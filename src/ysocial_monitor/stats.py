"""``ysocial-stats``: the statistics of one experiment, computed and stored by the SimulationShelf plugin.

The plugin runs under the Python of YSocial (it needs its libraries), so it is reached through
``shelf_bridge.py`` in a separate process. Nothing is written outside SimulationShelf's own folder.
"""
import argparse
import json
import re
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import zipfile
from collections import Counter
from contextlib import closing
from pathlib import Path

import psutil

from . import __version__, engine as E, export, logs, report, settings

BRIDGE = Path(__file__).with_name("shelf_bridge.py")
READ_TIMEOUT = 120
COMPUTE_TIMEOUT = 6 * 3600


class Cancelled(Exception):
    """A computation stopped on request."""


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


def of_process(process, root):
    """The Pythons a process of YSocial may be running with."""
    info = process.info
    command = info["cmdline"] or []
    if not command or not info["uids"] or info["uids"].real != os.getuid():
        return []
    named = any("y_social" in Path(part).name for part in command[:4])
    if not named:
        # Started otherwise (python -m, gunicorn, a wrapper): a process working in the YSocial folder.
        try:
            if Path(process.cwd()) != root:
                return []
        except (psutil.Error, OSError):
            return []
    try:
        environment = process.environ()
    except (psutil.Error, OSError):
        environment = {}
    # A virtual environment is seen in the command or in the environment, not in the executable.
    found = []
    first = command[0]
    if os.path.isabs(first):
        found.append(first)
    elif os.sep not in first:
        found.append(shutil.which(first, path=environment.get("PATH", "")) or "")
    for variable in ("VIRTUAL_ENV", "CONDA_PREFIX"):
        if environment.get(variable):
            found.append(str(Path(environment[variable]) / "bin" / "python"))
    try:
        found.append(process.exe())
    except (psutil.Error, OSError):
        pass
    return [p for p in found if Path(p).name.startswith("python")]


def pythons():
    """Where the Python of YSocial may be, best first."""
    if E.CFG["stats_python"]:
        return [str(E.absolute(E.CFG["stats_python"]))]
    root = E.EXP.parent.parent
    found = []
    for process in psutil.process_iter(["pid", "uids", "cmdline"]):
        found += of_process(process, root)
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
    tried = pythons()
    for python in tried:
        try:
            facts = run(python, "check", request(""), 60)
        except Unavailable as exc:
            problem = f"{python}: {exc}"
            continue
        with _guard:
            _working[key] = python, facts
        return python, facts
    raise Unavailable("no_python", "No Python can load SimulationShelf; set stats_python in the profile to the "
                                   f"Python that runs YSocial. Tried: {', '.join(tried) or 'none'}. Last error: {problem}")


def folder_name(db_name):
    """The folder of an experiment, from the database name YSocial records for it; None if there is none."""
    parts = str(db_name or "").replace("\\", "/").split("/")
    if len(parts) >= 3 and parts[0] == "experiments" and parts[1] not in ("", ".", ".."):
        return parts[1]
    if len(parts) == 1 and parts[0].startswith("experiments_"):
        return parts[0].removeprefix("experiments_")
    return None


def folder_of(experiment):
    with closing(E.ro(E.DB)) as db:
        row = db.execute("select db_name from exps where idexp=?", (experiment,)).fetchone()
    if not row:
        raise Unavailable("no_experiment", f"There is no experiment {experiment}.")
    name = folder_name(row[0])
    if not name:
        raise Unavailable("no_folder", "YSocial records no folder for this experiment.")
    return name


def uses_llm(experiment):
    """What YSocial records about the agents of the experiment using a language model; None if it says nothing."""
    try:
        with closing(E.ro(E.DB)) as db:
            row = db.execute("select llm_agents_enabled from exps where idexp=?", (experiment,)).fetchone()
    except Exception:       # an older dashboard database has no such column
        return None
    return None if not row or row[0] is None else bool(row[0])


def known_experiments(visible=None):
    """What the bridge needs to group experiments; ``visible`` limits them to what the caller may see."""
    with closing(E.ro(E.DB)) as db:
        rows = db.execute("select idexp, exp_name, db_name from exps order by idexp").fetchall()
    return [dict(id=number, name=E.clean(name or number), folder=folder_name(db_name))
            for number, name, db_name in rows
            if folder_name(db_name) and (visible is None or number in visible)]


_prints = {}      # experiments folder and folder -> [stamp of the configuration, fingerprint]
_loaded = set()   # state folders whose saved fingerprints have been read


def load_prints():
    """Reading hundreds of configurations takes minutes: what was read is kept across restarts."""
    with _guard:
        if str(E.DATA) in _loaded:
            return
        _loaded.add(str(E.DATA))
        try:
            saved = json.loads((E.DATA / "fingerprints.json").read_text(encoding="utf-8"))
            _prints.update({(str(E.EXP), name): value for name, value in saved[str(E.EXP)].items()})
        except (OSError, ValueError, KeyError, AttributeError):
            pass


def save_prints():
    with _guard:
        kept = {name: value for (root, name), value in _prints.items() if root == str(E.EXP)}
    write_state("fingerprints.json", {str(E.EXP): kept})


def copies_request(visible, **extra):
    load_prints()
    with _guard:
        known = {name: value for (root, name), value in _prints.items() if root == str(E.EXP)}
    return request("", experiments_list=known_experiments(visible), known=known, **extra)


def listing(visible=None, budget=None):
    """Per experiment: whether statistics are stored, and which others are copies of the same configuration.

    Returns them with the number of configurations still to be read, which is zero without a ``budget``.
    """
    python, _ = runtime()
    extra = {} if budget is None else dict(budget=budget, nice=10)
    raw = run(python, "list", copies_request(visible, **extra), COMPUTE_TIMEOUT if budget is None else 600)
    with _guard:
        _prints.update({(str(E.EXP), name): value for name, value in raw["known"].items()})
    save_prints()
    return raw["experiments"], raw.get("pending", 0)


def saved_listing():
    """The last list of copies written by ``save_listing``, so that it is there as soon as the API starts."""
    try:
        saved = json.loads((E.DATA / "copies.json").read_text(encoding="utf-8"))
        return saved["experiments"] if saved["of"] == str(E.EXP) else None
    except (OSError, ValueError, KeyError, TypeError):
        return None


def save_listing(found):
    write_state("copies.json", dict(of=str(E.EXP), experiments=found))


def seen_by(found, visible):
    """The list as who sees only ``visible`` experiments must get it: groups and their names are theirs."""
    kept = [e for e in found if e["id"] in visible]
    before, after = Counter(e["group"] for e in found), Counter(e["group"] for e in kept)
    changed = {group for group in after if group and after[group] != before[group]}
    if not changed:
        return kept
    names = {e["id"]: e["name"] for e in known_experiments(visible)}

    def name(group):
        own = [names[e["id"]] for e in kept if e["group"] == group and e["id"] in names]
        return os.path.commonprefix(own).rstrip("0123456789 _-.(#[") or (own[0] if own else None)
    return [e if e["group"] not in changed else
            dict(e, group=None, group_name=None) if after[e["group"]] < 2 else dict(e, group_name=name(e["group"]))
            for e in kept]


def write_state(name, value):
    """Replace a file of the profile's state at once; who cannot write there just computes again."""
    try:
        handle, temporary = tempfile.mkstemp(dir=E.DATA, prefix="writing")
        with os.fdopen(handle, "w", encoding="utf-8") as out:
            json.dump(value, out)
        os.replace(temporary, E.DATA / name)
    except OSError:
        pass


def copies_of(experiment, visible=None):
    """The experiment and its copies, by number."""
    found, _ = listing(visible)
    group = next((e["group"] for e in found if e["id"] == experiment), None)
    return [e["id"] for e in found if e["id"] == experiment or (group and e["group"] == group)]


def read(experiment, language="en", copies=False, visible=None, full=False):
    """One experiment or, with ``copies``, the median and spread over all the copies of its configuration."""
    return report.build(read_raw(experiment, copies, visible), language, full)


def read_raw(experiment, copies=False, visible=None):
    """What ``read`` is built from, the same in every language."""
    python, _ = runtime()
    if copies:
        raw = run(python, "group", copies_request(visible, experiment=experiment), READ_TIMEOUT)
    else:
        raw = run(python, "read", request(folder_of(experiment)), READ_TIMEOUT)
    if "error" in raw:
        raise Unavailable(raw["error"], "The folder of this experiment is not on this machine.")
    return raw


def compute(experiment, force=False, progress=lambda value: None, null_model=False, copies=False, visible=None,
            cancel=None, found_copies=lambda ids: None):
    """Fill what is missing or outdated; returns the subjects that could not be read."""
    wanted = copies_of(experiment, visible) if copies else [experiment]
    found_copies(wanted)
    failed = []
    for number, one in enumerate(wanted):
        if cancel and cancel.is_set():
            raise Cancelled
        started = time.monotonic()
        try:
            found = compute_one(one, force, lambda v, n=number: progress((n + v) / len(wanted)), null_model, cancel)
        except Unavailable as exc:
            if not copies:
                raise
            print(f"statistics of #{one}: {E.clean(exc)}", file=sys.stderr, flush=True)
            found = [exc.code]      # one broken copy does not stop the others
        print(f"statistics of #{one} ({number + 1}/{len(wanted)}): {round(time.monotonic() - started)} s"
              + (f", not computed: {', '.join(found)}" if found else ""), file=sys.stderr, flush=True)
        failed += [f"#{one} {name}" if copies else name for name in found]
    return failed


# Settings that say where something runs: shown as hidden whatever their value looks like.
PLACE = re.compile(r"(?i)(^|[._ ])(\w*(host|address|url|uri|endpoint|server_ip|ip)|llm|llm_v|base_url|path|folder|dir)$")
SECRET = re.compile(r"(?i)api_?key|password|passwd|secret|(^|_)token$|^email$")


HOSTPORT = re.compile(r"(?<![\w.-])(?:localhost|(?:[\w-]+\.)+[A-Za-z]{2,}):\d{2,5}\b")


def shown(value, key=""):
    """A setting or a configuration without addresses, paths, e-mails and keys."""
    if isinstance(value, dict):
        return {str(k): shown(v, str(k)) for k, v in value.items()}
    if isinstance(value, list):
        return [shown(v, key) for v in value]
    if isinstance(value, str) and value:
        if SECRET.search(key):
            return "***"
        if PLACE.search(key):
            return "<hidden>"
        value = HOSTPORT.sub("<url>", value)
        return "\n".join(logs.hide(line, None) for line in value.split("\n"))
    return value


def configuration(experiment):
    """``parameters`` (name → value) and ``files`` of an experiment."""
    python, _ = runtime()
    raw = run(python, "config", request(folder_of(experiment)), READ_TIMEOUT)
    if "error" in raw:
        raise Unavailable(raw["error"], "The folder of this experiment is not on this machine.")
    raw["parameters"] = {key: shown(value, key) for key, value in raw["parameters"].items()}
    raw["documents"] = shown(raw.get("documents") or {})
    # Logs and backups are not part of how a run was set up.
    listed = [f for f in raw["files"] if f["kind"] not in ("log", "extra")]
    raw["files"] = [dict(path=f["path"], kind=f["kind"], size=f["size"], viewable=f["kind"] == "configuration")
                    for f in listed]
    raw["total"], raw["size"] = len(listed), sum(f["size"] for f in listed)
    return raw


def configuration_file(experiment, path):
    """One configuration file as text, filtered like the parameters."""
    python, _ = runtime()
    raw = run(python, "file", request(folder_of(experiment), path=path), READ_TIMEOUT)
    if "error" in raw:
        raise Unavailable(raw["error"], "This file cannot be shown.")
    if "json" in raw:
        text = json.dumps(shown(raw["json"]), indent=2, ensure_ascii=False)
    else:
        text = shown(raw["text"])
    return dict(path=path, text=text, truncated=raw["truncated"], unreadable=raw.get("unreadable", False))


def stop_when(cancel, process):
    """End a computation when asked. Results are stored one subject at a time, each in one transaction."""
    while process.poll() is None:
        if cancel.wait(0.5):
            process.kill()
            return


def compute_one(experiment, force, progress, null_model, cancel=None):
    python, _ = runtime()
    text = request(folder_of(experiment), force=force, null_model=null_model is True,
                   hourly=null_model == "hourly")
    result = None
    with tempfile.TemporaryFile("w+", errors="replace") as errors:  # a pipe nobody reads would fill
        process = subprocess.Popen(command(python, "compute"), stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                   stderr=errors, text=True)
        timer = threading.Timer(COMPUTE_TIMEOUT, process.kill)
        timer.start()
        if cancel:
            threading.Thread(target=stop_when, args=(cancel, process), daemon=True).start()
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
        if cancel and cancel.is_set() and (result is None or "error" in result):
            raise Cancelled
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


def export_zip(experiment, target, language, copies=False, visible=None):
    """The data of the charts as CSV files in a ZIP; with ``copies``, the median and each copy."""
    wanted = [(experiment, False, f"experiment_{experiment}")]
    if copies:
        wanted = [(experiment, True, "median")] + [(one, False, f"experiment_{one}")
                                                   for one in copies_of(experiment, visible)]
    written = 0
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as out:
        for number, together, folder in wanted:
            for file in export.files(read(number, language, together, visible, full=True)):
                out.writestr(f"{folder}/{file['name']}", file["text"])
                written += 1
    return written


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
                        span = f"  ({item['range']})" if "range" in item else ""
                        out(f"  {item['label']}: {item['value']}{span}")
                elif block["type"] == "chart":
                    last = []
                    if block["kind"] == "line":
                        for series in block["series"]:
                            values = [v for v in series["y"] if v is not None]
                            if values:
                                names = block.get("y_categories")
                                value = names[values[-1]] if names else report.number(values[-1], data["lang"])
                                last.append(f"{series['name']} {value}")
                    out(f"  [{block['title']}] " + "; ".join(last))
                    if block.get("comment"):
                        out(f"    {block['comment']}")
                elif block["type"] == "bars":
                    out(f"  [{block['title']}] " + "; ".join(f"{i['label']} {i['text']}" for i in block["items"]))
                    if block.get("comment"):
                        out(f"    {block['comment']}")
                elif block["type"] == "compute":
                    out(f"  {block['text']} (ysocial-stats compute ID --null-model)")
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
    parser.add_argument("command", choices=("check", "show", "compute", "copies", "export"))
    parser.add_argument("experiment", nargs="?", type=int, help="experiment number, as shown by the monitor")
    parser.add_argument("--lang", choices=("en", "it"))
    parser.add_argument("--json", action="store_true", help="show: the data the app receives")
    parser.add_argument("--output", metavar="FILE", help="export: the ZIP to write (statistics_ID.zip)")
    parser.add_argument("--force", action="store_true", help="compute: also what is up to date")
    parser.add_argument("--all", action="store_true",
                        help="show: median over the copies of the experiment; compute: every copy; "
                             "export: the median and each copy")
    parser.add_argument("--null-model", action="store_true", help="compute: also the test against chance (slow)")
    args = parser.parse_args(argv)
    if args.command in ("show", "compute", "export") and args.experiment is None:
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
        elif args.command == "copies":
            found, _ = listing()
            names = {e["id"]: e["name"] for e in known_experiments()}
            for group in dict.fromkeys(e["group"] for e in found if e["group"]):
                members = [e for e in found if e["group"] == group]
                print(f"{members[0]['group_name']} ({len(members)} copies)")
                for e in members:
                    print(f"  #{e['id']}  {names[e['id']]}  [statistics: {e['stats']}]")
            single = [e for e in found if not e["group"]]
            for e in single:
                print(f"#{e['id']}  {names[e['id']]}  [statistics: {e['stats']}]")
        elif args.command == "export":
            target = args.output or f"statistics_{args.experiment}.zip"
            print(f"{export_zip(args.experiment, target, language, args.all)} CSV files in {target}")
        elif args.command == "show":
            data = read(args.experiment, language, args.all)
            print(json.dumps(data, ensure_ascii=False)) if args.json else show(data)
        else:
            def progress(value):
                print(f"\r{int(100 * value):3d}%", end="", file=sys.stderr, flush=True)
            failed = compute(args.experiment, args.force, progress, args.null_model, args.all)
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
