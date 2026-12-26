"""Read-only HTTP API over the saved sample. It opens metrics.db only, never writes and never runs commands."""
import hashlib
import hmac
import ipaddress
import json
import os
import re
import secrets
import socket
import ssl
import sys
import threading
import time
from collections import Counter
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from . import __version__, engine as E

API = 1
TOKEN_NAME = r"[A-Za-z0-9][A-Za-z0-9_.-]{0,47}"
MAX_CONNECTIONS = 32
MAX_FAILURES = 10          # per address and minute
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


def manage_tokens(state, action, name):
    tokens = load_tokens(state)
    if action == "list":
        for key, value in sorted(tokens.items()):
            print(key, time.strftime("%Y-%m-%d %H:%M", time.localtime(value["created"])))
        return
    if action not in ("add", "revoke") or not name or not re.fullmatch(TOKEN_NAME, name):
        raise ValueError("Use: token add NAME | token list | token revoke NAME")
    if action == "add":
        if name in tokens:
            raise ValueError("A token with this name exists: revoke it first")
        token = secrets.token_urlsafe(32)
        tokens[name] = dict(hash=digest(token), created=time.time())
        save_tokens(state, tokens)
        print(token)
        print("Shown only once: copy it into the app now.", file=sys.stderr)
    else:
        if tokens.pop(name, None) is None:
            raise ValueError("No token with this name")
        save_tokens(state, tokens)
        print(f"Revoked {name}")


def authorised(state, header):
    if not header or not header.startswith("Bearer "):
        return None
    given = digest(header[7:].strip())
    found = None
    for name, value in load_tokens(state).items():
        if hmac.compare_digest(given, value["hash"]):
            found = name
    return found


# ---- payloads: an explicit list of fields, so nothing else leaks ----

EXPERIMENT = ("id", "name", "group", "schedule", "cat", "health", "model", "frac", "source", "rounds", "target",
              "speed", "rate", "eta", "wait", "age", "idle", "start", "restarts", "restarts_hour", "last_restart",
              "storage", "bytes", "live")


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


def status(snap, name):
    r, st = snap["res"], snap["st"]
    web = r.get("web")
    if web:
        web = {k: web.get(k) for k in ("ok", "code", "ms", "checks", "failures")} | dict(trend=(web.get("trend") or [])[-60:])
    return dict(
        api=API, version=__version__, host=name, timestamp=snap["t"], age=max(0, time.time() - snap["t"]),
        interval=E.PERIOD,
        counts=dict(Counter(e["cat"] for e in snap["rows"])),
        scheduler={k: st.get(k) for k in ("available", "on", "hour", "eta", "cap", "busy", "duration")},
        machine=dict(cpu=r["cpu"], ram=r["ram"], disk=r["local"], shm=r["shm"], archive=r["hdd"],
                     gpu=[g for g in r["gpu"] if len(g) >= 6], ray=r["ray"], ray_bytes=r.get("ray_bytes"),
                     ollama=r["ollama"], full_in=r.get("full"), web=web,
                     history=[dict(t=v[0], cpu=v[1], ram=v[2], free=v[3], gpu=v[4]) for v in thin(snap["hist"])]),
        alerts=alerts(snap),
        experiments=[experiment(e) for e in snap["rows"]],
    )


# ---- server ----

class Server(ThreadingHTTPServer):
    daemon_threads = True
    request_queue_size = 16

    def __init__(self, host, port, state, context=None, name=""):
        address = ipaddress.ip_address(host)
        if address.is_unspecified:
            raise ValueError("Refusing to listen on all interfaces: give the address the phone will use")
        self.address_family = socket.AF_INET6 if address.version == 6 else socket.AF_INET
        self.state, self.context, self.name = state, context, name
        self.slots = threading.BoundedSemaphore(MAX_CONNECTIONS)
        self.failures = {}
        self.guard = threading.Lock()
        super().__init__((host, port), Handler)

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
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        ip = self.client_address[0]
        if self.server.blocked(ip):
            return self.reply(429, dict(error="too many failed attempts"))
        if not authorised(self.server.state, self.headers.get("Authorization")):
            self.server.blocked(ip, failed=True)
            return self.reply(401, dict(error="unauthorised"))
        match = re.fullmatch(r"/api/v1/(status|experiments/(\d{1,18}))", self.path)
        if not match:
            return self.reply(404, dict(error="not found"))
        try:
            snap = E.read()
        except Exception as exc:     # no sample yet, or metrics.db missing
            print("ysocial-monitor api:", E.clean(exc), file=sys.stderr)
            return self.reply(503, dict(error="no sample available: is the collector running?"))
        if match[2] is None:
            return self.reply(200, status(snap, self.server.name))
        for e in snap["rows"]:
            if e["id"] == int(match[2]):
                return self.reply(200, dict(api=API, timestamp=snap["t"], experiment=experiment(e, full=True)))
        return self.reply(404, dict(error="not found"))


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


def serve(state, profile, host, port, cert="", key=""):
    context, fingerprint = tls_context(cert and str(E.absolute(cert)), key and str(E.absolute(key)))
    if not load_tokens(state):
        print("No token yet: create one with 'ysocial-monitor token add NAME'", file=sys.stderr)
    with Server(host, port, state, context, profile) as server:
        shown = f"[{host}]" if ":" in host else host
        print(f"API v{API} on {'https' if context else 'http'}://{shown}:{server.server_port}", flush=True)
        if fingerprint:
            print(f"Certificate SHA-256: {fingerprint}", flush=True)
        elif not ipaddress.ip_address(host).is_loopback:
            print("Plain HTTP: use it only inside a VPN you trust.", flush=True)
        server.serve_forever()
