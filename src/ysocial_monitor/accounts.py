"""YSocial accounts, read from the dashboard database: password check and experiment visibility.

The rules mirror y_web/src/experiment/access.py in YSocial. Nothing is ever written.
"""
import hashlib
import hmac
from contextlib import closing

from . import engine as E

ROLES = ("admin", "researcher")


def verify(password, stored):
    """Check a Werkzeug hash (scrypt or pbkdf2), without depending on Werkzeug."""
    try:
        method, salt, expected = stored.split("$", 2)
        name, *args = method.split(":")
        data, salt = password.encode(), salt.encode()
        if name == "scrypt":
            n, r, p = (int(a) for a in args) if args else (2**15, 8, 1)
            if n > 2**17 or r > 16 or p > 4:
                return False
            actual = hashlib.scrypt(data, salt=salt, n=n, r=r, p=p, maxmem=132 * n * r * p).hex()
        elif name == "pbkdf2":
            algorithm = args[0] if args else "sha256"
            rounds = int(args[1]) if len(args) > 1 else 1_000_000
            if algorithm not in ("sha256", "sha512", "sha1") or rounds > 5_000_000:
                return False
            actual = hashlib.pbkdf2_hmac(algorithm, data, salt, rounds).hex()
        else:
            return False
        return hmac.compare_digest(actual, expected)
    except (ValueError, TypeError, AttributeError, UnicodeError):
        return False


def mark(stored):
    """Changes whenever the password does, so that tokens obtained with the old one stop working."""
    return hashlib.sha256(stored.encode()).hexdigest()[:16]


def find(email=None, user_id=None):
    column, value = ("id", user_id) if email is None else ("email", email)
    with closing(E.ro(E.DB)) as d:
        row = d.execute(f"select id,username,email,password,role from admin_users where {column}=?", (value,)).fetchone()
    return dict(row) if row else None


def visible(user):
    """Ids of the experiments the account may see; None means all of them."""
    if user["role"] == "admin":
        return None
    if user["role"] != "researcher":
        return set()
    with closing(E.ro(E.DB)) as d:
        columns = {r[1] for r in d.execute("pragma table_info(exps)")}
        tables = {r[0] for r in d.execute("select name from sqlite_master where type='table'")}
        shared = set()
        if "user_experiment" in tables:
            shared = {r[0] for r in d.execute("select exp_id from user_experiment where user_id=?", (user["id"],))}
        owner = "owner" if "owner" in columns else "null"
        rows = d.execute(f"select idexp,{owner},exp_group from exps").fetchall()
    groups = {r[2] for r in rows if r[0] in shared and r[2]}
    return {r[0] for r in rows
            if r[0] in shared or (r[1] and r[1] == user["username"]) or (r[2] and r[2].strip() and r[2] in groups)}
