"""Authentication routes: register, login, logout, profile, password reset."""
import hashlib
import secrets
import uuid
from datetime import datetime, timedelta, timezone

from flask import Blueprint, current_app, g, jsonify, request

from database import execute, query_one
from models import user as user_model
from services.email_service import send_password_reset_email
from services.security import (
    clean_text,
    issue_token,
    login_required,
    rate_limit,
    utcnow_iso,
    valid_email,
    valid_password,
)

auth_bp = Blueprint("auth", __name__, url_prefix="/api/auth")


def _json_body():
    return request.get_json(silent=True) or {}


@auth_bp.post("/register")
@rate_limit("auth", "AUTH_RATE_LIMIT_PER_HOUR")
def register():
    data = _json_body()
    name = clean_text(data.get("name"), 120)
    email = data.get("email", "")
    password = data.get("password", "")
    if not name:
        return jsonify(error="Name is required (max 120 characters)"), 400
    if not valid_email(email):
        return jsonify(error="A valid email is required"), 400
    if not valid_password(password):
        return jsonify(error="Password must be 8-128 characters"), 400
    if user_model.get_user_by_email(email):
        return jsonify(error="An account with this email already exists"), 409
    user = user_model.create_user(name, email, password)
    return (
        jsonify(token=issue_token(user["id"]), user=user_model.public_user(user)),
        201,
    )


@auth_bp.post("/login")
@rate_limit("auth", "AUTH_RATE_LIMIT_PER_HOUR")
def login():
    data = _json_body()
    email = data.get("email", "")
    password = data.get("password", "")
    if not valid_email(email) or not isinstance(password, str):
        return jsonify(error="Email and password are required"), 400
    user = user_model.get_user_by_email(email)
    # Same generic error either way, so emails cannot be enumerated.
    if not user or not user_model.check_password(user, password):
        return jsonify(error="Invalid email or password"), 401
    user = user_model.sync_allowlisted_admin(user)
    return jsonify(token=issue_token(user["id"]), user=user_model.public_user(user))


@auth_bp.post("/logout")
@login_required
def logout():
    # JWTs are stateless: the client discards the token. (Add a denylist
    # table here if instant server-side revocation is ever required.)
    return jsonify(message="Logged out")


@auth_bp.get("/profile")
@login_required
def profile():
    user = user_model.get_user_by_id(g.user_id)
    if not user:
        return jsonify(error="User not found"), 404
    return jsonify(user=user_model.public_user(user))


@auth_bp.put("/profile")
@login_required
def update_profile():
    name = clean_text(_json_body().get("name"), 120)
    if not name:
        return jsonify(error="Name is required (max 120 characters)"), 400
    user = user_model.update_profile(g.user_id, name)
    return jsonify(user=user_model.public_user(user))


@auth_bp.post("/forgot-password")
@rate_limit("auth", "AUTH_RATE_LIMIT_PER_HOUR")
def forgot_password():
    email = _json_body().get("email", "")
    # Always answer generically so registered emails cannot be enumerated.
    generic = jsonify(
        message="If an account exists for this email, a reset link has been sent"
    )
    if not valid_email(email):
        return generic
    user = user_model.get_user_by_email(email)
    if not user:
        return generic
    token = secrets.token_urlsafe(32)
    token_hash = hashlib.sha256(token.encode()).hexdigest()
    expires_at = datetime.now(timezone.utc) + timedelta(
        minutes=current_app.config["PASSWORD_RESET_EXPIRY_MINUTES"]
    )
    execute(
        "INSERT INTO password_resets (id, user_id, token_hash, expires_at, created_at) "
        "VALUES (?, ?, ?, ?, ?)",
        (str(uuid.uuid4()), user["id"], token_hash, expires_at.isoformat(), utcnow_iso()),
    )
    send_password_reset_email(user["email"], token)  # stub until a provider is set
    return generic


@auth_bp.post("/reset-password")
@rate_limit("auth", "AUTH_RATE_LIMIT_PER_HOUR")
def reset_password():
    data = _json_body()
    token = data.get("token", "")
    password = data.get("password", "")
    if not isinstance(token, str) or not token:
        return jsonify(error="Reset token is required"), 400
    if not valid_password(password):
        return jsonify(error="Password must be 8-128 characters"), 400
    token_hash = hashlib.sha256(token.encode()).hexdigest()
    reset = query_one(
        "SELECT * FROM password_resets WHERE token_hash = ?", (token_hash,)
    )
    if not reset or reset.get("used_at"):
        return jsonify(error="Invalid or already used reset token"), 400
    if datetime.fromisoformat(reset["expires_at"]) < datetime.now(timezone.utc):
        return jsonify(error="Reset token has expired"), 400
    user_model.set_password(reset["user_id"], password)
    execute(
        "UPDATE password_resets SET used_at = ? WHERE id = ?",
        (utcnow_iso(), reset["id"]),
    )
    return jsonify(message="Password updated, please log in again")
