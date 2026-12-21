"""Admin API tests: allowlist bootstrap, 403s, overview, revoke, guards.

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
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp.name}"
os.environ["SECRET_KEY"] = "test-only-secret-at-least-32-bytes-long"
os.environ["ADMIN_EMAILS"] = "admin@example.com"
os.environ.pop("GEMINI_API_KEY", None)
os.environ.pop("OPENAI_API_KEY", None)

from app import create_app  # noqa: E402


class AdminTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Explicit overrides so this suite is isolated even when run in the
        # same process as test_smoke.py.
        cls.client = create_app(
            {
                "DATABASE_URL": f"sqlite:///{_tmp.name}",
                "ADMIN_EMAILS": ["admin@example.com"],
            }
        ).test_client()

    def _register(self, name, email):
        response = self.client.post(
            "/api/auth/register",
            json={"name": name, "email": email, "password": "password123"},
        )
        self.assertEqual(response.status_code, 201, response.get_json())
        return response.get_json()

    def test_admin_flow(self):
        admin = self._register("Admin User", "admin@example.com")
        student = self._register("Regular Student", "learner@example.com")
        # Allowlisted email is promoted at register; regular user is not.
        self.assertTrue(admin["user"]["is_admin"])
        self.assertFalse(student["user"]["is_admin"])
        admin_headers = {"Authorization": f"Bearer {admin['token']}"}
        student_headers = {"Authorization": f"Bearer {student['token']}"}

        # Non-admin -> 403, unauthenticated -> 401.
        self.assertEqual(
            self.client.get("/api/admin/overview", headers=student_headers)
            .status_code,
            403,
        )
        self.assertEqual(self.client.get("/api/admin/overview").status_code, 401)

        # Overview returns real counts.
        overview = self.client.get("/api/admin/overview", headers=admin_headers)
        self.assertEqual(overview.status_code, 200)
        counts = overview.get_json()["overview"]
        self.assertGreaterEqual(counts["users"], 2)
        self.assertGreaterEqual(counts["admins"], 1)
        self.assertIn("certificates", counts)
        self.assertIsNone(counts["doubts"])  # no doubts table yet

        # User list: searchable, paginated, no password hashes anywhere.
        users = self.client.get(
            "/api/admin/users?q=learner", headers=admin_headers
        )
        self.assertEqual(users.status_code, 200)
        self.assertEqual(users.get_json()["total"], 1)
        self.assertNotIn("password_hash", users.get_data(as_text=True))

        # Student completes a course, gets a certificate, admin revokes it.
        self.client.post(
            "/api/progress",
            json={
                "course_id": "python",
                "course_name": "Python Programming",
                "completed_lessons": 10,
                "total_lessons": 10,
            },
            headers=student_headers,
        )
        issued = self.client.post(
            "/api/certificates", json={"course_id": "python"},
            headers=student_headers,
        )
        self.assertEqual(issued.status_code, 201)
        certificate_id = issued.get_json()["certificate"]["id"]

        revoked = self.client.post(
            f"/api/admin/certificates/{certificate_id}/revoke",
            json={"reason": "Issued in error (test)"},
            headers=admin_headers,
        )
        self.assertEqual(revoked.status_code, 200)
        self.assertFalse(revoked.get_json()["certificate"]["valid"])
        # Public verify now reports it invalid; double revoke -> 409.
        verify = self.client.get(f"/api/certificates/verify/{certificate_id}")
        self.assertFalse(verify.get_json()["valid"])
        again = self.client.post(
            f"/api/admin/certificates/{certificate_id}/revoke",
            json={}, headers=admin_headers,
        )
        self.assertEqual(again.status_code, 409)

        # Promote/demote guards: cannot demote self.
        student_id = student["user"]["id"]
        promoted = self.client.post(
            f"/api/admin/users/{student_id}/promote", headers=admin_headers
        )
        self.assertEqual(promoted.status_code, 200)
        self.assertTrue(promoted.get_json()["user"]["is_admin"])
        self_demote = self.client.post(
            f"/api/admin/users/{admin['user']['id']}/demote",
            headers=admin_headers,
        )
        self.assertEqual(self_demote.status_code, 403)
        demoted = self.client.post(
            f"/api/admin/users/{student_id}/demote", headers=admin_headers
        )
        self.assertEqual(demoted.status_code, 200)
        self.assertFalse(demoted.get_json()["user"]["is_admin"])
        # Now the sole admin also cannot be demoted by... themselves (403
        # above covers it); a non-admin cannot demote anyone.
        self.assertEqual(
            self.client.post(
                f"/api/admin/users/{admin['user']['id']}/demote",
                headers=student_headers,
            ).status_code,
            403,
        )

        # Announcements: create, list, deactivate.
        created = self.client.post(
            "/api/admin/announcements",
            json={"title": "New DSA lessons", "body": "Graphs are live!"},
            headers=admin_headers,
        )
        self.assertEqual(created.status_code, 201)
        announcement_id = created.get_json()["announcement"]["id"]
        listed = self.client.get(
            "/api/admin/announcements?active=1", headers=admin_headers
        )
        self.assertGreaterEqual(listed.get_json()["total"], 1)
        deactivated = self.client.post(
            f"/api/admin/announcements/{announcement_id}/deactivate",
            headers=admin_headers,
        )
        self.assertEqual(deactivated.status_code, 200)
        self.assertFalse(deactivated.get_json()["announcement"]["is_active"])

        # CSV export: header + users, no hashes.
        export = self.client.get(
            "/api/admin/export/users.csv", headers=admin_headers
        )
        self.assertEqual(export.status_code, 200)
        self.assertIn("text/csv", export.content_type)
        body = export.get_data(as_text=True)
        self.assertIn("admin@example.com", body)
        self.assertNotIn("password_hash", body)
        self.assertNotIn("scrypt", body)

        # Audit log recorded the mutating actions.
        audit = self.client.get("/api/admin/audit-log", headers=admin_headers)
        actions = {row["action"] for row in audit.get_json()["audit_log"]}
        self.assertTrue(
            {"user.promote", "certificate.revoke", "announcement.create"}
            <= actions
        )


if __name__ == "__main__":
    unittest.main()
