#!/usr/bin/python3
"""Archivio YSocial. Nessuna scrittura sul dashboard."""
import argparse, collections, ctypes, fcntl, hashlib, json, os, re, shutil, sqlite3, stat, subprocess, sys, tempfile, time
from pathlib import Path
from contextlib import closing

MAC=sys.platform=='darwin'
if MAC:
    import macos
FSTYPE='apfs' if MAC else 'ext4'

HOME=Path.home()
WEB=None  # <checkout>/y_web, set from the profile
MOUNT=None
UUID=None
ARCHIVE_DIR='YSocial'
NAME=re.compile(r'[0-9a-f]{8}(?:_[0-9a-f]{4}){3}_[0-9a-f]{12}',re.I)
def check(test,msg):
    if not test: raise RuntimeError(msg)
def paths():
    return WEB/'experiments', MOUNT/ARCHIVE_DIR/'experiments', MOUNT/ARCHIVE_DIR/'staging'
def mount():
    r=macos.volume(MOUNT) if MAC else subprocess.check_output(['findmnt','-n','-o','UUID,FSTYPE,OPTIONS','--mountpoint',str(MOUNT)],text=True).split()
    check(len(r)==3 and r[:2]==[UUID,FSTYPE] and 'rw' in r[2].split(','),'Archive assente, errato o non scrivibile')
    local,archive,stage=paths()
    for p in (local,archive.parent,archive,stage):
        check(p.resolve()==p and p.is_dir() and p.stat().st_uid==os.getuid() and os.access(p,os.W_OK|os.X_OK),f'Percorso non valido: {p}')
        if p!=local: check(p.stat().st_dev==MOUNT.stat().st_dev,'Dispositivo inatteso')
    check(local.stat().st_dev!=archive.stat().st_dev,'Sorgente e destinazione sullo stesso disco')
def db(p):
    check(p.is_file() and not p.is_symlink(),f'Database non valido: {p}')
    c=sqlite3.connect(p.as_uri()+'?mode=ro',uri=True,timeout=3)
    c.row_factory=sqlite3.Row
    c.execute('PRAGMA query_only=ON')
    c.execute('BEGIN')
    return c
def identify(raw):
    parts=(raw or '').split('/')
    if len(parts)==3 and parts[0]=='experiments' and NAME.fullmatch(parts[1]) and parts[2]=='database_server.db':
        return parts[1]
    return None
def pid_blocks(pid):
    if pid is None or pid==0: return False
    if type(pid)!=int or pid<1: return True
    try: os.kill(pid,0)  # Solo verifica, nessun segnale inviato
    except ProcessLookupError: return False
    except (OSError,OverflowError): return True
    return True

def records():
    with closing(db(WEB/'db/dashboard.db')) as c:
        data=list(c.execute('SELECT idexp,db_name,status,running,server_pid,exp_status,is_remote FROM exps'))
        counts=collections.Counter(identify(e['db_name']) for e in data)
        active=c.execute('SELECT 1 FROM experiment_schedule_status WHERE is_running OR launch_in_progress').fetchone()
        result={}
        for e in data:
            i=e['idexp']; name=identify(e['db_name']); reasons=[]
            if not name or counts[name]!=1: reasons.append('db_name ambiguo o non riconosciuto')
            if active and c.execute('SELECT 1 FROM experiment_schedule_items WHERE experiment_id=?',(i,)).fetchone(): reasons.append('pianificato con scheduler attivo')
            if e['is_remote']!=0 or e['running']!=0 or e['status']!=0 or e['server_pid'] not in (0,None) or e['exp_status']!='completed':
                reasons.append('esperimento non concluso o server associato')
            if c.execute('SELECT 1 FROM experiment_schedule_items i LEFT JOIN experiment_schedule_groups g ON g.id=i.group_id WHERE i.experiment_id=? AND coalesce(g.is_completed,0)<>1',(i,)).fetchone():
                reasons.append('gruppo incompleto')
            clients=list(c.execute('SELECT c.id,c.pid,c.status,x.terminal_state FROM client c LEFT JOIN client_execution x ON x.client_id=c.id WHERE c.id_exp=?',(i,)))
            if not clients or len({x['id'] for x in clients})!=len(clients) or any(x['status']!=0 or x['terminal_state']!='completed' for x in clients):
                reasons.append('client attivi, incompleti o con storico ambiguo')
            else:
                for x in clients:
                    if pid_blocks(x['pid']):
                        reasons.append(f"client {x['id']} PID {x['pid']} presente o non verificabile")
            result[i]=(name,reasons,e['db_name'])
        return result
def tree(p):
    yield p
    if not p.is_symlink() and p.is_dir():
        for child in p.iterdir():
            yield from tree(child)
def inspect(p,hashes=False):
    dev=p.stat().st_dev; result={}; last=0; size=0
    check((p/'database_server.db').is_file(),'database_server.db assente')
    for f in tree(p):
        st=f.lstat(); last=max(last,st.st_mtime)
        check(st.st_dev==dev and not f.is_symlink() and not f.is_mount(),f'Link o mount interno: {f}')
        directory=stat.S_ISDIR(st.st_mode)
        check(directory or (stat.S_ISREG(st.st_mode) and st.st_nlink==1),f'File speciale o hardlink: {f}')
        digest=None
        if not directory:
            size+=st.st_size
            if hashes:
                with f.open('rb') as stream: digest=hashlib.file_digest(stream,'sha256').hexdigest()
        result[str(f.relative_to(p))]=(directory,0 if directory else st.st_size,digest)
    return result,size,int((time.time()-last)/60)
def closed(p):
    if MAC:
        # Indexers and antivirus scanners hold new files for a moment: wait before giving up.
        for attempt in range(6):
            holders=macos.open_by_others(p)
            if not holders: return
            if attempt<5: time.sleep(2)
        check(False,'File aperti da: '+', '.join(holders[:5]))
    q=subprocess.run(['lsof','-nP','-w','+D',str(p)],capture_output=True,timeout=60)
    check(q.returncode==1 and not q.stdout and not q.stderr,'File aperti o controllo lsof non riuscito')
def exchange(a,b,flag=2):
    # 2 swaps the two names atomically, 1 renames only if the destination is free.
    if MAC: return macos.rename(a,b,flag==2)
    libc=ctypes.CDLL(None,use_errno=True)
    if libc.renameat2(-100,os.fsencode(a),-100,os.fsencode(b),flag):
        n=ctypes.get_errno(); raise OSError(n,os.strerror(n))
def flush(p):
    fd=os.open(p,os.O_RDONLY|os.O_DIRECTORY)
    try: os.fsync(fd)
    finally: os.close(fd)
from contextlib import contextmanager
GRACE=1800
RESERVE=100*2**30
def vault():
    return HOME/'.local/share/ysocial-retired'
def validroot():
    root=vault()
    root.mkdir(mode=0o700,parents=True,exist_ok=True)
    check(root.resolve()==root and root.stat().st_uid==os.getuid() and root.stat().st_mode&0o077==0 and root.stat().st_dev==paths()[0].stat().st_dev,'Deposito locale non privato o su altro filesystem')
    return root
def dbcheck(p):
    # SQLite può creare o aggiornare file ausiliari anche in lettura.
    stage=paths()[2]
    base='database_server.db'
    with tempfile.TemporaryDirectory(dir=stage,prefix='.check-') as tmp:
        with observe(p) as stable:
            for suffix in ('','-wal','-journal'):
                f=p/(base+suffix)
                if suffix and not os.path.lexists(f): continue
                check(stat.S_ISREG(f.lstat().st_mode),'File SQLite inatteso')
                check(shutil.disk_usage(stage).free>f.stat().st_size+RESERVE,'Spazio insufficiente per verifica SQLite')
                shutil.copyfile(f,Path(tmp)/f.name)
            stable()
        # SQLite ricostruisce il proprio indice SHM nella directory privata.
        with closing(db(Path(tmp)/base)) as c:
            check([r[0] for r in c.execute('pragma quick_check')]==['ok'],'quick_check fallito')
def fingerprint(p):
    files,_,_=inspect(p,True)
    return hashlib.sha256(json.dumps(files,sort_keys=True).encode()).hexdigest()
def regular(p):
    return p.is_dir() and not p.is_symlink() and p.resolve()==p and not p.is_mount()
def quiet(p):
    # lsof non copre gli altri UID: directory private e sole sessioni dello stesso utente.
    check(regular(p),'Directory non idonea')
    closed(p)
@contextmanager
def observe(p):
    # Segnala scritture, variazioni di metadati, spostamenti interni e overflow.
    if MAC:
        for f in tree(p):
            check(not f.is_symlink() and not f.is_mount(),'Link o mount inatteso')
        with macos.observe(p,'Modifiche durante il trasferimento') as verify:
            yield verify
        return
    libc=ctypes.CDLL(None,use_errno=True)
    fd=libc.inotify_init1(os.O_CLOEXEC|os.O_NONBLOCK)
    check(fd>=0,'inotify non disponibile')
    try:
        for f in tree(p):
            check(not f.is_symlink() and not f.is_mount(),'Link o mount inatteso')
            if f.is_dir():
                w=libc.inotify_add_watch(fd,os.fsencode(f),0x02|0x04|0x08|0x40|0x80|0x100|0x200|0x400|0x2000000)
                check(w>=0,'Impossibile sorvegliare tutte le directory')
        def verify():
            try: changed=os.read(fd,65536)
            except BlockingIOError: return
            check(not changed,'Modifiche durante il trasferimento')
        yield verify
    finally: os.close(fd)
def linked(a,b):
    return a.is_symlink() and os.readlink(a)==str(b) and regular(b)
def eligible(i,name):
    x=records().get(i)
    check(x and x[0]==name and not x[1],'Stato, percorso o client cambiati')
def write_json(p,value):
    with p.open('x') as out:
        json.dump(value,out);out.flush();(macos.full_sync if MAC else os.fsync)(out.fileno())
    flush(p.parent)
def snapshot(src,dst):
    shutil.copytree(src,dst,symlinks=True)
    files=inspect(dst,True)[0]
    source=inspect(src,True)[0]
    if files!=source:
        changed=sorted(k for k in files.keys()|source.keys() if files.get(k)!=source.get(k))
        raise RuntimeError(f'Hash diversi in {len(changed)} percorsi: {changed[:8]!r}')
    sig=hashlib.sha256(json.dumps(files,sort_keys=True).encode()).hexdigest()
    dbcheck(dst)
    for f in tree(dst):
        if f.is_file():
            with f.open('rb') as stream: (macos.full_sync if MAC else os.fsync)(stream.fileno())
    for d,_,_ in os.walk(dst,topdown=False): flush(d)
    return sig
def move(i,name,minutes,restore=False):
    mount();eligible(i,name)
    l,h,s=paths();a=l/name;b=h/name
    box=validroot()/name
    check(not os.path.lexists(box),'Originale in attesa di verifica o operazione sospesa')
    if restore: check(linked(a,b),'Link non riconosciuto')
    else: check(not os.path.lexists(b),'Archivio già presente')
    src=b if restore else a
    quiet(src)
    ident=src.stat()
    with observe(src) as clean:
        _,size,age=inspect(src)
        check(restore or age>=minutes,'Tempo di inattività insufficiente')
        dest=l if restore else s
        check(shutil.disk_usage(dest).free>size+RESERVE,f'Riserva {RESERVE//2**30} GiB insufficiente')
        with tempfile.TemporaryDirectory(prefix='.online-'+name+'-',dir=dest) as t:
            tmp=Path(t)/'copy'
            sig=snapshot(src,tmp)
            mount();eligible(i,name);quiet(src)
            check(os.path.samestat(ident,src.stat()),'Directory sostituita')
            clean()
            if restore:
                check(linked(a,b),'Link cambiato')
                exchange(tmp,a);flush(l);tmp.unlink()
                print(i,'ripristinato, copia di archivio conservata in',b)
                return
            box.mkdir(mode=0o700);flush(box.parent)
            old=box/'original'
            old.symlink_to(b,target_is_directory=True)
            flush(box)
            published=False
            try:
                exchange(tmp,b,1);published=True;flush(h)
                eligible(i,name);quiet(a)
                check(os.path.samestat(ident,a.stat()),'Sorgente sostituita')
                clean()
                exchange(a,old)
            except BaseException:
                if old.is_symlink() and not a.is_symlink():
                    if published:
                        # Mai eliminare una copia pubblicata se lo scambio fallisce.
                        saved=Path(tempfile.mkdtemp(dir=s,prefix=".review-"+name+"-"))
                        exchange(b,saved/"copy",1);flush(saved);flush(h)
                        print("Copia da controllare:",saved,file=sys.stderr)
                    old.unlink();box.rmdir()
                raise
            flush(l);flush(box)
            check(linked(a,b) and os.path.samestat(ident,old.stat()),'Scambio da verificare')
            clean();quiet(old);clean()
            write_json(box/'receipt.json',dict(id=i,folder=name,sha=sig,at=time.time()))
            print(i,'ARCHIVIATO online, originale protetto:',old)
def reclaim(i,name):
    mount();eligible(i,name)
    l,h,_=paths();a=l/name;b=h/name
    box=validroot()/name;old=box/'original';r=box/'receipt.json'
    check(regular(box) and r.is_file() and not r.is_symlink(),'Ricevuta assente, verificare manualmente')
    info=json.loads(r.read_text())
    check(info['id']==i and info['folder']==name and linked(a,b),'Associazione cambiata')
    if time.time()-info['at']<GRACE:
        print(i,f'originale in attesa, minimo {GRACE//60} minuti');return
    quiet(old);quiet(b)
    with observe(old) as co, observe(b) as cb:
        check(fingerprint(old)==info['sha']==fingerprint(b),'Copie diverse, originale conservato')
        mount();eligible(i,name);quiet(old);quiet(b)
        check(linked(a,b),'Link cambiato')
        co();cb()
    check(shutil.rmtree.avoids_symlink_attacks,'rmtree non sicuro')
    shutil.rmtree(old);r.unlink();box.rmdir();flush(box.parent)
    print(i,'spazio locale liberato')
def main():
    global HOME, WEB, MOUNT, UUID, ARCHIVE_DIR, RESERVE, GRACE
    from control import HOME, ROOT, MOUNT, UUID, ARCHIVE_DIR, RESERVE_GIB, GRACE_MINUTES
    RESERVE,GRACE=RESERVE_GIB*2**30,GRACE_MINUTES*60
    WEB=ROOT/"y_web"
    parser=argparse.ArgumentParser()
    parser.add_argument('action',choices=['preview','archive','restore','verify','cleanup','cycle'],nargs='?',default='preview')
    parser.add_argument('id',nargs='?',type=int)
    parser.add_argument('--apply',action='store_true')
    parser.add_argument('--min-age',default=30,type=int)
    args=parser.parse_args()
    check(os.getuid()!=0,'Use an unprivileged account')
    check(args.min_age>=5,'Minimo 5 minuti')
    if args.action=='restore':check(args.id is not None,'Specificare ID')
    os.umask(0o077)
    lock=open(HOME/'.ysocial-storage.lock','a')
    fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    check(MOUNT and UUID,"Configure archive_mount and archive_uuid first")
    mount();rows=records();l,h,_=paths()
    if args.id is not None:check(args.id in rows,'ID sconosciuto')
    print('Archive GiB liberi',round(shutil.disk_usage(h).free/2**30,1))
    if vault().is_dir():
        for item in vault().iterdir():
            if not (item/'receipt.json').is_file():
                print('VERIFICA MANUALE: deposito senza ricevuta',item,file=sys.stderr)
    errors=0
    for i,(name,why,raw) in rows.items():
        if args.id is not None and args.id!=i:continue
        try:
            if not name: print(i,'percorso non riconosciuto');continue
            a=l/name;b=h/name;box=vault()/name
            if a.is_symlink():
                check(linked(a,b) and (b/'database_server.db').is_file(),'Link non valido')
                print(i,'in archivio',name,'originale trattenuto' if box.exists() else '')
                if args.action=='verify':
                    inspect(b);dbcheck(b);print(i,'quick_check OK')
                elif args.apply and args.action=='restore':move(i,name,args.min_age,True)
                elif args.apply and args.action in ('cycle','cleanup') and box.exists():reclaim(i,name)
                continue
            if args.action in ('cleanup','restore','verify'):continue
            if why:print(i,'escluso:',why);continue
            check(regular(a),'Directory assente o inattesa')
            check(not os.path.lexists(b) and not os.path.lexists(box),'Destinazione occupata o operazione incompleta')
            _,size,age=inspect(a)
            print(i,name,round(size/2**20,2),'MiB, inattivo da',age,'min')
            if age<args.min_age:continue
            quiet(a)
            if args.apply and args.action in ('archive','cycle'):move(i,name,args.min_age)
            else:print(i,'CANDIDATO')
        except Exception as e:
            errors+=1;print(i,'RINVIATO / VERIFICARE:',e,file=sys.stderr)
    return int(bool(errors))
if __name__=='__main__':
    try: sys.exit(main())
    except Exception as exc: sys.exit('STOP: '+str(exc))
