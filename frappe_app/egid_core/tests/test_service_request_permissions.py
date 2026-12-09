from unittest.mock import patch

import frappe
from frappe.tests.utils import FrappeTestCase

from egid_core.permissions import (
    INTERNAL_ROLES,
    service_request_has_permission,
    service_request_query,
)


class TestServiceRequestPermissions(FrappeTestCase):
    def test_customer_can_read_only_owned_request(self):
        customer = "customer.one@example.invalid"
        own_request = frappe._dict(owner=customer)
        another_request = frappe._dict(owner="customer.two@example.invalid")

        with patch("frappe.get_roles", return_value=["EGID Customer"]):
            self.assertTrue(
                service_request_has_permission(own_request, customer, "read")
            )
            self.assertFalse(
                service_request_has_permission(another_request, customer, "read")
            )

    def test_frappe_ptype_keyword_is_honored_by_permission_hook(self):
        customer = "customer.one@example.invalid"
        own_request = frappe._dict(owner=customer)

        with patch("frappe.get_roles", return_value=["EGID Customer"]):
            self.assertTrue(
                service_request_has_permission(
                    own_request, user=customer, ptype="read"
                )
            )
            self.assertFalse(
                service_request_has_permission(
                    own_request, user=customer, ptype="write"
                )
            )

    def test_customer_cannot_write_or_delete_requests(self):
        customer = "customer.one@example.invalid"
        own_request = frappe._dict(owner=customer)

        with patch("frappe.get_roles", return_value=["EGID Customer"]):
            self.assertFalse(
                service_request_has_permission(own_request, customer, "write")
            )
            self.assertFalse(
                service_request_has_permission(own_request, customer, "delete")
            )

    def test_customer_list_query_is_scoped_to_session_user(self):
        customer = "customer.one@example.invalid"

        with patch("frappe.get_roles", return_value=["EGID Customer"]):
            condition = service_request_query(customer)

        self.assertEqual(
            condition,
            f"`tabService Request`.owner = {frappe.db.escape(customer)}",
        )

    def test_customer_identity_is_escaped_in_query_condition(self):
        # A malicious-looking identity must remain a quoted value, not SQL.
        user = "customer' OR 1=1 --@example.invalid"

        with patch("frappe.get_roles", return_value=["EGID Customer"]):
            condition = service_request_query(user)

        self.assertEqual(
            condition,
            f"`tabService Request`.owner = {frappe.db.escape(user)}",
        )
        self.assertNotEqual(
            condition,
            f"`tabService Request`.owner = '{user}'",
        )

    def test_guest_cannot_list_or_read_customer_requests(self):
        guest_request = frappe._dict(owner="customer.one@example.invalid")

        with patch("frappe.get_roles", return_value=["EGID Customer"]):
            self.assertEqual(service_request_query("Guest"), "1=0")
            self.assertFalse(
                service_request_has_permission(guest_request, "Guest", "read")
            )

    def test_non_operations_internal_roles_cannot_enumerate_customer_requests(self):
        request = frappe._dict(owner="customer.one@example.invalid")

        for role in INTERNAL_ROLES - {"EGID Operations"}:
            with self.subTest(role=role):
                with patch("frappe.get_roles", return_value=[role]):
                    self.assertEqual(service_request_query("staff@example.invalid"), "1=0")
                    self.assertFalse(
                        service_request_has_permission(
                            request, "staff@example.invalid", "read"
                        )
                    )

    def test_operations_role_retains_global_request_read_access(self):
        request = frappe._dict(owner="customer.one@example.invalid")
        with patch("frappe.get_roles", return_value=["EGID Operations"]):
            self.assertEqual(service_request_query("ops@example.invalid"), "")
            self.assertTrue(
                service_request_has_permission(request, "ops@example.invalid", "read")
            )

    def test_system_manager_retains_full_read_access(self):
        request = frappe._dict(owner="customer.one@example.invalid")

        with patch("frappe.get_roles", return_value=["System Manager"]):
            self.assertEqual(service_request_query("admin@example.invalid"), "")
            self.assertTrue(
                service_request_has_permission(
                    request, "admin@example.invalid", "read"
                )
            )
