"""Certificate routes: issue (only after completion) + public verification."""
from flask import Blueprint, g, jsonify, request

from models import certificate as certificate_model
from models import progress as progress_model
from models import user as user_model
from services.security import clean_text, login_required

certificates_bp = Blueprint("certificates", __name__, url_prefix="/api/certificates")


@certificates_bp.post("")
@login_required
def issue():
    data = request.get_json(silent=True) or {}
    course_id = clean_text(data.get("course_id"), 120)
    if not course_id:
        return jsonify(error="course_id is required"), 400
    enrollment = progress_model.get_enrollment(g.user_id, course_id)
    if not progress_model.is_completed(enrollment):
        return (
            jsonify(error="Certificate is issued only after completing the course"),
            403,
        )
    user = user_model.get_user_by_id(g.user_id)
    certificate = certificate_model.issue_certificate(
        g.user_id, course_id, enrollment["course_name"], user["name"]
    )
    return jsonify(certificate=certificate_model.public_certificate(certificate)), 201


@certificates_bp.get("")
@login_required
def mine():
    certificates = certificate_model.list_certificates(g.user_id)
    return jsonify(
        certificates=[certificate_model.public_certificate(c) for c in certificates]
    )


@certificates_bp.get("/verify/<certificate_id>")
def verify(certificate_id):
    """Public endpoint: anyone with the ID (e.g. from a QR code) can verify."""
    certificate = certificate_model.get_certificate(certificate_id.strip().upper())
    if not certificate:
        return jsonify(valid=False, error="Certificate not found"), 404
    public = certificate_model.public_certificate(certificate)
    if not public["valid"]:
        return jsonify(valid=False, error="Certificate revoked", certificate=public)
    return jsonify(valid=True, certificate=public)
