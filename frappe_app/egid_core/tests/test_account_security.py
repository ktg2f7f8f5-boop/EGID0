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
        # Frappe commits when it creates an authenticator secret; nothing from these tests may stay on the site.
        commit = patch.object(frappe.db, "commit")
        commit.start()
        self.addCleanup(commit.stop)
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
            api.send_phone_code(self.phone, frappe.generate_hash())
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

    def test_the_same_job_sends_its_code_once(self):
        self._user("EGID Client", mobile_no=self.phone)
        self._sms()
        ticket = frappe.generate_hash()
        with patch(SEND) as sent:
            for _again in range(3):
                api.send_phone_code(self.phone, ticket)
            self.assertEqual(sent.call_count, 1)
            api.send_phone_code(self.phone, frappe.generate_hash())
            self.assertEqual(sent.call_count, 2)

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
        tickets = [call.call_args.kwargs.pop("ticket") for call in (queued, again)]
        self.assertEqual(queued.call_args, again.call_args)
        self.assertNotEqual(*tickets)  # each request has its own, and nothing in it tells the two apart
        self.assertEqual(*map(len, tickets))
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

    def _staff(self):
        user = self._user("EGID Finance Officer", "System User").name
        frappe.set_user(self._user("EGID Owner", "System User").name)
        with patch.object(api, "_email_ready", return_value=True):
            api.set_two_step(1)
        frappe.set_user("Administrator")
        return user

    def _password_step(self, user):
        """What Frappe keeps between a correct password and the authenticator code."""
        tmp_id = frappe.generate_hash(length=8)
        frappe.cache.set_value(tmp_id + "_usr", user, expires_in_sec=60)
        self.addCleanup(frappe.cache.delete_value, tmp_id + "_usr")
        self.addCleanup(frappe.cache.delete_value, f"egid:recovery-code-tries:{user}")
        return tmp_id

    def test_a_recovery_code_works_once_and_only_after_the_password(self):
        from frappe.twofactor import get_default, get_otpsecret_for_, set_default

        user = self._staff()
        frappe.set_user(user)
        first = api.create_recovery_codes()["codes"]
        codes = api.create_recovery_codes()["codes"]
        self.assertEqual(len(set(codes)), 8)
        self.assertNotIn(codes[0].replace("-", ""), get_default(user + "_recovery"))
        old_secret = get_otpsecret_for_(user)
        set_default(user + "_otplogin", 1)
        frappe.set_user("Guest")
        for tmp_id, code in (("", codes[0]), ("missing", codes[0]), (self._password_step(user), first[0])):
            self.assertRaises(frappe.ValidationError, api.use_recovery_code, tmp_id, code)
        step = self._password_step(user)
        self.assertEqual(api.use_recovery_code(step, codes[0])["left"], 7)
        self.assertEqual(frappe.session.user, "Guest")
        self.assertIsNone(get_default(user + "_otplogin"))
        self.assertNotEqual(get_otpsecret_for_(user), old_secret)
        self.assertRaises(frappe.ValidationError, api.use_recovery_code, step, codes[1])
        self.assertRaises(frappe.ValidationError, api.use_recovery_code, self._password_step(user), codes[0])

    def test_two_requests_at_once_cannot_both_use_a_code(self):
        from frappe import twofactor

        user = self._staff()
        frappe.set_user(user)
        code = api.create_recovery_codes()["codes"][0]
        stale = twofactor.get_default(user + "_recovery")
        first, second = self._password_step(user), self._password_step(user)
        api.use_recovery_code(first, code)
        with patch.object(twofactor, "get_default", return_value=stale):
            self.assertRaises(frappe.ValidationError, api.use_recovery_code, second, code)

    def test_guessing_recovery_codes_stops(self):
        user = self._staff()
        frappe.set_user(user)
        codes = api.create_recovery_codes()["codes"]
        step = self._password_step(user)
        for _try in range(api.MAX_TRIES):
            self.assertRaises(frappe.ValidationError, api.use_recovery_code, step, "0000")
        self.assertRaises(frappe.ValidationError, api.use_recovery_code, step, codes[0])

    def test_another_authorized_person_resets_a_lost_authenticator(self):
        from frappe.twofactor import get_default

        user = self._staff()
        client, owner = self._user("EGID Client").name, self._user("EGID Owner", "System User").name
        frappe.set_user(user)
        api.create_recovery_codes()
        self.assertRaises(frappe.PermissionError, api.reset_staff_authenticator, owner, "Mine")
        frappe.set_user(client)
        self.assertRaises(frappe.PermissionError, api.create_recovery_codes)
        frappe.set_user(owner)
        self.assertRaises(frappe.PermissionError, api.reset_staff_authenticator, owner, "Mine")
        for account, reason in ((user, " "), (client, "Lost"), ("Administrator", "Lost")):
            self.assertRaises(frappe.ValidationError, api.reset_staff_authenticator, account, reason)
        api.reset_staff_authenticator(user, "Lost phone, identity checked by call")
        self.assertIsNone(get_default(user + "_recovery"))
        frappe.set_user("Administrator")
        self.assertTrue(frappe.db.exists("Comment", {"reference_doctype": "User", "reference_name": user, "content": ["like", f"%{owner}%"]}))
        entry = frappe.get_last_doc("EGID Governance Log", {"record_type": "User", "record_name": user})
        self.assertEqual((entry.user, entry.reason_recorded), (owner, 1))
        self.assertIn("Reset by another person", entry.changes)
