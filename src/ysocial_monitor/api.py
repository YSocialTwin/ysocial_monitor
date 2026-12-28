"""Read-only HTTP API over the saved sample. It never writes to YSocial and never runs commands.

Tokens made on the server see everything from metrics.db alone. Tokens tied to a YSocial account
(login, or `token add --user`) also read dashboard.db to apply that account's visibility.
"""
import contextlib
import fcntl
import gzip
import hashlib
import hmac
import ipaddress
import json
import tempfile
import os
import re
import secrets
import socket
import ssl
import subprocess
import sys
import threading
import urllib.parse
import time
from collections import Counter
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from . import __version__, accounts, engine as E, entrances, export, logs, setup_view, stats, webctl, report

API = 1
# Reading a request is held to 10 s; a phone on a slow link needs longer to receive the answer.
SEND_TIMEOUT = 60
TOKEN_NAME = r"[A-Za-z0-9][A-Za-z0-9_.-]{0,47}"
MAX_CONNECTIONS = 32
MAX_FAILURES = 10          # per address and minute
MAX_ACCOUNT_FAILURES = 10  # per e-mail address and quarter of an hour
MAX_LOGINS = 10            # login tokens kept per account
MAX_BODY = 4096
DUMMY_HASH = "scrypt:32768:8:1$none$" + "0" * 128
SYSTEM_ALERTS = {
    "Interfaccia web non risponde": "web_down",
    "Archivio assente o UUID inatteso": "archive_missing",
    "Timer archivio non attivo o non accessibile": "archive_timer",
    "Spazio locale sotto soglia": "disk_low",
    "locale: esaurimento stimato entro 24h al ritmo attuale": "disk_full_24h",
    "Scheduler: slot potenzialmente liberi con coda presente": "free_slots",
}


# ---- tokens: only their SHA-256 is stored ----

def token_file(state):
    return state / "tokens.json"


def load_tokens(state):
    try:
        return json.loads(token_file(state).read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {}


def save_tokens(state, tokens):
    target = token_file(state)
    part = target.with_suffix(".new")
    with os.fdopen(os.open(part, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w", encoding="utf-8") as file:
        json.dump(tokens, file)
    os.replace(part, target)


def digest(token):
    return hashlib.sha256(token.encode()).hexdigest()


@contextlib.contextmanager
def changing(state):
    """Serialise token changes between the server threads and the command line."""
    with (state / "tokens.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        tokens = load_tokens(state)
        yield tokens
        save_tokens(state, tokens)


def manage_tokens(state, action, name, user=None):
    if action == "list":
        for key, value in sorted(load_tokens(state).items()):
            print(key, time.strftime("%Y-%m-%d %H:%M", time.localtime(value["created"])),
                  value.get("email", "(full access)"))
        return
    if action not in ("add", "revoke") or not name or (action == "add" and not re.fullmatch(TOKEN_NAME, name)):
        raise ValueError("Use: token add NAME [--user EMAIL] | token list | token revoke NAME")
    if action == "add":
        record = {}
        if user:
            account = accounts.find(email=user)
            if not account or account["role"] not in accounts.ROLES:
                raise ValueError("No YSocial admin or researcher with this e-mail")
            record = dict(user=account["id"], email=account["email"])
        with changing(state) as tokens:
            if name in tokens:
                raise ValueError("A token with this name exists: revoke it first")
            token = secrets.token_urlsafe(32)
            tokens[name] = dict(hash=digest(token), created=time.time(), **record)
        print(token)
        print("Shown only once: copy it into the app now.", file=sys.stderr)
    else:
        with changing(state) as tokens:
            if tokens.pop(name, None) is None:
                raise ValueError("No token with this name")
        print(f"Revoked {name}")


def authorised(state, header):
    """Return (token name, experiment ids or None for all, account) or None."""
    if not header or not header.startswith("Bearer "):
        return None
    given = digest(header[7:].strip())
    found = None
    for name, value in load_tokens(state).items():
        if hmac.compare_digest(given, value["hash"]):
            found = name, value
    if not found:
        return None
    name, record = found
    if record.get("expires") and record["expires"] < time.time():
        return None
    if "user" not in record:
        return name, None, None
    # Checked at every request: a removed, demoted or renamed account loses access at once.
    account = accounts.find(user_id=record["user"])
    if (not account or account["email"] != record["email"] or account["role"] not in accounts.ROLES
            or ("mark" in record and record["mark"] != accounts.mark(account["password"]))):
        return None
    return name, accounts.visible(account), account


def login(state, email, password, device, days):
    """Exchange YSocial credentials for a token. Returns None when they are wrong."""
    account = accounts.find(email=email)
    # Always verify something, so that timing does not reveal which addresses exist.
    good = accounts.verify(password, account["password"] if account else DUMMY_HASH)
    if not good or not account or account["role"] not in accounts.ROLES:
        return None
    token = secrets.token_urlsafe(32)
    now = time.time()
    expires = now + days * 86400
    with changing(state) as tokens:
        for key in [k for k, v in tokens.items() if v.get("expires", now + 1) < now]:
            del tokens[key]
        mine = sorted((v["created"], k) for k, v in tokens.items() if v.get("user") == account["id"] and "mark" in v)
        for _, key in mine[: max(0, len(mine) - MAX_LOGINS + 1)]:
            del tokens[key]
        device = re.sub(r"[^A-Za-z0-9_.-]", "-", device)[:24] or "app"
        tokens[f"login-{account['id']}-{device}-{secrets.token_hex(3)}"] = dict(
            hash=digest(token), created=now, expires=expires, user=account["id"], email=account["email"],
            mark=accounts.mark(account["password"]))
    return dict(api=API, token=token, expires=expires, user=dict(name=account["username"], role=account["role"]))


def may_restart(account):
    """Who holds a token made on the server, or an administrator: not a researcher."""
    return account is None or account["role"] == "admin"


def may_switch(account):
    """Who may load and unload experiments in YSocial: administrators and researchers (on their own)."""
    return account is None or account["role"] in ("admin", "researcher")


def web_control(server):
    """The two remedies for a web interface that stopped answering, and how the last try of each went."""
    ready = webctl.ready(server.name)
    return dict(unstick=webctl.unstuck(server.state) | dict(ready=ready["unstick"]),
                restart=webctl.status(server.state) | dict(ready=ready["restart"]))


# ---- payloads: an explicit list of fields, so nothing else leaks ----

EXPERIMENT = ("id", "name", "group", "schedule", "cat", "health", "model", "frac", "source", "rounds", "target",
              "speed", "rate", "eta", "wait", "age", "idle", "start", "restarts", "restarts_hour", "last_restart",
              "storage", "bytes", "live", "platform_type", "simulator_type")


def experiment(e, full=False):
    out = {k: e.get(k) for k in EXPERIMENT}
    if full:
        stats = e.get("stats") or {}
        out["stats"] = {k: stats.get(k) for k in ("agents", "posts", "reactions", "mentions")}
        out["trend"] = (e.get("trend") or [])[-60:]
        out["groups"] = [g[2] for g in e.get("groups", [])]
        out["clients"] = [dict(id=c["id"], name=E.clean(c["name"]), llm=c.get("llm"), process=c.get("pidstate"),
                               state=c.get("terminal_state"), day=c.get("last_active_day"), days=c.get("days"),
                               hour=c.get("last_active_hour"), target=c.get("expected_duration_rounds"))
                          for c in e.get("clients", [])]
    return out


def alerts(snap):
    rows = {e["id"]: e for e in snap["rows"]}
    out = []
    for text in snap["alerts"]:
        match = re.match(r"#(\d+)  ", text)
        if match and int(match[1]) in rows:
            e = rows[int(match[1])]
            restarting = "  ·  ↻" in text
            kind = "restarting" if restarting else "experiment"
            out.append(dict(key=f"{kind}:{e['id']}:{'' if restarting else e['health'] + ':' + e['storage']}",
                            kind=kind, experiment=e["id"], name=e["name"], health=e["health"],
                            storage=e["storage"], restarts_hour=e.get("restarts_hour")))
        else:
            kind = SYSTEM_ALERTS.get(text, "archiver" if text.startswith("Archiviatore: ") else "other")
            out.append(dict(key=f"system:{kind}", kind=kind, experiment=None,
                            detail=text.partition(": ")[2] if kind == "archiver" else None))
    return out


def thin(rows, limit=120):
    step = max(1, (len(rows) + limit - 1) // limit)
    return rows[::step]


def offered():
    """What the status says about statistics."""
    shown = available()
    compute = shown and bool(E.CFG["stats_compute"])
    return dict(access=True, stats=shown, stats_compute=compute, jobs=compute, log_errors=bool(E.CFG["log_errors"]),
                sensitivity=shown, show_config=shown and bool(E.CFG["show_config"]))


def status(snap, name, allowed=None, account=None):
    r, st = snap["res"], snap["st"]
    rows = [e for e in snap["rows"] if allowed is None or e["id"] in allowed]
    found = [a for a in alerts(snap) if allowed is None or a["experiment"] is None or a["experiment"] in allowed]
    scheduler = {k: st.get(k) for k in ("available", "on", "hour", "eta", "cap", "busy", "duration")}
    if allowed is not None:
        # Queue figures are computed over everybody's experiments.
        scheduler |= dict(hour=None, eta=None, cap=None, busy=None, duration=None)
    web = r.get("web")
    if web:
        web = {k: web.get(k) for k in ("ok", "code", "ms", "checks", "failures")} | dict(trend=(web.get("trend") or [])[-60:])
    return dict(
        api=API, version=__version__, host=name, timestamp=snap["t"], age=max(0, time.time() - snap["t"]),
        interval=E.PERIOD,
        user=dict(name=account["username"], role=account["role"]) if account else None,
        web_url=E.CFG["web_url"] or None,
        **offered(),
        counts=dict(Counter(e["cat"] for e in rows)),
        scheduler=scheduler,
        machine=dict(cpu=r["cpu"], ram=r["ram"], disk=r["local"], shm=r["shm"], archive=r["hdd"],
                     gpu=[g for g in r["gpu"] if len(g) >= 6], ray=r["ray"], ray_bytes=r.get("ray_bytes"),
                     ollama=r["ollama"] if allowed is None else None, full_in=r.get("full"), web=web,
                     history=[dict(t=v[0], cpu=v[1], ram=v[2], free=v[3], gpu=v[4]) for v in thin(snap["hist"])]),
        alerts=found,
        experiments=[experiment(e) for e in rows],
    )


# ---- statistics (SimulationShelf) ----

MAX_JOBS = 5
LOOK_EVERY, LOOK_AGAIN, LOOK_BUDGET = 300, 10, 30     # seconds: between looks for copies, and for one look
_available = dict(value=False, checked=None)
_probing = threading.Lock()


def installed():
    """Whether the plugin's files are there: cheap enough to look at every time."""
    try:
        stats.plugin_folder()
        return True
    except Exception:
        return False


def probe():
    try:
        stats.runtime()
        _available.update(value=True, problem=None)
    except Exception as exc:     # not installed, or a Python that cannot load it
        problem = E.clean(exc)
        if problem != _available.get("problem"):     # said once, not at every look
            print("ysocial-monitor api: statistics off:", problem, flush=True)
        _available.update(value=False, problem=problem)


def available():
    """Whether statistics can be offered. The plugin is optional: without it nothing else changes.

    Whether a Python can load it is looked up in the background, so that nobody waits for it.
    """
    if not installed():
        _available.update(value=False, checked=None)
        return False
    now = time.monotonic()
    with _probing:
        wait = 600 if _available["value"] else 120
        if _available["checked"] is None or now - _available["checked"] > wait:
            _available["checked"] = now
            threading.Thread(target=probe, daemon=True).start()
    return _available["value"]


FRESH = 60              # seconds a reading is sent without looking again
KEPT_READINGS = 100
KEPT_JOBS = 20          # finished ones remembered across restarts


class Readings:
    """What was last read of an experiment or of a set of copies: shown at once, also after a restart."""

    def __init__(self):
        self.guard = threading.Lock()
        self.memory = {}
        self.busy = set()
        self.dropped = 0         # readings started before the last drop are not kept

    @staticmethod
    def file(key):
        text = json.dumps([str(E.EXP), str(E.CFG["stats_plugin"]), key[0], key[1], sorted(key[2] or ())])
        return E.DATA / "readings" / f"{hashlib.sha1(text.encode()).hexdigest()}.json"

    def get(self, key):
        """``(when, experiments it speaks of, raw)`` or None."""
        path = self.file(key)
        with self.guard:
            if path in self.memory:
                return self.memory[path]
        try:
            saved = json.loads(path.read_text(encoding="utf-8"))
            entry = (saved["at"], set(saved["of"]), saved["raw"])
        except (OSError, ValueError, KeyError, TypeError):
            return None
        with self.guard:
            return self.memory.setdefault(path, entry)

    def put(self, key, of, raw, since=None):
        path, at = self.file(key), time.time()
        with self.guard:
            if since is not None and since != self.dropped:
                return
            self.memory[path] = (at, set(of), raw)
        try:
            path.parent.mkdir(exist_ok=True)
            handle, temporary = tempfile.mkstemp(dir=path.parent, prefix="writing")
            with os.fdopen(handle, "w", encoding="utf-8") as out:
                json.dump(dict(at=at, of=sorted(of), raw=raw), out)
            os.replace(temporary, path)
            for old in sorted(path.parent.glob("*.json"), key=lambda p: p.stat().st_mtime)[:-KEPT_READINGS]:
                old.unlink()
        except (OSError, TypeError, ValueError):
            pass                # who cannot write there reads again after a restart

    def forget(self, experiments=None):
        """Drop what speaks of any of these experiments, everything when not said."""
        touched = None if experiments is None else set(experiments)
        with self.guard:
            self.dropped += 1
            paths = set(self.memory) | set((E.DATA / "readings").glob("*.json"))
            for path in paths:
                entry = self.memory.get(path)
                if entry is None and touched is not None:
                    try:
                        entry = (0, set(json.loads(path.read_text(encoding="utf-8"))["of"]), None)
                    except (OSError, ValueError, KeyError, TypeError):
                        entry = None
                if touched is None or entry is None or entry[1] & touched:
                    self.memory.pop(path, None)
                    try:
                        path.unlink()
                    except OSError:
                        pass


class Jobs:
    """Computations asked through the API: one at a time, so that simulations keep the machine."""

    def __init__(self):
        self.guard = threading.Lock()
        self.jobs = {}
        self.cancels = {}
        self.queue = []
        self.worker = None
        self.finished = lambda key, visible, done: None
        self.persist = False      # the server's jobs are kept on disk

    @staticmethod
    def public(job):
        return {name: value for name, value in job.items() if name not in ("members", "tries", "asked_with")}

    def find(self, experiment, copies):
        """The key of the job of this experiment; one of its copies may have asked for all of them."""
        found = [key for key, job in self.jobs.items() if key == (experiment, copies)
                 or (copies and key[1] and experiment in job.get("members", ()))]
        return max(found, key=lambda k: (self.jobs[k]["state"] in ("queued", "running"), self.jobs[k]["asked"]),
                   default=None)

    def state(self, experiment, copies=False):
        with self.guard:
            key = self.find(experiment, copies)
            return self.public(self.jobs[key]) if key else None

    def save(self):
        """Call with the guard held: what waits or runs goes on after a restart of the service."""
        if not self.persist:
            return
        waiting = {key: rest for key, *rest in self.queue}
        ended = [k for k, j in self.jobs.items() if j["state"] not in ("queued", "running")]
        for key in sorted(ended, key=lambda k: self.jobs[k]["asked"])[:-KEPT_JOBS]:
            del self.jobs[key]
        order = [key for key, *_ in self.queue]
        order = [k for k in self.jobs if k not in order] + order
        kept = []
        for key in order:
            job = self.jobs[key]
            force, null_model, visible = waiting.get(key) or job.get("asked_with") or (False, False, None)
            kept.append(dict(experiment=key[0], copies=key[1], job={n: v for n, v in job.items() if n != "asked_with"},
                             force=force, null_model=null_model,
                             visible=None if visible is None else sorted(visible)))
        stats.write_state("jobs.json", dict(of=str(E.EXP), jobs=kept))

    def restore(self):
        try:
            saved = json.loads((E.DATA / "jobs.json").read_text(encoding="utf-8"))
            kept = saved["jobs"] if saved["of"] == str(E.EXP) else []
            with self.guard:
                for one in kept:
                    key, job = (one["experiment"], one["copies"]), dict(one["job"])
                    visible = None if one["visible"] is None else frozenset(one["visible"])
                    if job["state"] in ("queued", "running"):
                        job["tries"] = job.get("tries", 0) + (job["state"] == "running")
                        if job["tries"] > 2:      # it may be what takes the service down
                            job.update(state="failed", error="interrupted")
                        else:
                            job.update(state="queued", progress=0.0,
                                       asked_with=(one["force"], one["null_model"], visible))
                            self.cancels[key] = threading.Event()
                            self.queue.append((key, one["force"], one["null_model"], visible))
                    self.jobs[key] = job
                self.start()
        except (OSError, ValueError, KeyError, TypeError):
            pass

    def start(self):
        if self.queue and not self.worker:
            self.worker = threading.Thread(target=self.work, daemon=True)
            self.worker.start()

    def all(self):
        """Every job since the service started, those waiting in the order they will run."""
        with self.guard:
            waiting = {key: n + 1 for n, (key, *_) in enumerate(self.queue)}
            return [dict(self.public(job), experiment=key[0], copies=key[1], position=waiting.get(key))
                    for key, job in self.jobs.items()]

    def cancel(self, experiment, copies=False):
        """Drop a waiting job or stop the running one; None when there is nothing to stop."""
        with self.guard:
            key = self.find(experiment, copies)
            job = self.jobs.get(key)
            if not job or job["state"] not in ("queued", "running"):
                return None
            if job["state"] == "queued":
                self.queue = [item for item in self.queue if item[0] != key]
                job["state"] = "cancelled"
                self.save()
            else:
                self.cancels[key].set()     # the worker says when it has stopped
            return self.public(job)

    def active(self):
        with self.guard:
            return any(job["state"] in ("queued", "running") for job in self.jobs.values())

    def submit(self, experiment, force=False, null_model=False, copies=False, visible=None, members=()):
        """The job of this experiment, new unless one is on its way; None when too many are waiting."""
        with self.guard:
            key = self.find(experiment, copies)
            job = self.jobs.get(key)
            if job and job["state"] in ("queued", "running"):
                return self.public(job)
            key = (experiment, copies)
            if len(self.queue) >= MAX_JOBS:
                return None
            self.jobs.pop(key, None)     # asked again: it goes to the end of the list too
            job = self.jobs[key] = dict(state="queued", progress=0.0, failed=[], error=None,
                                        null_model=null_model is True, hourly=null_model == "hourly",
                                        asked=time.time(),
                                        members=sorted(members), asked_with=(force, null_model, visible))
            self.cancels[key] = threading.Event()
            self.queue.append((key, force, null_model, visible))
            self.save()
            self.start()
            return self.public(job)

    def update(self, key, **values):
        with self.guard:
            self.jobs[key].update(values)

    def work(self):
        while True:
            with self.guard:
                if not self.queue:
                    self.worker = None
                    return
                key, force, null_model, visible = self.queue.pop(0)
                self.jobs[key]["state"] = "running"
                cancel = self.cancels[key]
                self.save()

            def members(ids, key=key):
                self.update(key, members=list(ids))
                with self.guard:
                    self.save()
            try:
                failed = stats.compute(key[0], force, lambda v: self.update(key, progress=v), null_model,
                                       key[1], visible, cancel, members)
                print(f"ysocial-monitor api: statistics of experiment {key[0]}{' and its copies' if key[1] else ''}"
                      f" finished" + (f", not computed: {', '.join(failed)}" if failed else ""), flush=True)
                # Read before it is said to be over, so that who is told finds the page ready.
                self.finished(key, visible, True)
                self.update(key, state="done", progress=1.0, failed=failed)
            except stats.Cancelled:
                self.finished(key, visible, False)
                self.update(key, state="cancelled")
            except Exception as exc:
                print("ysocial-monitor api:", E.clean(exc), file=sys.stderr)
                self.finished(key, visible, False)
                self.update(key, state="failed", error=getattr(exc, "code", "plugin_error"))
            with self.guard:
                self.save()


# ---- server ----

class Server(ThreadingHTTPServer):
    daemon_threads = True
    request_queue_size = 16

    def __init__(self, host, port, state, context=None, name="", allow_login=False, token_days=90):
        address = ipaddress.ip_address(host)
        if address.is_unspecified:
            raise ValueError("Refusing to listen on all interfaces: give the address the phone will use")
        self.address_family = socket.AF_INET6 if address.version == 6 else socket.AF_INET
        self.state, self.context, self.name = state, context, name
        # Passwords travel only over TLS (loopback is for tests and local tunnels).
        self.allow_login = allow_login and (context is not None or address.is_loopback)
        self.token_days = token_days
        self.hashing = threading.BoundedSemaphore(2)
        self.account_failures = {}
        self.slots = threading.BoundedSemaphore(MAX_CONNECTIONS)
        self.failures = {}
        self.guard = threading.Lock()
        self.jobs = Jobs()
        self.jobs.finished = self.computed
        self.jobs.persist = True
        self.reading = threading.BoundedSemaphore(2)     # each read is a process of its own
        self.readings = Readings()
        # (when, statistics stored and copies of every experiment, how many configurations are left to read)
        saved = stats.saved_listing()
        self.listed = (0, saved, 0) if saved is not None else None
        self.looking = None      # the thread that is finding them out
        super().__init__((host, port), Handler)
        if E.CFG["stats_compute"]:
            self.jobs.restore()

    def copies_listed(self, experiment):
        """The experiment and its copies as last found, without looking again."""
        found = self.listed[1] if self.listed else None
        group = next((e["group"] for e in found or () if e["id"] == experiment), None)
        return {experiment} | {e["id"] for e in found or () if group and e["group"] == group}

    def reading_key(self, experiment, copies, visible):
        """Any of the copies asks for the same reading of all of them."""
        if not copies:
            return experiment, False, None
        members = self.copies_listed(experiment)
        if visible is not None:
            members = (members & set(visible)) | {experiment}
        return min(members), True, visible

    def read_again(self, key, experiment):
        of = self.copies_listed(experiment) if key[1] else {experiment}
        since = self.readings.dropped
        raw = stats.read_raw(experiment, key[1], key[2])
        self.readings.put(key, of, raw, since)
        return raw

    def refresh_later(self, key, experiment):
        mark = str(self.readings.file(key))
        with self.readings.guard:
            if mark in self.readings.busy:
                return
            self.readings.busy.add(mark)

        def run():
            try:
                with self.reading:
                    self.read_again(key, experiment)
            except stats.Unavailable as exc:
                print("ysocial-monitor api:", E.clean(exc), file=sys.stderr)
                if exc.code in ("no_experiment", "no_folder"):
                    self.readings.forget([experiment])
            except Exception as exc:
                print("ysocial-monitor api:", E.clean(exc), file=sys.stderr)
            finally:
                with self.readings.guard:
                    self.readings.busy.discard(mark)
        threading.Thread(target=run, daemon=True).start()

    def computed(self, key, visible, done):
        experiment, copies = key
        job_members = set(self.jobs.jobs.get(key, {}).get("members", ()))
        self.forget_listing()
        self.readings.forget(job_members | self.copies_listed(experiment))
        if not done:
            return
        # The icons and what can be compared are up to date too when it is said to be over.
        with self.guard:
            looking = self.looking
        if looking and looking.is_alive():
            looking.join()           # it may have looked before the end
        self.find_copies()
        try:
            with self.reading:
                self.read_again(self.reading_key(experiment, copies, visible if copies else None), experiment)
        except Exception as exc:     # it is read when asked
            print("ysocial-monitor api:", E.clean(exc), file=sys.stderr)

    def forget_listing(self):
        """What was found is still sent, and looked at again soon."""
        if self.listed:
            self.listed = (0, *self.listed[1:])

    def look(self):
        """Find the copies again if it is time; the first time, wait a moment: with few that is enough."""
        with self.guard:
            kept = self.listed
            # Soon again while configurations are left to read, otherwise every few minutes.
            wait = LOOK_AGAIN if kept and kept[2] else LOOK_EVERY
            thread = self.looking
            if (not thread or not thread.is_alive()) and (not kept or time.monotonic() - kept[0] >= wait):
                thread = self.looking = threading.Thread(target=self.find_copies, daemon=True)
                thread.start()
        if thread and not kept:
            thread.join(3)

    def find_copies(self):
        try:
            found, pending = stats.listing(budget=LOOK_BUDGET)
        except Exception as exc:
            print("ysocial-monitor api:", E.clean(exc), file=sys.stderr)
            found, pending = self.listed[1] if self.listed else None, 0
        else:
            stats.save_listing(found)
        self.listed = time.monotonic(), found, pending

    def keep_looking(self):
        """Prepare the list of copies before anybody asks, and keep it up to date."""
        while True:
            try:
                if available():
                    self.look()
            except Exception as exc:
                print("ysocial-monitor api:", E.clean(exc), file=sys.stderr)
            time.sleep(LOOK_AGAIN)

    def process_request(self, request, client):
        if not self.slots.acquire(blocking=False):
            return self.shutdown_request(request)
        super().process_request(request, client)

    def process_request_thread(self, request, client):
        try:
            request.settimeout(10)
            if self.context:
                # The handshake runs here, so a silent client cannot block the accept loop.
                request = self.context.wrap_socket(request, server_side=True)
            self.finish_request(request, client)
        except OSError:
            pass
        finally:
            self.shutdown_request(request)
            self.slots.release()

    def account_blocked(self, email, failed=False):
        with self.guard:
            now = time.monotonic()
            if len(self.account_failures) > 1000:
                self.account_failures.clear()
            recent = [t for t in self.account_failures.get(email, []) if now - t < 900]
            if failed:
                recent.append(now)
            self.account_failures[email] = recent[-MAX_ACCOUNT_FAILURES:]
            return len(recent) >= MAX_ACCOUNT_FAILURES

    def blocked(self, ip, failed=False):
        with self.guard:
            now = time.monotonic()
            recent = [t for t in self.failures.get(ip, []) if now - t < 60]
            if failed:
                recent.append(now)
            self.failures[ip] = recent[-MAX_FAILURES:]
            return len(recent) >= MAX_FAILURES


class Handler(BaseHTTPRequestHandler):
    server_version = "ysocial-monitor"
    sys_version = ""

    def reply(self, code, body):
        data = json.dumps(body, allow_nan=False).encode()
        # Android asks for gzip by itself; a status shrinks to a fraction of its size.
        packed = len(data) > 1024 and "gzip" in self.headers.get("Accept-Encoding", "")
        if packed:
            data = gzip.compress(data, 6)
        self.connection.settimeout(SEND_TIMEOUT)
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        if packed:
            self.send_header("Content-Encoding", "gzip")
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(data)

    def caller(self):
        ip = self.client_address[0]
        if self.server.blocked(ip):
            self.reply(429, dict(error="too many failed attempts"))
            return None
        try:
            found = authorised(self.server.state, self.headers.get("Authorization"))
        except Exception as exc:     # dashboard.db unreadable: deny
            print("ysocial-monitor api:", E.clean(exc), file=sys.stderr)
            self.reply(503, dict(error="cannot check the account"))
            return None
        if not found:
            self.server.blocked(ip, failed=True)
            self.reply(401, dict(error="unauthorised"))
        return found

    def seen(self, allowed):
        """The experiments this caller may see; None after answering that there is no sample."""
        try:
            snap = E.read()
        except Exception as exc:
            print("ysocial-monitor api:", E.clean(exc), file=sys.stderr)
            self.reply(503, dict(error="no sample available: is the collector running?"))
            return None
        return frozenset(e["id"] for e in snap["rows"] if allowed is None or e["id"] in allowed)

    def visible(self, experiment, allowed):
        """The experiments this caller may see, with this one among them; answers itself when not."""
        found = self.seen(allowed)
        if found is not None and experiment not in found:
            self.reply(404, dict(error="not found"))
            return None
        return found

    def listing(self, allowed):
        """Which experiments have statistics, and which are copies of each other: prepared beforehand."""
        visible = self.seen(allowed)
        if visible is None:
            return
        self.server.look()
        kept = self.server.listed
        if kept is None:
            return self.reply(200, dict(api=API, available=True, pending=True, experiments=[]))
        _, found, pending = kept
        return self.reply(200, dict(api=API, available=found is not None, pending=bool(pending),
                                    experiments=stats.seen_by(found or [], visible)))

    def computations(self, allowed):
        """What is being computed, waits to be, or was since the service started."""
        visible = self.seen(allowed)
        if visible is None:
            return
        found = [job for job in self.server.jobs.all() if job["experiment"] in visible]
        return self.reply(200, dict(api=API, can_compute=bool(E.CFG["stats_compute"]), jobs=found))

    def cancel_statistics(self, experiment):
        found = self.caller()
        if not found:
            return
        if not E.CFG["stats_compute"]:
            return self.reply(403, dict(error="computing on request is disabled (stats_compute)"))
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 <= length <= MAX_BODY:
                raise ValueError
            copies = json.loads(self.rfile.read(length) or b"{}").get("scope") == "group"
        except (ValueError, AttributeError):
            return self.reply(400, dict(error="bad request"))
        if self.visible(experiment, found[1]) is None:
            return
        job = self.server.jobs.cancel(experiment, copies)
        if job is None:
            return self.reply(409, dict(error="nothing to cancel"))
        print(f"ysocial-monitor api: computation of experiment {experiment} cancelled by {E.clean(found[0])}",
              flush=True)
        return self.reply(202, dict(api=API, job=job))

    def log_errors(self, experiment):
        if not E.CFG["log_errors"]:
            return self.reply(200, dict(api=API, available=False, reason="disabled", entries=[]))
        try:
            folder = E.EXP / stats.folder_of(experiment)
            if not folder.is_dir():
                raise FileNotFoundError(f"The folder of experiment {experiment} is not on this machine.")
            found = logs.errors(folder)
        except Exception as exc:     # no folder on record, or it cannot be read
            print("ysocial-monitor api:", E.clean(exc), file=sys.stderr)
            return self.reply(200, dict(api=API, available=False, reason="no_folder", entries=[]))
        return self.reply(200, dict(api=API, available=True, reason=None, entries=found))

    def export_data(self, experiment, language, copies, visible):
        """The data of the charts at full resolution, as CSV texts."""
        if not self.server.reading.acquire(timeout=30):
            return self.reply(429, dict(error="busy"))
        try:
            read = stats.read(experiment, language, copies, visible, full=True)
            found = export.files(read)
        except Exception as exc:
            print("ysocial-monitor api:", E.clean(exc), file=sys.stderr)
            return self.reply(200, dict(api=API, available=False, files=[],
                                        reason=getattr(exc, "code", "plugin_error")))
        finally:
            self.server.reading.release()
        return self.reply(200, dict(api=API, available=True, reason=None, lang=language,
                                    status=read["status"], files=found))

    def configuration(self, experiment, language):
        """Parameters and files of an experiment, only when the profile allows them."""
        answer = dict(api=API, available=True, reason=None, blocks=[], files=[], total=0, size=0)
        if not E.CFG["show_config"]:
            return self.reply(200, answer | dict(available=False, reason="disabled"))
        if not self.server.reading.acquire(timeout=30):
            return self.reply(429, dict(error="busy"))
        try:
            found = stats.configuration(experiment)
            answer |= dict(blocks=report.configuration(found["parameters"], language), files=found["files"],
                          total=found["total"], size=found["size"],
                          **setup_view.arrange(found["documents"], language, llm=stats.uses_llm(experiment)))
        except stats.Unavailable as exc:
            print("ysocial-monitor api:", E.clean(exc), file=sys.stderr)
            answer |= dict(available=False, reason=exc.code)
        finally:
            self.server.reading.release()
        return self.reply(200, answer)

    def configuration_file(self, experiment, path):
        if not E.CFG["show_config"]:
            return self.reply(403, dict(error="showing configurations is disabled (show_config)"))
        if not self.server.reading.acquire(timeout=30):
            return self.reply(429, dict(error="busy"))
        try:
            found = stats.configuration_file(experiment, path)
        except stats.Unavailable as exc:
            return self.reply(404, dict(error=exc.code))
        finally:
            self.server.reading.release()
        return self.reply(200, dict(api=API, **found))

    def sensitivity(self, wanted, language, allowed):
        """What differs between configurations and how visibility moves with it; the first is the reference."""
        chosen = [(int(one.rstrip("g")), one.endswith("g")) for one in wanted]
        visible = None
        for experiment, _ in chosen:
            visible = self.visible(experiment, allowed)
            if visible is None:
                return
        if not self.server.reading.acquire(timeout=30):
            return self.reply(429, dict(error="busy"))
        try:
            raws, settings_of = [], []
            for experiment, copies in chosen:
                key = self.server.reading_key(experiment, copies, visible if copies else None)
                kept = self.server.readings.get(key)
                raws.append(kept[2] if kept else self.server.read_again(key, experiment))
                if E.CFG["show_config"]:
                    settings_of.append(stats.configuration(experiment)["parameters"])
            blocks = report.sensitivity(raws, settings_of or None, language)
        except stats.Unavailable as exc:
            return self.reply(200, dict(api=API, available=False, reason=exc.code, blocks=[]))
        finally:
            self.server.reading.release()
        return self.reply(200, dict(api=API, available=True, reason=None, blocks=blocks))

    def statistics(self, experiment, language, copies, visible, at=None):
        answer = dict(api=API, available=True, reason=None,
                      can_compute=bool(E.CFG["stats_compute"]) and installed(),
                      job=self.server.jobs.state(experiment, copies), lang=language, sections=[],
                      status=dict(computed=None, stale=False, missing=[]))
        # While a computation runs the app asks every few seconds only to follow it: reading again would
        # start a Python each time, on a machine already busy, so the last reading is sent with the job.
        key = self.server.reading_key(experiment, copies, visible if copies else None)
        kept = self.server.readings.get(key)
        if kept:
            running = answer["job"] and answer["job"]["state"] in ("queued", "running")
            if not running and time.time() - kept[0] >= FRESH:
                self.server.refresh_later(key, experiment)      # what is known goes now, the rest next time
            try:
                return self.reply(200, answer | report.build(kept[2], language, at=at))
            except (KeyError, TypeError, ValueError, AttributeError):
                self.server.readings.forget([experiment])       # written by another version
        if not self.server.reading.acquire(timeout=30):
            return self.reply(429, dict(error="busy"))
        try:
            answer |= report.build(self.server.read_again(key, experiment), language, at=at)
        except stats.Unavailable as exc:
            print("ysocial-monitor api:", E.clean(exc), file=sys.stderr)
            answer |= dict(available=False, reason=exc.code, can_compute=False)
        except Exception as exc:
            print("ysocial-monitor api:", E.clean(exc), file=sys.stderr)
            answer |= dict(available=False, reason="plugin_error", can_compute=False)
        finally:
            self.server.reading.release()
        return self.reply(200, answer)

    def entrances(self, allowed, account):
        """What can be entered now in the web interface; does not need the collector."""
        try:
            found = entrances.read(account, allowed)
        except Exception as exc:     # dashboard.db busy or unreadable
            print("ysocial-monitor api:", E.clean(exc), file=sys.stderr)
            return self.reply(503, dict(error="cannot read the YSocial database"))
        control = bool(E.CFG["frontend_control"]) and may_switch(account)
        return self.reply(200, dict(api=API, web_url=E.CFG["web_url"] or None, control=control) | found)

    def switch_frontend(self, experiment):
        found = self.caller()
        if not found:
            return
        name, allowed, account = found
        if not E.CFG["frontend_control"]:
            return self.reply(403, dict(error="loading experiments is disabled (frontend_control)"))
        if not may_switch(account):
            return self.reply(403, dict(error="only an administrator or a researcher can do this"))
        try:
            length = int(self.headers.get("Content-Length", ""))
            if not 0 < length <= MAX_BODY:
                raise ValueError
            active = json.loads(self.rfile.read(length))["active"]
            if not isinstance(active, bool):
                raise ValueError
        except (ValueError, KeyError, TypeError):
            return self.reply(400, dict(error="bad request"))
        if allowed is not None and experiment not in allowed:
            return self.reply(404, dict(error="not found"))
        try:
            done = entrances.switch(experiment, active, account)
        except Exception as exc:     # dashboard.db busy or not writable
            print("ysocial-monitor api:", E.clean(exc), file=sys.stderr)
            return self.reply(503, dict(error="cannot write the YSocial database"))
        if not done:
            return self.reply(404, dict(error="not found"))
        print(f"ysocial-monitor api: experiment {experiment} {'loaded' if active else 'unloaded'} by {E.clean(name)}",
              flush=True)
        return self.reply(200, dict(api=API, id=experiment, active=active))

    def do_GET(self):
        found = self.caller()
        if not found:
            return
        _, allowed, account = found
        wanted = re.fullmatch(r"/api/v1/experiments/(\d{1,18})/stats(?:\?lang=(en|it))?(?:[?&]scope=(group))?"
                              r"(?:[?&]at=(\d{1,7}))?", self.path)
        if wanted:
            visible = self.visible(int(wanted[1]), allowed)
            if visible is not None:
                self.statistics(int(wanted[1]), wanted[2] or E.CFG["language"], bool(wanted[3]), visible,
                                None if wanted[4] is None else int(wanted[4]))
            return
        wanted = re.fullmatch(r"/api/v1/experiments/(\d{1,18})/config(?:\?lang=(en|it))?", self.path)
        if wanted:
            if self.visible(int(wanted[1]), allowed) is not None:
                self.configuration(int(wanted[1]), wanted[2] or E.CFG["language"])
            return
        wanted = re.fullmatch(r"/api/v1/experiments/(\d{1,18})/config/file\?path=([^&#]{1,600})", self.path)
        if wanted:
            if self.visible(int(wanted[1]), allowed) is not None:
                self.configuration_file(int(wanted[1]), urllib.parse.unquote(wanted[2]))
            return
        wanted = re.fullmatch(r"/api/v1/stats/sensitivity\?ids=(\d{1,18}g?(?:,\d{1,18}g?){1,3})(?:&lang=(en|it))?",
                              self.path)
        if wanted:
            return self.sensitivity(wanted[1].split(","), wanted[2] or E.CFG["language"], allowed)
        wanted = re.fullmatch(r"/api/v1/experiments/(\d{1,18})/export(?:\?lang=(en|it))?(?:[?&]scope=(group))?",
                              self.path)
        if wanted:
            visible = self.visible(int(wanted[1]), allowed)
            if visible is not None:
                self.export_data(int(wanted[1]), wanted[2] or E.CFG["language"], bool(wanted[3]), visible)
            return
        if self.path == "/api/v1/access":
            return self.entrances(allowed, account)
        if self.path == "/api/v1/stats/experiments":
            return self.listing(allowed)
        if self.path == "/api/v1/jobs":
            return self.computations(allowed)
        wanted = re.fullmatch(r"/api/v1/experiments/(\d{1,18})/errors", self.path)
        if wanted:
            if self.visible(int(wanted[1]), allowed) is not None:
                self.log_errors(int(wanted[1]))
            return
        match = re.fullmatch(r"/api/v1/(status|experiments/(\d{1,18}))", self.path)
        if not match:
            return self.reply(404, dict(error="not found"))
        try:
            snap = E.read()
        except Exception as exc:     # no sample yet, or metrics.db missing
            print("ysocial-monitor api:", E.clean(exc), file=sys.stderr)
            return self.reply(503, dict(error="no sample available: is the collector running?"))
        if match[2] is None:
            answer = status(snap, self.server.name, allowed, account)
            if E.CFG["web_restart"] and may_restart(account):
                answer["web_control"] = web_control(self.server)
            return self.reply(200, answer)
        for e in snap["rows"]:
            if e["id"] == int(match[2]) and (allowed is None or e["id"] in allowed):
                return self.reply(200, dict(api=API, timestamp=snap["t"], experiment=experiment(e, full=True)))
        return self.reply(404, dict(error="not found"))

    def request_statistics(self, experiment):
        found = self.caller()
        if not found:
            return
        if not E.CFG["stats_compute"]:
            return self.reply(403, dict(error="computing on request is disabled (stats_compute)"))
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 <= length <= MAX_BODY:
                raise ValueError
            body = json.loads(self.rfile.read(length) or b"{}")
            force, null_model = body.get("force") is True, body.get("null_model") is True
            if body.get("hourly") is True:
                null_model = "hourly"      # one kind of slow computation at a time
            copies = body.get("scope") == "group"
        except (ValueError, AttributeError):
            return self.reply(400, dict(error="bad request"))
        visible = self.visible(experiment, found[1])
        if visible is None:
            return
        if not installed():
            return self.reply(404, dict(error="statistics are not available on this server"))
        job = self.server.jobs.submit(experiment, force, null_model, copies, visible,
                                      self.server.copies_listed(experiment) if copies else ())
        if job is None:
            return self.reply(429, dict(error="too many computations waiting"))
        print(f"ysocial-monitor api: statistics of experiment {experiment} asked by {E.clean(found[0])}", flush=True)
        return self.reply(202, dict(api=API, job=job))

    def web_remedy(self, kind):
        found = self.caller()
        if not found:
            return
        if not E.CFG["web_restart"]:
            return self.reply(403, dict(error="acting on the web interface is disabled (web_restart)"))
        if not may_restart(found[2]):
            return self.reply(403, dict(error="only an administrator can act on the web interface"))
        by = E.clean(found[0])
        done = (webctl.ask(self.server.state, by) if kind == "restart"
                else webctl.unstick(E.CFG["web_url"], self.server.state, by))
        if not done:
            return self.reply(409, dict(error="already going on, or just done"))
        print(f"ysocial-monitor api: web {kind} asked by {by}", flush=True)
        return self.reply(202, dict(api=API, web_control=web_control(self.server)))

    def do_POST(self):
        wanted = re.fullmatch(r"/api/v1/experiments/(\d{1,18})/frontend", self.path)
        if wanted:
            return self.switch_frontend(int(wanted[1]))
        wanted = re.fullmatch(r"/api/v1/web/(restart|unstick)", self.path)
        if wanted:
            return self.web_remedy(wanted[1])
        wanted = re.fullmatch(r"/api/v1/experiments/(\d{1,18})/stats/cancel", self.path)
        if wanted:
            return self.cancel_statistics(int(wanted[1]))
        wanted = re.fullmatch(r"/api/v1/experiments/(\d{1,18})/stats", self.path)
        if wanted:
            return self.request_statistics(int(wanted[1]))
        if self.path == "/api/v1/logout":
            found = self.caller()
            if not found:
                return
            with changing(self.server.state) as tokens:
                if "mark" in tokens.get(found[0], {}):     # tokens made on the server stay
                    del tokens[found[0]]
            return self.reply(200, dict(ok=True))
        if self.path != "/api/v1/login":
            return self.reply(404, dict(error="not found"))
        ip = self.client_address[0]
        if not self.server.allow_login:
            return self.reply(403, dict(error="password login is disabled"))
        try:
            length = int(self.headers.get("Content-Length", ""))
            if not 0 < length <= MAX_BODY:
                raise ValueError
            body = json.loads(self.rfile.read(length))
            email, password = body["email"].strip(), body["password"]
            device = str(body.get("device", ""))
            if not (email and password and isinstance(password, str)):
                raise ValueError
        except (ValueError, KeyError, TypeError, AttributeError):
            return self.reply(400, dict(error="bad request"))
        if self.server.blocked(ip) or self.server.account_blocked(email.lower()):
            return self.reply(429, dict(error="too many failed attempts"))
        try:
            with self.server.hashing:
                result = login(self.server.state, email, password, device, self.server.token_days)
        except Exception as exc:
            print("ysocial-monitor api:", E.clean(exc), file=sys.stderr)
            return self.reply(503, dict(error="cannot check the account"))
        if not result:
            self.server.blocked(ip, failed=True)
            self.server.account_blocked(email.lower(), failed=True)
            return self.reply(401, dict(error="wrong e-mail or password"))
        return self.reply(200, result)


def tls_context(cert, key):
    if not cert and not key:
        return None, None
    if not (cert and key):
        raise ValueError("api_tls_cert and api_tls_key go together")
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.minimum_version = ssl.TLSVersion.TLSv1_2
    context.load_cert_chain(cert, key)
    pem = E.absolute(cert).read_text(encoding="ascii")
    end = "-----END CERTIFICATE-----"
    der = ssl.PEM_cert_to_DER_cert(pem[pem.index("-----BEGIN CERTIFICATE-----"):pem.index(end) + len(end)])
    return context, hashlib.sha256(der).hexdigest()


def serve(state, profile, host, port, cert="", key="", allow_login=False, token_days=90):
    available()     # look for SimulationShelf before the first request
    context, fingerprint = tls_context(cert and str(E.absolute(cert)), key and str(E.absolute(key)))
    if not load_tokens(state) and not allow_login:
        print("No token yet: create one with 'ysocial-monitor token add NAME'", file=sys.stderr)
    with Server(host, port, state, context, profile, allow_login, token_days) as server:
        if allow_login and not server.allow_login:
            print("Password login stays off: it needs HTTPS (run 'ysocial-monitor cert').", file=sys.stderr)
        elif server.allow_login:
            print("Password login is on.", flush=True)
        shown = f"[{host}]" if ":" in host else host
        print(f"API v{API} on {'https' if context else 'http'}://{shown}:{server.server_port}", flush=True)
        if fingerprint:
            print(f"Certificate SHA-256: {fingerprint}", flush=True)
        elif not ipaddress.ip_address(host).is_loopback:
            print("Plain HTTP: use it only inside a VPN you trust.", flush=True)
        threading.Thread(target=server.keep_looking, daemon=True).start()
        server.serve_forever()


def make_certificate(config_dir, host, days=825):
    """Self-signed certificate next to the profiles, created with openssl."""
    cert, key = config_dir / "api.pem", config_dir / "api.key"
    if cert.exists() or key.exists():
        raise ValueError(f"{cert} or {key} already exists: remove them to create a new certificate")
    config_dir.mkdir(parents=True, mode=0o700, exist_ok=True)
    try:
        subprocess.run(["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", str(days),
                        "-subj", "/CN=ysocial-monitor", "-keyout", str(key), "-out", str(cert)],
                       check=True, capture_output=True)
    except (OSError, subprocess.SubprocessError):
        raise ValueError("openssl failed: is it installed?") from None
    key.chmod(0o600)
    _, fingerprint = tls_context(str(cert), str(key))
    print(f'api_tls_cert = "{cert}"\napi_tls_key = "{key}"')
    print(f"# Certificate SHA-256, to check in the app:\n# {fingerprint}")
