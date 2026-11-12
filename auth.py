"""Accounts: sign-up, log-in and login sessions, stored in props.db next to the saved props.

Passwords are stored only as salted scrypt hashes. A login session is a random token kept in the
browser's cookie; the database holds only its SHA-256, so a stolen database can't be used to log in.
Failed log-ins and sign-ups are counted per email and per address to slow down guessing."""
import base64
import hashlib
import hmac
import re
import secrets
import sqlite3
import time
from contextlib import contextmanager

import db

SCRYPT_N, SCRYPT_R, SCRYPT_P = 2 ** 15, 8, 3  # OWASP-recommended scrypt cost
SCRYPT_MAXMEM = 2 ** 27
PW_MIN, PW_MAX = 8, 128                       # the cap stops huge inputs from tying up the hasher
EMAIL_MAX = 254
EMAIL_RE = re.compile(r"[^@\s]+@[^@\s.]+(\.[^@\s.]+)+")
SESSION_DAYS = 30
WINDOW = 15 * 60                              # seconds a failed attempt counts against you
MAX_FAILS_EMAIL = 5                           # failed log-ins per email per window
MAX_FAILS_IP = 20                             # failed log-ins per address per window
SIGNUP_WINDOW = 60 * 60
KEEP = 24 * 60 * 60                           # seconds an attempt or use is remembered
MAX_SIGNUPS_IP = 5                            # new accounts per address per hour

BAD_LOGIN = "Email or password is incorrect."
TOO_MANY = "Too many attempts. Wait 15 minutes and try again."

STATES = ["AL", "AK", "AZ", "AR", "CA", "CO", "CT", "DE", "DC", "FL", "GA", "HI", "ID", "IL", "IN", "IA", "KS", "KY",
          "LA", "ME", "MD", "MA", "MI", "MN", "MS", "MO", "MT", "NE", "NV", "NH", "NJ", "NM", "NY", "NC", "ND", "OH",
          "OK", "OR", "PA", "RI", "SC", "SD", "TN", "TX", "UT", "VT", "VA", "WA", "WV", "WI", "WY"]

TABLES = [
    """CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        email TEXT NOT NULL UNIQUE,          -- lowercased
        pw_hash TEXT NOT NULL,               -- scrypt$n$r$p$salt$hash
        created_at REAL NOT NULL)""",
    """CREATE TABLE IF NOT EXISTS sessions (
        token_hash TEXT PRIMARY KEY,         -- SHA-256 of the cookie token
        user_id INTEGER NOT NULL,
        expires_at REAL NOT NULL)""",
    """CREATE TABLE IF NOT EXISTS auth_attempts (
        key TEXT NOT NULL,                   -- 'login:email:..', 'login:ip:..', 'signup:ip:..'
        at REAL NOT NULL)""",
    "CREATE INDEX IF NOT EXISTS auth_attempts_key ON auth_attempts (key, at)",
]


@contextmanager
def _db():
    c = db._conn()
    try:
        with c:
            for t in TABLES:
                c.execute(t)
            cols = {r[1] for r in c.execute("PRAGMA table_info(users)")}
            if "state" not in cols:
                c.execute("ALTER TABLE users ADD COLUMN state TEXT")  # US state, for per-state sportsbook sites
            if "trusted" not in cols:  # 1 = this account's settled props feed the shared learned correction
                c.execute("ALTER TABLE users ADD COLUMN trusted INTEGER NOT NULL DEFAULT 0")
            if "unlimited_lines" not in cols:  # 1 = no cap on book-line lookups (each can cost an odds-API credit)
                c.execute("ALTER TABLE users ADD COLUMN unlimited_lines INTEGER NOT NULL DEFAULT 0")
            yield c
    finally:
        c.close()


# ---------------------------------------------------------------- passwords

def normalize_email(email: str) -> str | None:
    email = (email or "").strip().lower()
    return email if len(email) <= EMAIL_MAX and EMAIL_RE.fullmatch(email) else None


def password_problem(pw: str) -> str | None:
    if len(pw) < PW_MIN:
        return f"Use a password of at least {PW_MIN} characters."
    if len(pw) > PW_MAX:
        return f"Use a password of at most {PW_MAX} characters."
    return None


def _scrypt(pw: str, salt: bytes, n: int, r: int, p: int) -> bytes:
    return hashlib.scrypt(pw.encode("utf-8"), salt=salt, n=n, r=r, p=p, maxmem=SCRYPT_MAXMEM, dklen=32)


def hash_password(pw: str) -> str:
    salt = secrets.token_bytes(16)
    b64 = lambda b: base64.b64encode(b).decode()
    return f"scrypt${SCRYPT_N}${SCRYPT_R}${SCRYPT_P}${b64(salt)}${b64(_scrypt(pw, salt, SCRYPT_N, SCRYPT_R, SCRYPT_P))}"


def verify_password(pw: str, stored: str) -> bool:
    try:
        kind, n, r, p, salt, want = stored.split("$")
        if kind != "scrypt" or len(pw) > PW_MAX:
            return False
        got = _scrypt(pw, base64.b64decode(salt), int(n), int(r), int(p))
        return hmac.compare_digest(got, base64.b64decode(want))
    except (ValueError, TypeError):
        return False


DUMMY_HASH = hash_password(secrets.token_urlsafe(16))  # checked when the email is unknown, so timing doesn't reveal it


# ---------------------------------------------------------------- throttling

def _recent(c, key: str, window: float) -> int:
    return c.execute("SELECT COUNT(*) FROM auth_attempts WHERE key = ? AND at > ?", (key, time.time() - window)).fetchone()[0]


def _note(c, *keys: str):
    c.executemany("INSERT INTO auth_attempts (key, at) VALUES (?, ?)", [(k, time.time()) for k in keys])
    c.execute("DELETE FROM auth_attempts WHERE at < ?", (time.time() - KEEP,))


def use_allowance(key: str, limits) -> bool:
    """Count one use against key unless it is over a limit. limits: ((most allowed, within seconds), ...)."""
    with _db() as c:
        if any(_recent(c, key, window) >= most for most, window in limits):
            return False
        _note(c, key)
        return True


# ---------------------------------------------------------------- sign-up and log-in

def sign_up(email: str, pw: str, pw_again: str, ip: str) -> tuple[dict | None, str | None]:
    """Create an account. Returns (user, None) or (None, message to show)."""
    addr = normalize_email(email)
    if addr is None:
        return None, "Enter a valid email address."
    if pw != pw_again:
        return None, "The two passwords don't match. Type them again."
    problem = password_problem(pw)
    if problem:
        return None, problem
    with _db() as c:
        if _recent(c, f"signup:ip:{ip}", SIGNUP_WINDOW) >= MAX_SIGNUPS_IP:
            return None, "Too many new accounts from this connection. Try again in an hour."
    pw_hash = hash_password(pw)
    with _db() as c:
        try:
            cur = c.execute("INSERT INTO users (email, pw_hash, created_at) VALUES (?, ?, ?)",
                            (addr, pw_hash, time.time()))
        except sqlite3.IntegrityError:
            return None, "An account with that email already exists. Log in instead."
        _note(c, f"signup:ip:{ip}")
        return {"id": cur.lastrowid, "email": addr}, None


def log_in(email: str, pw: str, ip: str) -> tuple[dict | None, str | None]:
    """Check an email and password. Returns (user, None) or (None, message to show). The message is
    the same whether the email or the password was wrong."""
    addr = normalize_email(email) or ""
    keys = (f"login:email:{addr}", f"login:ip:{ip}")
    with _db() as c:
        if _recent(c, keys[0], WINDOW) >= MAX_FAILS_EMAIL or _recent(c, keys[1], WINDOW) >= MAX_FAILS_IP:
            return None, TOO_MANY
        row = c.execute("SELECT id, email, pw_hash FROM users WHERE email = ?", (addr,)).fetchone()
    ok = verify_password(pw, row[2] if row else DUMMY_HASH) and row is not None
    if not ok:
        with _db() as c:
            _note(c, *keys)
        return None, BAD_LOGIN
    return {"id": row[0], "email": row[1]}, None


# ---------------------------------------------------------------- sessions

def _token_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def start_session(user_id: int) -> str:
    """Returns the token to keep in the browser's cookie."""
    token = secrets.token_urlsafe(32)
    with _db() as c:
        c.execute("DELETE FROM sessions WHERE expires_at < ?", (time.time(),))
        c.execute("INSERT INTO sessions (token_hash, user_id, expires_at) VALUES (?, ?, ?)",
                  (_token_hash(token), user_id, time.time() + SESSION_DAYS * 86400))
    return token


def session_user(token: str) -> dict | None:
    if not isinstance(token, str) or not token or len(token) > 100:
        return None
    with _db() as c:
        row = c.execute("SELECT u.id, u.email, u.state, u.created_at, u.unlimited_lines FROM sessions s "
                        "JOIN users u ON u.id = s.user_id WHERE s.token_hash = ? AND s.expires_at > ?",
                        (_token_hash(token), time.time())).fetchone()
    return ({"id": row[0], "email": row[1], "state": row[2], "created_at": row[3], "unlimited_lines": bool(row[4])}
            if row else None)


def set_state(user_id: int, state: str | None):
    with _db() as c:
        c.execute("UPDATE users SET state = ? WHERE id = ?", (state if state in STATES else None, user_id))


def trusted_owners() -> list[str]:
    """Owner ids (as stored in props.owner) of the accounts whose props feed the learned correction."""
    with _db() as c:
        return [str(r[0]) for r in c.execute("SELECT id FROM users WHERE trusted = 1")]


def _set_flag(column: str, email: str, on: bool) -> bool:
    """Turn an account flag on or off. Returns False if there is no account with that email."""
    assert column in ("trusted", "unlimited_lines")
    with _db() as c:
        return c.execute(f"UPDATE users SET {column} = ? WHERE email = ?",
                         (int(on), normalize_email(email) or "")).rowcount > 0


def set_trusted(email: str, trusted: bool) -> bool:
    return _set_flag("trusted", email, trusted)


def set_unlimited_lines(email: str, unlimited: bool) -> bool:
    return _set_flag("unlimited_lines", email, unlimited)


def end_session(token: str):
    with _db() as c:
        c.execute("DELETE FROM sessions WHERE token_hash = ?", (_token_hash(token),))


def action_key(token: str, action: str) -> str:
    """Signature for a link that changes data (e.g. 'del:12'), tied to this login session, so a link
    made by someone else can't trigger the action."""
    return hmac.new(token.encode(), action.encode(), hashlib.sha256).hexdigest()[:32]


def action_ok(token: str, action: str, key: str) -> bool:
    return hmac.compare_digest(action_key(token, action), key or "")


# ---------------------------------------------------------------- command line
# python auth.py list              accounts and whether each is trusted
# python auth.py trust <email>     its settled props start feeding the learned correction
# python auth.py untrust <email>   they stop
# python auth.py unlimit <email>   no cap on book-line lookups
# python auth.py limit <email>     the usual cap again

if __name__ == "__main__":
    import sys
    cmd, args = (sys.argv[1], sys.argv[2:]) if len(sys.argv) > 1 else ("list", [])
    actions = {"trust": ("trusted", True), "untrust": ("trusted", False),
               "unlimit": ("unlimited_lines", True), "limit": ("unlimited_lines", False)}
    if cmd == "list":
        with _db() as c:
            for uid, email, trusted, unl in c.execute("SELECT id, email, trusted, unlimited_lines FROM users ORDER BY id"):
                print(f"{uid:>4}  {'trusted' if trusted else '-      '}  {'unlimited lines' if unl else '-              '}  {email}")
    elif cmd in actions and len(args) == 1:
        column, on = actions[cmd]
        ok = _set_flag(column, args[0], on)
        print(f"{args[0]}: {cmd} done" if ok else f"No account with email {args[0]}")
        sys.exit(0 if ok else 1)
    else:
        print("Usage: python auth.py [list | trust <email> | untrust <email> | unlimit <email> | limit <email>]")
        sys.exit(2)
