"""Server contract used by the EGID web interface."""
import frappe
from frappe.tests.utils import FrappeTestCase

from egid_core.api.v1 import bootstrap, requests

CLIENT = "egid-interface-client@example.test"
OTHER = "egid-interface-other@example.test"


class TestEGIDPortalInterface(FrappeTestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        for email in (CLIENT, OTHER):
            if not frappe.db.exists("User", email):
                frappe.get_doc({
                    "doctype": "User", "email": email, "first_name": "EGID Interface Test",
                    "user_type": "Website User", "send_welcome_email": 0,
                    "roles": [{"role": "EGID Client"}],
                }).insert(ignore_permissions=True)

    def tearDown(self):
        frappe.set_user("Administrator")

    def _submit(self, project_reference=None):
        return requests.create_service_request(
            request_type="Service Request", subject="Interface contract", contact_name="Test Client",
            contact_email=CLIENT, project_reference=project_reference, contact_data_consent=1,
        )

    def test_guest_context_has_no_session_token(self):
        frappe.set_user("Guest")
        context = bootstrap.get_context()
        self.assertIsNone(context["csrf_token"])
        self.assertFalse(context["capabilities"]["view_own_portal"])

    def test_client_context_supports_the_interface(self):
        frappe.set_user(CLIENT)
        context = bootstrap.get_context()
        self.assertTrue(context["csrf_token"])
        self.assertTrue(context["capabilities"]["view_own_portal"])
        self.assertFalse(context["capabilities"]["view_projects"])

    def test_client_cannot_link_a_request_to_an_unowned_project(self):
        project = frappe.get_doc({
            "doctype": "EGID Project", "project_title": "Other client project",
            "project_type": "Factory / Facility Development", "client_name": "Other",
            "client_email": OTHER, "client_user": OTHER,
        })
        project.name = "EGID-TEST-OTHER-PROJECT"
        project.db_insert()
        frappe.set_user(CLIENT)
        for reference in (project.name, "EGID-NO-SUCH-PROJECT"):
            with self.assertRaises(frappe.PermissionError):
                self._submit(reference)
        self.assertTrue(self._submit()["name"])

    def test_interface_stages_come_from_the_approved_list_in_both_languages(self):
        from egid_core.api.v1.rc7_content import PROJECT_STAGES, STAGE_DETAILS_EN, interface_stages
        from egid_core.www.index import get_context

        stages = get_context(frappe._dict()).project_stages
        self.assertEqual(stages, interface_stages())
        self.assertEqual([row["ar"] for row in stages], [row["title_ar"] for row in PROJECT_STAGES])
        self.assertEqual(set(STAGE_DETAILS_EN), set(range(1, 14)))
        for row in stages:
            self.assertEqual(len(row["docs"]), len(row["docsEn"]), row["en"])
            self.assertEqual(len(row["tasks"]), len(row["tasksEn"]), row["en"])
            self.assertFalse({"cost", "duration"} & set(row))
