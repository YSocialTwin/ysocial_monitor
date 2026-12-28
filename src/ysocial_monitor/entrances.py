"""What can be entered now in the YSocial web interface: loaded experiments and, when the training plugin
is installed, the training modules that are running. Read from the dashboard database; nothing is written.

Addresses are given as paths: whoever shows them knows where the web interface is reached.
"""
import sqlite3
from contextlib import closing
from urllib.parse import quote

from . import engine as E

TRAINING_KEY = "training_modules"


def plugin_folder():
    given = E.CFG["training_plugin"]
    return E.absolute(given) if given else E.EXP.parent.parent / "external" / "TrainingModules"


def columns(d, table):
    return {r[1] for r in d.execute(f"pragma table_info({table})")}


def training_installed(d):
    """The plugin's files and tables are there and nobody disabled it: tables alone outlive a removal."""
    if not (plugin_folder() / "modules" / "training_editor").is_dir():
        return False
    if not all(columns(d, t) for t in ("tm_module", "tm_module_version", "tm_run", "tm_enrollment")):
        return False
    if columns(d, "plugin_state"):
        row = d.execute("select enabled from plugin_state where repo_key=?", (TRAINING_KEY,)).fetchone()
        if row is not None and not row[0]:
            return False
    return True


def signup_targets(d):
    """{(kind, ref)} a visitor may join by creating an account; empty while self-registration is off."""
    if not columns(d, "signup_settings") or not columns(d, "signup_target"):
        return set()
    if not d.execute("select 1 from signup_settings where id=1 and enabled").fetchone():
        return set()
    return {(r[0], str(r[1])) for r in d.execute("select kind,ref from signup_target")}


def experiments(d, visible, offered):
    """Experiments whose web interface is loaded."""
    have = columns(d, "exps")
    if not {"idexp", "exp_name", "status"} <= have:
        return []
    platform = "platform_type" if "platform_type" in have else "null"
    found = []
    for r in d.execute(f"select idexp,exp_name,{platform} from exps where status=1 order by exp_name"):
        if visible is not None and r[0] not in visible:
            continue
        signup = f"/signup?experiment={r[0]}" if ("experiment", str(r[0])) in offered else None
        found.append(dict(id=r[0], name=E.clean(r[1]), platform_type=r[2],
                          path=f"/admin/join_experiment/{r[0]}", signup_path=signup))
    return found


def modules(d, account, offered):
    """Runs that are active or paused. As in the plugin: an administrator sees all, others their own."""
    mine = None if account is None or account["role"] == "admin" else account["id"]
    archived = "m.archived_at" if "archived_at" in columns(d, "tm_module") else "null"
    preview = "and not r.is_preview" if "is_preview" in columns(d, "tm_run") else ""
    rows = d.execute(f"""select r.id, r.name, r.status, r.ends_at, r.created_by, m.id, m.module_uid, m.title,
        {archived},
        (select count(*) from tm_enrollment e where e.run_id=r.id and e.status!='withdrawn')
        from tm_run r join tm_module_version v on v.id=r.version_id join tm_module m on m.id=v.module_id
        where r.status in ('active','paused') {preview}
        order by lower(m.title), r.id desc""").fetchall()
    # Self-registration enrols in the newest active run of the module, and only there.
    joined = {}
    for r in rows:
        if r[2] == "active":
            joined[r[5]] = max(r[0], joined.get(r[5], 0))
    found = []
    for r in rows:
        if mine is not None and r[4] != mine:
            continue
        signup = None
        if joined.get(r[5]) == r[0] and not r[8] and ("training", str(r[6])) in offered:
            signup = f"/signup?module={quote(str(r[6]), safe='')}"
        found.append(dict(run_id=r[0], run=E.clean(r[1]), title=E.clean(r[7]), status=r[2],
                          ends_at=str(r[3])[:16] if r[3] else None, students=r[9],
                          path=f"/training/runs/{r[0]}", manage_path=f"/admin/training/runs/{r[0]}",
                          signup_path=signup))
    return found


def switch(experiment, active, account):
    """Load or unload the web interface of an experiment: what YSocial's "Activate" toggle records.

    YSocial binds the experiment database when a page of it is first asked for, and creates the participant of an
    administrator when the experiment is opened, so nothing else is needed. Only the status of this experiment
    changes (and, on loading, the account is added to its users). False when there is no such experiment.
    """
    with closing(sqlite3.connect(E.DB.as_uri() + "?mode=rw", uri=True, timeout=5)) as d, d:
        if not d.execute("update exps set status=? where idexp=?", (int(active), experiment)).rowcount:
            return False
        if active and account and {"user_id", "exp_id"} <= columns(d, "user_experiment"):
            d.execute("""insert into user_experiment(user_id,exp_id) select ?,?
                         where not exists(select 1 from user_experiment where user_id=? and exp_id=?)""",
                      (account["id"], experiment) * 2)
        return True


def read(account, visible):
    """[visible] are the experiment ids the caller may see (None: all of them)."""
    with closing(E.ro(E.DB)) as d:
        offered = signup_targets(d)
        training = training_installed(d)
        return dict(training=training, experiments=experiments(d, visible, offered),
                    modules=modules(d, account, offered) if training else [])
