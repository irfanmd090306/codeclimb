"""Auth helpers, validation, and a small in-memory rate limiter."""
import re
import time
from collections import defaultdict, deque
from datetime import datetime, timedelta, timezone
from functools import wraps

import jwt
from flask import current_app, g, jsonify, request

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def utcnow_iso():
    return datetime.now(timezone.utc).isoformat()


def valid_email(email):
    return isinstance(email, str) and len(email) <= 254 and bool(EMAIL_RE.match(email))


def valid_password(password):
    return isinstance(password, str) and 8 <= len(password) <= 128


def clean_text(value, max_length):
    if not isinstance(value, str):
        return None
    value = value.strip()
    if not value or len(value) > max_length:
        return None
    return value


def issue_token(user_id):
    now = datetime.now(timezone.utc)
    payload = {
        "sub": user_id,
        "iat": now,
        "exp": now + timedelta(hours=current_app.config["JWT_EXPIRY_HOURS"]),
    }
    return jwt.encode(payload, current_app.config["SECRET_KEY"], algorithm="HS256")


def _bearer_token():
    header = request.headers.get("Authorization", "")
    if header.startswith("Bearer "):
        return header[len("Bearer "):].strip()
    return None


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        token = _bearer_token()
        if not token:
            return jsonify(error="Authentication required"), 401
        try:
            payload = jwt.decode(
                token, current_app.config["SECRET_KEY"], algorithms=["HS256"]
            )
        except jwt.PyJWTError:
            return jsonify(error="Invalid or expired token"), 401
        g.user_id = payload.get("sub")
        if not g.user_id:
            return jsonify(error="Invalid token"), 401
        return view(*args, **kwargs)

    return wrapped


class RateLimiter:
    """Per-key sliding-window limiter (single process; fine for v1).

    For multiple workers/instances, move this to Redis or the API gateway.
    """

    def __init__(self):
        self._hits = defaultdict(deque)

    def allow(self, key, limit_per_hour):
        now = time.monotonic()
        window = self._hits[key]
        while window and window[0] <= now - 3600:
            window.popleft()
        if len(window) >= limit_per_hour:
            return False
        window.append(now)
        return True


rate_limiter = RateLimiter()


def rate_limit(bucket, limit_config_key):
    def decorator(view):
        @wraps(view)
        def wrapped(*args, **kwargs):
            identity = getattr(g, "user_id", None) or request.remote_addr or "unknown"
            limit = current_app.config[limit_config_key]
            if not rate_limiter.allow(f"{bucket}:{identity}", limit):
                return jsonify(error="Rate limit exceeded, try again later"), 429
            return view(*args, **kwargs)

        return wrapped

    return decorator
