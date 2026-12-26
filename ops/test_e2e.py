"""End-to-end check of the installed commands on a disposable account (CI).

Writes into the real HOME and, for the archive, needs YSOCIAL_TEST_VOLUME: an empty, writable
ext4 (Linux) or APFS (macOS) filesystem. Runs only with YSOCIAL_E2E=1.
"""
import json, os, pty, shutil, socket, sqlite3, subprocess, sys, time
from contextlib import closing
from pathlib import Path

if os.environ.get("YSOCIAL_E2E") != "1":
    sys.exit("Set YSOCIAL_E2E=1 on a throwaway account.")
HOME, REPO, MAC = Path.home(), Path(__file__).resolve().parents[1], sys.platform == "darwin"
BIN, ROOT, VOLUME = HOME / ".local/bin", HOME / "YSocial", Path(os.environ["YSOCIAL_TEST_VOLUME"]).resolve()
assert not ROOT.exists(), "refusing to overwrite an existing checkout"
with socket.socket() as s:
    s.bind(("127.0.0.1", 0))
    PORT = s.getsockname()[1]
NAME = "aaaaaaaa_bbbb_cccc_dddd_eeeeeeeeeeee"


def run(*cmd, ok=True, **kw):
    r = subprocess.run([str(c) for c in cmd], capture_output=True, text=True, timeout=300, **kw)
    print(f"$ {' '.join(map(str, cmd))}\n{r.stdout}{r.stderr}", flush=True)
    assert (r.returncode == 0) == ok, r.returncode
    return r.stdout + r.stderr


def ysocial(command, *args, ok=True):
    return run(BIN / command, *args, ok=ok)


# Fake checkout: login, scheduler stop route and two Ray-like children.
(ROOT / "y_web/db").mkdir(parents=True)
(ROOT / "y_social.py").write_text('''
import json, sqlite3, subprocess, sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
host, port = sys.argv[sys.argv.index("--host")+1], int(sys.argv[sys.argv.index("--port")+1])
ray = [subprocess.Popen([n, "600"], executable="/bin/sleep") for n in ("gcs_server", "raylet")]
FORM = '<form method="POST" action="/login"><input type="text" name="email"><input type="password" name="password"></form>'
class H(BaseHTTPRequestHandler):
    def reply(self, code, body="", **headers):
        self.send_response(code)
        for k, v in headers.items(): self.send_header(k.replace("_", "-"), v)
        self.send_header("Content-Length", str(len(body))); self.end_headers(); self.wfile.write(body.encode())
    def do_GET(self):
        if self.path == "/login": return self.reply(200, FORM)
        self.reply(200, '<a href="/logout">out</a>')
    def do_POST(self):
        data = self.rfile.read(int(self.headers.get("Content-Length", 0))).decode()
        if self.path == "/login":
            if "password=secret" in data: return self.reply(302, Location="/", Set_Cookie="session=ok; Path=/")
            return self.reply(200, FORM)
        if self.path == "/admin/schedule/stop" and "session=ok" in self.headers.get("Cookie", ""):
            with sqlite3.connect("y_web/db/dashboard.db") as c:
                c.execute("update experiment_schedule_status set is_running=0, current_group_id=null")
                c.execute("update exps set running=0, exp_status='stopped' where idexp=2")
            return self.reply(200, json.dumps({"success": True}))
        self.reply(403)
ThreadingHTTPServer((host, port), H).serve_forever()
''')
experiment = ROOT / "y_web/experiments" / NAME
experiment.mkdir(parents=True)
with closing(sqlite3.connect(experiment / "database_server.db")) as c, c:
    c.execute("create table post(x)")
with closing(sqlite3.connect(ROOT / "y_web/db/dashboard.db")) as c, c:
    c.executescript(f"""
    create table exps(idexp,exp_name,exp_group,db_name,status,running,server_pid,exp_status,is_remote,llm_agents_enabled);
    create table client(id,id_exp,name,status,pid,llm,days);
    create table client_execution(id,client_id,terminal_state,expected_duration_rounds,last_active_day,last_active_hour,elapsed_time);
    create table experiment_schedule_status(id,is_running,launch_in_progress,current_group_id,current_group_capacity,dynamic_filling_enabled);
    create table experiment_schedule_groups(id,name,order_index,is_completed);
    create table experiment_schedule_items(id,experiment_id,group_id,order_index);
    insert into exps values(1,'Done','t','experiments/{NAME}/database_server.db',0,0,null,'completed',0,0);
    insert into exps values(2,'Live','t','experiments/other/database_server.db',0,1,null,'active',0,0);
    insert into client values(1,1,'a',0,null,'x',1);
    insert into client_execution values(1,1,'completed',24,0,23,0);
    insert into experiment_schedule_status values(1,1,0,9,1,0);
    insert into experiment_schedule_groups values(9,'g',0,0);
    insert into experiment_schedule_items values(1,2,9,0);
    """)

# 1. One installer: monitor, every command and every alias, in the login shell of the platform.
shell = shutil.which("zsh" if MAC else "bash")
env = dict(os.environ, SHELL=shell)
# A command of the user's own stops the installer before it changes anything.
BIN.mkdir(parents=True, exist_ok=True)
(BIN / "ysocial-stop").write_text("#!/bin/sh\n# mine\n")
assert "ysocial-stop" in run("bash", REPO / "install.sh", env=env, ok=False)
assert not (BIN / "ysocial-monitor").exists() and not (HOME / ".local/share/ysocial-monitor").exists()
assert not (HOME / ".local/lib/ysocial-ops").exists() and (BIN / "ysocial-stop").read_text().endswith("# mine\n")
(BIN / "ysocial-stop").unlink()
run("bash", REPO / "install.sh", env=env)
run("bash", REPO / "install.sh", env=env)  # idempotent upgrade
commands = run("bash", "-c", f'. "{REPO}/ops/aliases.bash"; echo "${{ysocial_commands[@]}}"').split()
assert len(commands) == 14
for name in [*commands, "ysocial-monitor"]:
    assert os.access(BIN / name, os.X_OK), name
rc = HOME / (".zshrc" if MAC else ".bashrc")
assert rc.read_text().count("# >>> ysocial >>>") == 1
for sh in filter(None, [shutil.which("bash"), shutil.which("zsh")]):
    script = f'. "{HOME}/.local/lib/ysocial-ops/aliases.bash"; ' + "; ".join(f"alias {n}" for n in commands)
    out = run(sh, "-c", script)
    assert all(str(BIN / n) in out for n in commands), sh
assert str(BIN / "ysocial-stop") in run(shell, "-ic", "alias ysocial-stop")
assert "4." in ysocial("ysocial-monitor", "--version")

profile = HOME / ".config/ysocial-ops/control.toml"
text = profile.read_text().replace("port = 8080", f"port = {PORT}")
text = text.replace('launcher = [".venv/bin/python"]', f"launcher = [{json.dumps(sys.executable)}]")
text = text.replace('screen = "ysocial_run"', 'screen = "ysocial_e2e"')
if MAC:
    info = __import__("plistlib").loads(subprocess.check_output(["diskutil", "info", "-plist", str(VOLUME)]))
    uuid = info["VolumeUUID"]
else:
    uuid = subprocess.check_output(["findmnt", "-n", "-o", "UUID", "--mountpoint", str(VOLUME)], text=True).strip()
text = text.replace('archive_mount = ""', f"archive_mount = {json.dumps(str(VOLUME))}")
text = text.replace('archive_uuid = ""', f'archive_uuid = "{uuid}"').replace("archive_reserve_gib = 100", "archive_reserve_gib = 0")
profile.write_text(text)


def interactive(command, answers):
    """Drive a command that insists on a terminal (login prompts)."""
    pid, fd = pty.fork()
    if pid == 0:
        os.execv(str(BIN / command[0]), command)
    out = b""
    while True:
        try:
            chunk = os.read(fd, 1024)
        except OSError:
            break
        if not chunk:
            break
        out += chunk
        if answers and answers[0][0].encode() in out:
            time.sleep(0.3)
            os.write(fd, (answers.pop(0)[1] + "\n").encode())
    _, status = os.waitpid(pid, 0)
    print(f"$ {' '.join(command)}\n{out.decode(errors='replace')}", flush=True)
    assert os.waitstatus_to_exitcode(status) == 0 and not answers
    return out.decode(errors="replace")


def alive():
    with socket.socket() as s:
        return s.connect_ex(("127.0.0.1", PORT)) == 0


# 2. Process control: check, start, status, login, stop through the scheduler, restart.
ysocial("ysocial-start", "--check")
try:
    ysocial("ysocial-start")
    assert alive()
    ysocial("ysocial-start", ok=False)  # already running
    assert "ysocial_e2e" in ysocial("ysocial-status")
    ysocial("ysocial-stop", "--probe-login")
    interactive(["ysocial-stop", "--test-login"], [("Utente", "admin"), ("Password", "secret")])
    ysocial("ysocial-stop", "--backup")
    ysocial("ysocial-stop", "--dry-run")
    out = interactive(["ysocial-stop"], [("Utente", "admin"), ("Password", "secret"), ("Digitare STOP", "STOP")])
    assert "Stop nativo confermato" in out and not alive()
    assert "Screen: assente" in ysocial("ysocial-status")
    ysocial("ysocial")  # the short start command
    assert alive()
    ysocial("ysocial-restart")
    assert alive()
    ysocial("ysocial-stop")
    assert not alive()
finally:
    subprocess.run(["screen", "-S", "ysocial_e2e", "-X", "quit"], capture_output=True)
    leftover = subprocess.run(["pgrep", "-fl", "^(raylet|gcs_server) 600"], capture_output=True, text=True).stdout
assert not leftover, f"Ray processes left behind: {leftover}"

# 3. Archive cycle on a real second filesystem.
archive = VOLUME / "YSocial"
(archive / "experiments").mkdir(parents=True)
(archive / "staging").mkdir()
for p in [experiment, *experiment.rglob("*")]:
    os.utime(p, (1, 1))
assert "CANDIDATO" in ysocial("ysocial-storage")
ysocial("ysocial-preview", "1")
ysocial("ysocial-archive-preview", "1")
ysocial("ysocial-archive", "1", "--apply")
assert experiment.is_symlink() and (archive / "experiments" / NAME / "database_server.db").is_file()
assert "quick_check OK" in ysocial("ysocial-verify", "1")
assert "attesa" in ysocial("ysocial-cleanup", "1", "--apply")
receipt = HOME / ".local/share/ysocial-retired" / NAME / "receipt.json"
data = json.loads(receipt.read_text())
receipt.write_text(json.dumps(dict(data, at=0)))
ysocial("ysocial-cleanup", "1", "--apply")
assert not receipt.parent.exists()
ysocial("ysocial-restore", "1", "--apply")
assert experiment.is_dir() and not experiment.is_symlink()
# The archive copy is kept after a restore: archiving the same ID again is left to a manual review.
assert "Destinazione occupata" in ysocial("ysocial-online", "cycle", "--min-age", "30", ok=False)

# 4. Scheduling: the timer definition of the platform is valid; the log command works.
if MAC:
    plist = HOME / ".local/lib/ysocial-ops/com.ysocialtwin.ysocial-online.plist"
    run("plutil", "-lint", plist)
    log = HOME / "Library/Logs/ysocial-online.log"
    agent = f"gui/{os.getuid()}/com.ysocialtwin.ysocial-online"
    log.parent.mkdir(exist_ok=True)
    loaded = subprocess.run(["launchctl", "bootstrap", f"gui/{os.getuid()}", str(plist)], capture_output=True).returncode == 0
    if not loaded:
        loaded = subprocess.run(["launchctl", "bootstrap", f"user/{os.getuid()}", str(plist)], capture_output=True).returncode == 0
        agent = f"user/{os.getuid()}/com.ysocialtwin.ysocial-online"
    assert loaded, "launchd refused the agent"
    run("launchctl", "kickstart", agent)
    for _ in range(60):
        if log.exists() and "Archive GiB" in log.read_text():
            break
        time.sleep(1)
    run("launchctl", "bootout", agent)
    assert "Archive GiB" in ysocial("ysocial-archive-log")

# 5. The monitor reads the same checkout, including the macOS archive mount check.
ysocial("ysocial-monitor", "init", "--database", str(ROOT / "y_web/db/dashboard.db"))
monitor = HOME / ".config/ysocial-monitor/default.toml"
monitor.write_text(monitor.read_text().replace('archive_root = ""', f"archive_root = {json.dumps(str(archive / 'experiments'))}")
                   .replace('archive_mount = ""', f"archive_mount = {json.dumps(str(VOLUME))}")
                   .replace('archive_uuid = ""', f'archive_uuid = "{uuid}"'))
assert "2 experiments" in ysocial("ysocial-monitor", "check")
assert "Done" in ysocial("ysocial-monitor", "snapshot")
# 6. ysocial-update pulls the checkout it was installed from and reinstalls everything.
import tempfile
work = Path(tempfile.mkdtemp())
upstream, checkout = work / "upstream", work / "check out"  # the space checks the quoting
shutil.copytree(REPO, upstream, ignore=shutil.ignore_patterns(".git", "build", "*.egg-info", "__pycache__"))
git = ["git", "-c", "user.name=test", "-c", "user.email=test@example.invalid",
       "-c", "commit.gpgsign=false", "-C", upstream]
run("git", "init", "-q", "-b", "main", upstream)
run(*git, "add", "-A")
run(*git, "commit", "-qm", "base")
run("git", "clone", "-q", upstream, checkout)
run("bash", checkout / "install.sh", env=env)
assert "Already up to date" in ysocial("ysocial-update", "--check")
# Same package version on purpose: the new code must be installed anyway.
for relative, old, new in [("src/ysocial_monitor/cli.py", "SQLite edition", "SQLite edition updated"),
                           ("ops/aliases.bash", "# Source from", "# updated. Source from")]:
    text = (upstream / relative).read_text()
    assert old in text, relative
    (upstream / relative).write_text(text.replace(old, new))
run(*git, "commit", "-qam", "new release")
assert "new release" in ysocial("ysocial-update", "--check")
assert "updated" not in ysocial("ysocial-monitor", "--help")
ysocial("ysocial-update")
assert "SQLite edition updated" in " ".join(ysocial("ysocial-monitor", "--help").split())
assert "# updated." in (HOME / ".local/lib/ysocial-ops/aliases.bash").read_text()
assert rc.read_text().count("# >>> ysocial >>>") == 1
ysocial("ysocial-update", "--no-pull")
ysocial("ysocial-update", "--bogus", ok=False)

print(f"END-TO-END OK on {sys.platform}")
