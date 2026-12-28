"""Runs under the Python of YSocial, next to the installed SimulationShelf plugin; never imported by the monitor.

Usage: python shelf_bridge.py MODE, with a JSON request on standard input. ``check`` says whether the plugin
loads, ``read`` returns what SimulationShelf has stored for one experiment, ``compute`` fills what is missing
with the plugin's own code, so that the plugin and the monitor show the same numbers.
"""
import json
import os
import sys
import time
from pathlib import Path

# Reading a larger database takes long: its totals are then only produced by ``compute``.
INLINE_LIMIT = 100 * 1024 * 1024
MAX_VIEW = 200_000      # characters of a configuration file that are shown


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


def slim(value):
    """An hourly series without the degree counts: thousands of instants would make them huge."""
    if not value or not value.get("points"):
        return value
    return dict(value, points=[{k: v for k, v in point.items() if k not in ("degrees", "in_degrees", "out_degrees", "fits")}
                               for point in value["points"]])


def hourly_kinds(family):
    """Networks that can also be followed hour by hour; none with a plugin too old to keep them apart."""
    import inspect

    from simshelf.metrics import store
    if "granularity" not in inspect.signature(store.find).parameters:
        return []
    return [kind for what, kind in subjects(family) if what == "network"]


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


def stamp(folder):
    """Changes with the configuration files, which are all a fingerprint looks at."""
    return ";".join(f"{p.name}:{p.stat().st_size}:{p.stat().st_mtime_ns}" for p in sorted(folder.glob("*.json")))


def catalogue(experiments, request):
    """Each experiment of the request with its folder, its configuration and what is stored for it.

    ``known`` carries fingerprints from an earlier call: reading every configuration again is slow.
    """
    from simshelf.core import index
    from simshelf.core.classify import classify
    from simshelf.core.dashboard import dashboard_records
    from simshelf.core.replicas import fingerprint
    from simshelf.metrics import store
    records, known, found = dashboard_records(experiments), request.get("known") or {}, []
    # With a ``budget`` in seconds, only so long is spent on configurations not seen before: the others keep
    # ``replica`` None and are read by a later call. At least one is always read, so that the calls end.
    budget, started, fresh = request.get("budget"), time.monotonic(), 0
    for one in request["experiments_list"]:
        name = one["folder"]
        folder = experiments / name
        if name in ("", ".", "..") or Path(name).name != name or not folder.is_dir():
            continue
        try:
            seen, kept = stamp(folder), known.get(name)
            kind = classify(folder)
            if kept and kept[0] == seen:
                replica = kept[1]
            elif budget is not None and fresh and time.monotonic() - started > budget:
                replica = None
            else:
                replica, fresh = fingerprint(folder, kind), fresh + 1
            row = dict(id=index.simulation_id(folder), path=str(folder), family=kind.family,
                       signature=index._signature(folder, records.get(name)))
            states = [store.find([row], what, sub)[0] for what, sub in subjects(kind.family)]
            found.append(dict(id=one["id"], name=one["name"], folder=name, row=row, database=kind.database,
                              replica=replica, stamp=seen, states=states))
        except Exception as exc:  # one odd folder does not hide the others
            print(f"catalogue {name}: {type(exc).__name__}: {exc}", file=sys.stderr)
    return found


def listing(experiments, request):
    from simshelf.core.replicas import common_name
    found = catalogue(experiments, request)
    groups = {}
    for one in found:
        if one["replica"]:
            groups.setdefault(one["replica"], []).append(one)
    out = []
    for one in found:
        family = groups.get(one["replica"], [])
        ready = [s for s in one["states"] if s]
        state = ("none" if not ready else "partial" if len(ready) < len(one["states"])
                 else "stale" if any(s["stale"] for s in ready) else "ready")
        many = len(family) > 1
        out.append(dict(id=one["id"], stats=state, group=one["replica"] if many else None,
                        group_name=common_name([m["name"] for m in family]) if many else None))
    return dict(experiments=out, pending=sum(one["replica"] is None for one in found),
                known={one["folder"]: [one["stamp"], one["replica"]] for one in found if one["replica"] is not None})


def totals_of(folder, database):
    from simshelf.core import compare
    if database is not None and Path(database).stat().st_size <= INLINE_LIMIT:
        run, ratios = compare.measured(folder)
        return run, ratios
    return totals_kept(folder)


def summed_totals(members):
    """The totals of several copies: medians, with the bounds under ``ranges`` and ``series_ranges``."""
    from simshelf.core.aggregate import spread
    found = []
    for member in members:
        try:
            one = totals_of(Path(member["row"]["path"]), member["database"])
            if one:
                found.append(one)
        except Exception as exc:
            print(f"totals: {type(exc).__name__}: {exc}", file=sys.stderr)
    if not found:
        return None
    runs, ratios = [run for run, _ in found], [ratio or {} for _, ratio in found]
    ranges = {}

    def middle(key, values):
        value, low, high = spread(values)
        if key and len(found) > 1 and low is not None:
            ranges[key] = [low, high]
        return value

    def keys(dicts):
        return dict.fromkeys(k for d in dicts for k in d)

    run = {key: middle(None, [r.get(key) for r in runs]) for key in ("agents", "days", "rounds")}
    run["metrics"] = {k: middle(k, [(r.get("metrics") or {}).get(k) for r in runs])
                      for k in keys(r.get("metrics") or {} for r in runs)}
    run["errors"] = dict(count=middle(None, [(r.get("errors") or {}).get("count") for r in runs]))
    run["llm"] = {k: middle(None, [(r.get("llm") or {}).get(k) for r in runs])
                  for k in ("calls", "input_tokens", "output_tokens")}
    run["series"], run["series_ranges"] = {}, {}
    for key in keys(r.get("series") or {} for r in runs):
        daily = [({int(d): v for d, v in (r.get("series") or {}).get(key, {}).items()}, r.get("days")) for r in runs]
        for day in sorted({d for counts, _ in daily for d in counts}):
            # A copy that ended earlier says nothing about this day.
            value, low, high = spread([counts.get(day, 0) for counts, days in daily
                                       if days is None or day < days or day in counts])
            run["series"].setdefault(key, {})[day] = value
            run["series_ranges"].setdefault(key, {})[day] = [low, high]
    out = {k: middle(k, [r.get(k) for r in ratios]) for k in keys(ratios)}
    run["ranges"] = ranges
    return dict(run=run, ratios=out)


def group(experiments, request):
    """All the copies of one experiment seen as one, put together by the plugin's own functions."""
    from simshelf.core import aggregate, compare
    from simshelf.metrics import store
    asked, known = request["experiments_list"], request.get("known") or {}
    first = catalogue(experiments, dict(request, experiments_list=[e for e in asked if e["id"] == request["experiment"]]))
    if not first:
        return dict(error="no_folder")
    target = first[0]
    # Only what can be a copy is looked at: going through every experiment takes long.
    others = [e for e in asked if e["id"] != target["id"]
              and (known.get(e["folder"]) is None or known[e["folder"]][1] == target["replica"])]
    everyone = first + catalogue(experiments, dict(request, experiments_list=others))
    members = sorted((one for one in everyone
                      if one is target or (target["replica"] and one["replica"] == target["replica"])),
                     key=lambda one: one["id"])
    result = dict(family=target["row"]["family"], copies=len(members), totals=summed_totals(members), results=[])
    try:  # copies share their population: the first one speaks for all
        result["population"] = compare.populations([Path(members[0]["row"]["path"])])
    except Exception as exc:
        print(f"population: {type(exc).__name__}: {exc}", file=sys.stderr)
    for what, kind in subjects(result["family"]):
        rows = [m["row"] for m in members]
        states = store.find(rows, what, kind)
        ready = [(row, state) for row, state in zip(rows, states) if state]
        value = None
        if ready:
            try:
                value = aggregate.series([store.get(row, what, kind) for row, _ in ready],
                                         [compare_agents(row) for row, _ in ready])
            except Exception as exc:
                print(f"{what} {kind}: {type(exc).__name__}: {exc}", file=sys.stderr)
        result["results"].append(dict(what=what, kind=kind, value=value, of=len(rows), used=len(ready),
                                      computed=min(s["computed"] for _, s in ready) if ready else None,
                                      stale=any(s["stale"] for _, s in ready)))
    for kind in hourly_kinds(result["family"]):
        rows = [m["row"] for m in members]
        ready = [(row, state) for row, state in zip(rows, store.find(rows, "network", kind, "hour")) if state]
        value = None
        if ready:
            try:
                value = aggregate.series([slim(store.get(row, "network", kind, "hour")) for row, _ in ready],
                                         [compare_agents(row) for row, _ in ready])
            except Exception as exc:
                print(f"hourly {kind}: {type(exc).__name__}: {exc}", file=sys.stderr)
        result.setdefault("hourly", []).append(dict(kind=kind, value=value, of=len(rows), used=len(ready)))
    try:
        states = [null_model(m["row"]) for m in members]
        if states[0]:
            values = [s["value"] for s in states if s["value"] and "unavailable" not in s["value"]]
            value = None
            if len(values) == 1 and len(members) == 1:
                value = values[0]
            elif values:
                value = aggregate.nullmodel(values)
            result["null_model"] = dict(available=states[0]["available"], value=value, of=len(members),
                                        stale=any(s["stale"] for s in states))
    except Exception as exc:
        print(f"null model: {type(exc).__name__}: {exc}", file=sys.stderr)
    return result


def compare_agents(row):
    """How many agents the simulation has, to express network measures per agent."""
    from simshelf.core.classify import classify
    from simshelf.adapters import population
    try:
        return len(population.load_agents(classify(Path(row["path"])).population)) or None
    except Exception:
        return None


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
    for kind in hourly_kinds(row["family"]):
        state = store.find([row], "network", kind, "hour")[0]
        value = slim(store.get(row, "network", kind, "hour")) if state else None
        result.setdefault("hourly", []).append(dict(kind=kind, value=value))
    return result


def compute(row, force, null=False, hourly=False):
    from simshelf.core import compare
    from simshelf.metrics import cache, store
    if hasattr(os, "nice"):
        os.nice(10)  # running simulations come first
    todo = []
    for what, kind in [] if hourly else subjects(row["family"]):
        state = store.find([row], what, kind)[0]
        if force or not state or state["stale"]:
            todo.append((what, kind, "day"))
    for kind in hourly_kinds(row["family"]) if hourly else []:   # only on request: thousands of instants
        state = store.find([row], "network", kind, "hour")[0]
        if force or not state or state["stale"]:
            todo.append(("network", kind, "hour"))
    if null:  # only on request: it is slow
        state = null_model(row)
        if state and state["available"] and (force or state["value"] is None or state["stale"]):
            from simshelf.metrics import nullmodel
            todo.append(("nullmodel", str(nullmodel.PERMUTATIONS), "day"))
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
    for number, (what, kind, granularity) in enumerate(todo, 1):
        def inside(done, total, number=number):
            report((number + done / (total or 1)) / steps)
        report(number / steps)
        if not cache.compute(row, what, kind, granularity, inside):
            failed.append(f"{what} {kind}".strip() + (" hourly" if granularity == "hour" else ""))
    emit(dict(done=True, failed=failed, computed=len(todo)))


def configuration(experiments, request, mode):
    """The parameters and the files of an experiment as the plugin lists them, or one configuration file.

    The plugin masks the secrets it knows; the monitor takes out paths and addresses before answering.
    """
    from simshelf.adapters.mask import mask
    from simshelf.core import compare, detail
    row, found = locate(experiments, request["folder"])
    if row is None:
        return dict(error="no_folder")
    folder = Path(row["path"])
    listed = detail.files(folder, found)
    if mode == "config":
        documents = dict(server=detail.server(found)["raw"],
                         clients=[dict(name=c["name"], data=c["raw"]) for c in detail.clients(found)])
        return dict(parameters=compare._parameters_of(folder), documents=documents, files=listed["files"],
                    total=listed["total"], size=listed["size"])
    wanted = request["path"]
    one = next((f for f in listed["files"] if f["path"] == wanted and f["kind"] == "configuration"), None)
    path = folder / wanted
    if one is None or not path.resolve().is_relative_to(folder.resolve()):
        return dict(error="no_file")
    with path.open("rb") as handle:
        data = handle.read(MAX_VIEW + 1)
    text = data[:MAX_VIEW].decode("utf-8", errors="replace")
    if wanted.endswith(".json"):
        try:
            return dict(json=mask(json.loads(text)), truncated=False)
        except ValueError:
            if len(data) <= MAX_VIEW:
                return dict(text="", truncated=False, unreadable=True)
            return dict(text="", truncated=True, unreadable=True)     # cut JSON cannot be masked
    return dict(text=text, truncated=len(data) > MAX_VIEW)


def main():
    # The monitor's own modules must not be importable by the plugin's libraries.
    if sys.path and Path(sys.path[0]).resolve() == Path(__file__).resolve().parent:
        del sys.path[0]
    mode = sys.argv[1]
    request = json.load(sys.stdin)
    if request.get("nice"):
        os.nice(request["nice"])      # a look nobody waits for leaves the machine to the simulations
    experiments, version = prepare(request)
    if mode == "check":
        import simshelf.metrics.cache  # noqa: F401  (every dependency of the computations)
        from simshelf.config import home_dir
        return emit(dict(ok=True, version=version, home=str(home_dir())))
    if mode == "list":
        return emit(listing(experiments, request))
    if mode == "group":
        return emit(group(experiments, request))
    if mode in ("config", "file"):
        return emit(configuration(experiments, request, mode))
    row, found = locate(experiments, request["folder"])
    if row is None:
        return emit(dict(error="no_folder"))
    if mode == "read":
        return emit(read(row, found))
    compute(row, request.get("force", False), request.get("null_model", False), request.get("hourly", False))


if __name__ == "__main__":
    main()
