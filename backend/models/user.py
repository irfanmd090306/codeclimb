"""User model helpers. Passwords are only ever stored as werkzeug hashes."""
import uuid

from werkzeug.security import check_password_hash, generate_password_hash

from flask import current_app

from database import execute, query_one
from services.security import utcnow_iso


def is_allowlisted_admin(email):
    """True if the email is in the ADMIN_EMAILS server-env allowlist."""
    allowlist = current_app.config.get("ADMIN_EMAILS", []) if current_app else []
    return bool(email) and email.lower() in allowlist


def create_user(name, email, password):
    user_id = str(uuid.uuid4())
    now = utcnow_iso()
    execute(
        "INSERT INTO users (id, name, email, password_hash, is_admin, "
        "created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
        (
            user_id,
            name,
            email.lower(),
            generate_password_hash(password),
            1 if is_allowlisted_admin(email) else 0,
            now,
            now,
        ),
    )
    return get_user_by_id(user_id)


def get_user_by_email(email):
    return query_one("SELECT * FROM users WHERE email = ?", (email.lower(),))


def get_user_by_id(user_id):
    return query_one("SELECT * FROM users WHERE id = ?", (user_id,))


def check_password(user, password):
    return check_password_hash(user["password_hash"], password)


def update_profile(user_id, name):
    execute(
        "UPDATE users SET name = ?, updated_at = ? WHERE id = ?",
        (name, utcnow_iso(), user_id),
    )
    return get_user_by_id(user_id)


def set_password(user_id, password):
    execute(
        "UPDATE users SET password_hash = ?, updated_at = ? WHERE id = ?",
        (generate_password_hash(password), utcnow_iso(), user_id),
    )


def set_admin(user_id, is_admin):
    execute(
        "UPDATE users SET is_admin = ?, updated_at = ? WHERE id = ?",
        (1 if is_admin else 0, utcnow_iso(), user_id),
    )
    return get_user_by_id(user_id)


def count_admins():
    row = query_one("SELECT COUNT(*) AS total FROM users WHERE is_admin = 1")
    return int(row["total"]) if row else 0


def sync_allowlisted_admin(user):
    """Promote an allowlisted user on login (first-admin bootstrap path)."""
    if user and not user.get("is_admin") and is_allowlisted_admin(user["email"]):
        return set_admin(user["id"], True)
    return user


def public_user(user):
    return {
        "id": user["id"],
        "name": user["name"],
        "email": user["email"],
        "is_admin": bool(user.get("is_admin")),
        "created_at": user["created_at"],
    }
