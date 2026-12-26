import os,sqlite3,tempfile,subprocess
from pathlib import Path
import storage as m
from unittest.mock import patch
name='aaaaaaaa_bbbb_cccc_dddd_eeeeeeeeeeee'
def test(t,d):
    t,d=Path(t).resolve(),Path(d).resolve()
    m.HOME=Path(t);m.WEB=m.HOME/'YSocial/y_web';m.MOUNT=Path(d);m.RESERVE=0
    l,h,s=m.paths();a=l/name;b=h/name
    for p in (a,h,s,m.WEB/'db'):p.mkdir(parents=True)
    c=sqlite3.connect(m.WEB/'db/dashboard.db')
    c.executescript("""create table exps(idexp,db_name,status,running,server_pid,exp_status,is_remote);
    create table client(id,id_exp,status,pid);create table client_execution(id,client_id,terminal_state);
    create table experiment_schedule_status(is_running,launch_in_progress);
    create table experiment_schedule_groups(id,is_completed);
    create table experiment_schedule_items(experiment_id,group_id);
    insert into client values(2,1,0,null);insert into client_execution values(3,2,'completed');
    insert into experiment_schedule_status values(1,0);""")
    with c:c.execute("insert into exps values(1,?,0,0,null,'completed',0)",('experiments/'+name+'/database_server.db',))
    f=a/'database_server.db'
    con=sqlite3.connect(f);con.execute('pragma journal_mode=WAL');con.execute('create table test(x)');con.close()
    def age():
        for p in m.tree(a):os.utime(p,(1,1))
    def reject(fn,needle):
        try:fn()
        except RuntimeError as err:assert needle in str(err),err
        else:raise AssertionError(needle)
    for state in ('paused','running','failed','manual_stop'):
        with c:c.execute('update client_execution set terminal_state=?',(state,))
        assert m.records()[1][1]
    with c:c.execute("update client_execution set terminal_state='completed'")
    with c:c.execute("update client set pid=12345")
    for err,blocked in [(PermissionError(),True),(None,True),(ProcessLookupError(),False)]:
        with patch.object(m.os,"kill",side_effect=err) as k:
            assert bool(m.records()[1][1])==blocked
            k.assert_called_once_with(12345,0)
    with c:c.execute("update client set pid=null")
    go=lambda:m.move(1,name,5)
    reject(go,'inattività')
    age()
    with f.open('rb'):reject(go,'File aperti')
    original=m.snapshot
    def race(src,dst):
        sig=original(src,dst)
        (src/'changed').write_text('test')
        return sig
    with patch.object(m,'snapshot',race):reject(go,'Modifiche')
    assert not b.exists() and not a.is_symlink()
    age()
    worker=subprocess.Popen(['bash','-c','exec -a raylet sleep 60'])
    try:
        go();assert worker.poll() is None and a.is_symlink()
        con=sqlite3.connect(f);assert con.execute('select count(*) from test').fetchone()==(0,);con.close()
        m.reclaim(1,name)
        m.GRACE=0
        (b/'extra').touch()
        reject(lambda:m.reclaim(1,name),'Copie diverse')
        (b/'extra').unlink()
        m.reclaim(1,name);m.move(1,name,5,True)
        assert not a.is_symlink() and f.exists() and b.exists()
    finally:worker.terminate();worker.wait();c.close()
with tempfile.TemporaryDirectory() as t,tempfile.TemporaryDirectory(dir=os.environ.get('YSOCIAL_TEST_VOLUME','/dev/shm')) as d,patch.object(m,'mount'):
    test(t,d)
print('OK')
