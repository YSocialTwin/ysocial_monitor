"""Public command line. Never include a profile or state file in a distribution."""
import argparse
import csv
import json
import os
import sqlite3
import sys
import time
from threading import Event, Thread

from . import __version__, engine as E, settings


def init(name, path):
    config, _ = settings.paths(name)
    db = settings.absolute(path).resolve() if path else settings.discover()
    if not db.is_file():
        raise ValueError("Database not found")
    config.parent.mkdir(parents=True, mode=0o700, exist_ok=True)
    with config.open("x", encoding="utf-8") as file:
        for key, value in (settings.DEFAULTS | {"database": str(db)}).items():
            file.write(f"{key} = {json.dumps(value, ensure_ascii=False)}\n")
    print(config)


def report(snapshot, fmt):
    from .ui import summary, bar
    from .i18n import label, model
    if fmt == "text":
        print(*summary(snapshot), sep="\n")
        for row in snapshot["rows"]:
            print(row["id"], label(row["cat"]), row["name"], bar(row["frac"]), model(row),
                  label(row["health"]), label(row["storage"]))
        return
    # Deliberately exclude free-form strings, file paths, process IDs and log messages.
    keys = ("id", "cat", "frac", "eta", "speed", "health", "storage", "bytes", "restarts")
    rows = [{k: row.get(k) for k in keys} for row in snapshot["rows"]]
    if fmt == "json":
        print(json.dumps({"timestamp": snapshot["t"], "experiments": rows}, allow_nan=False))
    else:
        writer = csv.DictWriter(sys.stdout, fieldnames=keys)
        writer.writeheader()
        writer.writerows(rows)


def run():
    parser = argparse.ArgumentParser(description="YSocial Monitor · SQLite edition")
    parser.add_argument("--version", action="version", version=__version__)
    parser.add_argument("--profile", default="default", metavar="NAME")
    parser.add_argument("command", nargs="?", default="run",
                        choices=("init","check","run","collect","sample","attach","snapshot","profiles","serve","token","cert","web-restart"))
    parser.add_argument("action", nargs="?", choices=("add","list","revoke"), help="for token")
    parser.add_argument("name", nargs="?", help="token name")
    parser.add_argument("--user", metavar="EMAIL", help="token add: limit the token to this YSocial account")
    parser.add_argument("--host", help="IP address for serve")
    parser.add_argument("--port", type=int, help="port for serve")
    parser.add_argument("--database", help="absolute SQLite path for init")
    parser.add_argument("--format", choices=("text","csv","json"), default="text")
    parser.add_argument("--once", action="store_true", help="alias for snapshot")
    parser.add_argument("--cached", action="store_true", help="only use the saved sample")
    parser.add_argument("--requested", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--units", metavar="FOLDER", help="web-restart: write the systemd units for the app")
    args = parser.parse_args()
    cmd = "snapshot" if args.once else args.command
    if args.database and cmd != "init":
        parser.error("--database is only valid for init")
    if cmd != "token" and (args.action or args.name):
        parser.error("unexpected arguments")
    if cmd == "token" and not args.action:
        parser.error("use token add NAME, token list or token revoke NAME")
    if cmd != "serve" and (args.host or args.port is not None):
        parser.error("--host and --port are only valid for serve")
    if args.user and (cmd, args.action) != ("token", "add"):
        parser.error("--user is only valid for token add")
    if cmd == "cert":
        from . import api
        return api.make_certificate(settings.paths(args.profile)[0].parent, args.host)
    if cmd == "profiles":
        for file in sorted(settings.paths("default")[0].parent.glob("*.toml")):
            print(E.clean(file.stem))
        return
    if cmd == "init":
        return init(args.profile, args.database)
    cfg, state = settings.load(args.profile)
    E.configure(cfg, state)
    if cmd == "check":
        rows, _, _ = E.query()
        print(f"SQLite OK · {len(rows)} experiments")
        if E.ARCHIVE and not E.mounted_ok():
            raise ValueError("Archive mount unavailable or mismatched")
        return
    state.mkdir(parents=True, mode=0o700, exist_ok=True)
    if state.is_symlink() or state.stat().st_uid != os.getuid() or state.stat().st_mode & 0o077:
        raise ValueError("Profile state must be a private directory owned by the current user (0700)")
    if cmd == "token":
        from . import api
        return api.manage_tokens(state, args.action, args.name, args.user)
    if cmd == "web-restart":
        from . import webctl
        if args.units:
            if not cfg["web_url"]:
                raise ValueError("Set web_url in the profile first")
            return webctl.units(args.profile, cfg["web_url"], state, settings.absolute(args.units))
        return webctl.perform(cfg, state, args.requested)
    if cmd == "serve":
        from . import api
        settings.validate({"api_host": args.host or cfg["api_host"],
                           "api_port": cfg["api_port"] if args.port is None else args.port})
        return api.serve(state, args.profile, args.host or cfg["api_host"],
                         cfg["api_port"] if args.port is None else args.port,
                         cfg["api_tls_cert"], cfg["api_tls_key"],
                         cfg["api_login"], cfg["api_token_days"])
    if cmd in ("collect","sample"):
        E.query()
        return E.collect(cmd == "sample")
    if cmd == "snapshot":
        if not args.cached:
            try:
                E.collect(True)
            except BlockingIOError:
                pass  # The daemon owns the collector lock.
        snap = E.read()
        if time.time() - snap["t"] > 3 * E.PERIOD:
            print("Warning: stale snapshot", file=sys.stderr)
        return report(snap, args.format)
    from .ui import launch
    if cmd == "attach":
        return launch()
    E.query()
    stop = Event()
    errors = []

    def worker():
        try:
            E.collect(stop=stop)
        except BlockingIOError:
            pass  # Attach to the existing collector.
        except Exception as exc:
            errors.append(exc)

    thread = Thread(target=worker, daemon=True)
    thread.start()
    try:
        # Fail early on state/profile mismatches before starting the terminal UI.
        thread.join(0.25)
        if errors:
            raise errors[0]
        launch()
    finally:
        stop.set()
        thread.join(3)


def main():
    os.umask(0o077)
    try:
        run()
    except KeyboardInterrupt:
        return 130
    except (OSError, sqlite3.Error, ValueError, RuntimeError) as exc:
        print("ysocial-monitor:", E.clean(exc), file=sys.stderr)
        return 1
    return 0
