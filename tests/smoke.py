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
