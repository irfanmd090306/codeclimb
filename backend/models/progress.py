"""Enrolment / course-progress helpers."""
import uuid

from database import execute, query_all, query_one
from services.security import utcnow_iso


def upsert_progress(user_id, course_id, course_name, completed_lessons, total_lessons):
    percent = 0
    if total_lessons > 0:
        percent = min(100, round(completed_lessons * 100 / total_lessons))
    now = utcnow_iso()
    existing = get_enrollment(user_id, course_id)
    completed_at = now if percent >= 100 else None
    if existing:
        # Once completed, keep the original completion time.
        completed_at = existing.get("completed_at") or completed_at
        execute(
            "UPDATE enrollments SET course_name = ?, completed_lessons = ?, "
            "total_lessons = ?, percent = ?, completed_at = ?, updated_at = ? "
            "WHERE user_id = ? AND course_id = ?",
            (
                course_name,
                completed_lessons,
                total_lessons,
                percent,
                completed_at,
                now,
                user_id,
                course_id,
            ),
        )
    else:
        execute(
            "INSERT INTO enrollments (id, user_id, course_id, course_name, "
            "completed_lessons, total_lessons, percent, completed_at, updated_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                str(uuid.uuid4()),
                user_id,
                course_id,
                course_name,
                completed_lessons,
                total_lessons,
                percent,
                completed_at,
                now,
            ),
        )
    return get_enrollment(user_id, course_id)


def get_enrollment(user_id, course_id):
    return query_one(
        "SELECT * FROM enrollments WHERE user_id = ? AND course_id = ?",
        (user_id, course_id),
    )


def list_enrollments(user_id):
    return query_all(
        "SELECT * FROM enrollments WHERE user_id = ? ORDER BY updated_at DESC",
        (user_id,),
    )


def is_completed(enrollment):
    return bool(enrollment) and (
        enrollment.get("percent", 0) >= 100 or enrollment.get("completed_at")
    )
