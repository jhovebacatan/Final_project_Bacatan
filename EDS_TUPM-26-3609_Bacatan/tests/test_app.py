"""
Automated checks of the website (Table VIII of the paper).
Run from the project folder (virtual environment active):

    python -m unittest tests.test_app -v

The tests use a temporary database, so your real accounts are not touched.
Copy the PASS / FAIL result of each test into Table VIII of the paper.
"""
import os
import tempfile
import unittest
from unittest.mock import patch

# --- settings must be ready BEFORE app.py is imported ---
_tmp = tempfile.mkdtemp()
os.environ["SECRET_KEY"] = "test-secret-key-only-for-tests"
os.environ["DATABASE_URL"] = "sqlite:///" + os.path.join(_tmp, "test_users.db").replace("\\", "/")

from app import app, db                      # noqa: E402
from analysis.errors import DataError        # noqa: E402

GOOD = {"email": "student@example.com", "password": "Heart2026",
        "confirm_password": "Heart2026"}


class WebsiteChecks(unittest.TestCase):
    def setUp(self):
        app.config.update(TESTING=True, WTF_CSRF_ENABLED=False)
        with app.app_context():
            db.drop_all()
            db.create_all()
        self.client = app.test_client()

    def register(self, **changes):
        data = {**GOOD, **changes}
        return self.client.post("/register", data=data, follow_redirects=True)

    def login(self, password="Heart2026", email="student@example.com"):
        return self.client.post("/login", data={"email": email, "password": password},
                                follow_redirects=False)

    # ---------- 1 Registration ----------
    def test_1_registration_rejects_bad_input(self):
        self.assertIn(b"valid email", self.register(email="not-an-email").data.lower())
        self.assertIn(b"at least 8", self.register(password="a1", confirm_password="a1").data)
        self.assertIn(b"do not match", self.register(confirm_password="Different1").data)
        self.assertIn(b"one letter and one number",
                      self.register(password="onlyletters", confirm_password="onlyletters").data)

    def test_1_registration_success_and_duplicate(self):
        self.assertIn(b"Account created", self.register().data)
        self.assertIn(b"already registered", self.register().data)

    def test_1_password_is_hashed(self):
        self.register()
        from models import User
        with app.app_context():
            user = User.query.filter_by(email="student@example.com").first()
            self.assertNotEqual(user.password_hash, "Heart2026")
            self.assertTrue(user.check_password("Heart2026"))

    # ---------- 2 Login ----------
    def test_2_wrong_password_shows_message(self):
        self.register()
        reply = self.client.post("/login", data={"email": GOOD["email"], "password": "Wrong123"})
        self.assertIn(b"Invalid email or password", reply.data)

    def test_2_login_opens_dashboard(self):
        self.register()
        reply = self.login()
        self.assertEqual(reply.status_code, 302)
        self.assertTrue(reply.headers["Location"].endswith("/dashboard"))
        self.assertEqual(self.client.get("/dashboard").status_code, 200)

    # ---------- 3 Protected access ----------
    def test_3_protected_pages_need_login(self):
        for url in ["/dashboard", "/data", "/outputs/static/fig1_hrr1_histogram.png",
                    "/outputs/tables/results.json"]:
            reply = self.client.get(url)
            self.assertEqual(reply.status_code, 302, url)
            self.assertIn("/login", reply.headers["Location"], url)
        self.assertEqual(self.client.post("/run-analysis").status_code, 302)

    # ---------- 4 Logout ----------
    def test_4_logout_ends_session(self):
        self.register()
        self.login()
        reply = self.client.post("/logout", follow_redirects=True)
        self.assertIn(b"signed out", reply.data.lower())
        self.assertIn("login", self.client.get("/dashboard").headers["Location"])

    def test_4_logout_needs_post_and_csrf_token(self):
        self.register()
        self.login()
        self.assertEqual(self.client.get("/logout").status_code, 405)    # GET not allowed
        app.config["WTF_CSRF_ENABLED"] = True
        self.client.post("/logout")                                       # no token
        app.config["WTF_CSRF_ENABLED"] = False
        self.assertEqual(self.client.get("/dashboard").status_code, 200)  # still signed in

    # ---------- 5 Data errors ----------
    def test_5_data_error_is_readable(self):
        self.register()
        self.login()
        with patch("app.run_pipeline", side_effect=DataError("File not found: test.csv")):
            reply = self.client.post("/run-analysis", follow_redirects=True)
        self.assertIn(b"Data problem: File not found", reply.data)
        self.assertNotIn(b"Traceback", reply.data)

    def test_5_unknown_page_has_friendly_error(self):
        reply = self.client.get("/does-not-exist")
        self.assertEqual(reply.status_code, 404)
        self.assertNotIn(b"Traceback", reply.data)

    # ---------- 6 Animated pages load ----------
    def test_6_public_pages_load(self):
        for url in ["/", "/about", "/login", "/register", "/signed-out"]:
            self.assertEqual(self.client.get(url).status_code, 200, url)


if __name__ == "__main__":
    unittest.main(verbosity=2)
