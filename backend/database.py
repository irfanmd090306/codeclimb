"""Database layer: MySQL in production, SQLite fallback for local dev.

Set DATABASE_URL=mysql://user:password@host:3306/codeclimb for MySQL.
Without it (or with sqlite:///path.db) a local SQLite file is used, which is
fine for development and tests but not for production hosting.

Every query in this codebase is parameterized (placeholders + bound values);
user input is never interpolated into SQL strings, which prevents SQL
injection.
"""
import os
import sqlite3
from urllib.parse import unquote, urlparse

from flask import current_app, g

SCHEMA = [
    """
    CREATE TABLE IF NOT EXISTS users (
        id VARCHAR(36) PRIMARY KEY,
        name VARCHAR(120) NOT NULL,
        email VARCHAR(254) NOT NULL UNIQUE,
        password_hash VARCHAR(255) NOT NULL,
        is_admin INT NOT NULL DEFAULT 0,
        created_at VARCHAR(40) NOT NULL,
        updated_at VARCHAR(40) NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS password_resets (
        id VARCHAR(36) PRIMARY KEY,
        user_id VARCHAR(36) NOT NULL,
        token_hash VARCHAR(64) NOT NULL,
        expires_at VARCHAR(40) NOT NULL,
        used_at VARCHAR(40),
        created_at VARCHAR(40) NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS enrollments (
        id VARCHAR(36) PRIMARY KEY,
        user_id VARCHAR(36) NOT NULL,
        course_id VARCHAR(120) NOT NULL,
        course_name VARCHAR(200) NOT NULL,
        completed_lessons INT NOT NULL DEFAULT 0,
        total_lessons INT NOT NULL DEFAULT 0,
        percent INT NOT NULL DEFAULT 0,
        completed_at VARCHAR(40),
        updated_at VARCHAR(40) NOT NULL,
        UNIQUE (user_id, course_id)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS certificates (
        id VARCHAR(40) PRIMARY KEY,
        user_id VARCHAR(36) NOT NULL,
        course_id VARCHAR(120) NOT NULL,
        course_name VARCHAR(200) NOT NULL,
        student_name VARCHAR(120) NOT NULL,
        issued_at VARCHAR(40) NOT NULL,
        revoked_at VARCHAR(40),
        revoked_by VARCHAR(36),
        revoke_reason VARCHAR(500),
        UNIQUE (user_id, course_id)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS announcements (
        id VARCHAR(36) PRIMARY KEY,
        title VARCHAR(200) NOT NULL,
        body VARCHAR(2000) NOT NULL,
        is_active INT NOT NULL DEFAULT 1,
        created_by VARCHAR(36),
        created_at VARCHAR(40) NOT NULL,
        updated_at VARCHAR(40) NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS admin_audit_log (
        id VARCHAR(36) PRIMARY KEY,
        admin_user_id VARCHAR(36) NOT NULL,
        action VARCHAR(80) NOT NULL,
        target_type VARCHAR(40),
        target_id VARCHAR(120),
        details VARCHAR(1000),
        created_at VARCHAR(40) NOT NULL
    )
    """,
]

# Columns added after the first release; applied to existing databases too.
_MIGRATIONS = [
    ("users", "is_admin", "ALTER TABLE users ADD COLUMN is_admin INT NOT NULL DEFAULT 0"),
    ("certificates", "revoked_at", "ALTER TABLE certificates ADD COLUMN revoked_at VARCHAR(40)"),
    ("certificates", "revoked_by", "ALTER TABLE certificates ADD COLUMN revoked_by VARCHAR(36)"),
    ("certificates", "revoke_reason", "ALTER TABLE certificates ADD COLUMN revoke_reason VARCHAR(500)"),
]


def _database_url():
    return current_app.config.get("DATABASE_URL", "") or ""


def is_mysql():
    return _database_url().startswith(("mysql://", "mysql+pymysql://"))


def _sqlite_path():
    url = _database_url()
    if url.startswith("sqlite:///"):
        return url[len("sqlite:///"):]
    if url.startswith("sqlite://"):
        return url[len("sqlite://"):]
    return os.path.join(os.path.dirname(__file__), "codeclimb_dev.db")


def get_db():
    """Return a per-request DB connection (stored on Flask's `g`)."""
    if "db" not in g:
        if is_mysql():
            import pymysql  # imported lazily so SQLite dev needs no MySQL driver

            parsed = urlparse(_database_url())
            g.db = pymysql.connect(
                host=parsed.hostname or "localhost",
                port=parsed.port or 3306,
                user=unquote(parsed.username or ""),
                password=unquote(parsed.password or ""),
                database=(parsed.path or "/").lstrip("/"),
                charset="utf8mb4",
                cursorclass=pymysql.cursors.DictCursor,
                autocommit=True,
            )
        else:
            path = _sqlite_path()
            if path != ":memory:":
                os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
            conn = sqlite3.connect(path)
            conn.row_factory = sqlite3.Row
            g.db = conn
    return g.db


def close_db(_exception=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def _adapt(sql):
    """Translate '?' placeholders to MySQL's '%s' when needed."""
    return sql.replace("?", "%s") if is_mysql() else sql


def execute(sql, params=()):
    db = get_db()
    cursor = db.cursor()
    cursor.execute(_adapt(sql), tuple(params))
    if not is_mysql():
        db.commit()
    return cursor


def query_one(sql, params=()):
    cursor = execute(sql, params)
    row = cursor.fetchone()
    return dict(row) if row is not None else None


def query_all(sql, params=()):
    cursor = execute(sql, params)
    return [dict(row) for row in cursor.fetchall()]


def table_exists(name):
    if is_mysql():
        row = query_one(
            "SELECT TABLE_NAME AS name FROM information_schema.TABLES "
            "WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = ?",
            (name,),
        )
    else:
        row = query_one(
            "SELECT name FROM sqlite_master WHERE type = 'table' AND name = ?",
            (name,),
        )
    return row is not None


def _column_exists(table, column):
    if is_mysql():
        row = query_one(
            "SELECT COLUMN_NAME AS name FROM information_schema.COLUMNS "
            "WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = ? AND COLUMN_NAME = ?",
            (table, column),
        )
        return row is not None
    rows = query_all(f"PRAGMA table_info({table})")
    return any(row.get("name") == column for row in rows)


def init_db():
    for statement in SCHEMA:
        execute(statement)
    for table, column, ddl in _MIGRATIONS:
        if not _column_exists(table, column):
            execute(ddl)


def init_app(app):
    app.teardown_appcontext(close_db)
    with app.app_context():
        init_db()
