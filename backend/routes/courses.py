"""Course catalogue + enrolment/progress routes."""
from flask import Blueprint, g, jsonify, request

from models import progress as progress_model
from services.security import clean_text, login_required

courses_bp = Blueprint("courses", __name__, url_prefix="/api")

# Learning paths (the lesson content itself lives in the static frontend;
# the backend tracks enrolment and progress against these course ids).
COURSES = [
    {"id": "programming-fundamentals", "name": "Programming Fundamentals", "level": "Beginner"},
    {"id": "python", "name": "Python Programming", "level": "Beginner to Advanced"},
    {"id": "java", "name": "Java Programming", "level": "Beginner to Advanced"},
    {"id": "c", "name": "C Programming", "level": "Beginner to Advanced"},
    {"id": "dsa", "name": "Data Structures and Algorithms", "level": "Intermediate to Advanced"},
    {"id": "web-development", "name": "Web Development", "level": "Beginner to Advanced"},
    {"id": "dbms", "name": "Database Management Systems", "level": "Intermediate"},
    {"id": "artificial-intelligence", "name": "Artificial Intelligence", "level": "Intermediate to Advanced"},
    {"id": "machine-learning", "name": "Machine Learning", "level": "Intermediate to Advanced"},
    {"id": "deep-learning", "name": "Deep Learning", "level": "Advanced"},
    {"id": "generative-ai", "name": "Generative AI", "level": "Intermediate to Advanced"},
    {"id": "nlp", "name": "Natural Language Processing", "level": "Advanced"},
]


@courses_bp.get("/courses")
def list_courses():
    return jsonify(courses=COURSES)


@courses_bp.get("/courses/<course_id>")
def get_course(course_id):
    for course in COURSES:
        if course["id"] == course_id:
            return jsonify(course=course)
    return jsonify(error="Course not found"), 404


@courses_bp.get("/progress")
@login_required
def my_progress():
    return jsonify(enrollments=progress_model.list_enrollments(g.user_id))


@courses_bp.post("/progress")
@login_required
def save_progress():
    data = request.get_json(silent=True) or {}
    course_id = clean_text(data.get("course_id"), 120)
    course_name = clean_text(data.get("course_name"), 200) or course_id
    completed = data.get("completed_lessons")
    total = data.get("total_lessons")
    if not course_id:
        return jsonify(error="course_id is required"), 400
    if not isinstance(completed, int) or not isinstance(total, int):
        return jsonify(error="completed_lessons and total_lessons must be integers"), 400
    if completed < 0 or total < 0 or completed > max(total, 0):
        return jsonify(error="Invalid lesson counts"), 400
    enrollment = progress_model.upsert_progress(
        g.user_id, course_id, course_name, completed, total
    )
    return jsonify(enrollment=enrollment)
