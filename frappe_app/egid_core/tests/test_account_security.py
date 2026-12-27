"""Recovery by phone for customers only, one form for phones, and two-step sign-in for staff."""
import secrets
from unittest.mock import patch

import frappe
from frappe.tests.utils import FrappeTestCase

from egid_core.account_phone import normalize_phone
from egid_core.api.v1 import account_security as api

SEND = "frappe.core.doctype.sms_settings.sms_settings.send_request"


class TestAccountSecurity(FrappeTestCase):
    def setUp(self):
        self.addCleanup(frappe.set_user, "Administrator")
        frappe.set_user("Administrator")
        self.phone = f"010{secrets.randbelow(10**8):08d}"
        self.addCleanup(frappe.cache.delete_value, api._code_key(self.phone))

    def _user(self, role, user_type="Website User", **values):
        return frappe.get_doc({
            "doctype": "User", "email": f"security-{frappe.generate_hash(length=10)}@example.test", "first_name": "Security",
            "user_type": user_type, "send_welcome_email": 0, "roles": [{"role": role}], **values}).insert(ignore_permissions=True)

    def _sms(self):
        settings = frappe.get_doc("SMS Settings")
        settings.update({"sms_gateway_url": "https://sms.example.test", "message_parameter": "text", "receiver_parameter": "to"})
        settings.save()

    def _code(self):
        with patch(SEND) as sent:
            api.send_phone_code(self.phone)
        return sent.call_args.args[1]["text"].split(": ", 1)[1][:6] if sent.called else None

    def test_every_way_to_write_a_phone_gives_one_form(self):
        for text in ("01012345678", "+20 101 234 5678", "0020-1012345678", "201012345678", "٠١٠١٢٣٤٥٦٧٨", "1012345678"):
            self.assertEqual(normalize_phone(text), "01012345678")
        self.assertEqual(normalize_phone("00966501234567"), "+966501234567")
        for text in ("", None, "abc", "0123", "01912345678"):
            self.assertIsNone(normalize_phone(text))
        self.assertEqual(self._user("EGID Client", mobile_no="+20" + self.phone[1:]).mobile_no, self.phone)

    def test_a_correct_code_opens_the_new_password_page_once(self):
        user = self._user("EGID Client", mobile_no=self.phone)
        self._sms()
        code = self._code()
        frappe.set_user("Guest")
        wrong = "000000" if code != "000000" else "111111"
        self.assertRaises(frappe.ValidationError, api.confirm_phone_code, self.phone, wrong)
        link = api.confirm_phone_code("+20" + self.phone[1:], code)["link"]
        self.assertTrue(link.startswith("/update-password?key="))
        self.assertEqual(frappe.db.get_value("User", user.name, "reset_password_key"), frappe.utils.sha256_hash(link.split("key=")[1]))
        self.assertRaises(frappe.ValidationError, api.confirm_phone_code, self.phone, code)

    def test_guessing_stops_the_code(self):
        self._user("EGID Client", mobile_no=self.phone)
        self._sms()
        code = self._code()
        wrong = "000000" if code != "000000" else "111111"
        for _attempt in range(api.MAX_TRIES):
            self.assertRaises(frappe.ValidationError, api.confirm_phone_code, self.phone, wrong)
        self.assertRaises(frappe.ValidationError, api.confirm_phone_code, self.phone, code)

    def test_staff_disabled_and_unknown_accounts_get_no_code_and_the_same_answer(self):
        self._sms()
        with patch.object(frappe, "enqueue") as queued:
            unknown = api.request_phone_code(self.phone)
        self.assertIsNone(self._code())
        user = self._user("EGID Project Manager", "System User", mobile_no=self.phone)
        self.assertIsNone(self._code())
        user.mobile_no = None
        user.save()
        client = self._user("EGID Client", mobile_no=self.phone, enabled=0)
        self.assertIsNone(self._code())
        client.enabled = 1
        client.save()
        with patch.object(frappe, "enqueue") as again:
            self.assertEqual(api.request_phone_code(self.phone), unknown)
        self.assertEqual(queued.call_args, again.call_args)
        with patch.object(frappe, "enqueue") as limited:
            for _attempt in range(3):
                api.request_phone_code(self.phone)
        self.assertEqual(limited.call_count, 1)

    def test_without_an_sms_company_it_says_so(self):
        frappe.db.set_single_value("SMS Settings", "sms_gateway_url", None)
        self.assertFalse(api.get_recovery_options()["phone"])
        with self.assertRaisesRegex(frappe.ValidationError, "not active yet|غير مفعّلة"):
            api.request_phone_code(self.phone)

    def test_two_step_needs_email_and_covers_staff_only(self):
        for role, user_type in (("EGID Client", "Website User"), ("EGID Finance Officer", "System User")):
            frappe.set_user(self._user(role, user_type).name)
            self.assertRaises(frappe.PermissionError, api.set_two_step, 1)
            self.assertRaises(frappe.PermissionError, api.get_security_status)
            frappe.set_user("Administrator")
        frappe.set_user(self._user("EGID Owner", "System User").name)
        with patch.object(api, "_email_ready", return_value=False):
            self.assertRaises(frappe.ValidationError, api.set_two_step, 1)
        from frappe.twofactor import two_factor_is_enabled

        with patch.object(api, "_email_ready", return_value=True):
            self.assertTrue(api.set_two_step(1)["two_step"])
        frappe.set_user("Administrator")
        self.assertTrue(two_factor_is_enabled(self._user("EGID Finance Officer", "System User").name))
        self.assertFalse(two_factor_is_enabled(self._user("EGID Client").name))
