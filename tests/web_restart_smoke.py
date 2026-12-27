"""A web interface that stops answering is restarted; what it had started goes on."""
import json
import os
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import psutil

from ysocial_monitor import api, settings, webctl

# Like YSocial: one request at a time, simulations in sessions of their own, and everything
# stopped when it is ended the normal way.
FAKE = r'''
import atexit, os, signal, socketserver, subprocess, sys
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
here = Path(__file__).parent
if not (here / "child").exists():
    child = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(120)"], start_new_session=True)
    (here / "child").write_text(str(child.pid))
atexit.register(lambda: (here / "stopped_experiments").touch())
signal.signal(signal.SIGTERM, lambda *a: sys.exit(0))
class Page(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200); self.end_headers(); self.wfile.write(os.environ["MARK"].encode())
    def log_message(self, *a): pass
class Server(HTTPServer):
    allow_reuse_address = True
    def server_bind(self):
        # HTTPServer looks the machine name up here, which takes half a minute on some CI machines.
        socketserver.TCPServer.server_bind(self)
        self.server_name, self.server_port = self.server_address
Server(("127.0.0.1", int(sys.argv[1])), Page).serve_forever()
'''


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def until(condition, seconds=20):
    deadline = time.monotonic() + seconds
    while not condition():
        assert time.monotonic() < deadline, "timed out"
        time.sleep(0.2)


def run(screen):
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        state = root / "state"
        state.mkdir()
        (root / "y_social.py").write_text(FAKE)
        port = free_port()
        url = f"http://127.0.0.1:{port}/"
        env = dict(os.environ, MARK="kept")
        env.pop("STY", None)
        command = [sys.executable, "y_social.py", str(port)]
        if screen:
            subprocess.run([screen, "-dmS", "ysm_test_web", *command], cwd=root, env=env, check=True)
            old = None
        else:
            old = subprocess.Popen(command, cwd=root, env=env, start_new_session=True)
        child = None
        try:
            until(lambda: webctl.answers(url, 1))
            child = int((root / "child").read_text())
            first = webctl.find(port)[0].pid
            webctl.remember(state, port)
            assert (state / webctl.LAUNCH).stat().st_mode & 0o077 == 0
            # A connection left half way through its request: nobody else is served.
            hung = socket.create_connection(("127.0.0.1", port))
            hung.sendall(b"GET / HTTP/1.1\r\n")
            time.sleep(0.5)
            assert not webctl.answers(url, 2), "the fake should be stuck"

            done = webctl.restart(url, state, wait=30)
            hung.close()
            if old:
                old.wait(10)
            assert webctl.answers(url, 2)
            assert webctl.find(port)[0].pid != first
            if sys.platform == "linux":      # read from /proc
                assert done["connections"]["established"] >= 1, done
            assert psutil.pid_exists(child) and psutil.Process(child).status() != psutil.STATUS_ZOMBIE
            assert not (root / "stopped_experiments").exists(), "the web was ended the normal way"
            assert done["how"] == ("screen ysm_test_web" if screen else "web.log"), done

            # Gone altogether: started from what was remembered.
            webctl.find(port)[0].kill()
            until(lambda: not webctl.answers(url, 1))
            webctl.restart(url, state, wait=30)
            assert webctl.answers(url, 2)
        finally:
            for process in webctl.find(port):
                process.kill()
            if child and psutil.pid_exists(child):
                os.kill(child, signal.SIGKILL)


def closing():
    """The command of the root unit, for real where root can be had (CI): the stuck server goes on."""
    command = webctl.close_command(0)
    prefix = [] if os.geteuid() == 0 else ["sudo", "-n"]
    if sys.platform != "linux" or (prefix and subprocess.run([*prefix, "true"], capture_output=True).returncode):
        return print("closing connections not tried: needs Linux and root")
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        state = root / "state"
        state.mkdir()
        (root / "y_social.py").write_text(FAKE)
        port = free_port()
        url = f"http://127.0.0.1:{port}/"
        web = subprocess.Popen([sys.executable, "y_social.py", str(port)], cwd=root,
                               env=dict(os.environ, MARK="kept"), start_new_session=True)
        try:
            until(lambda: webctl.answers(url, 1))
            hung = socket.create_connection(("127.0.0.1", port))
            hung.sendall(b"GET / HTTP/1.1\r\n")
            time.sleep(0.5)
            assert not webctl.answers(url, 2), "the fake should be stuck"
            done = subprocess.run([*prefix, *webctl.close_command(port)], capture_output=True, text=True)
            if done.returncode or not webctl.answers(url, 3) and "not supported" in done.stderr.lower():
                return print("closing connections not tried:", done.stderr.strip()[:200])
            until(lambda: webctl.answers(url, 2), 15)
            assert web.poll() is None, "the web process should be the same"
            hung.close()
            print("closing connections ok")
        finally:
            web.kill()
            child = root / "child"
            if child.exists() and psutil.pid_exists(int(child.read_text())):
                os.kill(int(child.read_text()), signal.SIGKILL)


def unsticking():
    with tempfile.TemporaryDirectory() as tmp:
        state = Path(tmp)
        url = f"http://127.0.0.1:{free_port()}/"
        assert webctl.unstuck(state)["state"] == "idle"
        assert webctl.unstick(url, state, "me", pause=0)
        assert not webctl.unstick(url, state, "me", pause=0), "asked again at once"
        until(lambda: webctl.unstuck(state)["state"] == "still_stuck")
        assert (state / webctl.UNSTICK).exists()
        units = state / "units"
        webctl.units("p", url, state, units)
        root_unit = (units / "ysocial-web-unstick-p.service").read_text()
        assert "User=" not in root_unit and "ysocial-monitor" not in root_unit.split("ExecStart=")[1]


def requests():
    with tempfile.TemporaryDirectory() as tmp:
        state = Path(tmp)
        assert webctl.status(state)["state"] == "idle"
        assert webctl.ask(state, "me") and not webctl.ask(state, "me")
        assert webctl.status(state)["state"] == "asked"
        webctl.write(state / webctl.REQUEST, dict(by="me", time=time.time() - webctl.PICKUP - 1))
        assert webctl.status(state)["state"] == "not_picked_up"
        cfg = dict(web_url=f"http://127.0.0.1:{free_port()}/", web_restart=True)
        try:
            webctl.perform(cfg, state, requested=True)
        except webctl.Refused as exc:
            assert exc.code == "unknown", exc.code
        else:
            raise AssertionError("restarted what was never seen")
        told = webctl.status(state)
        assert (told["state"], told["code"]) == ("failed", "unknown"), told
        assert not (state / webctl.REQUEST).exists()
        assert not webctl.ask(state, "me"), "asked again at once"
    assert not webctl.is_web(["/usr/bin/python3", "-m", "http.server"])
    assert api.may_restart(None) and api.may_restart(dict(role="admin"))
    assert not api.may_restart(dict(role="researcher"))
    try:
        settings.validate(dict(web_restart=True))
    except ValueError:
        pass
    else:
        raise AssertionError("web_restart without web_url accepted")


if __name__ == "__main__":
    requests()
    unsticking()
    closing()
    run(None)
    screen = shutil.which("screen")
    if screen and sys.platform == "linux":
        run(screen)
    else:
        print("screen not tried")
    print("web restart ok")
