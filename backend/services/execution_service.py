"""Sandboxed code execution via an external service (Piston or Judge0).

Student code is NEVER executed on this server. It is sent to a dedicated
sandboxed execution API with a timeout and a language allowlist.
"""
import requests
from flask import current_app

# language -> (piston language name, piston version, judge0 language id, filename)
LANGUAGES = {
    "python": ("python", "3.10.0", 71, "main.py"),
    "java": ("java", "15.0.2", 62, "Main.java"),
    "c": ("c", "10.2.0", 50, "main.c"),
    "cpp": ("c++", "10.2.0", 54, "main.cpp"),
    "javascript": ("javascript", "18.15.0", 63, "main.js"),
}

MAX_CODE_CHARS = 20000
MAX_STDIN_CHARS = 2000


class ExecutionError(Exception):
    def __init__(self, message, status=502):
        super().__init__(message)
        self.status = status


def _run_piston(language, code, stdin):
    piston_language, version, _judge0_id, filename = LANGUAGES[language]
    response = requests.post(
        current_app.config["PISTON_API_URL"],
        json={
            "language": piston_language,
            "version": version,
            "files": [{"name": filename, "content": code}],
            "stdin": stdin,
            "run_timeout": 5000,
            "compile_timeout": 10000,
        },
        timeout=current_app.config["CODE_EXECUTION_TIMEOUT_SECONDS"],
    )
    if response.status_code != 200:
        raise ExecutionError("Code execution service returned an error")
    data = response.json()
    run = data.get("run", {})
    compile_stage = data.get("compile", {})
    return {
        "stdout": run.get("stdout", ""),
        "stderr": run.get("stderr", ""),
        "compile_output": compile_stage.get("stderr", "") or compile_stage.get("stdout", ""),
        "exit_code": run.get("code"),
    }


def _run_judge0(language, code, stdin):
    base = current_app.config["JUDGE0_API_URL"].rstrip("/")
    if not base:
        raise ExecutionError(
            "Judge0 is selected but JUDGE0_API_URL is not configured", status=503
        )
    _piston_language, _version, judge0_id, _filename = LANGUAGES[language]
    headers = {"Content-Type": "application/json"}
    if current_app.config.get("JUDGE0_API_KEY"):
        headers["X-Auth-Token"] = current_app.config["JUDGE0_API_KEY"]
    response = requests.post(
        f"{base}/submissions?wait=true",
        headers=headers,
        json={"language_id": judge0_id, "source_code": code, "stdin": stdin},
        timeout=current_app.config["CODE_EXECUTION_TIMEOUT_SECONDS"],
    )
    if response.status_code not in (200, 201):
        raise ExecutionError("Code execution service returned an error")
    data = response.json()
    return {
        "stdout": data.get("stdout") or "",
        "stderr": data.get("stderr") or "",
        "compile_output": data.get("compile_output") or "",
        "exit_code": (data.get("status") or {}).get("id"),
        "status": (data.get("status") or {}).get("description"),
    }


def run_code(language, code, stdin=""):
    if language not in LANGUAGES:
        raise ExecutionError(
            "Unsupported language. Allowed: " + ", ".join(sorted(LANGUAGES)), status=400
        )
    if not code or len(code) > MAX_CODE_CHARS:
        raise ExecutionError("Code is empty or too large", status=400)
    if len(stdin) > MAX_STDIN_CHARS:
        raise ExecutionError("Input is too large", status=400)
    try:
        if current_app.config["CODE_EXECUTION_PROVIDER"].lower() == "judge0":
            return _run_judge0(language, code, stdin)
        return _run_piston(language, code, stdin)
    except requests.Timeout:
        raise ExecutionError("Code execution timed out", status=504)
    except requests.RequestException:
        raise ExecutionError("Could not reach the code execution service")
