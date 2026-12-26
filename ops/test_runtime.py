"""Run real Python and optionally uv, without Screen or a YSocial installation."""
from pathlib import Path
import tempfile, os, pwd, subprocess, shutil, venv
from unittest.mock import patch
from types import SimpleNamespace

with tempfile.TemporaryDirectory() as d:
    home=Path(d).resolve()
    d=str(home)
    f=home/'.config/ysocial-ops/control.toml'
    f.parent.mkdir(parents=True)
    f.write_text(Path(__file__).with_name('control.example.toml').read_text())
    f.chmod(0o600)
    user=pwd.getpwuid(os.getuid()).pw_name
    with patch.dict(os.environ, HOME=d),patch.object(pwd,'getpwuid',return_value=SimpleNamespace(pw_dir=d,pw_name=user)):
        import control as c,stop
    root=c.ROOT
    root.mkdir()
    venv.EnvBuilder(symlinks=True,with_pip=False).create(root/'.venv')
    (root/'y_social.py').write_text("""
import sys,time
print(sys.prefix,flush=True)
time.sleep(30)
""")
    assert c.launcher({'micromamba':'/bin/micromamba','environment':'study'}) == ['/bin/micromamba','run','-n','study','python']
    for tool in ('conda','micromamba'):
        args=[tool,'run','-n','study','python']
        assert c.launcher({'launcher':args})==args
    for invalid in ([], 'python', [False], ['']):
        try:c.launcher({'launcher':invalid})
        except ValueError:pass
        else:raise AssertionError(invalid)
    wrapper=root/'wrapper with spaces'
    wrapper.write_text('#!/bin/sh\nexec .venv/bin/python "$@"\n')
    wrapper.chmod(0o700)
    cases=[['.venv/bin/python'],[str(wrapper)]]
    if shutil.which('uv'):
        cases.append(['uv','run','--offline','--no-project','--python',str(root/'.venv/bin/python'),'python'])
    for args in cases:
        with patch.object(c,'LAUNCH',c.launcher({'launcher':args})):
            c.check_runtime()
            cmd,env=c.command()
            env['STY']='123.'+c.NAME
            assert cmd[len(args):]==['y_social.py','-e','--host',c.HOST,'--port',str(c.PORT),'--no_notebook']
            proc=subprocess.Popen(cmd,cwd=root,env=env,stdout=subprocess.PIPE,text=True,start_new_session=True)
            try:
                assert proc.stdout.readline().strip()==str(root/'.venv')
                p=next(x for x in stop.scan().values() if x.app and x.cwd==str(root))
                assert stop.verified(p)
                assert not c.matches_environment([os.fsencode(f'RAY_TMPDIR={c.RAY_TMP}'),b'YSOCIAL_OPS_PROFILE=wrong'])
                print('OK',args[0])
            finally:
                import signal
                if proc.poll() is None:os.killpg(proc.pid,signal.SIGTERM)
                proc.wait()
