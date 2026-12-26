"""Customers and the read-only auditor cannot add files through any Frappe route."""
import frappe
from frappe.tests.utils import FrappeTestCase


class TestExternalUploadDenied(FrappeTestCase):
    def tearDown(self):
        frappe.set_user("Administrator")

    def _user(self, email, role, user_type):
        if not frappe.db.exists("User", email):
            frappe.get_doc({
                "doctype": "User", "email": email, "first_name": "Upload Test",
                "user_type": user_type, "send_welcome_email": 0, "roles": [{"role": role}],
            }).insert(ignore_permissions=True)
        return email

    def _insert_file(self):
        return frappe.get_doc({
            "doctype": "File", "file_name": f"{frappe.generate_hash(length=8)}.txt",
            "content": "synthetic", "is_private": 1,
        }).insert(ignore_permissions=True)

    def test_customer_and_guest_uploads_are_denied(self):
        client = self._user("egid-upload-client@example.test", "EGID Client", "Website User")
        for user in (client, "Guest"):
            frappe.set_user(user)
            with self.assertRaises(frappe.PermissionError):
                self._insert_file()

    def test_internal_staff_can_still_attach_files(self):
        staff = self._user("egid-upload-staff@example.test", "EGID Project Manager", "System User")
        frappe.set_user(staff)
        self.assertTrue(self._insert_file().name)

    def test_read_only_auditor_upload_is_denied(self):
        auditor = self._user("egid-upload-auditor@example.test", "EGID Read Only Auditor", "System User")
        frappe.set_user(auditor)
        with self.assertRaises(frappe.PermissionError):
            self._insert_file()
