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

        self.assertIn(
            f"`tabService Request`.owner = {frappe.db.escape(customer)}",
            condition,
        )
        self.assertIn("tabOrganization Member", condition)

    def test_customer_identity_is_escaped_in_query_condition(self):
        # A malicious-looking identity must remain a quoted value, not SQL.
        user = "customer' OR 1=1 --@example.invalid"

        with patch("frappe.get_roles", return_value=["EGID Customer"]):
            condition = service_request_query(user)

        self.assertIn(
            f"`tabService Request`.owner = {frappe.db.escape(user)}",
            condition,
        )
        self.assertIn("tabOrganization Member", condition)
        self.assertNotIn(f"= '{user}'", condition)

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
                    condition = service_request_query("staff@example.invalid")
                    self.assertIn("tabOrganization Member", condition)
                    self.assertIn("staff@example.invalid", condition)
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


    def test_internal_staff_requires_matching_organization_membership(self):
        request = frappe._dict(owner="customer@example.invalid", organization_ref="EG-ORG-0001")
        with patch("frappe.get_roles", return_value=["EGID Finance"]), patch(
            "egid_core.permissions._has_organization_membership", return_value=False
        ):
            self.assertFalse(
                service_request_has_permission(request, "finance@example.invalid", "read")
            )
        with patch("frappe.get_roles", return_value=["EGID Finance"]), patch(
            "egid_core.permissions._has_organization_membership", return_value=True
        ):
            self.assertTrue(
                service_request_has_permission(request, "finance@example.invalid", "read")
            )

    def test_internal_staff_list_query_uses_organization_membership(self):
        with patch("frappe.get_roles", return_value=["EGID Finance"]):
            condition = service_request_query("finance@example.invalid")
        self.assertIn("organization_ref", condition)
        self.assertIn("tabOrganization Member", condition)
        self.assertIn("finance@example.invalid", condition)

    def test_customer_membership_does_not_replace_owner_scope_for_unlinked_requests(self):
        request = frappe._dict(owner="other@example.invalid", organization_ref=None)
        with patch("frappe.get_roles", return_value=["EGID Customer"]), patch(
            "egid_core.permissions._has_organization_membership", return_value=False
        ):
            self.assertFalse(
                service_request_has_permission(request, "customer@example.invalid", "read")
            )
