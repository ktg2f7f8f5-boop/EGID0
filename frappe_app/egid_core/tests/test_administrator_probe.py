"""Disposable probe for the standard Frappe Administrator bypass vs EGID guards.

This test creates its project as a dedicated EGID Project Manager, then records
Administrator read/update/save behavior and rolls the attempted mutation back.
It intentionally does not alter any EGID permission or business guard.
"""
import traceback

import frappe
from frappe.tests.utils import FrappeTestCase


TEST_USER = "egid-admin-probe-pm@example.test"
ORIGINAL_TITLE = "Administrator Probe Test Project"
UPDATED_TITLE = "Administrator Probe Updated Title"


class TestAdministratorProbe(FrappeTestCase):
    def test_administrator_read_update_save_and_rollback(self):
        self.assertTrue(frappe.db.exists("Role", "EGID Project Manager"))
        self.assertTrue(frappe.db.exists("DocType", "EGID Project"))

        # Provision a disposable, dedicated Project Manager identity.
        if frappe.db.exists("User", TEST_USER):
            user = frappe.get_doc("User", TEST_USER)
            user.enabled = 1
            if not any(row.role == "EGID Project Manager" for row in user.roles):
                user.append("roles", {"role": "EGID Project Manager"})
            user.save(ignore_permissions=True)
        else:
            user = frappe.get_doc({
                "doctype": "User",
                "email": TEST_USER,
                "first_name": "EGID Administrator Probe",
                "enabled": 1,
                "user_type": "System User",
                "send_welcome_email": 0,
                "roles": [{"role": "EGID Project Manager"}],
            })
            user.insert(ignore_permissions=True)

        # Project creation must execute as the dedicated Project Manager.
        previous_user = frappe.session.user
        try:
            frappe.set_user(TEST_USER)
            self.assertIn("EGID Project Manager", set(frappe.get_roles(TEST_USER)))
            project = frappe.get_doc({
                "doctype": "EGID Project",
                "naming_series": "EGID-PRJ-.YYYY.-",
                "project_title": ORIGINAL_TITLE,
                "project_type": "New Industrial Establishment",
                "project_stage": "Opportunity",
                "project_status": "Draft",
                "client_name": "Administrator Probe Client",
            })
            project.insert()
            project_name = project.name
            print("PROJECT_CREATED_BY=egid-admin-probe-pm@example.test")
            print("PROJECT_NAME=" + project_name)
        finally:
            frappe.set_user("Administrator")

        # Savepoint is after legitimate creation: only the Administrator
        # mutation is rolled back, while the test transaction is rolled back
        # by FrappeTestCase at test completion.
        savepoint = "egid_admin_probe_before_admin_save"
        frappe.db.savepoint(savepoint)

        read_error = None
        try:
            admin_doc = frappe.get_doc("EGID Project", project_name)
            print("ADMIN_READ=READ_OK")
            print("ADMIN_READ_TITLE=" + str(admin_doc.project_title))
        except Exception as exc:
            read_error = exc
            print("ADMIN_READ=READ_EXCEPTION")
            print("ADMIN_READ_EXCEPTION_TYPE=" + type(exc).__name__)
            print("ADMIN_READ_EXCEPTION_MESSAGE=" + str(exc))
            print(traceback.format_exc())

        self.assertIsNone(read_error, "Administrator could not read the probe project")

        save_outcome = "SAVE_NOT_ATTEMPTED"
        try:
            admin_doc.project_title = UPDATED_TITLE
            admin_doc.save()
            save_outcome = "SAVE_OK"
            print("ADMIN_SAVE=SAVE_OK")
        except Exception as exc:
            save_outcome = "SAVE_EXCEPTION"
            print("ADMIN_SAVE=SAVE_EXCEPTION")
            print("ADMIN_SAVE_EXCEPTION_TYPE=" + type(exc).__name__)
            print("ADMIN_SAVE_EXCEPTION_MESSAGE=" + str(exc))
            print(traceback.format_exc())

        print("ADMIN_SAVE_OUTCOME=" + save_outcome)

        # Roll back regardless of whether the save succeeded or was rejected.
        frappe.db.rollback(save_point=savepoint)
        restored_title = frappe.db.get_value("EGID Project", project_name, "project_title")
        print("ROLLBACK_EXPECTED_TITLE=" + ORIGINAL_TITLE)
        print("ROLLBACK_ACTUAL_TITLE=" + str(restored_title))
        self.assertEqual(restored_title, ORIGINAL_TITLE)
        print("ROLLBACK=VERIFIED")

        # SAVE_OK is not classified here as an EGID vulnerability: the report
        # must distinguish the Frappe superuser bypass from EGID validation.
        print("INTERPRETATION=REVIEW_EGID_GUARDS_SEPARATELY; SAVE_OK_ALONE_IS_NOT_A_FINDING")
