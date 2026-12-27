"""Several employees of one client company, each with their own approved access."""
import frappe
from frappe.tests.utils import FrappeTestCase
from frappe.utils import add_days, nowdate

from egid_core.api.v1 import messages, projects, requests, shared_access

MEMBER = "EGID Company Member"


class TestCompanyMembers(FrappeTestCase):
    def setUp(self):
        self.addCleanup(frappe.set_user, "Administrator")
        frappe.set_user("Administrator")
        self.manager, self.owner = self._user("EGID Project Manager"), self._user("EGID Owner")
        self.buyer, self.engineer, self.director = (self._user("EGID Client", "Website User") for _ in range(3))
        frappe.set_user(self.buyer)
        self.request = requests.create_service_request(request_type="Service Request", subject="Synthetic company", contact_name="Private name",
                                                       contact_email=self.buyer, contact_data_consent=1)["name"]
        frappe.set_user(self.manager)
        self.company = frappe.get_doc({"doctype": "EGID Client Company", "company_name": f"Synthetic {frappe.generate_hash(length=6)}"}).insert().name

    def _user(self, role, user_type="System User"):
        return frappe.get_doc({
            "doctype": "User", "email": f"member-{frappe.generate_hash(length=10)}@example.test", "first_name": "Member",
            "user_type": user_type, "send_welcome_email": 0, "roles": [{"role": role}]}).insert(ignore_permissions=True).name

    def _member(self, account, approve=True, **values):
        frappe.set_user(self.manager)
        name = frappe.get_doc({"doctype": MEMBER, "company": self.company, "account": account, "access_level": "View Only", "reason": "Employee", **values}).insert().name
        if approve:
            shared_access.manager_approve(name, 1, 1, doctype=MEMBER)
            frappe.set_user(self.owner)
            shared_access.owner_decide(name, "Approved", conditions_confirmed=1, doctype=MEMBER)
        return name

    def _seen(self, user):
        frappe.set_user(user)
        return projects.get_my_egid_portal_overview()["shared"]["requests"]

    def test_employees_see_the_company_records_by_their_level(self):
        self._member(self.buyer)
        self._member(self.engineer)
        self._member(self.director, access_level="View and Reply", view_fees=1)
        frappe.db.set_value("EGID Service Request", self.request, {
            "consultation_fee_amount": 700, "finance_review_status": "Approved", "owner_approval_status": "Approved"})
        plain, full = self._seen(self.engineer)[0], self._seen(self.director)[0]
        self.assertEqual((plain.name, plain.can_message, plain.financial_summary), (self.request, False, None))
        self.assertEqual((full.can_message, full.financial_summary["fee_amount"]), (True, 700))
        self.assertNotIn("Private name", frappe.as_json(full))
        messages.send_message(self.request, "From the director")
        self.assertEqual(messages.get_messages(self.request)["messages"][0]["body"], "From the director")
        frappe.set_user(self.engineer)
        self.assertRaises(frappe.PermissionError, messages.get_messages, self.request)
        self.assertRaises(frappe.PermissionError, messages.send_message, self.request, "No")
        self.assertRaises(frappe.PermissionError, requests.cancel_service_request, self.request)

    def test_nothing_is_shared_before_both_approvals_or_after_an_end(self):
        self._member(self.buyer)
        waiting = self._member(self.engineer, approve=False)
        self.assertEqual(self._seen(self.engineer), [])
        frappe.set_user(self.manager)
        shared_access.manager_approve(waiting, 1, 1, doctype=MEMBER)
        self.assertEqual(self._seen(self.engineer), [])
        frappe.set_user(self.owner)
        shared_access.owner_decide(waiting, "Approved", conditions_confirmed=1, doctype=MEMBER)
        self.assertTrue(self._seen(self.engineer))
        frappe.db.set_value(MEMBER, waiting, "expires_on", add_days(nowdate(), -1))
        self.assertEqual(self._seen(self.engineer), [])
        frappe.db.set_value(MEMBER, waiting, "expires_on", None)
        frappe.set_user(self.manager)
        company = frappe.get_doc("EGID Client Company", self.company)
        company.status = "Suspended"
        company.save()
        self.assertEqual(self._seen(self.engineer), [])
        frappe.set_user(self.manager)
        company.reload()
        company.status = "Active"
        company.save()
        shared_access.revoke(waiting, "Left the company", doctype=MEMBER)
        self.assertEqual(self._seen(self.engineer), [])

    def test_another_company_and_direct_edits_are_refused(self):
        self._member(self.buyer)
        name = self._member(self.engineer, approve=False)
        self.assertRaises(frappe.ValidationError, self._member, self.engineer)
        self.assertRaises(frappe.ValidationError, self._member, self.manager)
        doc = frappe.get_doc(MEMBER, name)
        doc.status = "Active"
        self.assertRaises(frappe.PermissionError, doc.save)
        self.assertRaises(frappe.PermissionError, shared_access.revoke, name, "x", doctype="User")
        frappe.set_user(self.director)
        self.assertRaises(frappe.PermissionError, shared_access.manager_approve, name, 1, 1, doctype=MEMBER)
        self.assertEqual(self._seen(self.director), [])
