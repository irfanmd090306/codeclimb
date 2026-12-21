"""AI personal tutor endpoint (server-side proxy, keys never reach browser)."""
from flask import Blueprint, jsonify, request

from services import ai_service
from services.security import login_required, rate_limit

ai_tutor_bp = Blueprint("ai_tutor", __name__, url_prefix="/api/ai")

MAX_MESSAGE_CHARS = 4000
MAX_CODE_CHARS = 20000


@ai_tutor_bp.post("/tutor")
@login_required
@rate_limit("ai", "AI_RATE_LIMIT_PER_HOUR")
def tutor():
    data = request.get_json(silent=True) or {}
    mode = data.get("mode", "explain")
    message = data.get("message", "")
    code = data.get("code", "")
    language = data.get("language", "en")

    if mode not in ai_service.MODES:
        return jsonify(error="mode must be one of: " + ", ".join(ai_service.MODES)), 400
    if language not in ai_service.LANGUAGES:
        return jsonify(error="language must be 'en' or 'te'"), 400
    if not isinstance(message, str) or not message.strip():
        return jsonify(error="message is required"), 400
    if len(message) > MAX_MESSAGE_CHARS:
        return jsonify(error="message is too long"), 400
    if not isinstance(code, str) or len(code) > MAX_CODE_CHARS:
        return jsonify(error="code is too long"), 400

    try:
        reply = ai_service.ask_tutor(mode, message.strip(), code, language)
    except ai_service.AIError as exc:
        return jsonify(error=str(exc)), exc.status
    return jsonify(reply=reply, mode=mode, language=language)
