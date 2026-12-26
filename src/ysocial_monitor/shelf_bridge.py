"""Runs under the Python of YSocial, next to the installed SimulationShelf plugin; never imported by the monitor.

Usage: python shelf_bridge.py MODE, with a JSON request on standard input. ``check`` says whether the plugin
loads, ``read`` returns what SimulationShelf has stored for one experiment, ``compute`` fills what is missing
with the plugin's own code, so that the plugin and the monitor show the same numbers.
"""
import json
import os
import sys
from pathlib import Path

# Reading a larger database takes long: its totals are then only produced by ``compute``.
INLINE_LIMIT = 100 * 1024 * 1024


def emit(value):
    print(json.dumps(value, default=str), flush=True)


def prepare(request):
    sys.path.insert(0, request["plugin"])
    import hashlib

    from simshelf import __version__, config
    experiments = Path(request["experiments"]).resolve()
    # The same private home the plugin uses inside YSocial.
    key = hashlib.sha256(str(experiments).encode()).hexdigest()[:10]
    config.set_home(config.base_home() / f"ysocial-{key}")
    return experiments, __version__


def locate(experiments, name):
    from simshelf.core import index
    from simshelf.core.classify import classify
    from simshelf.core.dashboard import dashboard_records
    folder = experiments / name
    if name in ("", ".", "..") or Path(name).name != name or not folder.is_dir():
        return None, None
    found = classify(folder)
    row = dict(id=index.simulation_id(folder), path=str(folder), family=found.family,
               signature=index._signature(folder, dashboard_records(experiments).get(name)))
    return row, found


def subjects(family):
    from simshelf.metrics import network
    found = [("network", kind) for kind in network.kinds(family)]
    if family not in ("recruiting", "instant_messaging"):
        found.append(("visibility", ""))
    return found


def totals_kept(folder):
    """The plugin's last totals of this folder, however old, without reading the database."""
    import hashlib

    from simshelf.config import home_dir
    out = []
    for what in ("run", "ratios"):
        key = hashlib.sha1(f"{folder}|{what}".encode(errors="replace")).hexdigest()
        try:
            out.append(json.loads((home_dir() / "cache" / f"{what}-{key}.json").read_text(encoding="utf-8"))["value"])
        except (OSError, ValueError, KeyError):
            return None
    return out


def null_model(row):
    """Stored test against chance, and whether this Python could compute it; None where it does not apply."""
    try:
        from simshelf.metrics import exposure, nullmodel, store
    except ImportError:  # an older plugin
        return None
    if row["family"] not in exposure.FAMILIES:
        return None
    state = store.find([row], "nullmodel")[0]
    return dict(available=nullmodel.available(), value=store.get(row, "nullmodel") if state else None,
                computed=state["computed"] if state else None, stale=bool(state and state["stale"]))


def read(row, found):
    from simshelf.core import compare
    from simshelf.metrics import store
    folder = Path(row["path"])
    result = dict(family=row["family"], totals=None, results=[])
    try:
        small = found.database is not None and Path(found.database).stat().st_size <= INLINE_LIMIT
        if small:
            run, ratios = compare.measured(folder)
            result["totals"] = dict(run=run, ratios=ratios)
        else:
            kept = totals_kept(folder)
            if kept:
                result["totals"] = dict(run=kept[0], ratios=kept[1])
    except Exception as exc:  # a database being written, or one with an unexpected form
        print(f"totals: {type(exc).__name__}: {exc}", file=sys.stderr)
    try:
        result["population"] = compare.populations([folder])
    except Exception as exc:  # no such function in an older plugin, or an unexpected population file
        print(f"population: {type(exc).__name__}: {exc}", file=sys.stderr)
    try:
        result["null_model"] = null_model(row)
    except Exception as exc:
        print(f"null model: {type(exc).__name__}: {exc}", file=sys.stderr)
    for what, kind in subjects(row["family"]):
        state = store.find([row], what, kind)[0]
        value = store.get(row, what, kind) if state else None
        result["results"].append(dict(what=what, kind=kind, value=value,
                                      computed=state["computed"] if state else None,
                                      stale=bool(state and state["stale"])))
    return result


def compute(row, force, null=False):
    from simshelf.core import compare
    from simshelf.metrics import cache, store
    if hasattr(os, "nice"):
        os.nice(10)  # running simulations come first
    todo = []
    for what, kind in subjects(row["family"]):
        state = store.find([row], what, kind)[0]
        if force or not state or state["stale"]:
            todo.append((what, kind))
    if null:  # only on request: it is slow
        state = null_model(row)
        if state and state["available"] and (force or state["value"] is None or state["stale"]):
            from simshelf.metrics import nullmodel
            todo.append(("nullmodel", str(nullmodel.PERMUTATIONS)))
    steps, failed = len(todo) + 1, []
    last = [-1]

    def report(value):
        percent = min(99, int(100 * value))
        if percent > last[0]:
            last[0] = percent
            emit(dict(progress=percent / 100))

    report(0)
    try:
        compare.measured(Path(row["path"]))
    except Exception as exc:
        print(f"totals: {type(exc).__name__}: {exc}", file=sys.stderr)
        failed.append("totals")
    for number, (what, kind) in enumerate(todo, 1):
        def inside(done, total, number=number):
            report((number + done / (total or 1)) / steps)
        report(number / steps)
        if not cache.compute(row, what, kind, "day", inside):
            failed.append(f"{what} {kind}".strip())
    emit(dict(done=True, failed=failed, computed=len(todo)))


def main():
    # The monitor's own modules must not be importable by the plugin's libraries.
    if sys.path and Path(sys.path[0]).resolve() == Path(__file__).resolve().parent:
        del sys.path[0]
    mode = sys.argv[1]
    request = json.load(sys.stdin)
    experiments, version = prepare(request)
    if mode == "check":
        import simshelf.metrics.cache  # noqa: F401  (every dependency of the computations)
        from simshelf.config import home_dir
        return emit(dict(ok=True, version=version, home=str(home_dir())))
    row, found = locate(experiments, request["folder"])
    if row is None:
        return emit(dict(error="no_folder"))
    if mode == "read":
        return emit(read(row, found))
    compute(row, request.get("force", False), request.get("null_model", False))


if __name__ == "__main__":
    main()
