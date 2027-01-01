"""The address of a visitor and the single use of a two-step code. L01 in tenant_acceptance.py signs in over real HTTP."""
from types import SimpleNamespace
from unittest.mock import patch

import frappe
from frappe.tests.utils import FrappeTestCase

from egid_core import sign_in_guard as guard


class TestSignInGuard(FrappeTestCase):
    def test_the_address_comes_from_our_proxy_and_not_from_the_visitor(self):
        for forwarded, hops, expected in (
            ("203.0.113.7", 1, "203.0.113.7"),
            ("1.1.1.1, 203.0.113.7", 1, "203.0.113.7"),
            ("1.1.1.1, 2.2.2.2, 203.0.113.7, 198.51.100.1", 2, "203.0.113.7"),
            ("1.1.1.1, 203.0.113.7", 0, "10.0.0.9"),
            ("1.1.1.1, not-an-address", 1, "10.0.0.9"),
            ("2001:db8::1", 1, "2001:db8::1"),
            ("", 1, "10.0.0.9"), (None, 1, "10.0.0.9"), (" , ", 1, "10.0.0.9"),
        ):
            self.assertEqual(guard.visitor_address(forwarded, "10.0.0.9", hops), expected, forwarded)

    def test_an_allowed_address_that_the_visitor_wrote_is_checked_again(self):
        request = SimpleNamespace(headers={"X-Forwarded-For": "10.1.1.1, 203.0.113.7"}, remote_addr="10.0.0.9")
        before = getattr(frappe.local, "request", None), frappe.local.request_ip
        try:
            frappe.local.request, frappe.local.request_ip = request, "10.1.1.1"
            with patch.object(frappe, "_dev_server", 0), patch("frappe.auth.validate_ip_address") as check:
                guard.set_visitor_address()
                self.assertEqual(frappe.local.request_ip, "203.0.113.7")
                check.assert_called_once_with(frappe.session.user)
                guard.set_visitor_address()
                check.assert_called_once()
        finally:
            frappe.local.request, frappe.local.request_ip = before

    def test_a_code_signs_in_once_for_each_account(self):
        one, two = (SimpleNamespace(user=f"{frappe.generate_hash(length=10)}@example.test") for _ in range(2))
        before = getattr(frappe.local, "request", None)
        try:
            frappe.local.request = SimpleNamespace()
            with patch.dict(frappe.local.form_dict, {"otp": "123456"}):
                guard.use_code_once(one)
                guard.use_code_once(two)
                self.assertRaises(frappe.AuthenticationError, guard.use_code_once, one)
            # The same digits in another script are the same code to Frappe.
            with patch.dict(frappe.local.form_dict, {"otp": "１２３４５６"}):
                self.assertRaises(frappe.AuthenticationError, guard.use_code_once, one)
            with patch.dict(frappe.local.form_dict, {"otp": None}):
                guard.use_code_once(one)
        finally:
            frappe.local.request = before
