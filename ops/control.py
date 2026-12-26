"""One private control profile per unprivileged Linux account."""
import hashlib
import shutil
import ipaddress
import os
from pathlib import Path
import pwd
import re
import subprocess
import sys
import time
import tomllib

os.umask(0o077)
HOME = Path.home()
OWNER = pwd.getpwuid(os.getuid()).pw_name
PROFILE = HOME / ".config/ysocial-ops/control.toml"
if os.getuid() == 0 or HOME != Path(pwd.getpwuid(os.getuid()).pw_dir):
    sys.exit("Run as the application account with its own HOME.")
if not PROFILE.is_file() or PROFILE.is_symlink() or PROFILE.stat().st_uid != os.getuid() or PROFILE.stat().st_mode & 0o077:
    sys.exit(f"Expected a private profile (0600) at {PROFILE}")
cfg = tomllib.loads(PROFILE.read_text())
def path(key):
    value = Path(cfg[key]).expanduser()
    if not value.is_absolute() or '..' in value.parts:
        sys.exit(f"Expected absolute path for {key}")
    return value

ROOT = path("checkout").resolve()
LEGACY = "launcher" not in cfg and "micromamba" in cfg
RAY_TMP = path("ray_tmp")
HOST = str(ipaddress.IPv4Address(cfg["host"]))
PORT = cfg["port"]
NAME = cfg["screen"]
SCREEN = str(path("screen_bin")) if cfg.get("screen_bin") else "/usr/bin/screen"
MOUNT = path("archive_mount") if cfg.get("archive_mount") else None
UUID = cfg.get("archive_uuid")
ARCHIVE_DIR = cfg.get("archive_dir", "YSocial")
RESERVE_GIB = cfg.get("archive_reserve_gib", 100)
GRACE_MINUTES = cfg.get("archive_grace_minutes", 30)
if (not isinstance(ARCHIVE_DIR, str) or not ARCHIVE_DIR or Path(ARCHIVE_DIR).is_absolute()
        or '..' in Path(ARCHIVE_DIR).parts or not Path(ARCHIVE_DIR).parts):
    sys.exit("archive_dir must be a directory name relative to archive_mount.")
if type(RESERVE_GIB) != int or RESERVE_GIB < 0:
    sys.exit("archive_reserve_gib must be a non-negative integer.")
if type(GRACE_MINUTES) != int or GRACE_MINUTES < 5:
    sys.exit("archive_grace_minutes must be an integer of at least 5.")
if HOST == "0.0.0.0" or type(PORT) != int or not 1024 <= PORT <= 65535:
    sys.exit("Use a specific IPv4 address and an unprivileged port.")
if not all(re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_-]*", x) for x in (NAME,)):
    sys.exit("Invalid screen name.")

def launcher(config):
    if "launcher" not in config and "micromamba" in config:
        args = [config["micromamba"], "run", "-n", config["environment"], "python"]
    else:
        args = config.get("launcher", [".venv/bin/python"])
    if not isinstance(args,list) or not args or not all(
            isinstance(a,str) and a and not any(c in a for c in "\x00\r\n") for a in args):
        raise ValueError("launcher must be a non-empty TOML array of arguments")
    args = [os.path.expanduser(a) if a.startswith("~/") else a for a in args]
    if "/" in args[0]:
        # Preserve virtualenv symlinks. Resolving them can select system Python.
        args[0] = str(ROOT / args[0])
    elif args[0].startswith("-"):
        raise ValueError("Invalid launcher executable")
    return args

LAUNCH = launcher(cfg)
TAG = hashlib.sha256(os.fsencode(repr((str(ROOT),NAME,HOST,PORT,LAUNCH)))).hexdigest()

def matches_environment(entries):
    if os.fsencode(f"RAY_TMPDIR={RAY_TMP}") not in entries:
        return False
    if any(v.startswith(b"YSOCIAL_OPS_PROFILE=") for v in entries):
        return os.fsencode("YSOCIAL_OPS_PROFILE="+TAG) in entries
    return LEGACY and os.fsencode("CONDA_DEFAULT_ENV="+cfg["environment"]) in entries

def command():
    env = dict(os.environ, RAY_TMPDIR=str(RAY_TMP), YSOCIAL_OPS_PROFILE=TAG)
    for key in ("STY","YSOCIAL_HOME","RAY_ADDRESS","PYTHONPATH","PYTHONHOME",
                "VIRTUAL_ENV","CONDA_DEFAULT_ENV","CONDA_PREFIX","MAMBA_ROOT_PREFIX"):
        env.pop(key,None)
    if cfg.get("mamba_root"):
        env["MAMBA_ROOT_PREFIX"]=str(path("mamba_root"))
    executable = shutil.which(LAUNCH[0],path=env.get("PATH"))
    if not executable or not os.path.isabs(executable):
        raise RuntimeError("Launcher unavailable. Check launcher[0] and the service account PATH.")
    if len(LAUNCH)==1:
        directory=Path(executable).parent
        env["PATH"]=str(directory)+os.pathsep+env.get("PATH",os.defpath)
        if (directory.parent/"pyvenv.cfg").is_file():
            env["VIRTUAL_ENV"]=str(directory.parent)
    return [executable,*LAUNCH[1:],"y_social.py","-e","--host",HOST,
            "--port",str(PORT),"--no_notebook"], env

def check_runtime():
    cmd,env=command()
    probe="import sys; print(sys.executable); print(sys.prefix)"
    subprocess.run([*cmd[:len(LAUNCH)],"-c",probe],cwd=ROOT,env=env,check=True,timeout=60)

def start():
    import stop
    if stop.session() or stop.listening():
        sys.exit("Screen session or port already in use.")
    if not (ROOT/"y_social.py").is_file():
        sys.exit("Check checkout path.")
    RAY_TMP.mkdir(mode=0o700,parents=True,exist_ok=True)
    if RAY_TMP.resolve()!=RAY_TMP or RAY_TMP.stat().st_uid!=os.getuid() or RAY_TMP.stat().st_mode & 0o022:
        sys.exit("Unsafe Ray temporary directory.")
    cmd,env=command()
    subprocess.run([SCREEN,"-dmS",NAME,*cmd],cwd=ROOT,env=env,check=True)
    for _ in range(60):
        time.sleep(1)
        sid=stop.session()
        if sid and stop.listening():
            stop.local_app(sid)
            return
    sys.exit("Startup not confirmed. Inspect screen and ysocial-status before retrying.")

def main():
    action, *args = sys.argv[1:]
    sys.argv[0] = "ysocial-" + action
    if action=="start" and args==["--check"]:
        return check_runtime()
    if action in ("start","restart"):
        if args:
            sys.exit("No arguments accepted for start or restart.")
        if action=="restart":
            check_runtime()
            subprocess.run([sys.executable,"-I",__file__,"stop"],check=True)
            time.sleep(3)
        start()
    elif action in ("status","stop"):
        if action=="status" and args:
            sys.exit("Use ysocial-stop --status for extra options.")
        sys.argv[1:]=["--status"] if action=="status" else args
        import stop
        sys.exit(stop.main())
    else:
        import storage
        sys.argv[1:]=args if action=="online" else [action,*args]
        sys.exit(storage.main())

if __name__=="__main__":
    sys.modules["control"]=sys.modules[__name__]
    sys.path.insert(0,str(Path(__file__).resolve().parent))
    try:
        main()
    except KeyboardInterrupt:
        sys.exit("Interrupted. Check ysocial-status.")
    except (EOFError,ValueError):
        sys.exit("Interrupted or invalid input. Check ysocial-status.")
    except Exception as exc:
        sys.exit(f"[YSocial] {exc}")
