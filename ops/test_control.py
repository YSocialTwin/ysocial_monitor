"""Isolated configuration and shutdown checks. Never invoke a real Screen."""
import os, pwd, tempfile, sqlite3, sys
from pathlib import Path
from unittest.mock import patch
from types import SimpleNamespace
import unittest

class ControlTest(unittest.TestCase):
    def test_control(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d).resolve()
            d=str(root)
            f=root/'.config/ysocial-ops/control.toml'
            f.parent.mkdir(parents=True)
            f.write_text(Path(__file__).with_name('control.example.toml').read_text().replace('8080','19191'))
            f.chmod(0o600)
            with patch.dict(os.environ, HOME=d),patch.object(pwd,'getpwuid',return_value=SimpleNamespace(pw_dir=d,pw_name=pwd.getpwuid(os.getuid()).pw_name)):
                import control,stop
            self.assertEqual(stop.PORT,19191)
            self.assertEqual(control.SCREEN,'/usr/bin/screen')
            self.assertEqual((control.ARCHIVE_DIR,control.RESERVE_GIB,control.GRACE_MINUTES),('YSocial',100,30))
            self.assertEqual(stop.ROOT,root/'YSocial')
            stop.DB.parent.mkdir(parents=True)
            conn=sqlite3.connect(stop.DB)
            conn.executescript("""
            create table experiment_schedule_status(is_running,launch_in_progress,current_group_id);
            create table exps(idexp,running,exp_status);
            create table client(id_exp,status);
            create table experiment_schedule_items(group_id,experiment_id);
            insert into experiment_schedule_status values(1,0,9);
            insert into exps values(1,1,'active');
            insert into experiment_schedule_items values(9,1);
            """)
            conn.close()
            self.assertEqual(stop.state(),(1,0,9,{1},{1}))
            with self.assertRaises(RuntimeError): stop.safe_to_stop()
            stop.backup()
            self.assertEqual(len(list(root.rglob('dashboard-*.db'))),1)
            with patch.object(stop,'session',return_value='123.demo'),patch.object(stop,'listening',return_value=True),patch.object(stop,'LocalWeb') as web,patch('builtins.input',return_value='cancel'),patch.object(sys,'argv',['stop']):
                with self.assertRaises(RuntimeError):stop.main()
                web.return_value.shutdown.assert_not_called()
            with patch.object(control.subprocess,'run',side_effect=RuntimeError),patch.object(control,'start') as start,patch.object(sys,'argv',['ops','restart']):
                with self.assertRaises(RuntimeError):control.main()
                start.assert_not_called()

if __name__=='__main__':
    unittest.main()
