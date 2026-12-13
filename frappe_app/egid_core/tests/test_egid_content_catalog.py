"""Frappe tests for the EGID v4-derived canonical service catalog."""
import json
from pathlib import Path

import frappe
from frappe.tests.utils import FrappeTestCase


class TestEGIDServiceCatalogContent(FrappeTestCase):
    def test_seed_is_packaged_idempotent_and_never_publishes_content(self):
        from egid_core.install import seed_service_catalog_drafts

        app_root = Path(__file__).resolve().parents[1]
        seed_path = app_root / "egid_services" / "service_catalog_seed_ar.json"
        self.assertTrue(seed_path.is_file())
        seed = json.loads(seed_path.read_text(encoding="utf-8"))
        self.assertEqual(len(seed["services"]), 15)
        for item in seed["services"]:
            for field in ("title_en", "category_en", "description_en", "deliverables_en", "limitations_en"):
                self.assertTrue(item.get(field), f"{item['service_code']} is missing {field}")

        seed_service_catalog_drafts()
        seed_service_catalog_drafts()

        for item in seed["services"]:
            doc = frappe.get_doc("EGID Service Catalog Item", item["service_code"])
            self.assertEqual(doc.publication_status, "Draft")
            self.assertEqual(doc.indexing_status, "Noindex")
            self.assertEqual(doc.availability_status, "قيد الإعداد")
            self.assertFalse(doc.reviewed_by)
            self.assertFalse(doc.published_by)
            self.assertEqual(bool(doc.external_provider_allowed), bool(item["external_provider_allowed"]))
            self.assertEqual(doc.title_en, item["title_en"])
            self.assertEqual(doc.category_en, item["category_en"])
            self.assertEqual(doc.description_en, item["description_en"])
            self.assertEqual(doc.deliverables_en, item["deliverables_en"])
            self.assertEqual(doc.limitations_en, item["limitations_en"])
            if doc.external_provider_allowed:
                self.assertTrue(doc.written_agreement_required)

        # A local editorial change is never overwritten by a subsequent migration.
        sample = frappe.get_doc("EGID Service Catalog Item", seed["services"][0]["service_code"])
        sample.description_ar = "تحرير محلي محفوظ للاختبار."
        sample.save(ignore_permissions=True)
        seed_service_catalog_drafts()
        self.assertEqual(
            frappe.db.get_value("EGID Service Catalog Item", sample.name, "description_ar"),
            "تحرير محلي محفوظ للاختبار.",
        )

    def test_public_catalog_returns_only_published_available_allowlisted_fields(self):
        from egid_core.api.v1 import content as content_api

        original_user = frappe.session.user
        try:
            frappe.set_user("Administrator")
            published = frappe.get_doc({
                "doctype": "EGID Service Catalog Item",
                "service_code": "public_test_service",
                "title_ar": "خدمة اختبار منشورة",
                "category_ar": "اختبار",
                "description_ar": "وصف عام للخدمة.",
                "limitations_ar": "تخضع لمراجعة النطاق.",
                "availability_status": "قيد الإعداد",
                "publication_status": "Draft",
                "indexing_status": "Noindex",
                "requires_technical_review": 1,
                "technical_review_status": "Pending",
                "requires_legal_review": 0,
                "legal_review_status": "Not Required",
            })
            published.insert(ignore_permissions=True)

            draft = frappe.get_doc({
                "doctype": "EGID Service Catalog Item",
                "service_code": "draft_test_service",
                "title_ar": "خدمة مسودة",
                "category_ar": "اختبار",
                "description_ar": "لا يجب أن تظهر.",
                "limitations_ar": "مسودة.",
                "availability_status": "قيد الإعداد",
                "publication_status": "Draft",
                "indexing_status": "Noindex",
            })
            draft.insert(ignore_permissions=True)

            content_api.submit_service_for_review(published.name)
            content_api.review_service_catalog_item(
                name=published.name,
                technical_review_status="Approved",
                legal_review_status="Not Required",
                review_notes="اختبار مراجعة.",
            )
            content_api.set_service_availability(published.name, "متاحة")
            content_api.publish_service_catalog_item(published.name, index_page=0)

            result = content_api.list_published_service_catalog(start=0, page_length=50)
            names = {row["service_code"] for row in result["items"]}
            self.assertIn("public_test_service", names)
            self.assertNotIn("draft_test_service", names)
            row = next(row for row in result["items"] if row["service_code"] == "public_test_service")
            self.assertEqual(set(row), set(content_api.PUBLIC_SERVICE_FIELDS))
            self.assertIn("deliverables_en", content_api.PUBLIC_SERVICE_FIELDS)
            self.assertIn("limitations_en", content_api.PUBLIC_SERVICE_FIELDS)
            self.assertNotIn("review_notes", row)
            self.assertNotIn("external_provider_allowed", row)
            self.assertNotIn("reviewed_by", row)

            allowed = frappe.allowed_http_methods_for_whitelisted_func.get(
                content_api.list_published_service_catalog
            )
            self.assertEqual(set(allowed), {"GET"})
        finally:
            frappe.set_user(original_user)
