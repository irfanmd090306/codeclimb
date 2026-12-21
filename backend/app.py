"""CodeClimb backend — Flask application factory.

Run locally:  python app.py            (SQLite fallback, port 5000)
Production:   gunicorn app:app         (set env vars; see .env.example)

The static frontend stays on GitHub Pages; this API is deployed separately
and called by the browser over HTTPS. API keys live only in this server's
environment.
"""
import os

try:
    from dotenv import load_dotenv

    load_dotenv()
except ImportError:  # python-dotenv is optional in production (real env vars)
    pass

from flask import Flask, jsonify, request

import database
from config import Config
from routes.admin import admin_bp
from routes.ai_tutor import ai_tutor_bp
from routes.auth import auth_bp
from routes.certificates import certificates_bp
from routes.code_execution import code_bp
from routes.courses import courses_bp


def create_app(config_overrides=None):
    app = Flask(__name__)
    app.config.from_object(Config)
    if config_overrides:
        app.config.update(config_overrides)

    database.init_app(app)

    app.register_blueprint(auth_bp)
    app.register_blueprint(admin_bp)
    app.register_blueprint(courses_bp)
    app.register_blueprint(certificates_bp)
    app.register_blueprint(ai_tutor_bp)
    app.register_blueprint(code_bp)

    @app.get("/api/health")
    def health():
        return jsonify(status="ok", service="codeclimb-backend")

    @app.errorhandler(404)
    def not_found(_error):
        return jsonify(error="Not found"), 404

    @app.errorhandler(413)
    def too_large(_error):
        return jsonify(error="Request too large"), 413

    @app.errorhandler(500)
    def server_error(_error):
        return jsonify(error="Internal server error"), 500

    @app.after_request
    def add_security_and_cors_headers(response):
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Cache-Control"] = "no-store"
        origin = request.headers.get("Origin", "")
        if origin and origin in app.config["CORS_ORIGINS"]:
            response.headers["Access-Control-Allow-Origin"] = origin
            response.headers["Access-Control-Allow-Headers"] = (
                "Content-Type, Authorization"
            )
            response.headers["Access-Control-Allow-Methods"] = (
                "GET, POST, PUT, DELETE, OPTIONS"
            )
            response.headers["Vary"] = "Origin"
        return response

    @app.before_request
    def handle_preflight():
        if request.method == "OPTIONS":
            return jsonify(status="ok"), 200
        return None

    return app


app = create_app()

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=int(os.environ.get("PORT", "5000")))
