import json
from unittest.mock import patch

import frappe
from frappe.tests.utils import FrappeTestCase
from werkzeug.test import EnvironBuilder
from werkzeug.wrappers import Request, Response

from egid_core import http_headers, seo


def _headers(path):
    response = Response()
    http_headers.apply(response=response, request=Request(EnvironBuilder(path=path).get_environ()))
    return response.headers


class TestPublicPages(FrappeTestCase):
    def test_every_response_carries_the_protection_headers(self):
        headers = _headers("/")
        self.assertEqual(headers["X-Content-Type-Options"], "nosniff")
        self.assertEqual(headers["X-Frame-Options"], "SAMEORIGIN")
        self.assertIn("frame-ancestors 'self'", headers["Content-Security-Policy"])
        self.assertIn("Referrer-Policy", headers)

    def test_search_engines_are_refused_until_launch(self):
        with patch.dict(frappe.local.conf, {"egid_public_indexing": 0}):
            self.assertEqual(seo.homepage("ar")["robots"], "noindex, nofollow")
            self.assertEqual(seo.sitemap_entries(), [])
            self.assertEqual(_headers("/")["X-Robots-Tag"], "noindex, nofollow")

    def test_launch_opens_only_public_pages(self):
        with patch.dict(frappe.local.conf, {"egid_public_indexing": 1}):
            page = seo.homepage("en")
            self.assertEqual(page["robots"], "index, follow")
            self.assertTrue(page["canonical"].endswith("/?_lang=en"))
            self.assertNotIn("X-Robots-Tag", _headers("/"))
            for private in ("/egid-portal", "/login", "/desk", "/api/method/ping"):
                self.assertEqual(_headers(private)["X-Robots-Tag"], "noindex, nofollow")

    def test_only_published_indexed_services_reach_search_engines(self):
        name = frappe.db.get_value("EGID Service Catalog Item", {"service_code": "legal_contracts"})
        self.assertTrue(name)
        values = {"publication_status": "Draft", "indexing_status": "Noindex", "availability_status": "متاحة"}
        frappe.db.set_value("EGID Service Catalog Item", name, values)
        self.assertIsNone(seo.published_service("legal_contracts"))
        frappe.db.set_value("EGID Service Catalog Item", name, "publication_status", "Published")
        service = seo.published_service("legal_contracts")
        with patch.dict(frappe.local.conf, {"egid_public_indexing": 1}):
            self.assertEqual(seo.service_page(service, "ar")["robots"], "noindex, nofollow")
            self.assertFalse([url for url, _modified in seo.sitemap_entries() if "legal_contracts" in url])
            frappe.db.set_value("EGID Service Catalog Item", name, "indexing_status", "Index")
            self.assertTrue([url for url, _modified in seo.sitemap_entries() if "legal_contracts" in url])

    def test_structured_data_is_plain_json(self):
        self.assertEqual(json.loads(json.dumps(seo.homepage("ar")["structured_data"]))["@type"], "Organization")

    def test_one_account_cannot_flood_the_staff_queues(self):
        from egid_core.security import limit_submissions

        action = "test-" + frappe.generate_hash(length=8)
        with patch.object(frappe.local, "request", Request(EnvironBuilder().get_environ()), create=True):
            for _attempt in range(3):
                limit_submissions(action, limit=3)
            with self.assertRaises(frappe.RateLimitExceededError):
                limit_submissions(action, limit=3)
