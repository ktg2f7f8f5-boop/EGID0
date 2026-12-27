"""Colleagues see each other's records only after the manager and then the owner approve."""
import frappe
from frappe.tests.utils import FrappeTestCase
from frappe.utils import add_days, nowdate

from egid_core.api.v1 import projects, requests, shared_access as api


class TestSharedAccess(FrappeTestCase):
    def setUp(self):
        self.addCleanup(frappe.set_user, "Administrator")
        frappe.set_user("Administrator")
        self.colleague, self.viewer = (self._user("EGID Client", "Website User") for _ in range(2))
        self.manager, self.owner = self._user("EGID Project Manager"), self._user("EGID Owner")
        frappe.set_user(self.colleague)
        self.request = requests.create_service_request(
            request_type="Service Request", subject="Synthetic shared", contact_name="Private name",
            contact_email=self.colleague, preferred_channel="Email", contact_data_consent=1)["name"]

    def _user(self, role, user_type="System User"):
        return frappe.get_doc({
            "doctype": "User", "email": f"share-{frappe.generate_hash(length=8)}@example.test", "first_name": "Share",
            "user_type": user_type, "send_welcome_email": 0, "roles": [{"role": role}],
        }).insert(ignore_permissions=True).name

    def _grant(self, **values):
        frappe.set_user(self.manager)
        return frappe.get_doc({"doctype": "EGID Shared Access", "company_name": "Synthetic", "reason": "Same team",
                               "records_account": self.colleague, "viewer_account": self.viewer, **values}).insert()

    def _activate(self, name):
        frappe.set_user(self.manager)
        api.manager_approve(name, 1, 1)
        frappe.set_user(self.owner)
        api.owner_decide(name, "Approved", conditions_confirmed=1)

    def _seen(self, user=None):
        frappe.set_user(user or self.viewer)
        return projects.get_my_egid_portal_overview()["shared"]["requests"]

    def test_both_approvals_are_needed_in_order(self):
        name = self._grant().name
        self.assertEqual(self._seen(), [])
        frappe.set_user(self.owner)
        self.assertRaises(frappe.ValidationError, api.owner_decide, name, "Approved")
        frappe.set_user(self.manager)
        for checks in ((0, 0), (1, 0), (0, 1)):
            self.assertRaises(frappe.ValidationError, api.manager_approve, name, *checks)
        api.manager_approve(name, 1, 1)
        self.assertRaises(frappe.PermissionError, api.owner_decide, name, "Approved", conditions_confirmed=1)
        self.assertEqual(self._seen(), [])
        frappe.set_user(self.owner)
        self.assertRaises(frappe.ValidationError, api.owner_decide, name, "Approved")
        api.owner_decide(name, "Approved", conditions_confirmed=1)
        rows = self._seen()
        self.assertEqual([row.name for row in rows], [self.request])
        self.assertEqual(set(rows[0]), {"name", "subject", "request_type", "status", "creation", "colleague", "can_message", "financial_summary"})
        self.assertEqual((rows[0].can_message, rows[0].financial_summary), (False, None))
        self.assertEqual(self._seen(self.colleague), [])
        frappe.set_user("Administrator")
        steps = frappe.get_all("EGID Governance Log", {"record_name": name, "action": "State changed"}, ["user", "changes"])
        self.assertEqual({row.user for row in steps}, {self.manager, self.owner})
        self.assertIn("records_owner_agreed", frappe.as_json(steps))
        self.assertIn("conditions_confirmed", frappe.as_json(steps))

    def test_access_is_a_summary_and_never_opens_the_record(self):
        self._activate(self._grant().name)
        frappe.set_user(self.viewer)
        for action in ("read", "write", "delete"):
            self.assertFalse(frappe.has_permission("EGID Service Request", action, doc=self.request))

    def test_revoking_rejecting_and_expiry_stop_access(self):
        grant = self._grant(expires_on=add_days(nowdate(), 1))
        self._activate(grant.name)
        self.assertTrue(self._seen())
        frappe.db.set_value("EGID Shared Access", grant.name, "expires_on", add_days(nowdate(), -1))
        self.assertEqual(self._seen(), [])
        frappe.db.set_value("EGID Shared Access", grant.name, "expires_on", None)
        self.assertTrue(self._seen())
        frappe.set_user(self.owner)
        self.assertRaises(frappe.ValidationError, api.revoke, grant.name, " ")
        api.revoke(grant.name, "Left the company")
        self.assertEqual(self._seen(), [])
        other = self._grant().name
        api.manager_approve(other, 1, 1)
        frappe.set_user(self.owner)
        api.owner_decide(other, "Rejected", "No need")
        self.assertEqual(self._seen(), [])

    def test_approvals_cannot_be_written_or_requested_by_customers(self):
        grant = self._grant(status="Active", owner_approved_by=self.owner)
        self.assertEqual((grant.status, grant.owner_approved_by), ("Draft", None))
        grant.status = "Active"
        self.assertRaises(frappe.PermissionError, grant.save)
        for user in (self.viewer, self.colleague, "Guest"):
            frappe.set_user(user)
            self.assertRaises(frappe.PermissionError, api.manager_approve, grant.name)
            self.assertRaises(frappe.PermissionError, api.owner_decide, grant.name, "Approved")
            self.assertRaises(frappe.PermissionError, api.revoke, grant.name, "x")
            self.assertFalse(frappe.has_permission("EGID Shared Access", "read", user=user))

    def test_only_two_different_customer_accounts_can_be_linked(self):
        self.assertRaises(frappe.ValidationError, self._grant, viewer_account=self.colleague)
        self.assertRaises(frappe.ValidationError, self._grant, viewer_account=self.owner)
        self.assertRaises(frappe.ValidationError, self._grant, viewer_account="nobody@example.test")
