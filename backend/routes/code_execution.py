"""Online code editor run endpoint (proxies to a sandboxed external service)."""
from flask import Blueprint, jsonify, request

from services import execution_service
from services.security import login_required, rate_limit

code_bp = Blueprint("code", __name__, url_prefix="/api/code")


@code_bp.get("/languages")
def languages():
    return jsonify(languages=sorted(execution_service.LANGUAGES))


@code_bp.post("/run")
@login_required
@rate_limit("code", "CODE_RATE_LIMIT_PER_HOUR")
def run():
    data = request.get_json(silent=True) or {}
    language = data.get("language", "")
    code = data.get("code", "")
    stdin = data.get("stdin", "")
    if not isinstance(language, str) or not isinstance(code, str):
        return jsonify(error="language and code are required"), 400
    if not isinstance(stdin, str):
        return jsonify(error="stdin must be text"), 400
    try:
        result = execution_service.run_code(language.lower(), code, stdin)
    except execution_service.ExecutionError as exc:
        return jsonify(error=str(exc)), exc.status
    return jsonify(language=language.lower(), **result)
