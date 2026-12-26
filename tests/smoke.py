"""Synthetic fixture. Never query real services in tests."""
import tempfile,sys,sqlite3,time
from pathlib import Path
from unittest.mock import patch
from types import SimpleNamespace
import os, subprocess, json
from ysocial_monitor import engine as E, ui as M, settings
os.umask(0o077)
with tempfile.TemporaryDirectory() as tmp:
    web=Path(tmp)/'demo/y_web'
    (web/'db').mkdir(parents=True)
    file=web/'db/dashboard.db'
    E.configure(settings.DEFAULTS | dict(database=str(file),experiments=str(web/'experiments')),Path(tmp)/'state')
    d=sqlite3.connect(file)
    d.executescript("""
    create table exps(idexp,exp_name,exp_group,db_name,exp_status,running,server_pid,llm_agents_enabled,is_remote);
    create table client(id,id_exp,name,status,pid,llm,days);
    create table client_execution(id,client_id,terminal_state,expected_duration_rounds,last_active_day,last_active_hour,elapsed_time);
    create table experiment_schedule_status(id,is_running,current_group_id,current_group_capacity,dynamic_filling_enabled,launch_in_progress);
    create table experiment_schedule_groups(id,name,order_index,is_completed);
    create table experiment_schedule_items(id,experiment_id,group_id,order_index);
    create table exp_stats(id,exp_id,rounds,agents,posts,reactions,mentions);
    create table experiment_schedule_logs(id,created_at,message);
    insert into experiment_schedule_status values(1,1,1,1,1,0);
    insert into experiment_schedule_groups values(1,'Base',0,0);
    insert into experiment_schedule_items values(1,1,1,0),(2,2,1,1);
    insert into exps values(1,'Alpha','Test','demo','active',1,null,0,0),
    (2,'Beta','Test','demo2','stopped',0,null,1,0),(3,'Gamma','Test','demo3','completed',0,null,0,0),
    (4,'Delta','Test','demo4','stopped',0,null,0,0);
    insert into client values(1,1,'one',1,null,'llama3.2',10),(2,1,'two',1,null,'llama3.2',10),(3,2,'other',0,null,'llama3.2',10);
    insert into client_execution values(1,1,'failed',240,0,0,0),(2,1,'running',240,1,0,0),(3,2,'running',240,1,0,0);
    insert into exp_stats values(1,1,24,100,55,2,3);
    """)
    d.close()
    r=dict(cpu=28,ram=[1,2],local=[1,100*E.G,90*E.G],shm=[1,2],hdd=None,gpu=[],ollama=None,ray=2,procs=[],next='',archive='')
    before=file.read_bytes()
    with patch.object(E,'resources',return_value=r),patch.object(E,'run',return_value=''),patch.object(E,'du',return_value=None):
        E.collect(True)
        s=E.read()
    assert file.read_bytes()==before
    a,b,c,f=s['rows']
    assert len(a['clients'])==2 and a['model']=='Senza LLM' and a['frac']==.1 and b['model']=='llama3.2'
    assert [x['cat'] for x in s['rows']]==['Live','Piano','Finiti','Fermi']
    assert c['frac']==1 and not a['fail']
    app=SimpleNamespace(tab=0,searchtext='',issues=False,selected_id=None,help_open=False,grouping=2,compact=False,sortby=0,fold=set(),seen_groups=set())
    def visible():
        return [k for _,k,_ in M.view(app,s,110) if isinstance(k,int)]
    assert E.CFG["language"]=="en"
    assert "QUEUED" in M.summary(s)[1]
    assert "No LLM" in " ".join(M.detail(a))
    assert "Scheduled" == M.label("Piano")
    assert "SCHEDULED" in " ".join(x[0] for x in M.view(app,s,110))
    E.CFG["language"]="it"
    assert "PIANO" in M.summary(s)[1]
    assert "Senza LLM" in " ".join(M.detail(a))
    assert "Piano" == M.label("Piano")
    for app.tab in range(8):
        assert M.view(app,s,110)
    app.tab=0
    E.CFG["language"]="en"
    assert visible()==[1]
    assert len(app.fold)==3
    plan=next(k for k in app.fold if k.startswith('Piano|'))
    app.fold.remove(plan)
    assert visible()==visible()==[1,2]
    app.tab=2
    assert visible()==[1,2]
    app.tab=0
    app.fold.clear()
    assert visible()==[1,2,3,4]
    b['group']='New group'
    assert visible()==[1,3,4]
    b['cat']='Live'
    assert visible()==[1,2,3,4]
    b.update(cat='Piano',group='Test')
    print('OK group defaults, refresh, tabs and new arrivals')
    for app.tab in range(8):
        for width in (64,100,160):
            assert M.view(app,s,width)
    app.selected_id=1
    assert len(M.view(app,s,110))>6
    db=sqlite3.connect(':memory:')
    E.history(db)
    prior=b
    for j in range(5):
        e=dict(a,frac=.1+j*.05)
        E.enrich(db,e,prior,10000+j*E.PERIOD)
        prior=e
    if E.PERIOD>=15 and E.PERIOD<=300:
        assert e['eta'] and e['speed']>0
        E.schedule([e,b],s['st'],db,10000+4*E.PERIOD)
        assert s['st']['eta'] and b['wait']==e['eta']
    for j in range(5,6+int(60*E.CFG['stall_minutes']/E.PERIOD)):
        e=dict(a,frac=.3)
        E.enrich(db,e,prior,10000+j*E.PERIOD)
        prior=e
    assert e['health']=='STALLED',e['health']
    print('OK SQLite, modelli, gruppi, progressi, ETA, stallo, 8 viste')
    env=dict(os.environ,XDG_STATE_HOME=tmp+'/state-root',XDG_CONFIG_HOME=tmp+'/cfg',YSOCIAL_HOME=str(web.parent))

    def cli(*args,ok=True):
        result=subprocess.run([sys.executable,'-m','ysocial_monitor',*args],env=env,capture_output=True,text=True)
        assert bool(result.returncode)!=ok,(args,result.stderr)
        return result.stdout
    cli('init')
    cli('init',ok=False)
    cli('init','--profile','../bad',ok=False)
    cli('check')
    cli('init','--profile','second','--database',str(file))
    assert 'second' in cli('profiles')
    cli('snapshot','--cached','--profile','second',ok=False)
    out=cli('snapshot','--format','json')
    assert len(json.loads(out)['experiments'])==4 and 'Alpha' not in out and tmp not in out
    assert 'Alpha' not in cli('snapshot','--cached','--format','csv')
    assert "No LLM" in cli("--once","--cached")
    profile=Path(tmp)/"cfg/ysocial-monitor/default.toml"
    profile.write_text(profile.read_text().replace('language = "en"', 'language = "it"'))
    assert "Senza LLM" in cli("--once","--cached")
    assert out==cli("snapshot","--format","json","--cached")
    print("OK English default, Italian profile, stable JSON")
    assert file.read_bytes()==before
    assert (Path(tmp)/'cfg/ysocial-monitor/default.toml').stat().st_mode & 0o077==0
    print('OK CLI, privacy, discovery, profile isolation')
    if '--ui' in sys.argv:
        M.launch(s)
        print('OK Textual')
with tempfile.TemporaryDirectory() as tmp:
    web=Path(tmp)/'demo'
    E.configure(settings.DEFAULTS | dict(database=str(web/'db/dashboard.db'),experiments=str(web/'experiments'),
        archive_root=str(Path(tmp)/'archive'),retired_root=str(Path(tmp)/'retired')),Path(tmp)/'state')
    uuid='synthetic-run'
    a=web/'experiments'/uuid
    b=E.ARCHIVE/uuid
    a.mkdir(parents=True)
    (a/'database_server.db').touch()
    e=dict(c,db_name='experiments/'+uuid+'/database_server.db')
    assert E.storage(e,True,{},True)[0]=='PENDING'
    b.parent.mkdir(parents=True)
    a.rename(b)
    a.symlink_to(b)
    assert E.storage(e,True,{},True)[0]=='ARCHIVE'
    assert E.storage(e,False,{},True)[0]=='OFFLINE'
    box=E.RETIRED/uuid
    box.mkdir(parents=True)
    (box/'receipt.json').touch()
    assert E.storage(e,True,{},True)[0]=='RETAINED'
    (b/'database_server.db').unlink()
    assert E.storage(e,True,{},True)[0]=='BROKEN'
    print('OK storage, link, originali e mount assente')
with tempfile.TemporaryDirectory() as tmp:
    E.configure(settings.DEFAULTS | dict(database=tmp+'/dashboard.db',experiments=tmp+'/experiments'),Path(tmp)/'state')
    db=sqlite3.connect(':memory:')
    E.history(db)
    run=dict(id=1,db_name='experiments/x/database_server.db',cat='Live',server_pid=10,is_remote=0,clients=[dict(id=1,pid=20)],
             frac=.2,signature='s',target=100,model='Senza LLM',fail=False,inconsistent=False,dead=False)
    def step(prev,t,**change):
        e=dict(run,**change)
        E.track_restarts(db,e,t)
        E.enrich(db,e,prev,t)
        return e
    prev={}
    for j in range(5):
        prev=step(prev,1000+j*30,frac=.2+j*.01)
    assert prev['restarts']==0
    stopped=step(prev,1150,cat='Falliti',server_pid=None,clients=[dict(id=1,pid=None)],frac=.24)
    back=step(stopped,1180,server_pid=11,clients=[dict(id=1,pid=None)],frac=.24)
    back=step(back,1210,server_pid=11,clients=[dict(id=1,pid=21)],frac=.24)
    assert back['restarts']==1 and back['restarts_hour']==1,back['restarts']
    assert len(back['trend'])>=4 and back['start']==1180 and back['speed'] is None
    again=step(back,1600,server_pid=12,clients=[dict(id=1,pid=22)],frac=.25)
    assert again['restarts']==2
    done=step(again,1630,cat='Finiti',server_pid=None,frac=1)
    fresh=step(done,1660,server_pid=30,clients=[dict(id=1,pid=40)],frac=0)
    assert fresh['restarts']==2 and db.execute('select count(*) from ticks').fetchone()[0]==1
    print('OK restarts counted once, history kept across them')

    name='polarization_baseline_long_name_seed'
    assert M.fit(name+'1',14)!=M.fit(name+'2',14) and len(M.fit(name+'1',14))==14 and M.fit('short',14)=='short'
    row=dict(run,name=name+'1',health='SLOW',speed=1.0,rate=None,eta=60,trend=[],storage='LOCAL',groups=[],group='g',schedule='p',order=0,llm='x')
    view=SimpleNamespace(tab=0,searchtext='',issues=False,selected_id=None,help_open=False,grouping=0,compact=True,sortby=0,fold=set(),seen_groups=set())
    snap=dict(rows=[row],st=dict(cap=1),alerts=['#1  x  ·  SLOW  ·  LOCAL','Spazio locale sotto soglia'])
    line=next(x for x in M.view(view,snap,80) if x[1]==1)
    assert line[2]=='bold yellow' and 'seed1' in line[0] and len(line[0])<=76,line
    assert name+'1' in next(x for x in M.view(view,snap,160) if x[1]==1)[0]
    view.tab=6
    assert [x[1] for x in M.view(view,snap,80)]==[1,None]
    print('OK elastic names, SLOW colour, selectable alerts')

    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
    from threading import Thread
    class Page(BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path=='/hang':
                time.sleep(2)
            self.send_response({'/ok':200,'/login':302,'/broken':500}.get(self.path,200))
            self.send_header('Location','http://192.0.2.1/')
            self.send_header('Content-Length','0')
            self.end_headers()
        def log_message(self,*args):
            pass
    server=ThreadingHTTPServer(('127.0.0.1',0),Page)
    server.handle_error=lambda *args:None
    Thread(target=server.serve_forever,daemon=True).start()
    base='http://127.0.0.1:%d'%server.server_port
    assert E.probe_web() is None
    E.CFG['web_timeout']=1
    for path,ok,code in (('/ok',True,200),('/login',True,302),('/broken',False,500),('/hang',False,None)):
        E.CFG['web_url']=base+path
        got=E.probe_web()
        assert (got['ok'],got['code'])==(ok,code),(path,got)
    server.shutdown()
    E.CFG.update(web_url='',web_timeout=10)
    for bad in (dict(web_url='file:///etc/passwd'),dict(web_url='http://u:p@host/'),dict(web_url='http://host/?token=1'),dict(web_timeout=0),dict(restart_alert=0)):
        try:
            settings.validate(bad)
        except ValueError:
            continue
        raise AssertionError(bad)
    print('OK web probe: success, redirect, error, timeout, settings')

    folder=Path(tmp)/'sized'
    folder.mkdir()
    (folder/'f').write_bytes(b'x'*100000)
    def slow(p,timeout=5):
        time.sleep(.5)
        return 7
    sizes=E.Sizes()
    sizes.background=True
    with patch.object(E,'du',slow):
        start=time.monotonic()
        assert sizes.get(folder,None) is None and sizes.get(folder,None) is None
        assert time.monotonic()-start<.3
        while sizes.pending:
            time.sleep(.05)
        assert sizes.get(folder,None)==7 and not sizes.pending
    print('OK sizes measured off the sampling loop')

with tempfile.TemporaryDirectory() as tmp:
    E.configure(settings.DEFAULTS | dict(database=tmp+'/dashboard.db',experiments=tmp+'/experiments'),Path(tmp)/'state')
    db=sqlite3.connect(':memory:')
    E.history(db)
    run=dict(id=1,db_name='x',cat='Live',frac=.5,source='giorni',signature='days',model='Senza LLM',fail=False,inconsistent=False,dead=False,target=8640)
    def step(prev,j,**change):
        e=dict(run,**change)
        E.enrich(db,e,prev,1000+j*30)
        return e
    prev={}
    for j in range(5):
        prev=step(prev,j,frac=.5+j*.0001)
    glitch=step(prev,5,frac=0,source='round',signature='rounds')
    assert glitch['frac']==prev['frac'] and glitch['source']=='giorni' and glitch['start']==prev['start']
    after=step(glitch,6,frac=.5006)
    assert after['start']==prev['start'] and after['health']!='STARTING' and after['speed']>0
    assert max(after['trend'])<.001 and after['held']==0
    lost=after
    for j in range(7,11):
        lost=step(lost,j,frac=0,source='round',signature='rounds')
    assert lost['frac']==0  # a lasting zero is believed
    print('OK momentary zero progress ignored')
