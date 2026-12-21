"""Environment-based configuration. No secrets are hard-coded here.

All sensitive values (database credentials, JWT secret, AI API keys) must be
provided through environment variables on the server. See .env.example.
"""
import os
import secrets


def _env_bool(name, default=False):
    value = os.environ.get(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


class Config:
    ENV = os.environ.get("FLASK_ENV", "development")
    DEBUG = _env_bool("FLASK_DEBUG", False)

    # Auth signing secret. Required in production; in local dev an ephemeral
    # secret is generated so tokens simply stop working after a restart.
    SECRET_KEY = os.environ.get("SECRET_KEY") or os.environ.get("JWT_SECRET")
    if not SECRET_KEY:
        if ENV == "production":
            raise RuntimeError(
                "SECRET_KEY (or JWT_SECRET) environment variable is required in production"
            )
        SECRET_KEY = secrets.token_hex(32)

    JWT_EXPIRY_HOURS = int(os.environ.get("JWT_EXPIRY_HOURS", "24"))

    # Admin allowlist: comma-separated emails that are promoted to admin on
    # register/login. This is how the FIRST admin is created (set it in the
    # server environment, then register/login with that email) — there is no
    # hardcoded admin account or password. Further admins are promoted via
    # POST /api/admin/users/<id>/promote. Removing an email here does not
    # demote an existing admin; use the demote endpoint for that.
    ADMIN_EMAILS = [
        email.strip().lower()
        for email in os.environ.get("ADMIN_EMAILS", "").split(",")
        if email.strip()
    ]
    PASSWORD_RESET_EXPIRY_MINUTES = int(
        os.environ.get("PASSWORD_RESET_EXPIRY_MINUTES", "60")
    )

    # mysql://user:password@host:3306/dbname  OR  sqlite:///path/to/file.db
    # Unset -> local SQLite file for development only.
    DATABASE_URL = os.environ.get("DATABASE_URL", "")

    # Comma-separated list of allowed browser origins. Keep this restricted
    # to the real frontend origin(s) in production.
    CORS_ORIGINS = [
        origin.strip()
        for origin in os.environ.get(
            "CORS_ORIGINS",
            "https://irfanmd090306.github.io,http://localhost:8000,http://127.0.0.1:8000",
        ).split(",")
        if origin.strip()
    ]

    # AI providers (server-side only; never sent to the browser).
    GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "")
    GEMINI_MODEL = os.environ.get("GEMINI_MODEL", "gemini-2.0-flash")
    OPENAI_API_KEY = os.environ.get("OPENAI_API_KEY", "")
    OPENAI_MODEL = os.environ.get("OPENAI_MODEL", "gpt-4o-mini")

    # Sandboxed code execution (external service; code is never run locally).
    CODE_EXECUTION_PROVIDER = os.environ.get("CODE_EXECUTION_PROVIDER", "piston")
    JUDGE0_API_URL = os.environ.get("JUDGE0_API_URL", "")
    JUDGE0_API_KEY = os.environ.get("JUDGE0_API_KEY", "")
    PISTON_API_URL = os.environ.get(
        "PISTON_API_URL", "https://emkc.org/api/v2/piston/execute"
    )
    CODE_EXECUTION_TIMEOUT_SECONDS = int(
        os.environ.get("CODE_EXECUTION_TIMEOUT_SECONDS", "15")
    )

    # Rate limits (simple in-memory limiter; use Redis/a gateway at scale).
    AI_RATE_LIMIT_PER_HOUR = int(os.environ.get("AI_RATE_LIMIT_PER_HOUR", "30"))
    CODE_RATE_LIMIT_PER_HOUR = int(os.environ.get("CODE_RATE_LIMIT_PER_HOUR", "60"))
    AUTH_RATE_LIMIT_PER_HOUR = int(os.environ.get("AUTH_RATE_LIMIT_PER_HOUR", "20"))

    MAX_CONTENT_LENGTH = int(os.environ.get("MAX_CONTENT_LENGTH", str(256 * 1024)))
