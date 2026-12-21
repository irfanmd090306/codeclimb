"""Certificate helpers. Certificates are issued only after real completion."""
import secrets

from database import execute, query_all, query_one
from services.security import utcnow_iso


def _new_certificate_id():
    return "CC-" + secrets.token_hex(4).upper() + "-" + secrets.token_hex(2).upper()


def issue_certificate(user_id, course_id, course_name, student_name):
    existing = query_one(
        "SELECT * FROM certificates WHERE user_id = ? AND course_id = ?",
        (user_id, course_id),
    )
    if existing:
        return existing
    certificate_id = _new_certificate_id()
    execute(
        "INSERT INTO certificates (id, user_id, course_id, course_name, "
        "student_name, issued_at) VALUES (?, ?, ?, ?, ?, ?)",
        (certificate_id, user_id, course_id, course_name, student_name, utcnow_iso()),
    )
    return get_certificate(certificate_id)


def get_certificate(certificate_id):
    return query_one("SELECT * FROM certificates WHERE id = ?", (certificate_id,))


def list_certificates(user_id):
    return query_all(
        "SELECT * FROM certificates WHERE user_id = ? ORDER BY issued_at DESC",
        (user_id,),
    )


def revoke_certificate(certificate_id, admin_user_id, reason=None):
    execute(
        "UPDATE certificates SET revoked_at = ?, revoked_by = ?, "
        "revoke_reason = ? WHERE id = ?",
        (utcnow_iso(), admin_user_id, reason, certificate_id),
    )
    return get_certificate(certificate_id)


def public_certificate(certificate):
    revoked = bool(certificate.get("revoked_at"))
    return {
        "id": certificate["id"],
        "student_name": certificate["student_name"],
        "course_id": certificate["course_id"],
        "course_name": certificate["course_name"],
        "issued_at": certificate["issued_at"],
        "revoked_at": certificate.get("revoked_at"),
        "revoke_reason": certificate.get("revoke_reason"),
        "valid": not revoked,
    }
