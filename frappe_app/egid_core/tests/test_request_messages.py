from unittest.mock import patch

import frappe
from frappe.tests.utils import FrappeTestCase

from egid_core.api.v1 import messages, notices, requests, requirements
from egid_core.tests.owners import one_owner


class TestRequestMessages(FrappeTestCase):
    def setUp(self):
        self.addCleanup(frappe.set_user, "Administrator")
        frappe.set_user("Administrator")
        for name, role in (("client", "EGID Client"), ("other", "EGID Client"), ("manager", "EGID Project Manager"),
                           ("second", "EGID Project Manager"), ("verifier", "EGID Verification Officer"),
                           ("owner", "EGID Owner"), ("finance", "EGID Finance Officer")):
            setattr(self, name, self._user(role))
        doc = frappe.new_doc("EGID Service Request")
        doc.update({"request_type": "Service Request", "subject": "Demo", "contact_name": "Demo", "requested_by": self.client,
                    "contact_email": "demo@example.test", "status": "Received"})
        doc.name = "SR-" + frappe.generate_hash(length=8)
        doc.db_insert()
        self.request = doc.name

    def _user(self, role):
        user = frappe.get_doc({
            "doctype": "User", "email": f"msg-{frappe.generate_hash(length=10)}@example.test", "first_name": "Msg",
            "user_type": "Website User" if role == "EGID Client" else "System User", "send_welcome_email": 0,
            "enabled": 1, "roles": [{"role": role}],
        })
        before, frappe.flags.in_import = frappe.flags.in_import, True
        try:
            user.insert(ignore_permissions=True)
        finally:
            frappe.flags.in_import = before
        return user.name

    def _as(self, user, call, *args, **kwargs):
        frappe.set_user(user)
        return call(*args, **kwargs)

    def _denied(self, user, call, *args, **kwargs):
        frappe.set_user(user)
        with self.assertRaises(frappe.PermissionError):
            call(*args, **kwargs)

    def _bodies(self):
        return [row["body"] for row in self._as(self.client, messages.get_messages, self.request)["messages"]]

    def test_reply_reaches_the_client_only_after_two_other_people_agree(self):
        reply = self._as(self.manager, messages.write_reply, self.request, "Official text")["name"]
        self._as(self.manager, messages.submit_reply, reply)
        self._denied(self.manager, messages.review_reply, reply, "Approved")
        self._denied(self.owner, messages.review_reply, reply, "Approved")
        self.assertEqual(self._bodies(), [])
        frappe.set_user(self.owner)
        self.assertRaises(frappe.ValidationError, messages.approve_reply, reply, "Approved")
        self._as(self.verifier, messages.review_reply, reply, "Approved")
        self._denied(self.manager, messages.approve_reply, reply, "Approved")
        self._denied(self.finance, messages.approve_reply, reply, "Approved")
        self.assertEqual(self._bodies(), [])
        self._as(self.second, messages.approve_reply, reply, "Approved")
        self.assertEqual(self._bodies(), ["Official text"])
        frappe.set_user(self.manager)
        self.assertRaises(frappe.ValidationError, messages.withdraw_reply, reply, "Late")

    def test_rejected_reply_needs_a_reason_and_a_new_review(self):
        reply = self._as(self.manager, messages.write_reply, self.request, "First")["name"]
        self._as(self.manager, messages.submit_reply, reply)
        frappe.set_user(self.verifier)
        self.assertRaises(frappe.ValidationError, messages.review_reply, reply, "Rejected")
        messages.review_reply(reply, "Rejected", "Wrong date")
        self._denied(self.second, messages.write_reply, self.request, "Hijack", name=reply)
        self._as(self.manager, messages.write_reply, self.request, "Corrected", name=reply)
        self.assertIsNone(frappe.db.get_value("EGID Request Message", reply, "reviewed_by"))
        frappe.set_user(self.owner)
        self.assertRaises(frappe.ValidationError, messages.approve_reply, reply, "Approved")

    def test_a_client_reaches_only_own_requests(self):
        sent = self._as(self.client, messages.send_message, self.request, "Hello")["name"]
        self.assertEqual(self._bodies(), ["Hello"])
        for user in (self.other, self.manager):
            self._denied(user, messages.get_messages, self.request)
            self._denied(user, messages.send_message, self.request, "Not mine")
        self._denied(self.client, messages.write_reply, self.request, "Fake reply")
        self._denied(self.client, messages.mark_read, sent)
        self.assertFalse(frappe.has_permission("EGID Request Message", "read", sent, user=self.client))
        self.assertFalse(frappe.has_permission("EGID Request Message", "read", sent, user=self.finance))
        self.assertTrue(frappe.has_permission("EGID Request Message", "read", sent, user=self.manager))
        self._as(self.manager, messages.mark_read, sent)

    def test_messages_cannot_be_edited_or_deleted_directly(self):
        sent = self._as(self.client, messages.send_message, self.request, "Hello")["name"]
        frappe.set_user("Administrator")
        doc = frappe.get_doc("EGID Request Message", sent)
        doc.body = "Changed"
        self.assertRaises(frappe.PermissionError, doc.save)
        self.assertRaises(frappe.PermissionError, frappe.delete_doc, "EGID Request Message", sent)

    def test_closed_request_and_empty_message_are_refused(self):
        frappe.set_user(self.client)
        self.assertRaises(frappe.ValidationError, messages.send_message, self.request, "  ")
        frappe.db.set_value("EGID Service Request", self.request, "status", "Closed")
        self.assertRaises(frappe.ValidationError, messages.send_message, self.request, "Hello")

    def test_requirement_is_private_to_its_client_and_staff(self):
        frappe.set_user(self.client)
        name = requirements.save_my_requirement({"asset_type": "Factory", "first_city": "Badr City", "maximum_budget": "5000000"})["name"]
        self.assertEqual(requirements.save_my_requirement({"asset_type": "Warehouse", "first_city": "بدر"})["name"], name)
        saved = requirements.get_my_requirement()
        self.assertEqual((saved.asset_type, saved.first_city, saved.maximum_budget), ("Warehouse", "بدر", 0))
        self.assertRaises(frappe.ValidationError, requirements.save_my_requirement, {"first_city": "بدر", "second_city": "Badr City"})
        self.assertRaises(frappe.ValidationError, requirements.save_my_requirement, {"asset_type": "Castle"})
        self.assertEqual(self._as(self.other, requirements.get_my_requirement), {})
        self._denied(self.manager, requirements.save_my_requirement, {})
        self.assertTrue(frappe.has_permission("EGID Client Requirement", "read", name, user=self.manager))
        for user in (self.other, self.finance, self.verifier):
            self.assertFalse(frappe.has_permission("EGID Client Requirement", "read", name, user=user))

    def _notices(self, user):
        return self._as(user, notices.get_my_notices)

    def test_each_step_tells_only_the_person_who_acts_next(self):
        frappe.set_user("Administrator")
        role_only = self._user("EGID Owner")
        one_owner(self, self.owner)
        self._as(self.client, messages.send_message, self.request, "SECRET-TEXT")
        self.assertEqual(self._notices(self.manager)["unread"], 1)
        self.assertEqual(self._notices(self.finance)["unread"], 0)
        reply = self._as(self.manager, messages.write_reply, self.request, "SECRET-TEXT")["name"]
        self._as(self.manager, messages.submit_reply, reply)
        self.assertEqual(self._notices(self.verifier)["unread"], 1)
        self._as(self.verifier, messages.review_reply, reply, "Approved")
        self.assertEqual(self._notices(self.owner)["unread"], 1)
        self.assertFalse(frappe.db.exists("Notification Log", {"for_user": role_only}))
        self.assertEqual(self._notices(self.manager)["unread"], 1)
        self.assertEqual(self._notices(self.client)["unread"], 0)
        self._as(self.owner, messages.approve_reply, reply, "Approved")
        mine = self._notices(self.client)
        self.assertEqual((mine["unread"], len(mine["items"])), (1, 1))
        self.assertIn(self.request, mine["items"][0]["title"])
        self.assertEqual(self._notices(self.other)["items"], [])
        frappe.set_user("Administrator")
        texts = frappe.get_all("Notification Log", {"document_type": "EGID Request Message"}, ["title", "subject", "description"])
        self.assertNotIn("SECRET-TEXT", str(texts))
        self._as(self.client, notices.mark_all_read)
        self.assertEqual(self._notices(self.client)["unread"], 0)
        self.assertEqual(self._notices(self.verifier)["unread"], 1)

    def test_visitor_has_no_notices(self):
        self._denied("Guest", notices.get_my_notices)
        self._denied("Guest", notices.mark_all_read)

    def test_a_failed_notice_does_not_cancel_the_message(self):
        with patch("egid_core.notices._", side_effect=RuntimeError("broken")):
            sent = self._as(self.client, messages.send_message, self.request, "Hello")["name"]
        self.assertTrue(frappe.db.exists("EGID Request Message", sent))
        self.assertEqual(self._notices(self.manager)["unread"], 0)

    def test_client_is_told_a_new_request_arrived_and_when_it_moves(self):
        frappe.set_user(self.client)
        name = requests.create_service_request("Service Request", "Demo", "Demo", contact_email="demo@example.test",
                                               contact_data_consent=1)["name"]
        self.assertEqual(self._notices(self.client)["unread"], 1)
        self.assertEqual(self._notices(self.manager)["unread"], 1)
        frappe.set_user(self.manager)
        requests.transition_service_request(name, "Under Review")
        self.assertEqual(self._notices(self.client)["unread"], 2)
