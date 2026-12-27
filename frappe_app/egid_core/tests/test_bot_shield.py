"""AI crawlers, API keys and request floods are turned away; people are not."""
from unittest.mock import patch

import frappe
from frappe.tests.utils import FrappeTestCase
from werkzeug.test import EnvironBuilder
from werkzeug.wrappers import Request

from egid_core import bot_shield
from egid_core.api.v1 import assistant

BROWSER = "Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) AppleWebKit/605.1.15 Safari/604.1"


class TestBotShield(FrappeTestCase):
    def setUp(self):
        self.addCleanup(frappe.set_user, "Administrator")
        self.address = frappe.generate_hash(length=12)

    def _request(self, path="/", agent=BROWSER, method="GET", user="Guest", **headers):
        frappe.set_user(user)
        request = Request(EnvironBuilder(path=path, method=method, headers={"User-Agent": agent, **headers}).get_environ())
        # patch.object would delete these from the thread-local store afterwards, and a later test needs them.
        before = {key: getattr(frappe.local, key, None) for key in ("request", "request_ip")}
        frappe.local.request, frappe.local.request_ip = request, self.address
        try:
            bot_shield.guard_request()
            bot_shield.guard_api_keys()
        finally:
            for key, value in before.items():
                setattr(frappe.local, key, value)

    def test_named_ai_programs_are_refused_and_browsers_are_not(self):
        self._request()
        self._request(agent="Mozilla/5.0 (compatible; Googlebot/2.1; +http://www.google.com/bot.html)")
        for agent in ("Mozilla/5.0 (compatible; GPTBot/1.2)", "claudebot/1.0", "Mozilla/5.0 PerplexityBot/1.0", "Scrapy/2.11"):
            for path in ("/", "/login", "/api/method/ping"):
                with self.assertRaises(frappe.PermissionError):
                    self._request(path, agent)
            self._request("/robots.txt", agent)

    def test_launch_setting_opens_public_pages_only(self):
        with patch.dict(frappe.local.conf, {"egid_allow_ai_crawlers": 1}):
            self._request("/", "GPTBot/1.2")
            for path, method in (("/api/method/ping", "GET"), ("/login", "GET"), ("/app/egid", "GET"), ("/", "POST")):
                with self.assertRaises(frappe.PermissionError):
                    self._request(path, "GPTBot/1.2", method)

    def test_a_flood_from_one_address_stops_and_another_address_goes_on(self):
        with patch.dict(frappe.local.conf, {"egid_requests_per_minute": 10}):
            for _index in range(5):
                self._request("/api/method/ping")
            with self.assertRaises(frappe.TooManyRequestsError):
                self._request("/api/method/ping")
            self._request("/")
            self.address = frappe.generate_hash(length=12)
            self._request("/api/method/ping")

    def test_api_keys_are_closed_unless_the_server_names_the_account(self):
        key = {"Authorization": "token abc:def"}
        with self.assertRaises(frappe.AuthenticationError):
            self._request("/api/method/ping", user="Administrator", **key)
        self.assertEqual(frappe.session.user, "Guest")
        self._request("/api/method/ping", user="Administrator")
        with patch.dict(frappe.local.conf, {"egid_api_users": ["Administrator"]}):
            self._request("/api/method/ping", user="Administrator", **key)

    def test_robots_file_follows_the_launch_settings(self):
        with patch.dict(frappe.local.conf, {"egid_public_indexing": 0}):
            self.assertEqual(bot_shield.robots_text(), "User-agent: *\nDisallow: /\n")
        with patch.dict(frappe.local.conf, {"egid_public_indexing": 1}):
            text = bot_shield.robots_text()
            self.assertIn("Disallow: /api/", text)
            self.assertIn("User-agent: GPTBot", text)
            self.assertIn("/sitemap.xml", text)

    def test_assistant_has_a_daily_limit(self):
        with patch.dict(frappe.local.conf, {"egid_assistant_daily_limit": 2}), patch.object(frappe.utils, "nowdate", return_value=self.address):
            self.assertEqual([assistant._daily_questions_used({"name": "A", "daily_limit": 0}) for _index in range(3)], [False, False, True])
