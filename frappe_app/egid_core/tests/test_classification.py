import frappe
from frappe.tests.utils import FrappeTestCase

from egid_core import classification, site_content
from egid_core.api.v1 import assets


class TestClassification(FrappeTestCase):
    def setUp(self):
        self.addCleanup(frappe.set_user, "Administrator")
        frappe.set_user("Administrator")

    def _asset(self, **values):
        doc = frappe.get_doc({"doctype": "EGID Industrial Asset", "asset_title": "Demo", "asset_type": "Factory", **values})
        classification.normalize_location(doc)
        classification.validate_activity(doc)
        return doc

    def _first(self, kind):
        return next(row for row in classification.items() if row.kind == kind)

    def test_seed_holds_the_governorates_and_every_city_has_one(self):
        rows = classification.items(enabled_only=False)
        governorates = {row.name for row in rows if row.kind == "Governorate"}
        self.assertGreaterEqual(len(governorates), 27)
        self.assertTrue(all(row.governorate in governorates for row in rows if row.kind == "Industrial City"))
        count = frappe.db.count("EGID Classification")
        classification.seed_once()
        self.assertEqual(frappe.db.count("EGID Classification"), count)

    def test_official_sectors_are_added_once_and_a_removed_one_stays_removed(self):
        titles = [row.title_en for row in classification.items() if row.kind == "Industrial Activity"]
        for sector in ("Pharmaceuticals & Medical Supplies", "Building Materials & Mining", "Electrical & Electronics", "Wood & Furniture"):
            self.assertIn(sector, titles)
        self.assertEqual(titles[-1], "Other")
        row = next(row for row in classification.items() if row.title_en == "Recycling")
        frappe.db.savepoint("sector")
        self.addCleanup(frappe.db.rollback, save_point="sector")
        frappe.db.delete("EGID Classification", {"name": row.name})
        classification.seed_added_activities_once()
        self.assertFalse(frappe.db.exists("EGID Classification", row.name))

    def test_spelling_variants_are_stored_as_listed(self):
        doc = self._asset(governorate="Sharqia", city="10th of Ramadan")
        self.assertEqual((doc.governorate, doc.city), ("الشرقية", "العاشر من رمضان"))
        self.assertEqual(self._asset(city="٦ أكتوبر").city, "٦ أكتوبر")
        self.assertEqual(self._asset(city="6 اكتوبر").governorate, "الجيزة")

    def test_city_in_the_wrong_governorate_is_refused(self):
        with self.assertRaises(frappe.ValidationError):
            self._asset(governorate="القاهرة", city="العاشر من رمضان")

    def test_unlisted_city_is_kept_as_written(self):
        doc = self._asset(governorate="الفيوم", city="كوم أوشيم")
        self.assertEqual((doc.governorate, doc.city), ("الفيوم", "كوم أوشيم"))

    def test_activity_must_be_a_listed_activity(self):
        self._asset(city="بدر", industrial_activity=self._first("Industrial Activity").name)
        for value in (self._first("Governorate").name, "EGID-CLS-MISSING"):
            with self.assertRaises(frappe.ValidationError):
                self._asset(city="بدر", industrial_activity=value)

    def test_public_filters_accept_the_classification(self):
        result = assets.list_published(governorate="الشرقية", industrial_activity="EGID-CLS-MISSING")
        self.assertEqual(result["items"], [])

    def test_lists_reach_the_site_without_internal_fields(self):
        rows = site_content.build_payload()["classification"]
        self.assertEqual(set(rows[0]), set(classification.FIELDS))

    def test_duplicate_or_unplaced_entries_are_refused(self):
        frappe.flags.egid_seed_classification = True
        self.addCleanup(setattr, frappe.flags, "egid_seed_classification", False)
        for values in (
            {"kind": "Governorate", "title_ar": "القاهره", "title_en": "Cairo 2"},
            {"kind": "Industrial City", "title_ar": "مدينة تجريبية", "title_en": "Demo City"},
        ):
            with self.assertRaises(frappe.ValidationError):
                frappe.get_doc({"doctype": "EGID Classification", **values}).insert()

    def test_only_content_editors_change_the_lists(self):
        for role, allowed in (("EGID Project Manager", 1), ("EGID Owner", 1), ("EGID Brokerage Officer", 0)):
            rows = [row for row in frappe.get_meta("EGID Classification").permissions if row.role == role]
            self.assertEqual([row.write for row in rows], [allowed], role)
        self.assertFalse(any(row.role in ("EGID Client", "Guest", "All") for row in frappe.get_meta("EGID Classification").permissions))

    def test_building_ratios_are_a_list_that_staff_can_change(self):
        ratios = [classification.ratio_value(row.title_en) for row in classification.items() if row.kind == "Building Ratio"]
        for value in (70, 65, 60, 50, 10, 7):
            self.assertIn(value, ratios)
        # The list belongs to the project manager and the owner; Administrator is refused.
        manager = frappe.get_doc({
            "doctype": "User", "email": f"ratio-{frappe.generate_hash(length=8)}@example.test", "first_name": "Ratio Test",
            "send_welcome_email": 0, "roles": [{"role": "EGID Project Manager"}]}).insert(ignore_permissions=True)
        frappe.set_user(manager.name)
        for title_ar, title_en in (("كبيرة", "Large"), ("130%", "130%"), ("0%", "0%"), ("40%", "45%")):
            with self.assertRaises(frappe.ValidationError):
                frappe.get_doc({"doctype": "EGID Classification", "kind": "Building Ratio", "title_ar": title_ar, "title_en": title_en}).insert()
        row = frappe.get_doc({"doctype": "EGID Classification", "kind": "Building Ratio", "title_ar": "12.5%", "title_en": "12.5%"}).insert()
        self.assertIn("12.5%", [item.title_en for item in classification.items()])
        row.delete()
        self.assertNotIn("12.5%", [item.title_en for item in classification.items()])
