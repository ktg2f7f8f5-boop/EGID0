"""RC1's examples: visible, labelled by the site, editable by staff and never revived after deletion."""
import frappe
from frappe.tests.utils import FrappeTestCase

from egid_core import site_content
from egid_core.api.v1 import site_content as api


class TestSiteExamples(FrappeTestCase):
    def setUp(self):
        self.addCleanup(frappe.set_user, "Administrator")
        self.addCleanup(site_content.clear_payload)

    def _as(self, role):
        frappe.set_user("Administrator")
        user = frappe.get_doc({
            "doctype": "User", "email": f"exm-{frappe.generate_hash(length=8)}@example.test", "first_name": "Examples",
            "user_type": "Website User" if role == "EGID Client" else "System User",
            "send_welcome_email": 0, "roles": [{"role": role}],
        }).insert(ignore_permissions=True).name
        frappe.set_user(user)

    def test_staff_edit_remove_and_restore(self):
        self._as("EGID Project Manager")
        api.remove_examples()
        self.assertEqual(site_content.build_payload()["examples"], [])
        added = api.restore_examples()["added"]
        rows = site_content.build_payload()["examples"]
        self.assertEqual(len(rows), added)
        self.assertEqual({row.kind for row in rows}, {"Opportunity", "Supplier", "Room", "Deal", "Request", "Expert"})
        doc = frappe.get_doc("EGID Site Example", rows[0].name)
        doc.title_en = "Edited"
        doc.save()
        self.assertEqual(api.restore_examples()["added"], 0)
        self.assertEqual(doc.reload().title_en, "Edited")
        doc.published = 0
        doc.save()
        self.assertNotIn(doc.name, [row.name for row in site_content.build_payload()["examples"]])

    def test_an_update_never_revives_deleted_examples(self):
        self._as("EGID Owner")
        api.remove_examples()
        frappe.set_user("Administrator")
        frappe.db.set_default("egid_site_examples_seeded", "1")
        site_content.seed_examples_once()
        self.assertFalse(frappe.db.count("EGID Site Example"))

    def test_customers_and_other_staff_cannot_change_examples(self):
        name = frappe.db.get_value("EGID Site Example", {}) or self._create()
        for role in ("EGID Client", "EGID Finance Officer"):
            with self.subTest(role):
                self._as(role)
                self.assertRaises(frappe.PermissionError, api.remove_examples)
                self.assertRaises(frappe.PermissionError, api.restore_examples)
                self.assertRaises(frappe.PermissionError, frappe.delete_doc, "EGID Site Example", name)

    def _create(self):
        frappe.db.set_default("egid_site_examples_seeded", "")
        site_content.seed_examples_once()
        return frappe.db.get_value("EGID Site Example", {})

    def test_stage_must_exist(self):
        self._as("EGID Project Manager")
        doc = frappe.get_doc({"doctype": "EGID Site Example", "kind": "Deal", "title_ar": "أ", "title_en": "A", "stage": 11})
        self.assertRaises(frappe.ValidationError, doc.insert)
