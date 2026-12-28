"""The "Access" endpoint: what can be entered, with and without the training plugin, by account."""
import json
import sqlite3
import sys
import tempfile
import urllib.request
from pathlib import Path
from threading import Thread

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))
from ysocial_monitor import api, engine as E, entrances, settings

with tempfile.TemporaryDirectory() as tmp:
    web = Path(tmp) / "YSocial"
    (web / "y_web" / "experiments").mkdir(parents=True)
    file = web / "dashboard.db"
    state = Path(tmp) / "state"
    state.mkdir(mode=0o700)
    E.configure(settings.DEFAULTS | dict(database=str(file), experiments=str(web / "y_web" / "experiments")), state)
    db = sqlite3.connect(file)
    db.executescript("""
    create table admin_users(id integer primary key,username,email,password,role);
    create table exps(idexp integer primary key,exp_name,owner,exp_group,status,platform_type);
    insert into admin_users values(1,'root','r@x.org','h','admin'),(2,'ada','a@x.org','h','researcher');
    insert into exps values(1,'Open one','ada','',1,'microblogging'),(2,'Stopped','ada','',0,'forum'),
                           (3,'Of another','bob','',1,'forum');
    """)
    db.commit()
    root, ada = dict(id=1, role="admin"), dict(id=2, role="researcher")

    # An old YSocial, no plugin: the loaded experiments only, and nothing breaks.
    found = entrances.read(None, None)
    assert not found["training"] and found["modules"] == []
    assert [e["id"] for e in found["experiments"]] == [3, 1]
    assert all(e["signup_path"] is None for e in found["experiments"])
    assert [e["id"] for e in entrances.read(ada, {1, 2})["experiments"]] == [1]

    db.executescript("""
    create table signup_settings(id integer primary key,enabled);
    create table signup_target(id integer primary key,kind,ref);
    create table plugin_state(repo_key text primary key,enabled);
    insert into signup_settings values(1,0);
    insert into signup_target(kind,ref) values('experiment','1'),('training','u-1'),('anonymous','u-1');
    create table tm_module(id integer primary key,module_uid,title,archived_at);
    create table tm_module_version(id integer primary key,module_id);
    create table tm_run(id integer primary key,version_id,name,status,ends_at,created_by,is_preview);
    create table tm_enrollment(id integer primary key,run_id,status);
    insert into tm_module values(1,'u-1','Course',null),(2,'u-2','Other',null);
    insert into tm_module_version values(10,1),(20,2);
    insert into tm_run values(1,10,'spring','active',null,1,0),(2,10,'autumn','active','2027-01-31 00:00:00',2,0),
        (3,10,'preview','active',null,2,1),(4,10,'draft','draft',null,2,0),(5,10,'old','closed',null,2,0),
        (6,20,'held','paused',null,2,0);
    insert into tm_enrollment(run_id,status) values(2,'enrolled'),(2,'enrolled'),(2,'withdrawn');
    """)
    db.commit()
    # Tables left behind by a removed plugin are not shown.
    assert not entrances.read(None, None)["training"]
    (web / "external" / "TrainingModules" / "modules" / "training_editor").mkdir(parents=True)
    found = entrances.read(root, None)
    assert found["training"]
    assert [m["run_id"] for m in found["modules"]] == [2, 1, 6], found["modules"]
    assert found["modules"][0]["students"] == 2 and found["modules"][0]["ends_at"] == "2027-01-31 00:00"
    assert found["modules"][0]["path"] == "/training/runs/2"
    assert all(m["signup_path"] is None for m in found["modules"])          # registration is off
    db.execute("update signup_settings set enabled=1")
    db.commit()
    found = entrances.read(root, None)
    assert [m["signup_path"] for m in found["modules"]] == ["/signup?module=u-1", None, None]
    assert {e["id"]: e["signup_path"] for e in found["experiments"]} == {1: "/signup?experiment=1", 3: None}
    # A researcher sees the runs they created.
    assert [m["run_id"] for m in entrances.read(ada, {1})["modules"]] == [2, 6]
    db.execute("insert into plugin_state values('training_modules',0)")
    db.commit()
    assert not entrances.read(root, None)["training"]
    db.execute("update plugin_state set enabled=1")
    db.commit()

    api.manage_tokens(state, "add", "full")
    server = api.Server("127.0.0.1", 0, state)
    Thread(target=server.serve_forever, daemon=True).start()
    address = f"http://127.0.0.1:{server.server_address[1]}/api/v1/access"
    token = "t" * 40
    tokens = api.load_tokens(state)
    tokens["known"] = dict(hash=api.digest(token), created=0)
    api.save_tokens(state, tokens)
    try:
        urllib.request.urlopen(address)
        raise AssertionError("no token, but answered")
    except urllib.error.HTTPError as exc:
        assert exc.code == 401
    request = urllib.request.Request(address, headers={"Authorization": "Bearer " + token})
    with urllib.request.urlopen(request) as answer:       # works without any sample of the collector
        body = json.load(answer)
    assert body["training"] and len(body["modules"]) == 3 and body["web_url"] is None
    server.shutdown()
    server.server_close()
    db.close()
    # Loading and unloading: off by default, then by role and visibility; nothing else changes.
    db2 = sqlite3.connect(file)
    db2.execute("create table user_experiment(id integer primary key,user_id,exp_id)")
    db2.commit()
    server = api.Server("127.0.0.1", 0, state)
    Thread(target=server.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{server.server_address[1]}/api/v1"

    def post(experiment, body):
        request = urllib.request.Request(f"{base}/experiments/{experiment}/frontend", data=body,
                                         headers={"Authorization": "Bearer " + token})
        try:
            with urllib.request.urlopen(request) as answer:
                return answer.status
        except urllib.error.HTTPError as exc:
            return exc.code

    status = lambda: dict(db2.execute("select idexp,status from exps"))
    assert post(2, b'{"active": true}') == 403 and status()[2] == 0
    E.CFG["frontend_control"] = True
    assert post(2, b'{"active": 1}') == 400 and post(99, b'{"active": true}') == 404
    assert post(2, b'{"active": true}') == 200 and status() == {1: 1, 2: 1, 3: 1}
    assert post(2, b'{"active": false}') == 200 and status() == {1: 1, 2: 0, 3: 1}
    assert entrances.switch(2, True, ada) and entrances.switch(2, True, ada)
    assert db2.execute("select user_id,exp_id from user_experiment").fetchall() == [(2, 2)]
    assert api.may_switch(ada) and not api.may_switch(dict(role="teacher"))
    server.shutdown()
    server.server_close()
    db2.close()
    print("OK access: experiments, training runs, self-registration, visibility, plugin missing or off")
