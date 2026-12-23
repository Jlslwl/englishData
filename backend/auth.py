"""Local administrator sessions."""
import secrets
import os
import threading
import time
from http.cookies import SimpleCookie

_sessions = {}
_lock = threading.Lock()
TTL = 8 * 60 * 60


def login(username, password):
    expected_user = os.environ.get("ADMIN_USERNAME", "admin")
    expected_password = os.environ.get("ADMIN_PASSWORD", "admin")
    if not (secrets.compare_digest(username.encode(), expected_user.encode()) and
            secrets.compare_digest(password.encode(), expected_password.encode())):
        return None
    token = secrets.token_urlsafe(32)
    with _lock:
        now = time.monotonic()
        for key in list(_sessions):
            if _sessions[key] <= now:
                del _sessions[key]
        _sessions[token] = now + TTL
    return token


def session_token(cookie_header):
    try:
        cookie = SimpleCookie()
        cookie.load(cookie_header or "")
        return cookie["admin_session"].value if "admin_session" in cookie else ""
    except Exception:
        return ""


def authenticated(token):
    with _lock:
        return _sessions.get(token, 0) > time.monotonic()


def logout(token):
    with _lock:
        _sessions.pop(token, None)
