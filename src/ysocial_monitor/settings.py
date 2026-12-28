"""User-owned profiles. No configuration is loaded from the working directory."""
import ipaddress
import os
import re
import tomllib
from pathlib import Path
from urllib.parse import urlsplit

DEFAULTS = dict(
    language="en",
    database="", experiments="", interval=30, retention_days=14, stall_minutes=15,
    slow_fraction=0.4, disk_warning_gib=10, storage_minutes=10, archive_minutes=30,
    theme="textual-dark", gpu=True, ray=True, ray_dir="", processes=False,
    scheduler_logs=False, ollama_url="", archive_root="", archive_mount="",
    archive_uuid="", retired_root="", archive_service="", archive_timer="",
    web_url="", web_timeout=10, restart_alert=3,
    api_host="127.0.0.1", api_port=8765, api_tls_cert="", api_tls_key="", api_login=False, api_token_days=90,
    stats_plugin="", stats_python="", stats_compute=False,
    training_plugin="",
    log_errors=False, web_restart=False, show_config=False, frontend_control=False,
)

def root(var, fallback):
    p = Path(os.getenv(var) or fallback).expanduser()
    if not p.is_absolute():
        raise ValueError(f"{var} must be absolute")
    return p / "ysocial-monitor"

def paths(name):
    if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_-]{0,47}", name):
        raise ValueError("Invalid profile name")
    return (root("XDG_CONFIG_HOME", "~/.config") / (name + ".toml"),
            root("XDG_STATE_HOME", "~/.local/state") / name)

def absolute(value):
    p = Path(value).expanduser()
    if not p.is_absolute():
        raise ValueError("Use absolute paths or ~/... in profiles")
    return p

def discover():
    home = os.getenv("YSOCIAL_HOME")
    locations = [Path(home).expanduser()] if home else [Path.cwd(), Path.home() / "YSocial"]
    for p in locations:
        for relative in ("y_web/db/dashboard.db", "db/dashboard.db", "dashboard.db"):
            db = p / relative
            if db.is_file():
                return db.resolve()
    raise ValueError("Cannot discover dashboard.db. Pass --database /path/to/dashboard.db to init.")

def validate(values):
    for k, v in values.items():
        if k not in DEFAULTS or type(v) is not type(DEFAULTS[k]):
            raise ValueError(f"Unknown option or invalid type: {k}")
    cfg = DEFAULTS | values
    if cfg["language"] not in ("en", "it"):
        raise ValueError("language must be en or it")
    for key in ("interval","retention_days","stall_minutes","disk_warning_gib","storage_minutes","archive_minutes","restart_alert"):
        if cfg[key] < 1:
            raise ValueError(f"Invalid {key}")
    if not 10 <= cfg["interval"] <= 300 or not 0 < cfg["slow_fraction"] < 1:
        raise ValueError("Use interval 10..300 and slow_fraction between 0 and 1.")
    for key in ("archive_root","archive_mount","retired_root","ray_dir","experiments","database",
                "stats_plugin","stats_python","training_plugin"):
        if cfg[key]:
            absolute(cfg[key])
    if cfg["archive_uuid"] and not cfg["archive_mount"]:
        raise ValueError("archive_uuid requires archive_mount")
    if cfg["archive_mount"] and not cfg["archive_root"]:
        raise ValueError("archive_mount requires archive_root")
    if cfg["archive_mount"] and not absolute(cfg["archive_root"]).resolve().is_relative_to(absolute(cfg["archive_mount"]).resolve()):
        raise ValueError("Archive root must be under archive mount")
    for key in ("archive_timer","archive_service"):
        if cfg[key] and not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.@-]*",cfg[key]):
            raise ValueError("Invalid systemd unit")
    try:
        if ipaddress.ip_address(cfg["api_host"]).is_unspecified:
            raise ValueError
    except ValueError:
        raise ValueError("api_host must be one IP address of this machine, not all interfaces") from None
    if not 1 <= cfg["api_port"] <= 65535:
        raise ValueError("Use api_port 1..65535")
    if not 1 <= cfg["api_token_days"] <= 365:
        raise ValueError("Use api_token_days 1..365")
    if bool(cfg["api_tls_cert"]) != bool(cfg["api_tls_key"]):
        raise ValueError("api_tls_cert and api_tls_key go together")
    for key in ("api_tls_cert","api_tls_key"):
        if cfg[key]:
            absolute(cfg[key])
    if not 1 <= cfg["web_timeout"] <= 60:
        raise ValueError("Use web_timeout 1..60")
    if cfg["web_url"]:
        u = urlsplit(cfg["web_url"])
        if u.scheme not in ("http","https") or not u.hostname or u.username is not None or u.query or u.fragment:
            raise ValueError("web_url must be a plain http(s) address without credentials or query")
    if cfg["web_restart"] and not cfg["web_url"]:
        raise ValueError("web_restart needs web_url")
    if cfg["ollama_url"]:
        u = urlsplit(cfg["ollama_url"])
        if (u.scheme != "http" or u.hostname not in ("127.0.0.1","::1")
                or u.username is not None or u.query or u.fragment or u.path not in ("","/") or not u.port):
            raise ValueError("Use an HTTP loopback address with explicit port")
    return cfg

def load(profile):
    path, state = paths(profile)
    if not path.is_file() and profile != "default":
        raise ValueError("Initialize this profile first")
    cfg = validate(tomllib.loads(path.read_text(encoding="utf-8")) if path.is_file() else {})
    db = absolute(cfg["database"]) if cfg["database"] else discover()
    if not db.is_file():
        raise ValueError("Configured database not found")
    cfg["database"] = str(db)
    if not cfg["experiments"]:
        cfg["experiments"] = str((db.parent.parent if db.parent.name == "db" else db.parent) / "experiments")
    return cfg, state
