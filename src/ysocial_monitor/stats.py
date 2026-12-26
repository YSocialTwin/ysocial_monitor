"""``ysocial-stats``: the statistics of one experiment, computed and stored by the SimulationShelf plugin.

The plugin runs under the Python of YSocial (it needs its libraries), so it is reached through
``shelf_bridge.py`` in a separate process. Nothing is written outside SimulationShelf's own folder.
"""
import argparse
import json
import os
import subprocess
import sys
import tempfile
import threading
from contextlib import closing
from pathlib import Path

import psutil

from . import __version__, engine as E, report, settings

BRIDGE = Path(__file__).with_name("shelf_bridge.py")
READ_TIMEOUT = 120
COMPUTE_TIMEOUT = 6 * 3600


class Unavailable(Exception):
    """``code`` is stable (the app translates it); the message explains what to do."""

    def __init__(self, code, message):
        super().__init__(message)
        self.code = code


def plugin_folder():
    given = E.CFG["stats_plugin"]
    folder = E.absolute(given) if given else E.EXP.parent.parent / "external" / "SimulationShelf"
    if not (folder / "simshelf" / "metrics" / "cache.py").is_file():
        raise Unavailable("no_plugin", f"SimulationShelf is not installed in {folder} (profile option stats_plugin).")
    return folder


def pythons():
    """Where the Python of YSocial may be, best first."""
    if E.CFG["stats_python"]:
        return [str(E.absolute(E.CFG["stats_python"]))]
    found = []
    for process in psutil.process_iter(["pid", "uids", "cmdline"]):
        try:
            command = process.info["cmdline"] or []
            if not process.info["uids"] or process.info["uids"].real != os.getuid():
                continue
            if not any(Path(part).name in ("y_social.py", "y_social_launcher.py") for part in command[1:4]):
                continue
            # A virtual environment is seen in the command or in the environment, not in the executable.
            if os.path.isabs(command[0]) and "python" in Path(command[0]).name:
                found.append(command[0])
            virtual = process.environ().get("VIRTUAL_ENV")
            if virtual:
                found.append(str(Path(virtual) / "bin" / "python"))
        except (psutil.Error, OSError):
            continue
    root = E.EXP.parent.parent
    found += [str(root / name / "bin" / "python") for name in (".venv", "venv")]
    found.append(sys.executable)
    return [p for p in dict.fromkeys(found) if Path(p).is_file()]


def command(python, mode):
    return [python, str(BRIDGE), mode]


def request(folder, **extra):
    return json.dumps(dict(plugin=str(plugin_folder()), experiments=str(E.EXP), folder=folder, **extra))


def run(python, mode, text, timeout):
    try:
        done = subprocess.run(command(python, mode), input=text, capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        raise Unavailable("timeout", "SimulationShelf took too long to answer.") from None
    except OSError as exc:
        raise Unavailable("no_python", f"Cannot run {python}: {exc}") from None
    lines = done.stdout.strip().splitlines()
    if done.returncode or not lines:
        last = (done.stderr.strip().splitlines() or ["no output"])[-1]
        raise Unavailable("plugin_error", f"SimulationShelf failed: {E.clean(last)}")
    return json.loads(lines[-1])


_working = {}
_guard = threading.Lock()


def runtime():
    """``(python, facts)`` of a Python that can load the plugin."""
    key = (str(plugin_folder()), E.CFG["stats_python"], str(E.EXP))
    with _guard:
        if key in _working:
            return _working[key]
    problem = "no Python found"
    for python in pythons():
        try:
            facts = run(python, "check", request(""), 60)
        except Unavailable as exc:
            problem = f"{python}: {exc}"
            continue
        with _guard:
            _working[key] = python, facts
        return python, facts
    raise Unavailable("no_python", "No Python can load SimulationShelf; set stats_python in the profile to the "
                                   f"Python that runs YSocial. Last error: {problem}")


def folder_of(experiment):
    """The folder name of an experiment, from the database name YSocial records for it."""
    with closing(E.ro(E.DB)) as db:
        row = db.execute("select db_name from exps where idexp=?", (experiment,)).fetchone()
    if not row:
        raise Unavailable("no_experiment", f"There is no experiment {experiment}.")
    parts = str(row[0] or "").replace("\\", "/").split("/")
    if len(parts) >= 3 and parts[0] == "experiments" and parts[1] not in ("", ".", ".."):
        return parts[1]
    if len(parts) == 1 and parts[0].startswith("experiments_"):
        return parts[0].removeprefix("experiments_")
    raise Unavailable("no_folder", "YSocial records no folder for this experiment.")


def read(experiment, language="en"):
    python, _ = runtime()
    raw = run(python, "read", request(folder_of(experiment)), READ_TIMEOUT)
    if "error" in raw:
        raise Unavailable(raw["error"], "The folder of this experiment is not on this machine.")
    return report.build(raw, language)


def compute(experiment, force=False, progress=lambda value: None):
    """Fill what is missing or outdated; returns the subjects that could not be read."""
    python, _ = runtime()
    text = request(folder_of(experiment), force=force)
    result = None
    with tempfile.TemporaryFile("w+", errors="replace") as errors:  # a pipe nobody reads would fill
        process = subprocess.Popen(command(python, "compute"), stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                   stderr=errors, text=True)
        timer = threading.Timer(COMPUTE_TIMEOUT, process.kill)
        timer.start()
        try:
            process.stdin.write(text)
            process.stdin.close()
            for line in process.stdout:
                try:
                    message = json.loads(line)
                except ValueError:
                    continue
                if not isinstance(message, dict):
                    continue
                if "progress" in message:
                    progress(message["progress"])
                elif "done" in message or "error" in message:
                    result = message
            process.wait()
        finally:
            timer.cancel()
            if process.poll() is None:
                process.kill()
        if result is None or "error" in result:
            errors.seek(0)
            last = (errors.read().strip().splitlines() or ["stopped"])[-1]
            raise Unavailable("plugin_error", f"The computation failed: {E.clean(last)}")
    return result["failed"]


def choose_profile(name):
    """``default`` when it exists, else the only profile there is."""
    if name:
        return name
    folder = settings.paths("default")[0].parent
    names = sorted(p.stem for p in folder.glob("*.toml"))
    if "default" in names or len(names) != 1:
        return "default"
    return names[0]


def show(data, out=print):
    state = data["status"]
    if state["computed"]:
        out("Computed: " + report.when(state["computed"], data["lang"]) + (" (outdated)" if state["stale"] else ""))
    if state["missing"]:
        out("Not computed: " + ", ".join(state["missing"]))
    for section in data["sections"]:
        out(f"\n== {section['title']} ==")
        for group in section["groups"]:
            if group["title"]:
                out(f"\n-- {group['title']} --")
            for block in group["blocks"]:
                if block["type"] == "heading":
                    out(f"\n{block['title']}")
                elif block["type"] == "figures":
                    for item in block["items"]:
                        out(f"  {item['label']}: {item['value']}")
                elif block["type"] == "chart":
                    last = []
                    if block["kind"] == "line":
                        for series in block["series"]:
                            values = [v for v in series["y"] if v is not None]
                            if values:
                                last.append(f"{series['name']} {report.number(values[-1], data['lang'])}")
                    out(f"  [{block['title']}] " + "; ".join(last))
                    if block.get("comment"):
                        out(f"    {block['comment']}")
                elif block["type"] == "matrix":
                    out(f"  {block['title']}")
                    for row in block["rows"]:
                        out("    " + " ".join(f"{v:4d}" for v in row))
                elif block["type"] == "note":
                    out(f"  {block['text']}")


def main(argv=None):
    parser = argparse.ArgumentParser(prog="ysocial-stats",
                                     description="Statistics of an experiment, through the SimulationShelf plugin.")
    parser.add_argument("--version", action="version", version=__version__)
    parser.add_argument("--profile", metavar="NAME")
    parser.add_argument("command", choices=("check", "show", "compute"))
    parser.add_argument("experiment", nargs="?", type=int, help="experiment number, as shown by the monitor")
    parser.add_argument("--lang", choices=("en", "it"))
    parser.add_argument("--json", action="store_true", help="show: the data the app receives")
    parser.add_argument("--force", action="store_true", help="compute: also what is up to date")
    args = parser.parse_args(argv)
    if args.command != "check" and args.experiment is None:
        parser.error("give the experiment number")
    try:
        cfg, state = settings.load(choose_profile(args.profile))
        E.configure(cfg, state)
        language = args.lang or cfg["language"]
        if args.command == "check":
            python, facts = runtime()
            print(f"SimulationShelf {facts['version']} in {plugin_folder()}")
            print(f"Python: {python}")
            print(f"Results: {facts['home']}")
            print("Requests from the app: " + ("on" if cfg["stats_compute"] else "off (stats_compute = false)"))
        elif args.command == "show":
            data = read(args.experiment, language)
            print(json.dumps(data, ensure_ascii=False)) if args.json else show(data)
        else:
            def progress(value):
                print(f"\r{int(100 * value):3d}%", end="", file=sys.stderr, flush=True)
            failed = compute(args.experiment, args.force, progress)
            print("\r100%", file=sys.stderr)
            if failed:
                print("Could not be read: " + ", ".join(failed), file=sys.stderr)
                return 1
            print("Done.")
    except (Unavailable, ValueError, OSError) as exc:
        print(f"ysocial-stats: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
