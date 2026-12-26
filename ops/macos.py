"""macOS counterparts of the Linux facilities used by the operations scripts.

Processes and sockets come from psutil (Linux reads /proc), volumes from diskutil (findmnt),
atomic renames from renamex_np (renameat2) and change detection from stat snapshots (inotify).
"""
import ctypes
import fcntl
import hashlib
import os
import plistlib
import socket
import subprocess
from contextlib import contextmanager

try:
    import psutil
except ImportError:  # only the process commands need it
    psutil = None

F_GETPATH = getattr(fcntl, "F_GETPATH", 50)
RENAME_SWAP, RENAME_EXCL = 0x2, 0x4
_observed = set()  # descriptors held by observe(); lsof lists them as open files


def need_psutil():
    if psutil is None:
        raise RuntimeError("psutil is missing. Rerun install.sh.")


def process(pid):
    """Fields of one process of this user as a dict, or None. Raises FileNotFoundError if gone."""
    need_psutil()

    def optional(call, default):
        try:
            return call()
        except (psutil.AccessDenied, psutil.ZombieProcess, OSError, ValueError, SystemError):
            return default

    try:
        p = psutil.Process(pid)
        if p.uids().real != os.getuid():
            return None
        zombie = p.status() == psutil.STATUS_ZOMBIE
        name = p.name()
        args, env, cwd = [], {}, ""
        if not zombie:
            args = optional(p.cmdline, [])
            env = optional(p.environ, {})
            cwd = optional(p.cwd, "")
        if name.lower().startswith("python"):
            name = name.lower()  # framework builds call the process "Python"
        return dict(pid=pid, ppid=p.ppid(), birth=int(p.create_time() * 1e6),
                    state="Z" if zombie else "R", name=name, args=tuple(args),
                    env=[os.fsencode(f"{k}={v}") for k, v in env.items()], cwd=cwd)
    except psutil.NoSuchProcess as exc:
        raise FileNotFoundError(str(exc)) from None
    except psutil.AccessDenied:
        return None


def pids():
    need_psutil()
    return psutil.pids()


def connections(pid):
    need_psutil()
    try:
        p = psutil.Process(pid)
        method = getattr(p, "net_connections", None) or p.connections
        return method(kind="tcp4")
    except (psutil.Error, OSError):
        return []


def listening(host, port):
    """True if anything, of any account, accepts connections on the dashboard port."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(1)
        return s.connect_ex((host, port)) == 0


def listeners(port):
    """(host, "pid:N") for every listening socket of this account on the port."""
    result = []
    for pid in pids():
        for c in connections(pid):
            if c.status == psutil.CONN_LISTEN and c.laddr and c.laddr.port == port:
                result.append((c.laddr.ip, f"pid:{pid}"))
    return result


def owns_connection(pid, local, remote):
    """True if pid holds the accepted end of our (local -> remote) connection."""
    return any(c.status == psutil.CONN_ESTABLISHED and c.raddr
               and (c.laddr.ip, c.laddr.port) == remote[:2]
               and (c.raddr.ip, c.raddr.port) == local[:2]
               for c in connections(pid))


def volume(mount_point):
    """[UUID, filesystem type, "rw" or "ro"] of the volume mounted exactly at mount_point."""
    out = subprocess.check_output(["/usr/sbin/diskutil", "info", "-plist", str(mount_point)], timeout=30)
    info = plistlib.loads(out)
    if os.path.realpath(info.get("MountPoint", "")) != os.path.realpath(mount_point):
        return []
    writable = info.get("WritableVolume", info.get("Writable", False))
    return [info.get("VolumeUUID", ""), info.get("FilesystemType", ""), "rw" if writable else "ro"]


def rename(a, b, swap):
    libc = ctypes.CDLL(None, use_errno=True)
    libc.renamex_np.argtypes = [ctypes.c_char_p, ctypes.c_char_p, ctypes.c_uint]
    if libc.renamex_np(os.fsencode(a), os.fsencode(b), RENAME_SWAP if swap else RENAME_EXCL):
        n = ctypes.get_errno()
        raise OSError(n, os.strerror(n))


def full_sync(fd):
    """Flush to the physical disk: fsync alone does not on macOS."""
    try:
        fcntl.fcntl(fd, fcntl.F_FULLFSYNC)
    except OSError:
        os.fsync(fd)


def open_by_others(path):
    """Processes with something open below path, other than our own watch descriptors."""
    q = subprocess.run(["/usr/sbin/lsof", "-nP", "-w", "-Fpcf", "+D", str(path)],
                       capture_output=True, text=True, timeout=60)
    if q.returncode not in (0, 1) or q.stderr:
        raise RuntimeError("lsof failed: " + q.stderr.strip()[:200])
    pid, name, holders = None, "?", {}
    for line in q.stdout.splitlines():
        if line.startswith("p"):
            pid, name = int(line[1:]), "?"
        elif line.startswith("c"):
            name = line[1:]
        elif line.startswith("f"):
            if not (pid == os.getpid() and line[1:].isdigit() and int(line[1:]) in _observed):
                holders[pid] = f"{name} ({pid})"
    return list(holders.values())


def _signature(root):
    digest = hashlib.sha256()
    for folder, dirs, files in os.walk(root):
        dirs.sort()
        if folder == root:
            st = os.lstat(root)  # not ctime: renaming the folder itself changes it
            digest.update(repr((st.st_ino, st.st_mode, st.st_mtime_ns)).encode())
        for name in sorted(dirs + files):
            path = os.path.join(folder, name)
            st = os.lstat(path)
            digest.update(repr((os.path.relpath(path, root), st.st_ino, st.st_mode, st.st_size,
                                st.st_mtime_ns, st.st_ctime_ns)).encode())
    return digest.digest()


@contextmanager
def observe(path, changed_message):
    """Yield a check that fails if anything below path changed, following renames of path."""
    fd = os.open(path, os.O_RDONLY)
    _observed.add(fd)
    try:
        def current():
            return fcntl.fcntl(fd, F_GETPATH, bytes(1024)).split(b"\0", 1)[0].decode()

        before = _signature(current())

        def verify():
            if _signature(current()) != before:
                raise RuntimeError(changed_message)
        yield verify
    finally:
        _observed.discard(fd)
        os.close(fd)
