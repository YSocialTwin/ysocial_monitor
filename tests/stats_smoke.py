"""ysocial-stats and its API, against a stand-in for the SimulationShelf plugin. Synthetic data only.

Set SIMSHELF_PLUGIN (and run with a Python that has networkx and flask) to try the real plugin too.
"""
import json
import zipfile
import io
import csv
import os
import sqlite3
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from threading import Thread
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from ysocial_monitor import api, engine as E, logs, report, settings, stats, export, setup_view

STUB = {
    "__init__.py": "__version__ = '0-stub'\n",
    "config.py": """
import os
from pathlib import Path
_home = None
def set_home(path):
    global _home
    _home = path
def base_home():
    return Path(os.environ['SIMSHELF_HOME'])
def home_dir():
    path = _home or base_home()
    path.mkdir(parents=True, exist_ok=True)
    return path
""",
    "core/__init__.py": "",
    "core/index.py": """
def simulation_id(path):
    return path.name
def _signature(folder, record):
    return str(sorted((p.name, p.stat().st_size) for p in folder.iterdir()))
""",
    "core/classify.py": """
class Found:
    def __init__(self, folder):
        self.family = 'microblogging'
        self.database = folder / 'database_server.db'
def classify(folder):
    return Found(folder)
""",
    "core/dashboard.py": "def dashboard_records(path):\n    return {}\n",
    "core/compare.py": """
def measured(folder):
    return ({'agents': 3, 'days': 2, 'rounds': 48, 'metrics': {'posts': 1234}}, {'toxicity': 0.25})
""",
    "adapters/__init__.py": "",
    "adapters/population.py": "def load_agents(found):\n    return []\n",
    "core/replicas.py": """
def fingerprint(folder, found):
    return (folder / 'config.json').read_text() if (folder / 'config.json').exists() else ''
def common_name(names):
    return names[0].split()[0]
""",
    "core/aggregate.py": """
import statistics
def spread(values):
    known = sorted(v for v in values if v is not None)
    return (statistics.median(known), known[0], known[-1]) if known else (None, None, None)
def series(members, agents):
    if len(members) == 1:
        return members[0]
    points = []
    for row in zip(*(m['points'] for m in members)):
        point = {'x': row[0]['x'], 'n': len(row)}
        for key in row[0]:
            if key not in ('x', 'degrees', 'fits'):
                point[key], point[key + ':lo'], point[key + ':hi'] = spread([p.get(key) for p in row])
        points.append(point)
    return {'points': points}
def nullmodel(members):
    return members[0]
""",
    "metrics/__init__.py": "",
    "metrics/network.py": "def kinds(family):\n    return ('follow',)\n",
    "metrics/store.py": """
import json
from ..config import home_dir
def _file(row, what, kind):
    return home_dir() / f"{row['id']}-{what}-{kind}.json"
def find(rows, what, kind=''):
    out = []
    for row in rows:
        try:
            kept = json.loads(_file(row, what, kind).read_text())
            out.append({'computed': 100.0, 'stale': kept['signature'] != row['signature']})
        except OSError:
            out.append(None)
    return out
def get(row, what, kind=''):
    return json.loads(_file(row, what, kind).read_text())['value']
def put(row, value, what, kind=''):
    _file(row, what, kind).write_text(json.dumps({'signature': row['signature'], 'value': value}))
""",
    "metrics/exposure.py": "FAMILIES = ('microblogging',)\n",
    "metrics/nullmodel.py": "PERMUTATIONS = 300\ndef available():\n    return True\n",
    "metrics/cache.py": """
from . import store
def compute(row, what, kind, granularity, progress):
    if what == 'nullmodel':
        one = {'c_mean': .5, 'null_mean': .2, 'null_sd': .1, 'z': 3.0, 'p': .01, 'routing': 60.0,
               'histogram': [[.1, 4], [.2, 9]], 'bands': [{'x': 1, 'mean': .1, 'low': 0, 'high': .2}],
               'windows': [{'x': 1, 'null_mean': .1}]}
        store.put(row, {'permutations': int(kind), 'posts': one, 'comments': {'missing': 'exposure_none_written'}},
                  what, '')
        return True
    progress(1, 2)
    print('noise from a library')
    if what == 'network':
        value = {'points': [
            {'x': d, 'users': 40, 'active': 30 + d, 'edges': 10 * d, 'density': .01 * d, 'modularity': .5,
             'triangles': d, 'transitivity': .1, 'reciprocity': None, 'avg_degree': d / 2, 'components': 2,
             'largest_share': .9, 'isolates': 1, 'degrees': [[0, 1], [1, 20], [4, 19]],
             'fits': {'total': {'model': 'power_law', 'ks': .03, 'params': {}, 'curve': [[1, 1.0], [4, .5]]}}}
            for d in range(1, 301)]}
    else:
        value = {'points': [{'x': 1, 'served': 5, 'contents': 3, 'authors': 2, 'gini': .2, 'top10_share': .5,
                             'recsys:Random': 100.0, 'recsys_posts:Random': 25, 'recsys_requests': 5}],
                 'per_content': [[1, 2], [3, 1]], 'per_author': [[2, 2]], 'recommenders': ['Random'],
                 'recsys': {'modes': ['Random'], 'coverage': 0.5},
                 'exposure': {'posts': {'totals': {}, 'bands': [{'x': 2, 'c_median': -1.0}],
                                        'windows': [{'x': 1, 'c_mean': .4}]},
                              'comments': {'missing': 'exposure_none_written'}}}
    store.put(row, value, what, kind)
    return True
""",
}


def stub(folder):
    for name, text in STUB.items():
        path = folder / "simshelf" / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    return folder


def call(server, path, token, body=None, expect=200):
    data = None if body is None else json.dumps(body).encode()
    request = Request(f"http://127.0.0.1:{server.server_port}{path}", data=data,
                      headers={"Authorization": "Bearer " + token}, method="GET" if body is None else "POST")
    try:
        with urlopen(request, timeout=60) as answer:
            status, payload = answer.status, json.load(answer)
    except HTTPError as error:
        status, payload = error.code, json.load(error)
    assert status == expect, (path, status, payload)
    return payload


def blocks(data, kind):
    return [b for s in data["sections"] for g in s["groups"] for b in g["blocks"] if b["type"] == kind]


def check_report():
    """Everything the plugin's pages draw for one simulation reaches the report."""
    run = {"agents": 4, "days": 2, "rounds": 48, "metrics": {"posts": 8}, "errors": {"count": 1},
           "series": {"posts": {"0": 5, "1": 3}}, "llm": {"calls": 7, "input_tokens": 1, "output_tokens": 2}}
    point = {"users": 40, "active": 30, "edges": 1}
    fits = ["geometric", "power_law", "power_law"]
    network = {"points": [dict(point, x=d + 1, fits={"total": {"model": m, "ks": .2, "curve": []}})
                          for d, m in enumerate(fits)]}
    people = {"sizes": [4], "distributions": [
        {"name": "gender", "labels": ["female", "male"], "counts": [[3, 1]]},
        {"name": "nationality", "labels": ["Italian"], "counts": [[4]]},
        {"name": "custom_trait", "labels": ["a", "b"], "counts": [[2, 2]]}]}
    data = report.build(dict(family="microblogging", totals=dict(run=run, ratios={}), population=people,
                             results=[dict(what="network", kind="follow", value=network, computed=1.0,
                                           stale=False)]), "it")
    assert [s["key"] for s in data["sections"]] == ["overview", "population", "network"]
    assert [g["key"] for g in data["sections"][1]["groups"]] == ["who", "other"]
    gender = blocks(data, "bars")[0]
    assert gender["title"] == "Genere" and gender["items"][0] == dict(label="female", value=75.0, text="75% · 3")
    assert any("Nazionalità: Italian" in n["text"] for n in blocks(data, "note"))
    activity = next(c for c in charts(data) if c["title"] == "Attività nel tempo")
    assert activity["series"][0]["x"] == [1, 2] and activity["series"][0]["y"] == [5, 3]
    changes = next(c for c in charts(data) if c.get("y_categories"))
    assert changes["y_categories"] == ["Geometrica", "Legge di potenza"] and changes["series"][0]["y"] == [0, 1, 1]
    for language in ("en", "it"):
        lines = []
        stats.show(report.build(dict(family="x", totals=dict(run=run, ratios={}), population=people, results=[]),
                                language), lines.append)
        assert any("female 75% · 3" in line for line in lines)


def check_copies():
    """Values of several copies keep their median and their bounds."""
    b = report.Build("en")
    chart = b.over_days("Links", [{"x": 1, "edges": 5, "edges:lo": 3, "edges:hi": 9}, {"x": 2, "edges": 7}],
                        [("edges", "Links")])
    assert chart["series"][0]["lo"] == [3, 7] and chart["series"][0]["hi"] == [9, 7]
    assert b.figures([("Links", 5, 0, 3, 9), ("Users", 4, 0, 4, 4)])["items"] == [
        dict(label="Links", value="5", range="3 – 9"), dict(label="Users", value="4")]
    degrees = b.degree("Total degree", {"ccdf": [[1, 1.0], [4, .5]], "users": 3}, "degrees", "total")
    assert degrees["series"][0]["y"] == [1.0, .5]


def check_kept(server, token, state):
    """Readings and computations outlive the service; a copy asked for all of them is found from any."""
    from threading import Event
    real_read, real_compute, finish, asked = stats.read_raw, stats.compute, Event(), []

    def compute(experiment, force, progress, null_model, copies, visible, cancel, found):
        asked.append(experiment)
        found([1, 2])
        finish.wait(30)
        return ["#2 plugin_error"]

    other = None
    try:
        # What was read once is sent again without the plugin, by this service and by the next one.
        call(server, "/api/v1/experiments/1/stats?lang=it", token)
        stats.read_raw = lambda *args: (_ for _ in ()).throw(AssertionError("read again"))
        assert call(server, "/api/v1/experiments/1/stats?lang=en", token)["sections"]
        server.readings.memory.clear()
        assert call(server, "/api/v1/experiments/1/stats", token)["sections"]
        stats.read_raw = real_read

        stats.compute = compute
        call(server, "/api/v1/experiments/1/stats", token, {"scope": "group"}, expect=202)
        for _ in range(200):
            if server.jobs.find(2, True) and server.jobs.state(2, True)["state"] == "running":
                break
            time.sleep(0.1)
        seen = server.jobs.state(2, True)
        assert seen and seen["state"] == "running" and "members" not in seen and "asked_with" not in seen
        assert server.jobs.submit(2, copies=True)["state"] == "running" and not server.jobs.queue

        # A service started while it runs takes it up again.
        asked.clear()
        other = api.Server("127.0.0.1", 0, server.state, name="demo")
        for _ in range(200):
            if asked:
                break
            time.sleep(0.1)
        assert asked == [1] and other.jobs.state(2, True)["state"] == "running"
        finish.set()
        for jobs in (server.jobs, other.jobs):
            for _ in range(200):
                if jobs.state(1, True)["state"] == "done":
                    break
                time.sleep(0.1)
            assert jobs.state(2, True)["failed"] == ["#2 plugin_error"]
    finally:
        finish.set()
        stats.read_raw, stats.compute = real_read, real_compute
        if other:
            other.server_close()


def check_filter_and_tables():
    """Nothing that says where things run, or that opens something, leaves with a configuration."""
    given = dict(api_key="sk-abcdefgh12345678", llm="gpu.example.org:11434", server_url="http://10.0.0.1/v1",
                 database_uri="postgresql://u:pw@db/x", nested=dict(password="secret", ip="10.1.2.3"),
                 note="see /home/someone/private/x.txt, gpu.lab.example:8000 or a@b.example\nnext", threshold=0.7)
    text = json.dumps(stats.shown(given))
    for secret in ("abcdefgh", "example", "10.0.0.1", "10.1.2.3", "pw@", "secret\"", "someone"):
        assert secret not in text, (secret, text)
    assert stats.shown(given)["threshold"] == 0.7 and "\n" in stats.shown(given)["note"]

    fits = dict(total=dict(model="poisson", ks=0.1, params={}, curve=[], candidates=[
        dict(model="poisson", params={"λ": 2.0}, aic=10.0, ks=0.1), dict(model="geometric", params={}, aic=14.0, ks=0.2)]))
    points = [dict(x=x, users=10, edges=x, degrees=[[1, 10]], fits=fits) for x in (1, 2, 3)]
    raw = dict(family="microblogging", population=dict(sizes=[10], distributions=[]), hourly=[dict(kind="follow", value=None)],
               results=[dict(what="network", kind="follow", value=dict(points=points), computed=1, stale=False)])
    network = next(s for s in report.build(raw, "it", at=2)["sections"] if s["key"] == "network")
    blocks = network["groups"][0]["blocks"]
    assert next(b for b in blocks if b["type"] == "instants")["at"] == 2
    assert next(b for b in blocks if b["type"] == "table")["rows"][1][3] == "4"
    assert next(b for b in blocks if b["type"] == "compute")["subject"] == "hourly"
    assert any(b.get("per_agent") == 10 for b in blocks)

    visibility = lambda g: dict(family="x", results=[dict(what="visibility", kind="", value=dict(
        exposure=dict(posts=dict(totals=dict(gini_content=g, c_mean=0.1)))))])
    found = report.sensitivity([visibility(0.5), visibility(0.75)],
                               [{"server.seed": 1, "server.k": 1}, {"server.seed": 2, "server.k": 2}], "en")
    tables = [b for b in found if b["type"] == "table"]
    assert tables[0]["rows"] == [["server.k", "1", "2"]] and tables[1]["rows"][0][2] == "+0.25", tables
    assert not any(b["type"] == "table" and b["columns"][0] == "Parameter"
                   for b in report.sensitivity([visibility(0.5), visibility(0.75)], None, "en"))


def check_setup_view():
    """Parameters by subject: each in the form that suits it, unknown ones kept, idle parts left out."""
    client = dict(client_name="c", llm=dict(model="m", port=11434, llm_max_tokens=-1),
                  simulation=dict(num_days=3, note="remark", actions_likelihood=dict(post=3, share=1, cast=0),
                                  hourly_activity={"0": 0.5, "23": 0.5}, activity_profiles=dict(Night="0,1,x,30"),
                                  opinion_dynamics=None, something_new=7),
                  opinion_dynamics=dict(enabled=True, opinion_groups=dict(Low=[0, 0.5])))
    server = dict(platform_type="microblogging", address="<hidden>", database=dict(type="sqlite", sqlite=dict(a=1),
                                                                                  mysql=dict(b=2)))
    out = setup_view.arrange(dict(server=server, clients=[dict(name="c", data=client)]), "en")
    assert [h["value"] for h in out["highlights"]][:3] == ["Microblogging", "3", "1"], out["highlights"]
    found = {e["key"]: (s["key"], e) for c in out["components"] for s in c["subjects"]
             for g in s["groups"] for e in g["entries"]}
    share = found["simulation.actions_likelihood"][1]
    assert [i["text"] for i in share["items"]] == ["75%", "25%"] and share["unused"] == ["Cast"], share
    assert found["simulation.hourly_activity"][1]["values"][23] == 0.5
    assert found["simulation.activity_profiles"][1]["rows"][0]["hours"] == [0, 1]
    assert found["opinion_dynamics.opinion_groups"][1]["items"][0]["to"] == 0.5
    assert found["llm.port"][0] == "system" and found["llm.port"][1]["value"] == "11434"
    assert found["llm.llm_max_tokens"][1]["value"] == "No limit"
    assert "simulation.something_new" in found and "database.sqlite.a" in found
    assert not {"address", "simulation.note", "client_name", "database.mysql.b"} & set(found), sorted(found)
    # Archetypes are the client's to say, stress and reward the server's.
    both = dict(simulation=dict(agent_archetypes=dict(enabled=True), num_days=1), stress_reward=dict(enabled=True),
                stress_reward_enabled=True)
    off = dict(simulation=dict(agent_archetypes=dict(enabled=False)), stress_reward=dict(enabled=False))
    out = setup_view.arrange(dict(server=both, clients=[dict(name="c", data=off)]), "en")
    keys = {c["title"]: {e["key"] for s in c["subjects"] for g in s["groups"] for e in g["entries"]}
            for c in out["components"]}
    assert keys["Server"] == {"simulation.num_days", "stress_reward.enabled", "stress_reward_enabled"}, keys
    assert keys["Client"] == {"simulation.agent_archetypes.enabled"}, keys
    # Without LLM agents nothing about models is said, on either side.
    model = dict(llm=dict(model="m", temperature=0.9), llm_v=dict(model="v"), simulation=dict(num_days=1),
                 agents=dict(llm_agents=[], llm_v_agent="v", memory_backend="x", max_length_thread_reading=5),
                 logging=dict(enable_llm_usage_log=True))
    kept = {"simulation.num_days", "agents.max_length_thread_reading"}
    for agents, llm in (([], False), ([None], None)):
        model["agents"]["llm_agents"] = agents
        out = setup_view.arrange(dict(server=model, clients=[dict(name="c", data=model)]), "en", llm=llm)
        for part in out["components"]:
            found = {e["key"] for s in part["subjects"] for g in s["groups"] for e in g["entries"]}
            assert found == kept, (part["title"], found)
        shown = {h["label"]: h["value"] for h in out["highlights"]}
        assert shown["Model"] == "None (rules)" and "Temperature" not in shown, shown
    model["agents"]["llm_agents"] = ["m"]
    out = setup_view.arrange(dict(server={}, clients=[dict(name="c", data=model)]), "en", llm=True)
    assert {h["label"]: h["value"] for h in out["highlights"]}["Model"] == "m", out["highlights"]


def charts(data):
    return [b for s in data["sections"] for g in s["groups"] for b in g["blocks"] if b["type"] == "chart"]


def check_logs():
    """What leaves the machine from a log: the error, not where things are or who may use them."""
    hidden = logs.hide("open /home/someone/YSocial/y_web/experiments/abc/pop.json at http://10.1.2.3:5000/x?k=1 "
                       "from 192.168.0.7:80, api_key=abcdef123456 Authorization: Bearer XyZ.123 mail a.b@cnr.it "
                       "sk-proj-abcdefgh123456 C:\\Users\\me\\file.txt fe80::1ff:fe23:4567:890a")
    for secret in ("/home/", "someone", "10.1.2.3", "192.168", "abcdef123456", "XyZ.123", "a.b@cnr.it",
                   "sk-proj", "Users", "fe80"):
        assert secret not in hidden, (secret, hidden)
    assert "…/pop.json" in hidden and "…\\file.txt" in hidden, hidden
    assert logs.hide("done 3/5 rounds at 10:00:00") == "done 3/5 rounds at 10:00:00"
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp) / "abc"
        (folder / "logs").mkdir(parents=True)
        fatal = json.dumps(dict(timestamp="2026-01-02T03:04:05", level="ERROR", message="fatal runtime error",
                                error_type="ActorDiedError", traceback="Traceback\n  File /srv/x.py\nBoom: no"))
        (folder / "logs" / "abc:base_execution.log").write_text(
            json.dumps(dict(level="INFO", message="fine")) + "\n" + fatal + "\n" + fatal + "\n")
        (folder / "server.log").write_text("2026-01-01 10:00:00 INFO ok\n"
                                           "2026-01-01 10:00:01 ERROR - cannot reach /opt/ray/sock\n")
        outside = Path(tmp) / "outside.log"
        outside.write_text("ERROR private\n")
        (folder / "logs" / "link.log").symlink_to(outside)
        found = logs.errors(folder)
        assert [e["file"] for e in found] == ["server.log", "base_execution.log"], found
        assert found[0]["text"] == "ERROR - cannot reach …/sock", found
        assert found[1]["count"] == 2 and found[1]["text"].endswith("ActorDiedError · Boom: no"), found
        assert logs.errors(Path(tmp) / "none") == []


def check_cancel():
    """Asking to stop ends the process of the computation; waiting jobs are dropped."""
    from threading import Event
    process = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"])
    cancel = Event()
    Thread(target=stats.stop_when, args=(cancel, process), daemon=True).start()
    cancel.set()
    process.wait(timeout=10)
    real, started = stats.compute, Event()

    def slow(experiment, force, progress, null_model, copies, visible, cancel, found):
        started.set()
        if cancel.wait(30):
            raise stats.Cancelled
        return []

    stats.compute = slow
    try:
        jobs = api.Jobs()
        jobs.submit(1)
        assert started.wait(5)
        jobs.submit(2, null_model=True, copies=True)
        listed = {(j["experiment"], j["copies"]): j for j in jobs.all()}
        assert listed[1, False]["state"] == "running" and listed[2, True]["position"] == 1
        assert listed[2, True]["null_model"] is True
        assert jobs.cancel(2, True)["state"] == "cancelled" and jobs.cancel(2, True) is None
        assert jobs.cancel(1) and jobs.cancel(7) is None
        for _ in range(100):
            if jobs.state(1)["state"] == "cancelled":
                break
            time.sleep(0.05)
        assert jobs.state(1)["state"] == "cancelled" and not jobs.active()
    finally:
        stats.compute = real


def main():
    assert report.number(1234567, "it") == "1.234.567" and report.number(0.25, "en") == "0.25"
    assert report.number(None) == "–" and report.thin(range(1000), 120)[-1] == 999
    assert len(report.thin(range(1000), 120)) == 120
    check_report()
    check_copies()
    check_logs()
    check_cancel()
    check_filter_and_tables()
    check_setup_view()
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp).resolve()
        os.environ["SIMSHELF_HOME"] = str(tmp / "shelf")
        web = tmp / "demo/y_web"
        (web / "db").mkdir(parents=True)
        folder = web / "experiments/abc"
        folder.mkdir(parents=True)
        (folder / "database_server.db").write_bytes(b"x")
        database = web / "db/dashboard.db"
        d = sqlite3.connect(database)
        d.executescript("create table exps(idexp, db_name, exp_name);"
                        "insert into exps values(1,'experiments/abc/database_server.db','Alpha'),(2,'experiments/gone/x.db','Gone'),"
                        "(3,'experiments/../x.db','Bad');")
        d.commit()
        d.close()
        base = dict(database=str(database), experiments=str(web / "experiments"), stats_python=sys.executable)

        def configure(**more):
            E.configure(settings.DEFAULTS | base | more, tmp / "state")

        configure(stats_plugin=str(tmp / "nowhere"))
        try:
            stats.read(1)
        except stats.Unavailable as error:
            assert error.code == "no_plugin"
        else:
            raise AssertionError("a missing plugin must be said")

        # Without the plugin, which is optional, nothing is offered and nothing else is touched.
        configure(stats_plugin="", stats_compute=True)
        assert api.offered() == dict(access=True, stats=False, stats_compute=False, jobs=False, log_errors=False,
                                     sensitivity=False, show_config=False)
        rows = [dict(id=1)]
        E.read = lambda: dict(rows=rows, t=time.time())
        bare = tmp / "bare"
        bare.mkdir()
        key = "b" * 40
        api.save_tokens(bare, {"phone": dict(hash=api.digest(key), created=0)})
        server = api.Server("127.0.0.1", 0, bare, name="demo")
        server.RequestHandlerClass.log_message = lambda *args: None
        Thread(target=server.serve_forever, daemon=True).start()
        try:
            answer = call(server, "/api/v1/experiments/1/stats", key)
            assert not answer["available"] and answer["reason"] == "no_plugin" and not answer["can_compute"]
            call(server, "/api/v1/experiments/1/stats", key, {}, expect=404)
            assert server.jobs.state(1) is None
        finally:
            server.shutdown()

        # YSocial started with a bare "python" from a conda environment is found.
        import psutil
        conda = tmp / "conda"
        (conda / "bin").mkdir(parents=True)
        (conda / "bin" / "python").symlink_to(sys.executable)

        class Running:
            info = dict(uids=type("U", (), {"real": os.getuid()}), cmdline=["python", "y_social.py"])

            def environ(self):
                return dict(PATH=str(conda / "bin"), CONDA_PREFIX=str(conda))

            def cwd(self):
                raise psutil.AccessDenied()

            def exe(self):
                return str(conda / "bin" / "python")

        assert str(conda / "bin" / "python") in stats.of_process(Running(), web.parent)
        Running.info = dict(Running.info, cmdline=["bash", "other.sh"])
        assert stats.of_process(Running(), web.parent) == []

        configure(stats_plugin=str(stub(tmp / "plugin")))
        assert stats.runtime()[1]["version"] == "0-stub"
        for experiment, code in ((9, "no_experiment"), (2, "no_folder"), (3, "no_folder")):
            try:
                stats.read(experiment)
            except stats.Unavailable as error:
                assert error.code == code, (experiment, error.code)
            else:
                raise AssertionError(experiment)

        before = stats.read(1, "it")
        assert before["status"]["computed"] is None and len(before["status"]["missing"]) == 2
        assert [s["key"] for s in before["sections"]] == ["overview"]
        assert before["sections"][0]["title"] == "Panoramica"

        seen = []
        assert stats.compute(1, progress=seen.append) == []
        assert seen == sorted(seen) and seen[-1] > 0.5
        after = stats.read(1, "en")
        assert after["status"] == dict(computed=100.0, stale=False, missing=[])
        assert [s["key"] for s in after["sections"]] == ["overview", "network", "visibility"]
        assert max(len(c["series"][0]["x"]) for c in charts(after)) == report.LINE_POINTS
        degree = next(c for c in charts(after) if c["title"] == "Total degree")
        assert degree["log_x"] and degree["comment"].startswith("Best fit: Power law (good agreement")
        assert not any(c["title"] == "Reciprocity" for c in charts(after))     # nothing recorded, no chart
        json.dumps(after, allow_nan=False)
        (folder / "new-round").write_bytes(b"1")
        assert stats.read(1)["status"]["stale"]
        assert stats.compute(1) == [] and not stats.read(1)["status"]["stale"]

        titles = [c["title"] for c in charts(after)]
        for wanted in ("Recommendations per content", "Recommendations per author", "Posts recommended per day",
                       "Median C by band of visibility"):
            assert wanted in titles, (wanted, titles)
        assert any("covers 50% of" in n["text"] for n in blocks(after, "note"))
        assert [b["subject"] for b in blocks(after, "compute")] == ["null_model"]
        assert stats.compute(1, null_model=True) == []
        tested = stats.read(1, "en")
        assert not blocks(tested, "compute") and "Observed against chance" in [c["title"] for c in charts(tested)]
        json.dumps(tested, allow_nan=False)

        # Export: every point, unrounded, one CSV per chart or table, and a ZIP from the command.
        complete = stats.read(1, "en", full=True)
        assert max(len(s["x"]) for c in charts(complete) for s in c["series"]) > report.LINE_POINTS
        files = export.files(complete)
        assert len({f["name"] for f in files}) == len(files) > 5
        for f in files:
            table = list(csv.reader(io.StringIO(f["text"])))
            assert len(table) > 1 and len({len(row) for row in table}) == 1, f["name"]
        total = next(f for f in files if f["title"] == "Total degree")
        assert total["section"] == "network" and total["text"].startswith("series,")
        assert export.cell("=1+1") == "'=1+1" and export.cell(-2.5) == -2.5
        assert stats.export_zip(1, tmp / "one.zip", "en") == len(files)
        with zipfile.ZipFile(tmp / "one.zip") as z:
            assert all(n.startswith("experiment_1/") and n.endswith(".csv") for n in z.namelist())

        lines = []
        stats.show(after, lines.append)
        assert any("== Network ==" in line for line in lines)

        # The API: visibility as for the experiments, computing only when the profile allows it.
        rows = [dict(id=1), dict(id=2)]
        E.read = lambda: dict(rows=rows, t=time.time())
        state = tmp / "state"
        state.mkdir(exist_ok=True)
        token = "t" * 40
        api.save_tokens(state, {"phone": dict(hash=api.digest(token), created=0)})
        server = api.Server("127.0.0.1", 0, state, name="demo")
        server.RequestHandlerClass.log_message = lambda *args: None
        Thread(target=server.serve_forever, daemon=True).start()
        try:
            answer = call(server, "/api/v1/experiments/1/stats?lang=it", token)
            assert answer["available"] and not answer["can_compute"] and answer["sections"]
            assert answer["lang"] == "it" and answer["job"] is None
            call(server, "/api/v1/experiments/1/stats", "wrong" * 8, expect=401)
            exported = call(server, "/api/v1/experiments/1/export?lang=it", token)
            assert exported["available"] and exported["files"][0]["text"] and exported["status"]["computed"]
            call(server, "/api/v1/experiments/1/export", "wrong" * 8, expect=401)
            call(server, "/api/v1/experiments/7/export", token, expect=404)
            call(server, "/api/v1/experiments/7/stats", token, expect=404)
            call(server, "/api/v1/experiments/1/stats", token, {}, expect=403)
            assert call(server, "/api/v1/experiments/2/stats", token)["reason"] == "no_folder"

            configure(stats_plugin=str(tmp / "plugin"), stats_compute=True)
            call(server, "/api/v1/experiments/7/stats", token, {}, expect=404)
            (folder / "another-round").write_bytes(b"12")
            job = call(server, "/api/v1/experiments/1/stats", token, {"null_model": True}, expect=202)["job"]
            assert job["state"] in ("queued", "running")
            for _ in range(200):
                answer = call(server, "/api/v1/experiments/1/stats", token)
                if answer["job"]["state"] == "done":
                    break
                time.sleep(0.1)
            assert answer["job"]["state"] == "done" and answer["can_compute"] and not answer["status"]["stale"]
            assert not blocks(answer, "compute")

            # The queue, and the errors of the logs only when the profile allows them.
            queue = call(server, "/api/v1/jobs", token)
            assert queue["can_compute"] and [(j["experiment"], j["state"]) for j in queue["jobs"]] == [(1, "done")]
            call(server, "/api/v1/jobs", "wrong" * 8, expect=401)
            call(server, "/api/v1/experiments/1/stats/cancel", token, {}, expect=409)
            call(server, "/api/v1/experiments/7/stats/cancel", token, {}, expect=404)
            off = call(server, "/api/v1/experiments/1/errors", token)
            assert off["reason"] == "disabled" and off["entries"] == []
            (folder / "server.log").write_text("ERROR boom in /very/private/place.py\n")
            configure(stats_plugin=str(tmp / "plugin"), stats_compute=True, log_errors=True)
            found = call(server, "/api/v1/experiments/1/errors", token)
            assert found["available"] and found["entries"][0]["text"] == "ERROR boom in …/place.py"
            assert call(server, "/api/v1/experiments/2/errors", token)["reason"] == "no_folder"
            call(server, "/api/v1/experiments/7/errors", token, expect=404)
            (folder / "server.log").unlink()

            # Copies of one configuration: grouped, and read as one only within what the caller may see.
            listed = call(server, "/api/v1/stats/experiments", token)
            assert listed["pending"] is False
            assert stats.saved_listing() is not None
            whole = [dict(id=1, stats="ready", group="g", group_name="Alpha"),
                     dict(id=2, stats="none", group="g", group_name="Alpha")]
            assert stats.seen_by(whole, {1, 2}) == whole
            assert stats.seen_by(whole, {1}) == [dict(whole[0], group=None, group_name=None)]
            assert listed["available"] and [e["group"] for e in listed["experiments"] if e["id"] == 1] == [None]
            call(server, "/api/v1/stats/experiments", "wrong" * 8, expect=401)
            alone = call(server, "/api/v1/experiments/1/stats?lang=en&scope=group", token)
            assert alone["available"] and alone["sections"]

            # While a computation runs, following it does not read through the plugin again.
            from threading import Event
            real_read, real_compute, reads, finish = stats.read_raw, stats.compute, [], Event()
            stats.read_raw = lambda *args: reads.append(args) or real_read(*args)
            stats.compute = lambda *args: finish.wait(30) and []
            try:
                call(server, "/api/v1/experiments/1/stats", token, {"force": True}, expect=202)
                for _ in range(3):
                    during = call(server, "/api/v1/experiments/1/stats", token)
                    assert during["job"]["state"] in ("queued", "running") and during["sections"]
                assert not reads
                finish.set()
                for _ in range(200):
                    if call(server, "/api/v1/experiments/1/stats", token)["job"]["state"] == "done":
                        break
                    time.sleep(0.1)
                assert reads      # read afresh once it is over
            finally:
                finish.set()
                stats.read_raw, stats.compute = real_read, real_compute

            check_kept(server, token, tmp / "state")

            # A plugin without the newer functions still gives everything else.
            (tmp / "plugin/simshelf/metrics/nullmodel.py").unlink()
            server.readings.forget()
            older = call(server, "/api/v1/experiments/1/stats", token)
            assert older["sections"] and not blocks(older, "compute")
        finally:
            server.shutdown()

        real = os.environ.get("SIMSHELF_PLUGIN")
        if real:
            configure(stats_plugin=real)
            (folder / "database_server.db").unlink()
            assert stats.runtime()[1]["ok"]
    print("stats ok")


if __name__ == "__main__":
    main()
