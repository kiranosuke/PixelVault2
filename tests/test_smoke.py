"""Дымовые тесты: python -m unittest discover -s tests -v

Используют временную БД, поэтому рабочий pixelvault.db не затрагивается.
"""
import os
import re
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import database  # noqa: E402

_tmp = tempfile.TemporaryDirectory()
database.DatabaseManager.DB_NAME = os.path.join(_tmp.name, "test.db")
os.environ["PV_SECRET"] = "test-secret"

import app as pv  # noqa: E402


class PixelVaultTests(unittest.TestCase):
    def setUp(self):
        pv.app.config.update(TESTING=True)
        pv._FAILED_LOGINS.clear()
        self.client = pv.app.test_client()

    # -- helpers
    def token(self, client=None):
        client = client or self.client
        with client.session_transaction() as sess:
            sess.setdefault("_csrf", "t" * 32)
            return sess["_csrf"]

    def post(self, url, data=None, client=None):
        client = client or self.client
        payload = dict(data or {}, csrf_token=self.token(client))
        return client.post(url, data=payload)

    def login(self, user="PlayerOne", password="123"):
        client = pv.app.test_client()
        client.post("/login", data={"username": user, "password": password,
                                    "csrf_token": self.token(client)})
        return client

    # -- tests
    def test_catalog_has_25_games(self):
        r = self.client.get("/health")
        self.assertEqual(r.get_json(), {"status": "ok", "games": 25})

    def test_anonymous_redirected_to_login(self):
        self.assertEqual(self.client.get("/").status_code, 302)

    def test_post_without_csrf_is_rejected(self):
        r = self.client.post("/login", data={"username": "admin", "password": "admin"})
        self.assertEqual(r.status_code, 302)
        self.assertNotIn("username", self.client.get("/login").headers.get("Set-Cookie", ""))

    def test_pages_render(self):
        user = self.login()
        for url in ["/", "/?q=100%25_x", "/?genre=Arcade&sort=rating", "/?sale=1",
                    "/library", "/achievements", "/game/1"]:
            with self.subTest(url=url):
                self.assertEqual(user.get(url).status_code, 200)

    def test_search_escapes_like_wildcards(self):
        user = self.login()
        html = user.get("/?q=%25").get_data(as_text=True)
        self.assertIn("<strong>0</strong> игр по запросу", html)

    def test_open_redirect_blocked(self):
        self.assertEqual(pv.safe_next("//evil.com", "/"), "/")
        self.assertEqual(pv.safe_next("/\\evil.com", "/"), "/")
        self.assertEqual(pv.safe_next("/library", "/"), "/library")
        self.assertEqual(pv.safe_next(None, "/x"), "/x")

    def test_purchase_charges_wallet_exactly(self):
        pv.app.config["TESTING"] = True
        client = pv.app.test_client()
        self.post("/register", {"username": "buyer_1", "password": "pass1"}, client)
        self.post("/login", {"username": "buyer_1", "password": "pass1"}, client)
        self.post("/buy/1", {"payment_method": "card", "apply_tax": "on"}, client)
        conn = pv.db.connect()
        balance = conn.execute("SELECT wallet_balance FROM users WHERE username='buyer_1'").fetchone()[0]
        owned = conn.execute("SELECT COUNT(*) FROM library WHERE username='buyer_1'").fetchone()[0]
        conn.close()
        self.assertEqual(owned, 1)
        self.assertEqual(balance, round(25.0 - 4.99 * 1.05, 2))
        # повторная покупка не списывает деньги
        self.post("/buy/1", {}, client)
        conn = pv.db.connect()
        again = conn.execute("SELECT wallet_balance FROM users WHERE username='buyer_1'").fetchone()[0]
        conn.close()
        self.assertEqual(again, balance)

    def test_cannot_overspend(self):
        client = pv.app.test_client()
        self.post("/register", {"username": "poor_1", "password": "pass1"}, client)
        self.post("/login", {"username": "poor_1", "password": "pass1"}, client)
        for game_id in range(1, 26):
            self.post(f"/buy/{game_id}", {"apply_tax": "on"}, client)
        conn = pv.db.connect()
        balance = conn.execute("SELECT wallet_balance FROM users WHERE username='poor_1'").fetchone()[0]
        conn.close()
        self.assertGreaterEqual(balance, 0)

    def test_admin_only(self):
        self.assertEqual(self.login().get("/admin").status_code, 302)
        self.assertEqual(self.login("admin", "admin").get("/admin").status_code, 200)

    def test_login_throttle(self):
        for _ in range(pv.LOGIN_LIMIT):
            self.post("/login", {"username": "ghost", "password": "bad"})
        r = self.post("/login", {"username": "ghost", "password": "bad"})
        self.assertEqual(r.status_code, 429)

    def test_game_scripts_exist(self):
        conn = pv.db.connect()
        scripts = [r[0] for r in conn.execute("SELECT script_name FROM games")]
        conn.close()
        for script in scripts:
            with self.subTest(script=script):
                self.assertTrue(os.path.isfile(os.path.join(ROOT, "games_repo", script)))

    def test_all_covers_exist(self):
        conn = pv.db.connect()
        covers = [r[0] for r in conn.execute("SELECT cover_url FROM games")]
        conn.close()
        for url in covers:
            with self.subTest(cover=url):
                self.assertTrue(os.path.isfile(os.path.join(ROOT, url.lstrip("/"))))


if __name__ == "__main__":
    unittest.main()
