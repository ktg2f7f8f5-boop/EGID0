"""Desk staff see colleagues, and only the customer accounts their role works with."""
import frappe
from frappe.tests.utils import FrappeTestCase


class TestUserDirectoryPermissions(FrappeTestCase):
    def setUp(self):
        frappe.set_user("Administrator")
        self.client = self._user("egid-dir-client@example.test", "EGID Client", "Website User")
        self.inquirer = self._user("egid-dir-inquirer@example.test", "EGID Client", "Website User")
        self.expert = self._user("egid-dir-expert@example.test", "EGID Expert", "Website User")
        self.colleague = self._user("egid-dir-staff@example.test", "EGID Finance Officer", "System User")
        if not frappe.db.exists("EGID Asset Inquiry", "EGID-DIR-TEST"):
            inquiry = frappe.new_doc("EGID Asset Inquiry")
            inquiry.name = "EGID-DIR-TEST"
            inquiry.requested_by = self.inquirer
            inquiry.db_insert()
        self.people = {self.client, self.inquirer, self.expert, self.colleague}

    def tearDown(self):
        frappe.set_user("Administrator")

    def _user(self, email, *roles):
        *names, user_type = roles
        if not frappe.db.exists("User", email):
            frappe.get_doc({
                "doctype": "User", "email": email, "first_name": "Directory Test",
                "user_type": user_type, "send_welcome_email": 0,
                "roles": [{"role": name} for name in names],
            }).insert(ignore_permissions=True)
        return email

    def _visible_to(self, *roles):
        actor = self._user(f"egid-dir-{frappe.scrub('-'.join(roles))}@example.test", *roles, "System User")
        frappe.set_user(actor)
        listed = set(frappe.get_list("User", pluck="name", limit_page_length=0))
        self.assertIn(actor, listed)
        return self.people & listed

    def test_roles_without_customer_forms_see_colleagues_only(self):
        for role in ("EGID Finance Officer", "EGID Read Only Auditor", "EGID AI Operations Manager"):
            with self.subTest(role=role):
                self.assertEqual(self._visible_to(role), {self.colleague})
                frappe.set_user("Administrator")

    def test_owner_and_project_manager_also_see_experts(self):
        for role in ("EGID Owner", "EGID Project Manager"):
            with self.subTest(role=role):
                self.assertEqual(self._visible_to(role), {self.colleague, self.expert})
                frappe.set_user("Administrator")

    def test_broker_sees_only_customers_with_an_inquiry(self):
        self.assertEqual(self._visible_to("EGID Brokerage Officer"), {self.colleague, self.inquirer})

    def test_verification_officer_can_pick_portal_accounts(self):
        self.assertEqual(self._visible_to("EGID Verification Officer"), self.people)

    def test_conflicted_identity_gets_no_customer_accounts(self):
        visible = self._visible_to("EGID Brokerage Officer", "EGID Verification Officer")
        self.assertEqual(visible, {self.colleague})

    def test_system_manager_keeps_account_administration(self):
        self.assertEqual(self._visible_to("System Manager"), self.people)

    def test_known_customer_address_cannot_be_confirmed_by_filter(self):
        self._visible_to("EGID Read Only Auditor")
        self.assertFalse(frappe.get_list("User", filters={"email": self.client}))
