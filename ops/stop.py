#!/usr/bin/python3
"""Stop the dedicated YSocial screen job and its Ray processes (Linux and macOS)."""
import argparse
import os
import pwd
import re
import signal
import subprocess
import sys
import time
from dataclasses import dataclass
from pathlib import Path

from control import ROOT, HOME, OWNER, HOST, PORT, RAY_TMP, matches_environment, NAME, SCREEN
MAC = sys.platform == "darwin"
if MAC:
    import macos
DEAD = {"Z", "X", "x"}
SHELLS = {"bash", "sh", "dash", "zsh", "fish", "ksh"}
RAY_COMPONENTS = re.compile(
    r"/ray/(?:dashboard/|_private/(?:log_monitor|runtime_env/agent/|workers/|"
    r"ray_process_reaper|monitor[.]py)|autoscaler/_private/monitor[.]py|"
    r"core/src/ray/|util/client/server/|_private/ray_constants[.]py)"
)

@dataclass
class Proc:
    pid: int
    ppid: int
    birth: int
    state: str
    name: str
    args: tuple
    sty: str
    cwd: str
    project_env: bool = False

    @property
    def key(self):
        return self.pid, self.birth

    @property
    def ray(self):
        return (self.name in {"raylet", "gcs_server", "ray::IDLE", "ray_worker"}
                or any(a.startswith("ray::") for a in self.args[:1])
                or self.name.startswith("ray::")
                or any(RAY_COMPONENTS.search(arg) for arg in self.args)
                or any(Path(arg).name in {"raylet", "gcs_server"} for arg in self.args[:1]))

    @property
    def app(self):
        if self.ray:
            return False
        # Working directory alone does not identify a web server.
        if self.name in {"micromamba","mamba","conda"}:
            return False
        if self.name in SHELLS:
            return any(Path(a).name in {"ysocial-start","ysocial-start.sh"} for a in self.args[1:3])
        if self.name.startswith("python"):
            for arg in self.args[1:]:
                if arg in {"-c","-m"}:
                    return False
                if not arg.startswith("-"):
                    return Path(arg).name=="y_social.py"
        return False

def job(p):
    if not p.name.startswith("python") or p.ray:
        return None
    for arg in p.args[1:]:
        if arg in ("-c","-m"):
            return None
        if not arg.startswith("-"):
            name=Path(arg).name
            return name if name in ("run_client.py","run_server.py") else None
    return None

def verified(p):
    return p.project_env and p.cwd==str(ROOT) and bool(re.fullmatch(r"\d+[.]"+NAME,p.sty))

def listening():
    if MAC:
        return macos.listening(HOST, PORT)
    for name in ("tcp","tcp6"):
        try:
            rows=Path("/proc/net",name).read_text().splitlines()
        except FileNotFoundError:
            if name=="tcp6":
                continue
            raise
        for line in rows[1:]:
            fields=line.split()
            if fields[3]=="0A" and int(fields[1].split(":")[-1],16)==PORT:
                return True
    return False

def diagnostic(p):
    script=next((Path(a).name for a in p.args[1:5] if a.endswith(".py")),None)
    return f"PID {p.pid} PPID {p.ppid} {p.name!r} script={script!r}"

def proc(path):
    if MAC:
        info = macos.process(int(path.name))
        if info is None:
            return None
        env = info.pop("env")
        sty = next((os.fsdecode(x[4:]) for x in env if x.startswith(b"STY=")), "")
        return Proc(sty=sty, project_env=matches_environment(env), **info)
    if path.stat().st_uid != os.getuid():
        return None
    data = (path/"stat").read_text(errors="replace")
    end = data.rindex(")")
    name = data[data.index("(")+1:end]
    fields = data[end+2:].split()
    args, sty, cwd = (), "", ""
    project_env=False
    if fields[0] not in DEAD:
        args = tuple(os.fsdecode(a) for a in (path/"cmdline").read_bytes().split(b"\0") if a)
        try:
            env = (path/"environ").read_bytes().split(b"\0")
            project_env=matches_environment(env)
            sty = next((os.fsdecode(x[4:]) for x in env if x.startswith(b"STY=")), "")
        except OSError:
            pass
        try:
            cwd = os.readlink(path/"cwd")
        except OSError:
            pass
    return Proc(int(path.name), int(fields[1]), int(fields[19]), fields[0], name, args, sty, cwd, project_env)

def scan():
    result = {}
    entries = [Path(str(i)) for i in macos.pids()] if MAC else Path("/proc").iterdir()
    for path in entries:
        if not path.name.isdigit():
            continue
        try:
            p = proc(path)
            if p and p.pid != os.getpid():
                result[p.pid] = p
        except (OSError, ValueError, IndexError):
            continue
    return result

def screen(*args):
    env = dict(os.environ, LC_ALL="C")
    env.pop("STY", None)
    return subprocess.run([SCREEN,*args], text=True, capture_output=True,
                          env=env, timeout=5, errors="replace")

def session():
    r = screen("-ls")
    out = r.stdout + r.stderr
    matches = re.findall(r"^\s*(\d+\."+re.escape(NAME)+r")\s+.*?\((?:Attached|Detached|Multi[^)]*)\)", out, re.M)
    if len(matches) > 1:
        raise RuntimeError("Più sessioni YSocial, arresto annullato.")
    if not matches and "No Sockets" not in out and "Socket" not in out:
        raise RuntimeError("Impossibile verificare screen -ls.")
    return matches[0] if matches else None

def children(ps, roots):
    ids = set(roots)
    while True:
        new = {p.pid for p in ps.values() if p.ppid in ids} - ids
        if not new:
            return ids
        ids.update(new)

def send(p, sig, driver=False):
    # A pidfd plus start time keeps a recycled PID out of the signal path.
    try:
        fd = None if MAC else os.pidfd_open(p.pid)
        try:
            now = proc(Path("/proc")/str(p.pid))
            if not now or now.key!=p.key or now.state in DEAD:
                return
            if driver:
                if not (verified(now) and now.sty==p.sty and job(now) and job(now)==job(p)):
                    return
            if driver or now.ray:
                if MAC:
                    os.kill(p.pid, sig)
                else:
                    signal.pidfd_send_signal(fd, sig)
        finally:
            if fd is not None:
                os.close(fd)
    except (ProcessLookupError, FileNotFoundError):
        pass

def describe(ps):
    return ", ".join(f"{p.pid} ({p.name!r})" for p in ps) or "nessuno"

import sqlite3
import ast
import tempfile
from contextlib import closing

DB=ROOT/'y_web/db/dashboard.db'

def database():
    c=sqlite3.connect(DB.as_uri()+'?mode=ro',uri=True,timeout=3)
    c.execute("PRAGMA query_only=ON")
    return c

def backup():
    folder=HOME/'.local/share/ysocial-stop/backups'
    folder.mkdir(mode=0o700,parents=True,exist_ok=True)
    if folder.resolve()!=folder or folder.stat().st_uid!=os.getuid() or folder.stat().st_mode & 0o077:
        raise RuntimeError("Percorso backup non privato")
    with closing(database()) as src:
        fd,path=tempfile.mkstemp(dir=folder,prefix='dashboard-'+time.strftime('%Y%m%d-%H%M%S-'),suffix='.db')
        os.close(fd)
        with closing(sqlite3.connect(path)) as dst:
            src.backup(dst,pages=512)
            if dst.execute('pragma quick_check').fetchall()!=[('ok',)]:
                raise RuntimeError("Backup non verificato: "+path)
        print("[YSocial] Backup solo dashboard verificato:",path)

def safe_to_stop(report=False):
    with closing(database()) as db:
        db.execute('BEGIN')
        sched=db.execute('SELECT is_running,launch_in_progress,current_group_id FROM experiment_schedule_status').fetchall()
        active=db.execute("""SELECT DISTINCT e.idexp FROM exps e
          LEFT JOIN client c ON c.id_exp=e.idexp
          WHERE e.running=1 OR e.exp_status='active' OR c.status=1 ORDER BY e.idexp""").fetchall()
        if report:
            print("[YSocial] Scheduler (is_running, launch_in_progress, gruppo):",sched)
            print("[YSocial] ID attivi secondo dashboard:",[i for i, in active])
            for row in db.execute("""SELECT e.idexp,e.exp_status,e.server_pid,c.id,c.pid,x.terminal_state,
              x.last_active_day,x.last_active_hour
              FROM exps e LEFT JOIN client c ON c.id_exp=e.idexp
              LEFT JOIN client_execution x ON x.id=(SELECT max(id) FROM client_execution WHERE client_id=c.id)
              WHERE e.running=1 OR e.exp_status='active' OR c.status=1 OR x.terminal_state='failed'
              ORDER BY e.idexp,c.id"""):
                print("EXP %s  %s  server=%s  client=%s  pid=%s  stato=%s  giorno=%s ora=%s"%row)
    errors=[]
    if any(r!=0 or launch!=0 for r,launch,_ in sched):
        errors.append("scheduler attivo o lancio in corso")
    if active:
        errors.append("esperimenti ancora attivi nel dashboard")
    if errors:
        message="; ".join(errors)+". Usa prima i controlli nativi di YSocial."
        if report:
            print("[BLOCCO]",message)
        else:
            raise RuntimeError(message)

def native_info():
    for rel,names in [
      ('routes/admin/sub/experiments/_schedule.py',{'stop_schedule'}),
      ('src/simulation/execution_backend.py',{'stop_client_for_experiment','stop_server_for_experiment'}),
      ('src/hpc/log_metrics.py',{'_restart_failed_schedule_experiment'}),
      ('routes/admin/sub/clients/_execution.py',{'resume_client'})]:
        text=(ROOT/'y_web'/rel).read_text()
        for node in ast.walk(ast.parse(text)):
            if isinstance(node,(ast.FunctionDef,ast.AsyncFunctionDef)) and node.name in names:
                print('===',rel,node.name,'===')
                start=min([node.lineno]+[dec.lineno for dec in node.decorator_list])
                print('\n'.join(text.splitlines()[start-1:node.end_lineno]))


def stop(args):
    safe_to_stop(report=args.dry_run)
    sid = session()
    ps = scan()
    cleanup=getattr(args,"cleanup",False)
    stop_jobs=getattr(args,"stop_jobs",False)
    stop_driver=stop_jobs
    old_sids={p.sty for p in ps.values() if p.state not in DEAD and p.sty!=sid
              and p.project_env and (p.ray or job(p)) and re.fullmatch(r"\d+[.]"+NAME,p.sty)}
    previous=getattr(args,"previous",None)
    if previous:
        if previous not in old_sids:
            raise RuntimeError("Sessione precedente non verificata. Usa --status.")
        old_sids={previous}
    scopes={sid} if sid else set()
    if cleanup or not sid:
        if len(old_sids)>1:
            raise RuntimeError("Più sessioni precedenti. Specificare --previous tra "+str(sorted(old_sids)))
        scopes.update(old_sids)
    if not sid and not cleanup:
        scopes.clear()
    drivers=set()
    for p in ps.values():
        if (p.state in DEAD or job(p)!="run_server.py" or p.app or p.ray
            or p.sty not in scopes or not p.project_env or p.cwd!=str(ROOT)):
            continue
        direct={q.name for q in ps.values() if q.ppid==p.pid and q.state not in DEAD
                and q.sty==p.sty and q.project_env and q.cwd==str(ROOT)}
        if {"gcs_server","raylet"}<=direct:
            drivers.add(p.key)
    if old_sids:
        print("[YSocial] Ray di sessioni precedenti:",", ".join(sorted(old_sids)),
              "(inclusi)" if cleanup else "(esclusi, usare --cleanup)")
    root = int(sid.split(".")[0]) if sid else None
    if root and (root not in ps or ps[root].name.lower() != 'screen'):
        raise RuntimeError("PID screen non verificato.")
    identity = ps[root].key if root else None
    tracked = set()

    def inspect():
        ps = scan()
        live = {k:p for k,p in ps.items() if p.state not in DEAD}
        roots = {p.pid for p in live.values() if p.key in tracked}
        if root in live and live[root].key == identity:
            roots.add(root)
        for p in live.values():
            if p.sty in scopes and (p.sty==sid or p.project_env):
                roots.add(p.pid)
        ids = children(live, roots) - {root}
        members = [p for p in live.values() if p.pid in ids and
                   (p.sty==sid or not p.sty or (p.sty in scopes and p.project_env))]
        if not sid:
            members=[p for p in members if p.sty in scopes and p.project_env]
        tracked.update(p.key for p in members)
        rays = [p for p in members if p.ray]
        apps = [p for p in members if p.app]
        others = [p for p in members if not p.ray and not p.app and p.name not in SHELLS]
        return apps, rays, others, ps

    apps, rays, others, ps = inspect()
    print("[YSocial] Screen:", sid or "assente")
    print("[YSocial] Sessioni:",", ".join(sorted(scopes)) or "nessuna")
    for p in ps.values():
        if p.key in drivers:
            print("[YSocial] Padre verificato GCS + raylet:",diagnostic(p),
                  "→ SIGTERM" if stop_driver else "→ escluso")
    print("[YSocial] Ray tmp:",RAY_TMP/"ray")
    print(f"[YSocial] Porta {PORT}:", "in ascolto" if listening() else "libera")
    print("[YSocial] Applicazione:", describe(apps))
    print("[YSocial] Ray attivi associati:", describe(rays))
    ignored = [p for p in ps.values() if p.state in DEAD]
    print("[YSocial] Zombie dell'utente ignorati:", len(ignored))
    external = [p for p in ps.values() if p.ray and p.state not in DEAD and p.key not in tracked]
    if external:
        print("[YSocial] Ray non attribuibili alla sessione, esclusi:", describe(external))
    def jobs_of(members):
        return [p for p in members if job(p)]
    targets=jobs_of(others)
    for role in ("run_client.py","run_server.py"):
        batch=[p for p in targets if job(p)==role]
        print("[YSocial]",role,len(batch),"PID:",", ".join(str(p.pid) for p in batch) or "—")
    pending={p.key for p in targets}
    for p in targets:
        if not verified(p):
            print("[BLOCCO] Identità non verificata:",diagnostic(p))
    if targets and not stop_jobs:
        print("[INFO] Direct termination blocked. Use normal ysocial-stop for scheduled jobs.")
    if others:
        print("[YSocial] Altri processi, nessun segnale diretto:")
        for p in others:
            if not job(p):
                print("  "+diagnostic(p))
    if args.dry_run:
        return 0
    if targets and (not stop_jobs or not all(verified(p) for p in targets)):
        raise RuntimeError("Simulazioni in esecuzione o non verificate. Nessun segnale inviato.")
    if previous and any(p.sty!=previous for p in targets):
        raise RuntimeError("Presenti simulazioni anche nella sessione attuale. Nessun segnale inviato.")
    if any(not verified(p) or p.sty!=sid for p in apps):
        raise RuntimeError("Altra applicazione attiva nella selezione. Nessun segnale inviato.")
    if not scopes:
        if external or listening():
            raise RuntimeError("Nessuna associazione sicura con YSocial. Nessun segnale inviato.")
        print("[YSocial] Nessun processo associato rilevato.")
        return 0
    if apps and not sid:
        raise RuntimeError("YSocial presente senza screen verificato. Nessun segnale inviato.")
    if sid and apps:
        if session() != sid:
            raise RuntimeError("Sessione cambiata.")
        safe_to_stop()
        print("[YSocial] Invio Ctrl+C a YSocial...", flush=True)
        if screen("-S",sid,"-p","0","-X","stuff","\x03").returncode:
            raise RuntimeError("Invio Ctrl+C non riuscito. Verifica la finestra 0.")
        limit = time.monotonic() + args.timeout
        while True:
            apps,rays,others,ps = inspect()
            if not apps and not listening():
                break
            if time.monotonic() >= limit:
                raise RuntimeError(f"YSocial è ancora attivo o la porta {PORT} è occupata. Nessun segnale diretto a Ray: "+describe(apps))
            time.sleep(.25)
    elif listening():
        raise RuntimeError(f"Porta {PORT} occupata senza launcher verificato. Nessun segnale inviato.")
    print("[YSocial] Applicazione non più attiva.")
    def guard():
        active,ray_procs,members,_=inspect()
        if active or listening() or session() not in (sid,None):
            raise RuntimeError("Piattaforma riavviata o sessione cambiata.")
        current=jobs_of(members)
        if any(p.key not in pending or not verified(p) for p in current):
            raise RuntimeError("Nuova simulazione o identità cambiata. Pulizia sospesa.")
        return current

    def phase(p):
        if job(p)=="run_client.py":
            return 0
        return 2 if p.key in drivers else 1

    for idx,title in enumerate(("client","server","server padre di Ray")):
        batch=[p for p in guard() if phase(p)==idx]
        if not batch:
            continue
        print("[YSocial] SIGTERM ai processi",title,describe(batch),flush=True)
        safe_to_stop()
        for p in batch:
            send(p,signal.SIGTERM,driver=True)
        end=time.monotonic()+args.job_timeout
        while True:
            left=[p for p in guard() if phase(p)<=idx]
            if not left:
                break
            if time.monotonic()>=end:
                raise RuntimeError("Simulazioni ancora attive, Ray non terminato: "+describe(left))
            time.sleep(.25)
    if guard():
        raise RuntimeError("Simulazioni ancora attive. Stop Ray sospeso.")
    for sig, grace in [(signal.SIGTERM,5),(signal.SIGKILL,2)]:
        apps,rays,others,ps = inspect()
        if jobs_of(others) or apps or listening() or session() not in (sid,None):
            raise RuntimeError("Applicazione, porta o sessione cambiata. Operazione interrotta.")
        if not rays:
            break
        print(f"[YSocial] {sig.name} ai soli Ray attivi:",describe(rays),flush=True)
        safe_to_stop()
        for p in rays:
            send(p,sig)
        limit = time.monotonic()+grace
        while time.monotonic()<limit:
            if not inspect()[1]:
                break
            time.sleep(.2)
    apps,rays,others,ps = inspect()
    if apps or rays:
        raise RuntimeError("Processi ancora attivi: "+describe(apps+rays))
    if others:
        print("[AVVISO] Processi non classificati ancora presenti:",describe(others))
    if sid and session()==sid:
        if any(p.sty in ("",sid) for p in others) or listening():
            raise RuntimeError("Screen mantenuto per processi residui o porta occupata.")
        if screen("-S",sid,"-X","quit").returncode and session()==sid:
            raise RuntimeError("Chiusura screen non riuscita.")
    safe_to_stop()
    print("[YSocial] Nessun Ray attivo associato rilevato.")
    return 0

def state():
    with closing(database()) as db:
        db.execute("BEGIN")
        rows=db.execute("""SELECT is_running,launch_in_progress,current_group_id
                           FROM experiment_schedule_status""").fetchall()
        if len(rows)>1:
            raise RuntimeError("Stato scheduler ambiguo.")
        running,launch,group=rows[0] if rows else (0,0,None)
        active=set(r[0] for r in db.execute("""SELECT DISTINCT e.idexp FROM exps e
          LEFT JOIN client c ON c.id_exp=e.idexp
          WHERE e.running=1 OR e.exp_status='active' OR c.status=1"""))
        members={r[0] for r in db.execute("""SELECT e.idexp FROM exps e
            JOIN experiment_schedule_items i ON i.experiment_id=e.idexp
            WHERE i.group_id=? AND e.running=1""",(group,))}
        return running,launch,group,active,members

def show_results(ids):
    with closing(database()) as db:
        for i in sorted(ids):
            for r in db.execute("""SELECT e.idexp,e.exp_status,c.id,x.terminal_state,
              x.last_active_day,x.last_active_hour
              FROM exps e LEFT JOIN client c ON c.id_exp=e.idexp
              LEFT JOIN client_execution x ON x.id=(SELECT max(id) FROM client_execution WHERE client_id=c.id)
              WHERE e.idexp=?""",(i,)):
                print("EXP %s  %s  client=%s  stato=%s  ultimo giorno=%s ora=%s"%r)

import getpass
import http.client
from http.cookiejar import CookieJar
from html.parser import HTMLParser
import json
import socket
import urllib.parse as url
from urllib.request import Request
import warnings

STOP_PATH="/admin/schedule/stop"

class Page(HTMLParser):
    def __init__(self,body):
        super().__init__()
        self.forms=[]
        self.form=None
        self.logout=False
        self.csrf=""
        self.feed(body)
    def handle_starttag(self,tag,attrs):
        a=dict((k,v or "") for k,v in attrs)
        if tag=="form":
            self.form=(a,[])
            self.forms.append(self.form)
        if tag=="input" and self.form and a.get("name"):
            self.form[1].append(a)
        if tag in ("input","meta") and a.get("name","").lower() in ("csrf_token","csrf-token","_csrf"):
            self.csrf=a.get("value") or a.get("content","")
        if tag in ("a","form") and re.search(r"/(?:logout|signout|sign-out)/?(?:[?#]|$)",a.get("href",a.get("action","")),re.I):
            self.logout=True
    def handle_endtag(self,tag):
        if tag=="form":
            self.form=None

def fields(page):
    choices=[]
    for form,inputs in page.forms:
        if form.get("method","").lower()!="post":
            continue
        passwords=[a for a in inputs if a.get("type","").lower()=="password"]
        users=[a for a in inputs if a.get("type","text").lower() in ("email","text")
               and a["name"].lower() in ("username","email","user","mail","login","identifier","email_or_username")]
        if len(passwords)==len(users)==1:
            hidden={a["name"]:a.get("value","") for a in inputs if a.get("type","").lower()=="hidden"}
            choices.append((form.get("action",""),users[0]["name"],passwords[0]["name"],hidden))
    return choices

def owner_socket(app,conn):
    # Verify the accepted end belongs to this Screen's Python before sending HTTP data.
    def address(pair):
        host,port=pair[:2]
        return socket.inet_aton(host)[::-1].hex().upper()+f":{port:04X}"
    local=address(conn.sock.getsockname())
    remote=address(conn.sock.getpeername())
    path=Path("/proc")/str(app.pid)
    end=time.monotonic()+3
    while time.monotonic()<end:
        current=proc(path)
        if not current or current.key!=app.key or not current.app or current.state in DEAD:
            break
        if MAC:
            if macos.owns_connection(app.pid,conn.sock.getsockname(),conn.sock.getpeername()):
                return
            time.sleep(.05)
            continue
        matches={f"socket:[{r[9]}]" for row in Path("/proc/net/tcp").read_text().splitlines()[1:]
                 if (r:=row.split())[1:4]==[remote,local,"01"] and r[9]!="0"}
        for fd in (path/"fd").iterdir() if matches else ():
            try:
                if os.readlink(fd) in matches:
                    return
            except FileNotFoundError:
                pass
        time.sleep(.05)
    raise RuntimeError("Connessione non verificata sul processo YSocial. Usa --wait-native.")

def listeners():
    if MAC:
        return macos.listeners(PORT)
    result=[]
    for line in Path("/proc/net/tcp").read_text().splitlines()[1:]:
        r=line.split()
        ip,port=r[1].split(":")
        if r[3]=="0A" and int(port,16)==PORT:
            host=socket.inet_ntoa(int(ip,16).to_bytes(4,sys.byteorder))
            result.append((host,"socket:["+r[9]+"]"))
    return result

def local_app(sid,wait=10):
    if not sid or session()!=sid:
        raise RuntimeError("Sessione YSocial assente o cambiata.")
    deadline=time.monotonic()+wait
    announced=False
    while True:
        endpoints=listeners()
        ps=scan()
        matches=[]
        details=[]
        for p in ps.values():
            if not (p.name.startswith("python") and p.app and p.state not in DEAD):
                continue
            sockets={f"pid:{p.pid}"} if MAC else set()
            try:
                for fd in () if MAC else (Path("/proc")/str(p.pid)/"fd").iterdir():
                    try:
                        sockets.add(os.readlink(fd))
                    except FileNotFoundError:
                        continue
            except FileNotFoundError:
                continue
            owned=[host for host,inode in endpoints if inode in sockets]
            reasons=[]
            if p.sty!=sid: reasons.append("STY differente")
            if not p.project_env: reasons.append("RAY_TMPDIR o YSOCIAL_OPS_PROFILE non verificati")
            if p.cwd!=str(ROOT): reasons.append("directory inattesa")
            if not owned: reasons.append(f"nessun socket IPv4 :{PORT} del PID")
            if reasons:
                details.append(f"PID {p.pid}: "+", ".join(reasons))
                continue
            for host in owned:
                if host == HOST:
                    matches.append((p,host))
                else:
                    details.append(f"PID {p.pid}: indirizzo non autorizzato")
        if len(matches)==1:
            if session()!=sid:
                raise RuntimeError("Sessione cambiata.")
            p,host=matches[0]
            print(f"[YSocial] Listener verificato: PID {p.pid}, {host}:{PORT}")
            return p,host
        if len(matches)>1:
            raise RuntimeError(f"{len(matches)} listener YSocial verificati. Nessuna credenziale inviata.")
        if time.monotonic()>=deadline:
            raise RuntimeError(f"IPv4 :{PORT} in ascolto: {len(endpoints)}. Nessuna corrispondenza. "+
                               ("; ".join(details) or "Nessun processo python y_social.py visibile."))
        if not announced:
            print("[YSocial] Attendo il listener della dashboard (massimo 10 secondi)...",flush=True)
            announced=True
        time.sleep(.5)

class LocalWeb:
    def __init__(self,sid):
        self.app,self.host=local_app(sid)
        self.origin="http://"+self.host+f":{PORT}"
        self.cookies=CookieJar()
    def path(self,base,target):
        parsed=url.urlsplit(url.urljoin(self.origin+base,target))
        if (parsed.scheme+"://"+parsed.netloc!=self.origin or not parsed.path.startswith("/")
            or parsed.path.startswith("//") or "\\" in parsed.path):
            raise RuntimeError("URL esterno o ambiguo rifiutato.")
        return parsed.path+("?"+parsed.query if parsed.query else "")
    def request(self,path,data=None,csrf="",referer="/",timeout=15):
        path=self.path("/",path)
        req=Request(self.origin+path)
        self.cookies.add_cookie_header(req)
        headers=dict(req.header_items())
        headers.update({"Connection":"close","Referer":self.origin+referer})
        body=None
        if data is not None:
            headers.update({"Origin":self.origin,"Content-Type":"application/x-www-form-urlencoded"})
            if csrf:
                headers["X-CSRFToken"]=csrf
            body=url.urlencode(data).encode()
        with closing(http.client.HTTPConnection(self.host,PORT,timeout=timeout)) as conn:
            conn.connect()
            owner_socket(self.app,conn)
            conn.request("GET" if body is None else "POST",path,body,headers)
            res=conn.getresponse()
            self.cookies.extract_cookies(res,req)
            content=res.read(4194305)
            if len(content)>4194304:
                raise RuntimeError("Risposta troppo grande.")
            return res.status,res.getheader("Location",""),content.decode(errors="replace")
    def page(self,path,after=False):
        for _ in range(5):
            if not re.fullmatch(r"/(?:[a-zA-Z0-9_/-]*)",path.split("?")[0]) or re.search(
                    r"/(logout|delete|stop|start|resume|reset|remove|restart)(?:[/_?]|$)",path,re.I):
                raise RuntimeError("Percorso di navigazione inatteso.")
            code,loc,body=self.request(path)
            if code in (301,302,303,307,308) and loc:
                path=self.path(path,loc)
                continue
            return path,Page(body) if code==200 else None
        raise RuntimeError("Troppi reindirizzamenti.")
    def login(self,probe=False):
        for candidate in ("/login","/auth/login","/admin/login","/"):
            path,page=self.page(candidate)
            choices=fields(page) if page else []
            if len(choices)==1:
                action,user,password,hidden=choices[0]
                dest=self.path(path,action or path)
                if dest.split("?")[0].rstrip("/") not in ("/login","/auth/login","/admin/login",""):
                    continue
                break
        else:
            raise RuntimeError("Modulo di accesso non riconosciuto. Usa --wait-native.")
        print("[YSocial] Modulo riconosciuto:",dest.split("?")[0],"· campi:",user,password)
        if probe:
            return
        if not sys.stdin.isatty():
            raise RuntimeError("Accesso disponibile solo da terminale interattivo.")
        name=input("Utente o email YSocial: ").strip()
        with warnings.catch_warnings():
            warnings.simplefilter("error", getpass.GetPassWarning)
            secret=getpass.getpass("Password YSocial: ")
        if not name or not secret:
            raise RuntimeError("Accesso annullato.")
        code,loc,body=self.request(dest,{**hidden,user:name,password:secret},page.csrf,path)
        del secret
        if code in (302,303) and loc:
            where,logged=self.page(self.path(dest,loc),True)
        elif code==200:
            where,logged=dest,Page(body)
        else:
            raise RuntimeError(f"Accesso non confermato (HTTP {code}). Nessun arresto richiesto.")
        if not logged or not logged.logout or fields(logged) or not list(self.cookies):
            raise RuntimeError("Sessione autenticata non confermata. Nessuna richiesta di stop. Usa --wait-native.")
        self.csrf=logged.csrf
        self.referer=where
        print("[YSocial] Sessione web autenticata. I privilegi di stop sono verificati da YSocial.")
    def shutdown(self,timeout):
        try:
            code,_,body=self.request(STOP_PATH,{},self.csrf,self.referer,timeout)
            result=json.loads(body) if code==200 else None
        except (ValueError,OSError,http.client.HTTPException):
            raise RuntimeError("Esito stop incerto. Non ripetere il POST. Verifica --status.") from None
        if not isinstance(result,dict) or result.get("success") is not True:
            raise RuntimeError(f"Stop non confermato (HTTP {code}). Nessun segnale locale. Verifica --status.")



def native_wait(args):
    running,launch,group,active,members=state()
    sid=session()
    print("[YSocial] Scheduler:",running,"gruppo:",group,"ID attivi:",sorted(active))
    if launch!=0:
        raise RuntimeError("Transizione scheduler in corso. Riprovare al termine.")
    if running not in (0,1) or (running and group is None):
        raise RuntimeError("Stato scheduler non riconosciuto.")
    if running or active:
        if not sid or not listening():
            raise RuntimeError("Dashboard non disponibile. Nessun processo terminato.")
    if running:
        print("[YSocial] Stop nativo HPC = manual_stop. Il gruppo corrente viene azzerato.")
        if active-members:
            print("[AVVISO] Fuori dal gruppo gestito dallo stop:",sorted(active-members))
    if args.dry_run:
        return
    if not sid and not active and not running and not args.cleanup:
        print("[YSocial] Scheduler fermo e screen assente. Nessuna azione.")
        return
    auto=not getattr(args,"wait_native",True)
    if auto and (active-members or (active and not running)):
        raise RuntimeError("Esperimenti fuori dallo stop automatico. Usa --wait-native.")
    if auto and running:
        web=LocalWeb(sid)
        web.login()
        if input("Digitare STOP per arrestare lo scheduler e il gruppo indicato: ").strip()!="STOP":
            raise RuntimeError("Annullato.")
    backup()
    if auto and running:
        if session()!=sid or state()!=(running,launch,group,active,members):
            raise RuntimeError("Piano cambiato durante la preparazione. Nessuno stop inviato.")
        web.shutdown(args.wait_timeout)
        print("[YSocial] Stop nativo confermato, verifico il database.")
    if (running or active) and not auto:
        print("[YSocial] Dalla dashboard amministrativa arresta lo scheduler se attivo, "
              "quindi ferma eventuali esperimenti rimasti attivi. Ctrl+C annulla l'attesa.",flush=True)
    if running or active:
        deadline=time.monotonic()+args.wait_timeout
        last=None
        stable=0
        while True:
            if time.monotonic()>=deadline:
                raise RuntimeError("Tempo scaduto. Nessun segnale inviato dal comando.")
            if session()!=sid:
                raise RuntimeError("Sessione cambiata. Stop automatico annullato.")
            flag,busy,current,remaining,_=state()
            info=(flag,busy,current,sorted(remaining))
            if info!=last:
                print("[YSocial] (scheduler, transizione, gruppo, attivi):",info,flush=True)
                last=info
            if flag==0 and busy==0 and not remaining and (not running or current is None):
                stable+=1
                if stable>=3:
                    break
            else:
                stable=0
            time.sleep(1)
        show_results(active)
    if session()!=sid:
        raise RuntimeError("Sessione cambiata.")
    safe_to_stop()
    # Do not silently force-stop a client after the web route cleared its flags.
    if not args.stop_jobs:
        remaining=[p for p in scan().values() if p.state not in DEAD and job(p)
                   and (p.sty==sid or verified(p))]
        if remaining:
            raise RuntimeError("Processi ancora presenti dopo lo stop nativo: "+describe(remaining)+
                               ". Verifica con --status --cleanup prima di procedere.")
    return stop(args)

def main():
    parser=argparse.ArgumentParser()
    modes=parser.add_mutually_exclusive_group()
    modes.add_argument("--probe-login",action="store_true",help="Riconosci il modulo senza effettuare il login")
    modes.add_argument("--test-login",action="store_true",help="Prova il login senza inviare lo stop")
    modes.add_argument("--backup",action="store_true",help="Solo backup di dashboard.db")
    modes.add_argument("--native-info",action="store_true",help="Mostra funzioni native dal checkout senza eseguirle")
    modes.add_argument("--dry-run","--status",action="store_true")
    parser.add_argument("--wait-native",action="store_true",help="Backup, attesa dello stop dalla dashboard amministrativa e chiusura controllata")
    parser.add_argument("--wait-timeout",type=int,default=300,help="Timeout stop nativo (secondi)")
    parser.add_argument("--cleanup",action="store_true",help="Dopo lo stop include Ray della sessione precedente verificata")
    parser.add_argument("--previous",help="Seleziona STY precedente, es. 123.<screen-name>")
    parser.add_argument("--stop-driver",action="store_true",help=argparse.SUPPRESS)
    parser.add_argument("--stop-jobs",action="store_true",help="Interrompi anche i client e i server delle simulazioni, inclusi i server padre di Ray")
    parser.add_argument("--job-timeout",type=int,default=10,help="Massimo in secondi per ciascuna fase delle simulazioni")
    parser.add_argument("--timeout",type=int,default=20,help="attesa massima per YSocial in secondi")
    args=parser.parse_args()
    if args.stop_driver and not args.stop_jobs:
        parser.error("--stop-driver sostituito da --stop-jobs. Controlla prima con --dry-run.")
    if args.previous:
        args.cleanup=True
    if args.job_timeout<1:
        parser.error("--job-timeout deve essere positivo")
    if args.timeout<1:
        parser.error("--timeout deve essere positivo")
    if pwd.getpwuid(os.getuid()).pw_name!=OWNER:
        parser.error("Use the configured service account")
    if args.wait_timeout<1:parser.error("--wait-timeout deve essere positivo")
    if args.probe_login or args.test_login:
        LocalWeb(session()).login(probe=args.probe_login)
        return 0
    if args.wait_native and (args.native_info or args.backup or args.stop_jobs):
        parser.error("--wait-native non si combina con --backup, --native-info o --stop-jobs")
    if args.wait_native:return native_wait(args)
    if args.native_info:return native_info()
    if args.backup:return backup()
    if not args.dry_run and not args.stop_jobs and not args.cleanup:
        return native_wait(args)
    return stop(args)

if __name__=="__main__":
    try:
        sys.exit(main())
    except (EOFError,getpass.GetPassWarning,http.client.HTTPException,ValueError):
        sys.exit("Operazione interrotta. Verifica --status prima di riprovare.")
    except KeyboardInterrupt:
        sys.exit("Comando interrotto. Verifica lo stato con --status.")
    except (OSError,RuntimeError,sqlite3.Error,subprocess.TimeoutExpired) as exc:
        sys.exit("[YSocial] "+str(exc))
