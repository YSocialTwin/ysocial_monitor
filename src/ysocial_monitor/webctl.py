"""Restart a YSocial web interface that stopped answering, leaving its simulations running.

The first remedy is lighter: close the connections of the web port and leave the process alone. A
web interface that serves one request at a time (YSocial on Linux, unless YSOCIAL_THREADED=1) stops
altogether on one connection left half way. Closing the sockets of another process takes root, so a
system unit does it with `ss -K` and nothing else: no code of this program runs as root.

For the restart: stopping YSocial the normal way (Ctrl+C, SIGTERM) also stops every experiment, so the web process
alone is killed outright and started again with the command, folder and environment it had. The
simulations run in sessions of their own and go on.

The API never runs anything: it leaves a request in the state folder, which a separate systemd unit
picks up (`web-restart --units` writes it).
"""
import fcntl
import getpass
import json
import os
import shutil
import subprocess
import threading
import sys
import time
import urllib.error
import urllib.request
from contextlib import contextmanager
from pathlib import Path
from urllib.parse import urlsplit

import psutil

REQUEST, RESULT, LAUNCH = "web-restart.request", "web-restart.json", "web-launch.json"
UNSTICK, UNSTUCK = "web-unstick.request", "web-unstick.json"
BETWEEN = 15        # seconds between two requests to close connections
PAUSE = 60          # seconds between two restarts
PICKUP = 45         # a request still there after this is not going to be served
STARTUP = 120       # how long the new process has to answer


class Refused(RuntimeError):
    """A restart that cannot be done; [code] is what the app words."""

    def __init__(self, code, text):
        super().__init__(text)
        self.code = code


def port_of(url):
    u = urlsplit(url)
    return u.port or (443 if u.scheme == "https" else 80)


def is_web(command):
    """Whether this command line is a YSocial web interface: nothing else is ever killed."""
    return any(Path(part).name in ("y_social.py", "y_social") or part.startswith("y_web")
               for part in command)


def find(port):
    """The web processes of this account listening on [port]."""
    found = []
    for process in psutil.process_iter():
        try:
            if process.uids().real != os.getuid() or not is_web(process.cmdline()):
                continue
            connections = getattr(process, "net_connections", None) or process.connections
            if any(c.status == psutil.CONN_LISTEN and c.laddr.port == port for c in connections(kind="tcp")):
                found.append(process)
        except (psutil.Error, OSError):
            continue
    return found


def connections(port):
    """Connections of the web port by state, and how many wait to be accepted (Linux)."""
    found = dict(established=0, close_wait=0, waiting=0)
    for name in ("/proc/net/tcp", "/proc/net/tcp6"):
        try:
            lines = Path(name).read_text().splitlines()[1:]
        except OSError:
            continue
        for line in lines:
            fields = line.split()
            if int(fields[1].rsplit(":", 1)[1], 16) != port:
                continue
            if fields[3] == "01":
                found["established"] += 1
            elif fields[3] == "08":
                found["close_wait"] += 1
            elif fields[3] == "0A":
                found["waiting"] += int(fields[4].split(":")[1], 16)
    return found


def close_command(port):
    """What the root unit runs: the established connections whose local port is the web one."""
    return [shutil.which("ss") or "/usr/bin/ss", "-K", "-t", "state", "established", "sport", "=", f":{port}"]


def unit_name(kind, profile):
    return f"ysocial-web-{kind}-{profile}"


def ready(profile):
    """Which of the two remedies has its unit watching."""
    found = {}
    for kind in ("unstick", "restart"):
        try:
            found[kind] = bool(shutil.which("systemctl")) and subprocess.run(
                ["systemctl", "is-active", "--quiet", unit_name(kind, profile) + ".path"], timeout=10).returncode == 0
        except (OSError, subprocess.SubprocessError):
            found[kind] = False
    return found


def unstick(url, state, by, pause=4):
    """Ask for the connections to be closed, then say whether the web interface answers. False if just asked."""
    told = unstuck(state)
    if told["state"] == "running" or time.time() - (told["asked"] or 0) < BETWEEN:
        return False
    port = port_of(url)
    before = connections(port)
    record = dict(state="running", asked=time.time(), by=by, connections=before)
    write(state / UNSTUCK, record)

    def follow():
        # Written in place: the unit watches this file for being written and closed.
        (state / UNSTICK).write_text(f"{by} {time.time():.0f}\n")
        time.sleep(pause)
        after = connections(port)
        if answers(url, 8):
            record["state"] = "done"
        elif before["established"] and after["established"] >= before["established"]:
            record["state"] = "not_picked_up"
        else:
            record["state"] = "still_stuck"
        record["finished"] = time.time()
        write(state / UNSTUCK, record)

    threading.Thread(target=follow, daemon=True).start()
    return True


def unstuck(state):
    last = read(state / UNSTUCK) or {}
    name = last.get("state", "idle")
    if name == "running" and time.time() - last.get("asked", 0) > 120:
        name = "idle"
    return dict(state=name, asked=last.get("asked"), finished=last.get("finished"),
                connections=last.get("connections"))


def answers(url, timeout):
    class Stay(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, *args):
            return None

    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), Stay())
    try:
        with opener.open(url, timeout=timeout) as answer:
            answer.read(1)
            return answer.status < 500
    except urllib.error.HTTPError as exc:
        return exc.code < 500
    except Exception:
        return False


def write(path, value):
    """Private and whole: these files can hold the environment of the web process."""
    temporary = path.with_suffix(".new")
    handle = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(handle, "w") as file:
        json.dump(value, file)
    os.replace(temporary, path)


def read(path):
    try:
        return json.loads(path.read_text())
    except (OSError, ValueError):
        return None


def launch_of(process):
    """What it takes to start this process again."""
    env = process.environ()
    session = env.get("STY", "")
    screen = session.partition(".")[2]
    # Whether the session was made for this program alone, or holds a shell somebody typed into.
    try:
        own = bool(session) and process.parent().name().lower().startswith("screen")
    except (psutil.Error, AttributeError):
        own = False
    for key in ("STY", "WINDOW", "TERMCAP"):
        env.pop(key, None)
    return dict(argv=process.cmdline(), cwd=process.cwd(), env=env, screen=screen, session=session if own else "", pid=process.pid)


def remember(state, port):
    """Keep how the running web interface was started, for the day it is no longer there at all."""
    found = find(port)
    if not found:
        return
    saved = read(state / LAUNCH)
    if not saved or saved.get("pid") != found[0].pid:
        write(state / LAUNCH, launch_of(found[0]))


def supervisor(process):
    """The systemd unit that will start it again by itself, or None."""
    try:
        lines = Path(f"/proc/{process.pid}/cgroup").read_text().splitlines()
        unit = next((part for line in lines for part in reversed(line.split("/"))
                     if part.endswith(".service") and not part.startswith("user@")), None)
        if not unit or not shutil.which("systemctl"):
            return None
        said = subprocess.run(["systemctl", "show", unit, "-p", "Restart", "--value"],
                              capture_output=True, text=True, timeout=10).stdout.strip()
        return unit if said not in ("", "no") else None
    except (OSError, subprocess.SubprocessError):
        return None


def screen_sessions(binary, name):
    said = subprocess.run([binary, "-ls"], capture_output=True, text=True, timeout=10).stdout
    return [line.split()[0] for line in said.splitlines()
            if line.startswith("\t") and line.split()[0].partition(".")[2] == name]


def start(launch, state):
    """Start the web interface again, in a screen session when it was in one."""
    binary = shutil.which("screen", path=launch["env"].get("PATH")) or shutil.which("screen")
    name = launch.get("screen")
    if name and binary:
        # The session of the killed program stays while its simulations hold the terminal: closing it
        # does not reach them, as they are in sessions of their own.
        if launch.get("session") in screen_sessions(binary, name):
            subprocess.run([binary, "-S", launch["session"], "-X", "quit"], timeout=10)
            time.sleep(1)
        # A shell left behind keeps the old session: the new one then takes a name of its own.
        if screen_sessions(binary, name):
            name += "-web"
        subprocess.run([binary, "-dmS", name, *launch["argv"]], cwd=launch["cwd"], env=launch["env"],
                       check=True, timeout=30)
        return f"screen {name}"
    log = os.open(state / "web.log", os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
    try:
        subprocess.Popen(launch["argv"], cwd=launch["cwd"], env=launch["env"], stdin=subprocess.DEVNULL,
                         stdout=log, stderr=log, start_new_session=True)
    finally:
        os.close(log)
    return "web.log"


@contextmanager
def alone(state):
    handle = os.open(state / "web-restart.lock", os.O_RDWR | os.O_CREAT, 0o600)
    try:
        try:
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise Refused("busy", "A restart is already going on") from None
        yield
    finally:
        os.close(handle)


def restart(url, state, wait=STARTUP, say=print):
    """Kill the web process and bring it back. Returns what was done; raises Refused."""
    port = port_of(url)
    found = find(port)
    seen = connections(port)
    say(f"Web port {port}: {len(found)} process(es), {seen['established']} connections established, "
        f"{seen['close_wait']} half closed, {seen['waiting']} waiting to be accepted")
    if len(found) > 1:
        # A reloader or forked workers: restart the one the others come from.
        pids = {p.pid for p in found}
        found = [p for p in found if p.ppid() not in pids] or found[:1]
    unit = None
    if found:
        launch = launch_of(found[0])
        write(state / LAUNCH, launch)
        unit = supervisor(found[0])
        found[0].kill()      # never SIGTERM: YSocial would stop every experiment on its way out
        try:
            found[0].wait(20)
        except psutil.TimeoutExpired:
            raise Refused("stuck", f"Process {found[0].pid} does not end") from None
        say(f"Web process {launch['pid']} killed; the simulations were not touched")
    else:
        launch = read(state / LAUNCH)
        if not launch:
            raise Refused("unknown", "The web interface is not running and was never seen: start it once by hand")
    if unit:
        how = unit
    else:
        deadline = time.monotonic() + 30
        while any(c.status == psutil.CONN_LISTEN and c.laddr.port == port for c in _all_connections()):
            if time.monotonic() > deadline:
                raise Refused("port_taken", f"Port {port} is still held by another process")
            time.sleep(1)
        how = start(launch, state)
    say(f"Started again ({how}); waiting for it to answer")
    deadline = time.monotonic() + wait
    while time.monotonic() < deadline:
        time.sleep(2)
        if answers(url, 5):
            return dict(how=how, connections=seen)
    raise Refused("no_answer", "Started again, but it does not answer yet: see its screen or log")


def _all_connections():
    """Listening sockets seen by this account: enough to know that a port is still taken."""
    for process in psutil.process_iter():
        try:
            if process.uids().real == os.getuid():
                yield from (getattr(process, "net_connections", None) or process.connections)(kind="tcp")
        except (psutil.Error, OSError):
            continue


def perform(cfg, state, requested=False):
    """The command: restart now, keeping what happened for the API to tell."""
    if not cfg["web_url"]:
        raise ValueError("Set web_url in the profile first")
    request = read(state / REQUEST) if requested else None
    if requested:
        if not cfg["web_restart"]:
            raise ValueError("web_restart is off in this profile")
        (state / REQUEST).unlink(missing_ok=True)
        if not request:
            return
    by = request.get("by", "app") if request else "command line"
    with alone(state):
        last = read(state / RESULT)
        if requested and last and last.get("state") != "running" and time.time() - last.get("finished", 0) < PAUSE:
            return
        record = dict(state="running", asked=(request or {}).get("time", time.time()), by=by)
        write(state / RESULT, record)
        try:
            done = restart(cfg["web_url"], state, say=lambda text: print("ysocial-monitor web:", text, flush=True))
            record.update(state="done", **done)
        except Refused as exc:
            record.update(state="failed", code=exc.code)
            raise
        except Exception:
            record.update(state="failed", code="error")
            raise
        finally:
            record["finished"] = time.time()
            write(state / RESULT, record)


def ask(state, by):
    """Leave a request for the unit that restarts. False when one is already waiting or just done."""
    now = time.time()
    told = status(state)
    if told["state"] in ("asked", "running") or now - (told["finished"] or 0) < PAUSE:
        return False
    write(state / REQUEST, dict(by=by, time=now))
    return True


def status(state):
    request, last = read(state / REQUEST), read(state / RESULT) or {}
    now = time.time()
    name = last.get("state", "idle")
    asked = last.get("asked")
    if name == "running" and now - (asked or 0) > STARTUP + 180:
        name = "failed"      # cut off before it could say
    if request:
        asked = request.get("time")
        name = "asked" if now - (asked or 0) < PICKUP else "not_picked_up"
    return dict(state=name, asked=asked, finished=last.get("finished"), code=last.get("code"),
                connections=last.get("connections"))


def units(profile, url, state, folder):
    """Write the systemd units that serve the requests of the app."""
    folder.mkdir(parents=True, exist_ok=True)
    command = os.path.abspath(shutil.which(sys.argv[0]) or sys.argv[0])
    remedies = (
        ("unstick", "Close the stuck connections of the YSocial web interface", "PathChanged", UNSTICK,
         # Runs as root: only the system's ss, with a fixed port.
         f"ExecStart={' '.join(close_command(port_of(url)))}\n"),
        ("restart", "Restart the YSocial web interface", "PathExists", REQUEST,
         f"User={getpass.getuser()}\n# The web interface it starts must outlive this unit.\nKillMode=process\n"
         f"ExecStart={command} --profile {profile} web-restart --requested\n"),
    )
    written, watchers = [], []
    for kind, what, watch, request, service in remedies:
        name = unit_name(kind, profile)
        (folder / f"{name}.path").write_text(f"""[Unit]
Description={what}, when asked ({profile})

[Path]
{watch}={state / request}

[Install]
WantedBy=multi-user.target
""")
        (folder / f"{name}.service").write_text(f"""[Unit]
Description={what} ({profile})

[Service]
Type=oneshot
{service}""")
        written += [f"{folder / name}.path", f"{folder / name}.service"]
        watchers.append(f"{name}.path")
    print(f"Written in {folder}. Read them, then as an administrator:")
    print(f"  sudo cp {' '.join(written)} /etc/systemd/system/")
    print(f"  sudo systemctl daemon-reload && sudo systemctl enable --now {' '.join(watchers)}")
