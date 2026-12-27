"""YSocial monitor. Read dashboard in one transaction. Never open simulation DBs."""
import os, sys, json, plistlib, sqlite3, time, subprocess, shutil, re, statistics, heapq, fcntl
import urllib.request, urllib.error, http.client, queue, threading
from pathlib import Path
from contextlib import closing
import psutil

from .settings import absolute, DEFAULTS

CFG = DEFAULTS.copy()
G = 1024**3



def configure(cfg, state):
    global DB, DATA, EXP, PERIOD, ARCHIVE, MOUNT, RETIRED
    CFG.update(cfg)
    DATA = state
    DB = absolute(cfg['database'])
    EXP = absolute(cfg['experiments'])
    PERIOD = CFG['interval']
    ARCHIVE = absolute(cfg['archive_root']) if cfg['archive_root'] else None
    MOUNT = absolute(cfg['archive_mount']) if cfg['archive_mount'] else None
    RETIRED = absolute(cfg['retired_root']) if cfg['retired_root'] else None



def mounted_ok():
    if not ARCHIVE:
        return False
    if MOUNT:
        if CFG['archive_uuid']:
            if volume_uuid(MOUNT) != CFG['archive_uuid']:
                return False
        elif not MOUNT.is_mount():
            return False
    return ARCHIVE.is_dir()



def volume_uuid(path):
    """UUID of the filesystem mounted at path: findmnt on Linux, diskutil on macOS."""
    if sys.platform != 'darwin':
        return run('findmnt','-n','-o','UUID','--mountpoint',str(path))
    if not path.is_mount():
        return ''
    try:
        return plistlib.loads(run('/usr/sbin/diskutil','info','-plist',str(path),timeout=30).encode()).get('VolumeUUID','')
    except (ValueError, plistlib.InvalidFileException):
        return ''



def is_ray_worker(p,name):
    if name.startswith('ray::') or name=='ray_worker':
        return True
    # macOS keeps the Python executable as process name; Ray renames argv[0] only.
    return sys.platform=='darwin' and name.lower().startswith('python') and ''.join(p.cmdline()[:1]).startswith('ray::')



class NoRedirect(urllib.request.HTTPRedirectHandler):

    def redirect_request(self, *args):
        return None



def clean(x):
    return ''.join(ch if ch.isprintable() else ' ' for ch in str(x if x is not None else '—'))[:200]


def run(*cmd,timeout=3):
    try:
        return subprocess.check_output(cmd,text=True,timeout=timeout,stderr=subprocess.DEVNULL).strip()
    except (OSError,subprocess.SubprocessError):
        return ''


def ro(p):
    db=sqlite3.connect(p.as_uri()+'?mode=ro',uri=True,timeout=2)
    db.row_factory=sqlite3.Row
    db.execute('pragma query_only=ON')
    db.execute('BEGIN')
    return db


def pidstate(p,remote):
    if remote or not p:
        return '—'
    if not isinstance(p,int) or p<1:
        return '?'
    try:
        proc=psutil.Process(p)
        if not hasattr(proc,'uids'):
            return '?'
        if proc.status()==psutil.STATUS_ZOMBIE:
            return 'assente'
        return 'presente' if proc.uids().real==os.getuid() else 'altro UID'
    except psutil.NoSuchProcess:
        return 'assente'
    except (psutil.Error,OSError,OverflowError):
        return '?'


def query():
    with closing(ro(DB)) as d:
        tables={r[0] for r in d.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        missing={'exps','client','client_execution'}-tables
        if missing:
            raise ValueError('Missing YSocial tables: '+', '.join(sorted(missing)))
        scheduling={'experiment_schedule_status','experiment_schedule_items','experiment_schedule_groups'}<=tables
        st=d.execute('select is_running,current_group_id,current_group_capacity,dynamic_filling_enabled,launch_in_progress from experiment_schedule_status order by id desc limit 1').fetchone() if scheduling else None
        st=dict(st) if st else {}
        groups={}
        for j,r in enumerate(d.execute("""select i.experiment_id,g.id,g.name,g.is_completed from experiment_schedule_items i
          join experiment_schedule_groups g on g.id=i.group_id order by g.is_completed,g.order_index,g.id,i.order_index,i.id""") if scheduling else []):
            groups.setdefault(r[0],[]).append([j,r[1],clean(r[2]),r[3]])
        clients={}
        for r in d.execute("""with latest as (select client_id,max(id) id from client_execution group by client_id)
          select c.id,c.id_exp,c.name,c.status,c.pid,c.llm,c.days,x.id execution,x.terminal_state,x.expected_duration_rounds,
          x.last_active_day,x.last_active_hour,x.elapsed_time from client c left join latest l on c.id=l.client_id
          left join client_execution x on x.id=l.id order by c.id"""):
            clients.setdefault(r['id_exp'],[]).append(dict(r))
        stats={}
        for r in d.execute('select exp_id,rounds,agents,posts,reactions,mentions from exp_stats order by id') if 'exp_stats' in tables else []:
            stats[r[0]]=dict(r)
        # Older YSocial databases have neither column.
        have={r[1] for r in d.execute('PRAGMA table_info(exps)')}
        kind=''.join(f',{c}' for c in ('platform_type','simulator_type') if c in have)
        rows=[dict(r) for r in d.execute(f'select idexp id,exp_name name,exp_group,db_name,exp_status,running,server_pid,llm_agents_enabled,is_remote{kind} from exps')]
        logs=[clean(r[0])+'  '+clean(r[1]) for r in d.execute('select created_at,message from experiment_schedule_logs order by id desc limit 60')] if CFG["scheduler_logs"] and "experiment_schedule_logs" in tables else []
    st['available']=scheduling
    st['on']=bool(st.get('is_running') or st.get('launch_in_progress'))
    for e in rows:
        i=e['id']
        cs=clients.get(i,[])
        gs=groups.get(i,[])
        g=gs[0] if gs else None
        state=e['exp_status']
        live=[c for c in cs if c['status']==1]
        failed=state=='failed' or any(c['terminal_state']=='failed' for c in cs)
        if state=='active' or e['running']==1 or live:
            cat='Live'
        elif state=='completed':
            cat='Finiti'
        elif failed:
            cat='Falliti'
        elif g and not g[3] and state in ('stopped','queued','ready','scheduled','pending',None,''):
            cat='Piano'
        else:
            cat='Fermi'
        model=[]
        totals=[]
        estimates=[]
        active_pids=[]
        for c in cs:
            flag=str(e['llm_agents_enabled']).lower()
            c['llm']='Senza LLM' if flag in ('0','false') else clean(c['llm'] or '—') if flag in ('1','true') else 'N/D'
            if c['llm'] not in model:
                model.append(c['llm'])
            c['pidstate']=pidstate(c['pid'],e['is_remote']) if c['status'] else '—'
            if c['status']:
                active_pids.append(c['pidstate'])
            total=c['expected_duration_rounds'] or 0
            d,h,n=c['last_active_day'],c['last_active_hour'],c['days']
            if total>0:
                totals.append(total)
            if c['terminal_state']=='completed':
                estimates.append(1)
            elif c['terminal_state'] is None and not c['status']:
                estimates.append(0)
            elif None not in (d,h,n) and n>0 and d>=0 and 0<=h<24:
                estimates.append(min(.999,(d+h/24)/n))
        s=stats.get(i,{})
        rounds=s.get('rounds')
        target=max(totals) if totals and len(totals)==len(cs) else None
        frac=None
        source='—'
        if cat=='Finiti':
            frac=1
            source='stato'
        elif target and rounds is not None and 0<=rounds<=target and (rounds>0 or not any(estimates)):
            frac=min(.999,rounds/target)
            source='round'
        elif estimates and len(estimates)==len(cs):
            frac=min(.999,statistics.mean(estimates))
            source='giorni'
        elif cat=='Piano':
            frac=0
            source='piano'
        e.update(platform_type=clean(e.get('platform_type') or ''),simulator_type=clean(e.get('simulator_type') or ''),
          name=clean(e['name'] or i),cat=cat,clients=cs,stats=s,groups=gs,group=clean(e['exp_group'] or 'Senza gruppo'),
          schedule=f'#{g[1]} {g[2]}' if g else 'Fuori piano',order=g[0] if g else 10**9,
          target=target,frac=frac,source=source,rounds=rounds,model=' + '.join(model) or ('Senza LLM' if e['llm_agents_enabled']==0 else '—'),
          live=len(live),dead='assente' in active_pids,fail=failed,
          inconsistent=bool((cat=='Live' and state in ('completed','failed')) or 'altro UID' in active_pids),
          signature=json.dumps([e['db_name'],[c['execution'] for c in cs],target,source]))
    return rows,st,logs



def du(p,timeout=5):
    if not p or p.is_symlink() or not p.is_dir():
        return None
    result = run("du","-sk",str(p),timeout=timeout).split()
    return int(result[0])*1024 if result and result[0].isdigit() else None


class Sizes:
    """Directory sizes. The daemon measures them on its own thread, so sampling never waits for du."""

    def __init__(self):
        self.background=False
        self.values={}
        self.done={}
        self.pending=set()
        self.jobs=queue.Queue()
        self.thread=None

    def get(self,p,previous,changed=False,scan=False):
        if not self.background:
            return du(p) if changed or scan or previous is None else previous
        key=str(p)
        age=time.monotonic()-self.done.get(key,-1e18)
        if (changed or age>=60*CFG['storage_minutes']) and key not in self.pending:
            self.pending.add(key)
            self.jobs.put(p)
            if not self.thread:
                self.thread=threading.Thread(target=self.work,daemon=True)
                self.thread.start()
        return self.values.get(key,previous)

    def work(self):
        while True:
            p=self.jobs.get()
            key=str(p)
            try:
                value=du(p,timeout=120)
                if value is not None:
                    self.values[key]=value
            except OSError:
                pass
            self.done[key]=time.monotonic()
            self.pending.discard(key)


SIZES = Sizes()



def storage(e,mounted,previous,scan):
    raw=e['db_name'] or ''
    match=re.fullmatch(r'experiments/([a-zA-Z0-9][a-zA-Z0-9_.-]*)/database_server[.]db',raw)
    if not match:
        return 'N/D',None
    a=EXP/match[1]
    b=ARCHIVE/a.name if ARCHIVE else None
    box=RETIRED/a.name if RETIRED else None
    if a.is_symlink():
        if not ARCHIVE:
            return 'LINK',None
        if not mounted:
            return 'OFFLINE',None
        if b.is_symlink() or a.resolve()!=b.resolve() or not (b/'database_server.db').is_file():
            return 'BROKEN',None
        state='ARCHIVE'
        if box and box.exists():
            state='RETAINED' if (box/'receipt.json').is_file() else 'BLOCKED'
        p=b
    elif a.is_dir():
        state='LOCAL'
        p=a
        if ARCHIVE and e['cat']=='Finiti':
            if not mounted or (box and box.exists()) or b.exists() or e['server_pid'] or e['is_remote'] or any(not g[3] for g in e['groups']):
                state='BLOCKED'
            else:
                age=time.time()-max(a.stat().st_mtime,(a/'database_server.db').stat().st_mtime)
                state='PENDING' if age<CFG['archive_minutes']*60 else 'IN ATTESA'
    else:
        return 'ASSENTE',None
    old=previous.get(str(e['id']),{})
    size=old.get('bytes')
    if not p.is_symlink():
        size=SIZES.get(p,size,changed=old.get('storage') not in (None,state),scan=scan)
    return state,size


def disk(p):
    u=shutil.disk_usage(p)
    return [u.used,u.total,u.free]


def probe_web():
    """One GET against the configured YSocial page. No proxy, no redirects, no credentials."""
    if not CFG['web_url']:
        return None
    opener=urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect())
    start=time.monotonic()
    try:
        with opener.open(CFG['web_url'],timeout=CFG['web_timeout']) as f:
            f.read(1)
            code=f.status
    except urllib.error.HTTPError as exc:
        code=exc.code
        exc.close()
    except (OSError,ValueError,http.client.HTTPException):
        return dict(ok=False,code=None,ms=None)
    return dict(ok=code<500,code=code,ms=int((time.monotonic()-start)*1000))


def resources(mounted):
    v=psutil.virtual_memory()
    r=dict(cpu=psutil.cpu_percent(),ram=[v.total-v.available,v.total],local=disk(EXP if EXP.is_dir() else DB.parent),shm=disk('/dev/shm') if Path('/dev/shm').is_dir() else None,
           hdd=disk(ARCHIVE) if mounted else None,gpu=[],ollama=None,ray=0,procs=[],web=probe_web())
    for line in run('nvidia-smi','--query-gpu=name,utilization.gpu,memory.used,memory.total,temperature.gpu,power.draw','--format=csv,noheader,nounits').splitlines() if CFG['gpu'] else []:
        r['gpu'].append([v.strip() for v in line.split(',')])
    try:
        if not CFG['ollama_url']:
            raise ValueError
        op=urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect())
        with op.open(CFG['ollama_url'].rstrip('/')+'/api/ps',timeout=1) as f:
            r['ollama']=[[clean(m['name']),m.get('size_vram',0)] for m in json.loads(f.read(1048576))['models']]
    except Exception:
        pass
    for p in psutil.process_iter() if CFG['processes'] or CFG['ray'] else []:
        try:
            name=clean(p.name())
            if CFG['ray'] and is_ray_worker(p,name):
                r['ray']+=1
            if CFG['processes']:
                r['procs'].append([p.pid,name,p.cpu_percent(),p.memory_info().rss])
        except (OSError,psutil.Error):
            pass
    r['procs']=sorted(r['procs'],key=lambda x:(-x[2],-x[3]))[:12]
    r['next']=run('systemctl','show',CFG['archive_timer'],'-p','NextElapseUSecRealtime','--value') if CFG['archive_timer'] else ''
    r['archive']=run('systemctl','show',CFG['archive_service'],'-p','Result','--value') if CFG['archive_service'] else ''
    return r


def history(d):
    d.executescript("""
    create table if not exists ticks(i integer,t real,sig text,f real,primary key(i,t));
    create index if not exists ticks_t on ticks(t);
    create table if not exists finished(i integer,sig text,t real,duration real,primary key(i,sig));
    create table if not exists machine(t real primary key,cpu real,ram real,free real,gpu real);
    create table if not exists cache(k integer primary key,payload text);
    create table if not exists runs(i integer primary key,db text,server integer,clients text);
    create table if not exists restarts(i integer,t real);
    create table if not exists web(t real primary key,ms integer,ok integer);
    """)


def track_restarts(d,e,t):
    """A restart is a known server or client coming back with another PID before the run completed."""
    i=e['id']
    old=d.execute('select db,server,clients from runs where i=?',(i,)).fetchone()
    if old and old[0]!=e['db_name']:
        d.execute('delete from restarts where i=?',(i,))
        old=None
    server=e.get('server_pid')
    clients={str(c['id']):c['pid'] for c in e['clients'] if c.get('pid')}
    if e['cat']=='Finiti':
        d.execute('delete from runs where i=?',(i,))
    elif not e.get('is_remote'):
        known=json.loads(old[2]) if old else {}
        changed=bool(old and server and old[1] and server!=old[1]) or any(k in known and known[k]!=v for k,v in clients.items())
        # A server and its clients come back a few seconds apart: count them once.
        if changed and not d.execute('select 1 from restarts where i=? and t>?',(i,t-max(120,2*PERIOD))).fetchone():
            d.execute('insert into restarts values(?,?)',(i,t))
        d.execute('insert or replace into runs values(?,?,?,?)',(i,e['db_name'],server or (old[1] if old else None),json.dumps(known|clients)))
    total,recent,last=d.execute('select count(*),coalesce(sum(t>=?),0),max(t) from restarts where i=?',(t-3600,i)).fetchone()
    e.update(restarts=total,restarts_hour=recent,last_restart=last)


def enrich(d,e,prev,t):
    i=e['id']
    f=e['frac']
    sig=e['signature']
    e.update(speed=None,eta=None,trend=[],age=None,idle=None,health=e['cat'],rate=None)
    if e['cat']=='Finiti':
        if prev.get('cat')=='Live' and prev.get('db_name')==e['db_name']:
            elapsed=t-prev['start'] if prev.get('observed') else None
            d.execute('insert or ignore into finished values(?,?,?,?)',(i,sig,t,elapsed))
        return
    if e['cat']!='Live':
        return
    # A sample can read no progress while YSocial rewrites the client state: hold the last good value briefly.
    held=prev.get('held',0)+1 if not f and prev.get('cat')=='Live' and prev.get('db_name')==e.get('db_name') and prev.get('frac') else 0
    if 0<held<=3:
        f,sig=prev['frac'],prev['signature']
        e.update(frac=f,signature=sig,source=prev.get('source',e.get('source')))
    e['held']=held
    continued=prev.get('cat')=='Live' and prev.get('signature')==sig and t-prev['sample']<=3*PERIOD and not (f is not None and prev['frac'] is not None and f<prev['frac'])
    # Keep the history across restarts; only a relaunch of a completed or different run clears it.
    if prev.get('cat')=='Finiti' or prev.get('db_name',e['db_name'])!=e['db_name']:
        d.execute('delete from ticks where i=?',(i,))
    start=prev['start'] if continued else t
    e.update(start=start,age=t-start,sample=t,observed=prev['observed'] if continued else prev.get('cat') in ('Piano','Fermi'))
    last=prev['last'] if continued and f==prev['frac'] else t
    e.update(last=last,idle=t-last)
    if f is not None:
        d.execute('insert or replace into ticks values(?,?,?,?)',(i,t,sig,f))
        points=d.execute('select t,f from ticks where i=? and t>=? order by t',(i,t-1800)).fetchall()

        def rate(seq):
            if len(seq)<2 or seq[-1][0]-seq[0][0]<max(60,PERIOD*2):
                return None
            return (seq[-1][1]-seq[0][1])/(seq[-1][0]-seq[0][0])
        current=[p for p in points if p[0]>=start]
        base=rate([p for p in current if p[0]<=t-600])
        v=rate([p for p in current if p[0]>=t-max(600,PERIOD*3)])
        e['trend']=[max(0,(b[1]-a[1])/(b[0]-a[0])) for a,b in zip(points,points[1:])]
        if v is not None:
            e['rate']=v*360000
            if e['target']:
                e['speed']=v*60*e['target']
            if v>0:
                e['eta']=(1-f)/v
    if e['fail']:
        e['health']='FAILED'
    elif e['inconsistent']:
        e['health']='INCONSISTENT'
    elif e['dead']:
        e['health']='PID ASSENTE'
    elif f is None:
        e['health']='N/D'
    elif t-last>=CFG['stall_minutes']*60*(2 if e['model']!='Senza LLM' else 1):
        e['health']='STALLED'
        e['eta']=None
    elif v is not None and base and v<base*CFG['slow_fraction']:
        e['health']='SLOW'
    elif t-start<60:
        e['health']='STARTING'
    else:
        e['health']='OK' if f!=0 else 'WAIT'


def schedule(rows,st,d,t):
    live=[e for e in rows if e['cat']=='Live']
    queued=sorted([e for e in rows if e['cat']=='Piano'],key=lambda x:x['order'])
    cap=st.get('current_group_capacity') or len(live)
    st['cap']=cap
    st['eta']=None
    fin=d.execute('select t,duration from finished where t>=? order by t desc',(t-86400,)).fetchall()
    st['hour']=sum(x[0]>=t-3600 for x in fin)
    durations=[v for _,v in fin if v]
    if not durations:
        durations=[e['eta']/(1-e['frac']) for e in live if e['eta'] and e['frac']<1]
    avg=statistics.median(durations) if durations else None
    st['duration']=avg
    st['group_times']={}
    for e in rows:
        if e['cat']=='Finiti':
            duration=d.execute('select duration from finished where i=? and sig=?',(e['id'],e['signature'])).fetchone()
            if duration and duration[0]:
                e['age']=duration[0]
                st['group_times'].setdefault(e['schedule'],[]).append(duration[0])
    if not st['on'] or not cap or cap>4096:
        return
    jobs=[e for e in live if e['groups'] and not e['groups'][0][3]]
    st['busy']=len(jobs)
    if any(e['eta'] is None or e['health'] in ('PID ASSENTE','INCONSISTENT','FAILED') for e in jobs):
        return
    if not jobs and not queued:
        return
    if queued and not avg:
        return
    slots=[e['eta'] for e in jobs]+[0]*max(0,cap-len(jobs))
    heapq.heapify(slots)
    prior=jobs[0]['schedule'] if jobs else None
    for e in queued:
        if prior!=e['schedule'] and not st.get('dynamic_filling_enabled'):
            slots=[max(slots)]*cap
        prior=e['schedule']
        e['wait']=heapq.heappop(slots)
        heapq.heappush(slots,e['wait']+avg)
    st['eta']=max(slots)


def sample(d):
    t=time.time()
    rows,st,logs=query()
    old=d.execute('select payload from cache where k=1').fetchone()
    old=json.loads(old[0]) if old else {}
    prev={str(e['id']):e for e in old.get('rows',[])}
    scan=t-old.get('scan',0)>=60*CFG['storage_minutes']
    mounted=mounted_ok()
    res=resources(mounted)
    res['timer']=run('systemctl','is-active',CFG['archive_timer']) or 'non attivo' if CFG['archive_timer'] else '—'
    res['ray_bytes']=SIZES.get(absolute(CFG['ray_dir']),old.get('res',{}).get('ray_bytes'),scan=scan) if CFG['ray'] and CFG['ray_dir'] else None
    res['retired']=SIZES.get(RETIRED,old.get('res',{}).get('retired'),scan=scan) if RETIRED else None
    alerts=[]
    for e in rows:
        try:
            e['storage'],e['bytes']=storage(e,mounted,prev,scan)
        except (OSError,RuntimeError):
            e['storage'],e['bytes']='N/D',None
    with d:
        for e in rows:
            track_restarts(d,e,t)
            enrich(d,e,prev.get(str(e['id']),{}),t)
            if e['health'] in ('FAILED','Falliti','STALLED','INCONSISTENT','PID ASSENTE','SLOW') or e['storage'] in ('BROKEN','BLOCKED','ASSENTE'):
                alerts.append(f"#{e['id']}  {e['name']}  ·  {e['health']}  ·  {e['storage']}")
            if e['cat']!='Finiti' and e['restarts_hour']>=CFG['restart_alert']:
                alerts.append(f"#{e['id']}  {e['name']}  ·  ↻{e['restarts_hour']}/1h  ·  {e['storage']}")
        schedule(rows,st,d,t)
        web=res.get('web')
        if web:
            d.execute('insert into web values(?,?,?)',(t,web['ms'],int(web['ok'])))
            seen=d.execute('select ms,ok from web where t>=? order by t',(t-3600,)).fetchall()
            if web['ok'] and CFG['web_restart']:
                try:
                    from . import webctl
                    webctl.remember(DATA, webctl.port_of(CFG['web_url']))
                except Exception as exc:     # a convenience: sampling goes on without it
                    print('ysocial-monitor:', clean(exc), file=sys.stderr)
            web.update(checks=len(seen),failures=sum(not ok for _,ok in seen),trend=[ms for ms,ok in seen if ms is not None])
            if not web['ok']:
                alerts.append('Interfaccia web non risponde')
        if ARCHIVE and not mounted:
            alerts.append('Archivio assente o UUID inatteso')
        if CFG['archive_timer'] and res['timer']!='active':
            alerts.append('Timer archivio non attivo o non accessibile')
        if res['archive'] and res['archive']!='success':
            alerts.append('Archiviatore: '+res['archive'])
        if res['local'][2]<CFG['disk_warning_gib']*G:
            alerts.append('Spazio locale sotto soglia')
        gpu=res['gpu'][0][1] if res['gpu'] and len(res['gpu'][0])>1 else None
        d.execute('insert into machine values(?,?,?,?,?)',(t,res['cpu'],res['ram'][0],res['local'][2],int(gpu) if gpu and gpu.isdigit() else None))
        hist=d.execute('select * from machine where t>=? order by t',(t-3600,)).fetchall()
        res['full']=None
        if t-hist[0][0]>=1800:
            drop=hist[0][3]-hist[-1][3]
            if drop>128*2**20:
                res['full']=hist[-1][3]*(t-hist[0][0])/drop
                if res['full']<86400:
                    alerts.append('locale: esaurimento stimato entro 24h al ritmo attuale')
        if st['on'] and st.get('busy',0)<st['cap'] and any(e['cat']=='Piano' for e in rows):
            alerts.append('Scheduler: slot potenzialmente liberi con coda presente')
        for table in ('ticks','finished','machine','restarts','web'):
            d.execute('delete from '+table+' where t<?',(t-max(1,CFG['retention_days'])*86400,))
        snap=dict(t=t,scan=t if scan else old['scan'],rows=rows,st=st,res=res,alerts=alerts,hist=hist,logs=logs)
        d.execute('insert or replace into cache values(1,?)',(json.dumps(snap),))
    return snap


def read():
    with closing(ro(DATA/'metrics.db')) as d:
        if d.execute('select path from origin').fetchone()[0]!=str(DB.resolve()):
            raise ValueError('Database changed. Use a new profile.')
        row=d.execute('select payload from cache where k=1').fetchone()
        if not row:
            raise RuntimeError('Primo campionamento in corso')
        return json.loads(row[0])


def collect(once=False,stop=None):
    SIZES.background=not once
    DATA.mkdir(mode=0o700,parents=True,exist_ok=True)
    with (DATA/'lock').open('a') as lock,closing(sqlite3.connect(DATA/'metrics.db')) as d:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        d.execute('pragma journal_mode=WAL')
        d.execute('create table if not exists origin(path text)')
        with d:
            old=d.execute('select path from origin').fetchone()
            if old and old[0]!=str(DB.resolve()):
                raise ValueError('Database changed. Use a new profile.')
            if not old:
                d.execute('insert into origin values(?)',(str(DB.resolve()),))
        history(d)
        while True:
            start=time.monotonic()
            try:
                sample(d)
            except Exception:
                if once:
                    raise
                import traceback
                traceback.print_exc()
            if once:
                return
            delay=max(2,PERIOD-time.monotonic()+start)
            if stop is None:
                time.sleep(delay)
            elif stop.wait(delay):
                return
