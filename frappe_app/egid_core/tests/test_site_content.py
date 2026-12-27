"""Staff edits to the public site: who may edit, what visitors receive, and safe output."""
import json

import frappe
from frappe.tests.utils import FrappeTestCase

from egid_core import site_content as store
from egid_core.api.v1 import site_content as api

HOSTILE = '</script><img src=x onerror=alert(1)>'


class TestSiteContent(FrappeTestCase):
    def setUp(self):
        self.addCleanup(store.clear_payload)
        self.addCleanup(frappe.set_user, "Administrator")
        self.tag = frappe.generate_hash(length=8)

    def _as(self, role, user_type="System User"):
        frappe.set_user("Administrator")
        user = frappe.get_doc({
            "doctype": "User", "email": f"site-{frappe.scrub(role)}-{frappe.generate_hash(length=6)}@example.test",
            "first_name": "Site Test", "user_type": user_type, "send_welcome_email": 0, "roles": [{"role": role}],
        }).insert(ignore_permissions=True)
        frappe.set_user(user.name)

    def _text(self, custom, original=None):
        return api.save_texts([{"language": "ar", "original": original or f"نص {self.tag}", "custom": custom}])

    def _section(self, **values):
        return {"page": "home", "position": "Top", "title_ar": "قسم", "title_en": self.tag, **values}

    def test_text_can_be_changed_emptied_and_restored(self):
        self._as("EGID Project Manager")
        original = f"نص {self.tag}"
        self.assertEqual(self._text("جديد", f"  نص\n {self.tag} ")["texts"]["ar"][original], "جديد")
        self._text("")
        self.assertEqual(api.get_content()["texts"]["ar"][original], "")
        self._text(None)
        self.assertNotIn(original, api.get_content()["texts"]["ar"])

    def test_symbols_reach_visitors_as_typed(self):
        self._as("EGID Project Manager")
        self._text("مساحة > 500 م & مرافق")
        self.assertEqual(api.get_content()["texts"]["ar"][f"نص {self.tag}"], "مساحة > 500 م & مرافق")

    def test_block_can_be_hidden_and_shown(self):
        self._as("EGID Owner")
        for _attempt in range(2):
            rows = api.hide_block("home", "Item", "عنوان", self.tag)["hidden"]
        mine = [row for row in rows if row.title_en == self.tag]
        self.assertEqual(len(mine), 1)
        self.assertNotIn(self.tag, frappe.as_json(api.show_block(mine[0].name)["hidden"]))

    def test_section_can_be_added_edited_and_deleted(self):
        self._as("System Manager")
        row = next(row for row in api.save_section(self._section())["sections"] if row.title_en == self.tag)
        rows = api.save_section({"body_en": "Text", "name": "x", "owner": "x"}, row.name)["sections"]
        self.assertEqual(next(item for item in rows if item.name == row.name).body_en, "Text")
        self.assertNotIn(row.name, [item.name for item in api.delete_section(row.name)["sections"]])

    def test_unsafe_links_and_images_are_rejected(self):
        self._as("EGID Project Manager")
        button = {"button_ar": "زر", "button_en": "Button"}
        for link in ("javascript:alert(1)", "//evil.example", "/\\evil.example", "http://evil.example", "data:text/html,x"):
            with self.subTest(link):
                self.assertRaises(frappe.ValidationError, api.save_section, self._section(button_link=link, **button))
        self.assertRaises(frappe.ValidationError, api.save_section, self._section(image="https://evil.example/x.png"))
        for link in ("opps", "/about", "https://example.com/a"):
            api.save_section(self._section(button_link=link, **button))

    def test_only_content_editors_can_change_the_site(self):
        self._as("EGID Project Manager")
        name = api.save_section(self._section())["sections"][-1].name
        for role, user_type in (("EGID Client", "Website User"), ("EGID Finance Officer", "System User"),
                                ("EGID Read Only Auditor", "System User"), (None, None)):
            frappe.set_user("Guest") if role is None else self._as(role, user_type)
            with self.subTest(role):
                self.assertRaises(frappe.PermissionError, self._text, "x")
                self.assertRaises(frappe.PermissionError, api.hide_block, "home", "Item", "x", "x")
                self.assertRaises(frappe.PermissionError, api.save_section, self._section())
                self.assertRaises(frappe.PermissionError, api.delete_section, name)
                self.assertRaises(frappe.PermissionError, frappe.get_doc(
                    {"doctype": "EGID Site Section", **self._section()}).insert, ignore_permissions=True)

    def test_saved_text_cannot_break_out_of_the_page(self):
        self._as("EGID Project Manager")
        self._text(HOSTILE)
        page = frappe.render_template(
            "<script>{{ value | tojson }}</script>", {"value": {"saved": api.get_content(), "raw": HOSTILE}})
        body = page.removeprefix("<script>").removesuffix("</script>")
        self.assertNotIn("<", body)
        self.assertEqual(json.loads(body)["raw"], HOSTILE)

    def test_authority_guide_is_sourced_editable_and_under_review(self):
        rows = {row["item_key"]: row for row in store.build_payload()["items"] if row["kind"] == "Information Page"}
        for key in ("company-setup", "land-allocation", "building-permit", "operating-licence", "activity-guide", "laws"):
            row = rows[key]
            self.assertEqual(row["review_status"], "Under Review", key)
            self.assertTrue(row["link_url"].startswith("https://"), key)
            self.assertIn("المصدر:", row["details_ar"], key)
            self.assertIn("Source:", row["details_en"], key)

    def test_a_new_language_is_added_from_desk_for_public_titles_only(self):
        title = next(row["title_en"] for row in store.build_payload()["items"] if row["kind"] == "Glossary Term")
        for source, text in ((title, f"Terme {self.tag} <b>"), (f"Internal {self.tag}", "Interne")):
            frappe.get_doc({"doctype": "Translation", "language": "fr", "source_text": source, "translated_text": text}).insert()
        added = {row["code"]: row for row in store.get_payload()["languages"]}["fr"]
        self.assertIn(self.tag, added["words"][store.normalize(title)])
        self.assertNotIn(f"Internal {self.tag}", added["words"])
        self.assertFalse(added["rtl"])
