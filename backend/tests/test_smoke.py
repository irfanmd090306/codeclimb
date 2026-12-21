"""Smoke tests: auth, progress, certificates, AI-without-key error.

Run from backend/:  python3 -m unittest discover -s tests -v
Uses a temporary SQLite database; no network or API keys needed.
"""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

_tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
_tmp.close()
os.environ["DATABASE_URL"] = "sqlite:///" + _tmp.name
os.environ["SECRET_KEY"] = "test-only-secret-at-least-32-bytes-long"
os.environ.pop("GEMINI_API_KEY", None)
os.environ.pop("OPENAI_API_KEY", None)

from app import create_app  # noqa: E402


class SmokeTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = create_app().test_client()

    def _register(self):
        response = self.client.post(
            "/api/auth/register",
            json={
                "name": "Test Student",
                "email": "student@example.com",
                "password": "password123",
            },
        )
        self.assertEqual(response.status_code, 201)
        return response.get_json()["token"]

    def test_full_flow(self):
        token = self._register()
        headers = {"Authorization": f"Bearer {token}"}

        login = self.client.post(
            "/api/auth/login",
            json={"email": "student@example.com", "password": "password123"},
        )
        self.assertEqual(login.status_code, 200)

        # Certificate must be refused before completion.
        refused = self.client.post(
            "/api/certificates", json={"course_id": "python"}, headers=headers
        )
        self.assertEqual(refused.status_code, 403)

        progress = self.client.post(
            "/api/progress",
            json={
                "course_id": "python",
                "course_name": "Python Programming",
                "completed_lessons": 10,
                "total_lessons": 10,
            },
            headers=headers,
        )
        self.assertEqual(progress.status_code, 200)
        self.assertEqual(progress.get_json()["enrollment"]["percent"], 100)

        issued = self.client.post(
            "/api/certificates", json={"course_id": "python"}, headers=headers
        )
        self.assertEqual(issued.status_code, 201)
        certificate_id = issued.get_json()["certificate"]["id"]

        verify = self.client.get(f"/api/certificates/verify/{certificate_id}")
        self.assertEqual(verify.status_code, 200)
        self.assertTrue(verify.get_json()["certificate"]["valid"])

        # No AI key configured -> clean 503, not a crash or fake answer.
        ai = self.client.post(
            "/api/ai/tutor",
            json={"mode": "explain", "message": "What is a loop?", "language": "te"},
            headers=headers,
        )
        self.assertEqual(ai.status_code, 503)

        # Unauthenticated calls are rejected.
        self.assertEqual(self.client.get("/api/progress").status_code, 401)


if __name__ == "__main__":
    unittest.main()
