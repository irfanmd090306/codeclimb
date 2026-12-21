"""Admin audit log: every mutating admin action is recorded."""
import uuid

from database import execute, query_all
from services.security import utcnow_iso


def log_admin_action(admin_user_id, action, target_type=None, target_id=None,
                     details=None):
    execute(
        "INSERT INTO admin_audit_log (id, admin_user_id, action, target_type, "
        "target_id, details, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
        (
            str(uuid.uuid4()),
            admin_user_id,
            action,
            target_type,
            str(target_id)[:120] if target_id is not None else None,
            str(details)[:1000] if details is not None else None,
            utcnow_iso(),
        ),
    )


def list_audit_log(limit=50, offset=0):
    return query_all(
        "SELECT * FROM admin_audit_log ORDER BY created_at DESC "
        "LIMIT ? OFFSET ?",
        (limit, offset),
    )
