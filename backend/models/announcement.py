"""Announcement helpers (admin-managed notices for learners)."""
import uuid

from database import execute, query_all, query_one
from services.security import utcnow_iso


def create_announcement(title, body, created_by, is_active=True):
    announcement_id = str(uuid.uuid4())
    now = utcnow_iso()
    execute(
        "INSERT INTO announcements (id, title, body, is_active, created_by, "
        "created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
        (announcement_id, title, body, 1 if is_active else 0, created_by, now, now),
    )
    return get_announcement(announcement_id)


def get_announcement(announcement_id):
    return query_one(
        "SELECT * FROM announcements WHERE id = ?", (announcement_id,)
    )


def list_announcements(active_only=False, limit=50, offset=0):
    if active_only:
        return query_all(
            "SELECT * FROM announcements WHERE is_active = 1 "
            "ORDER BY created_at DESC LIMIT ? OFFSET ?",
            (limit, offset),
        )
    return query_all(
        "SELECT * FROM announcements ORDER BY created_at DESC LIMIT ? OFFSET ?",
        (limit, offset),
    )


def set_announcement_active(announcement_id, is_active):
    execute(
        "UPDATE announcements SET is_active = ?, updated_at = ? WHERE id = ?",
        (1 if is_active else 0, utcnow_iso(), announcement_id),
    )
    return get_announcement(announcement_id)


def public_announcement(announcement):
    return {
        "id": announcement["id"],
        "title": announcement["title"],
        "body": announcement["body"],
        "is_active": bool(announcement.get("is_active")),
        "created_by": announcement.get("created_by"),
        "created_at": announcement["created_at"],
        "updated_at": announcement["updated_at"],
    }
