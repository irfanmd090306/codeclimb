"""Admin API: overview, users, certificates, announcements, export.

Every endpoint requires a JWT for a user with is_admin set; non-admins get
403 and unauthenticated calls get 401. The first admin is created only via
the ADMIN_EMAILS server-env allowlist (promoted on register/login) — there
is no hardcoded admin account or password. Mutating actions are written to
the admin_audit_log table. Password hashes are never returned.
"""
import csv
import io
from functools import wraps

from flask import Blueprint, Response, g, jsonify, request

from database import query_all, query_one, table_exists
from models import announcement as announcement_model
from models import audit_log
from models import certificate as certificate_model
from models import progress as progress_model
from models import user as user_model
from services.security import clean_text, login_required

admin_bp = Blueprint("admin", __name__, url_prefix="/api/admin")


def admin_required(view):
    @wraps(view)
    @login_required
    def wrapped(*args, **kwargs):
        user = user_model.get_user_by_id(g.user_id)
        if not user:
            return jsonify(error="User not found"), 404
        user = user_model.sync_allowlisted_admin(user)
        if not user.get("is_admin"):
            return jsonify(error="Admin access required"), 403
        g.admin_user = user
        return view(*args, **kwargs)

    return wrapped


def _pagination():
    try:
        page = max(1, int(request.args.get("page", "1")))
        per_page = min(100, max(1, int(request.args.get("per_page", "20"))))
    except ValueError:
        page, per_page = 1, 20
    return page, per_page, (page - 1) * per_page


def _count(sql, params=()):
    row = query_one(sql, params)
    return int(row["total"]) if row else 0


def _search_clause(columns, query):
    """Parameterized LIKE search; wildcards in the query are escaped."""
    escaped = (
        query.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    )
    like = f"%{escaped}%"
    clause = " OR ".join(f"{column} LIKE ? ESCAPE '\\'" for column in columns)
    return f"({clause})", [like] * len(columns)


@admin_bp.get("/overview")
@admin_required
def overview():
    doubts = None
    if table_exists("doubts"):
        doubts = _count("SELECT COUNT(*) AS total FROM doubts")
    return jsonify(
        overview={
            "users": _count("SELECT COUNT(*) AS total FROM users"),
            "admins": user_model.count_admins(),
            "enrollments": _count("SELECT COUNT(*) AS total FROM enrollments"),
            "completions": _count(
                "SELECT COUNT(*) AS total FROM enrollments "
                "WHERE percent >= 100 OR completed_at IS NOT NULL"
            ),
            "certificates": _count("SELECT COUNT(*) AS total FROM certificates"),
            "revoked_certificates": _count(
                "SELECT COUNT(*) AS total FROM certificates "
                "WHERE revoked_at IS NOT NULL"
            ),
            "announcements": _count(
                "SELECT COUNT(*) AS total FROM announcements"
            ),
            "active_announcements": _count(
                "SELECT COUNT(*) AS total FROM announcements WHERE is_active = 1"
            ),
            # No doubts table in the backend yet; null (not a fake 0) until
            # a doubts feature lands, then this counts it automatically.
            "doubts": doubts,
        }
    )


@admin_bp.get("/users")
@admin_required
def list_users():
    page, per_page, offset = _pagination()
    query = (request.args.get("q") or "").strip()[:120]
    where, params = "", []
    if query:
        clause, params = _search_clause(["name", "email"], query)
        where = f"WHERE {clause}"
    total = _count(f"SELECT COUNT(*) AS total FROM users {where}", params)
    rows = query_all(
        "SELECT id, name, email, is_admin, created_at, updated_at FROM users "
        f"{where} ORDER BY created_at DESC LIMIT ? OFFSET ?",
        [*params, per_page, offset],
    )
    users = []
    for row in rows:
        users.append(
            {
                **user_model.public_user(row),
                "enrollments": _count(
                    "SELECT COUNT(*) AS total FROM enrollments WHERE user_id = ?",
                    (row["id"],),
                ),
                "certificates": _count(
                    "SELECT COUNT(*) AS total FROM certificates WHERE user_id = ?",
                    (row["id"],),
                ),
            }
        )
    return jsonify(users=users, total=total, page=page, per_page=per_page)


@admin_bp.get("/users/<user_id>")
@admin_required
def get_user(user_id):
    user = user_model.get_user_by_id(user_id)
    if not user:
        return jsonify(error="User not found"), 404
    return jsonify(
        user=user_model.public_user(user),
        enrollments=progress_model.list_enrollments(user_id),
        certificates=[
            certificate_model.public_certificate(c)
            for c in certificate_model.list_certificates(user_id)
        ],
    )


@admin_bp.post("/users/<user_id>/promote")
@admin_required
def promote_user(user_id):
    user = user_model.get_user_by_id(user_id)
    if not user:
        return jsonify(error="User not found"), 404
    if user.get("is_admin"):
        return jsonify(user=user_model.public_user(user), message="Already admin")
    updated = user_model.set_admin(user_id, True)
    audit_log.log_admin_action(
        g.admin_user["id"], "user.promote", "user", user_id, user["email"]
    )
    return jsonify(user=user_model.public_user(updated))


@admin_bp.post("/users/<user_id>/demote")
@admin_required
def demote_user(user_id):
    user = user_model.get_user_by_id(user_id)
    if not user:
        return jsonify(error="User not found"), 404
    if not user.get("is_admin"):
        return jsonify(user=user_model.public_user(user), message="Not an admin")
    if user_id == g.admin_user["id"]:
        return jsonify(error="You cannot demote yourself"), 403
    if user_model.count_admins() <= 1:
        return jsonify(error="Cannot demote the last admin"), 403
    updated = user_model.set_admin(user_id, False)
    audit_log.log_admin_action(
        g.admin_user["id"], "user.demote", "user", user_id, user["email"]
    )
    return jsonify(user=user_model.public_user(updated))


@admin_bp.get("/certificates")
@admin_required
def list_certificates():
    page, per_page, offset = _pagination()
    query = (request.args.get("q") or "").strip()[:120]
    where, params = "", []
    if query:
        clause, params = _search_clause(
            ["c.id", "c.student_name", "c.course_name", "u.email"], query
        )
        where = f"WHERE {clause}"
    total = _count(
        "SELECT COUNT(*) AS total FROM certificates c "
        f"LEFT JOIN users u ON u.id = c.user_id {where}",
        params,
    )
    rows = query_all(
        "SELECT c.*, u.email AS user_email FROM certificates c "
        "LEFT JOIN users u ON u.id = c.user_id "
        f"{where} ORDER BY c.issued_at DESC LIMIT ? OFFSET ?",
        [*params, per_page, offset],
    )
    certificates = [
        {**certificate_model.public_certificate(row),
         "user_id": row["user_id"], "user_email": row.get("user_email")}
        for row in rows
    ]
    return jsonify(
        certificates=certificates, total=total, page=page, per_page=per_page
    )


@admin_bp.post("/certificates/<certificate_id>/revoke")
@admin_required
def revoke_certificate(certificate_id):
    certificate = certificate_model.get_certificate(certificate_id.strip().upper())
    if not certificate:
        return jsonify(error="Certificate not found"), 404
    if certificate.get("revoked_at"):
        return jsonify(error="Certificate already revoked"), 409
    data = request.get_json(silent=True) or {}
    reason = data.get("reason")
    if reason is not None:
        reason = clean_text(reason, 500)
        if reason is None:
            return jsonify(error="reason must be text (max 500 characters)"), 400
    updated = certificate_model.revoke_certificate(
        certificate["id"], g.admin_user["id"], reason
    )
    audit_log.log_admin_action(
        g.admin_user["id"], "certificate.revoke", "certificate",
        certificate["id"], reason,
    )
    return jsonify(certificate=certificate_model.public_certificate(updated))


@admin_bp.get("/announcements")
@admin_required
def list_announcements():
    page, per_page, offset = _pagination()
    active_only = request.args.get("active") in {"1", "true", "yes"}
    rows = announcement_model.list_announcements(
        active_only=active_only, limit=per_page, offset=offset
    )
    total = _count(
        "SELECT COUNT(*) AS total FROM announcements"
        + (" WHERE is_active = 1" if active_only else "")
    )
    return jsonify(
        announcements=[
            announcement_model.public_announcement(row) for row in rows
        ],
        total=total,
        page=page,
        per_page=per_page,
    )


@admin_bp.post("/announcements")
@admin_required
def create_announcement():
    data = request.get_json(silent=True) or {}
    title = clean_text(data.get("title"), 200)
    body = clean_text(data.get("body"), 2000)
    if not title:
        return jsonify(error="title is required (max 200 characters)"), 400
    if not body:
        return jsonify(error="body is required (max 2000 characters)"), 400
    is_active = data.get("is_active", True)
    if not isinstance(is_active, bool):
        return jsonify(error="is_active must be true or false"), 400
    announcement = announcement_model.create_announcement(
        title, body, g.admin_user["id"], is_active=is_active
    )
    audit_log.log_admin_action(
        g.admin_user["id"], "announcement.create", "announcement",
        announcement["id"], title,
    )
    return (
        jsonify(
            announcement=announcement_model.public_announcement(announcement)
        ),
        201,
    )


@admin_bp.post("/announcements/<announcement_id>/deactivate")
@admin_required
def deactivate_announcement(announcement_id):
    announcement = announcement_model.get_announcement(announcement_id)
    if not announcement:
        return jsonify(error="Announcement not found"), 404
    updated = announcement_model.set_announcement_active(announcement_id, False)
    audit_log.log_admin_action(
        g.admin_user["id"], "announcement.deactivate", "announcement",
        announcement_id, announcement["title"],
    )
    return jsonify(
        announcement=announcement_model.public_announcement(updated)
    )


@admin_bp.get("/audit-log")
@admin_required
def get_audit_log():
    page, per_page, offset = _pagination()
    return jsonify(
        audit_log=audit_log.list_audit_log(limit=per_page, offset=offset),
        total=_count("SELECT COUNT(*) AS total FROM admin_audit_log"),
        page=page,
        per_page=per_page,
    )


def _csv_safe(value):
    """Neutralize spreadsheet formula injection in exported cells."""
    text = "" if value is None else str(value)
    if text[:1] in {"=", "+", "-", "@", "\t", "\r"}:
        return "'" + text
    return text


@admin_bp.get("/export/users.csv")
@admin_required
def export_users_csv():
    rows = query_all(
        "SELECT id, name, email, is_admin, created_at FROM users "
        "ORDER BY created_at ASC"
    )
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(["id", "name", "email", "is_admin", "created_at"])
    for row in rows:
        writer.writerow(
            [
                _csv_safe(row["id"]),
                _csv_safe(row["name"]),
                _csv_safe(row["email"]),
                1 if row.get("is_admin") else 0,
                _csv_safe(row["created_at"]),
            ]
        )
    audit_log.log_admin_action(
        g.admin_user["id"], "users.export_csv", "user", None,
        f"{len(rows)} users exported",
    )
    return Response(
        buffer.getvalue(),
        mimetype="text/csv",
        headers={
            "Content-Disposition": "attachment; filename=codeclimb-users.csv"
        },
    )
