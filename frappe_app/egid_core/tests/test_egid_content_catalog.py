"""Frappe runtime tests for the canonical EGID service catalogue."""
import json
from pathlib import Path

import frappe
from frappe.tests.utils import FrappeTestCase


class TestEGIDServiceCatalogContent(FrappeTestCase):
    def test_seed_is_idempotent_bilingual_and_never_publishes_content(self):
        from egid_core.install import seed_service_catalog_drafts

        app_root = Path(__file__).resolve().parents[1]
        seed_path = app_root / "egid_services" / "service_catalog_seed_ar.json"
        self.assertTrue(seed_path.is_file())
        seed = json.loads(seed_path.read_text(encoding="utf-8"))
        self.assertEqual(len(seed["services"]), 15)
        required = (
            "title_en", "category_en", "description_en", "deliverables_en", "limitations_en",
            "slug_en", "seo_title_ar", "seo_title_en", "meta_description_ar", "meta_description_en",
        )
        for item in seed["services"]:
            for field in required:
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
            self.assertEqual(doc.title_en, item["title_en"])
            self.assertEqual(doc.category_en, item["category_en"])
            self.assertEqual(doc.description_en, item["description_en"])
            self.assertEqual(doc.deliverables_en, item["deliverables_en"])
            self.assertEqual(doc.limitations_en, item["limitations_en"])
            self.assertEqual(doc.slug_en, item["slug_en"])
            self.assertEqual(doc.seo_title_ar, item["seo_title_ar"])
            self.assertEqual(doc.seo_title_en, item["seo_title_en"])
            self.assertEqual(doc.meta_description_ar, item["meta_description_ar"])
            self.assertEqual(doc.meta_description_en, item["meta_description_en"])
            self.assertEqual(doc.indexing_status, "Noindex")
            if item["external_provider_allowed"]:
                self.assertTrue(doc.written_agreement_required)

        sample = frappe.get_doc("EGID Service Catalog Item", seed["services"][0]["service_code"])
        sample.description_ar = "تحرير محلي محفوظ للاختبار."
        from unittest.mock import patch
        with (
            patch.dict(frappe.session, {"user": "catalog-pm@example.test"}),
            patch("egid_core.security.frappe.get_roles", return_value={"EGID Project Manager"}),
        ):
            sample.save(ignore_permissions=True)
        seed_service_catalog_drafts()
        self.assertEqual(
            frappe.db.get_value("EGID Service Catalog Item", sample.name, "description_ar"),
            "تحرير محلي محفوظ للاختبار.",
        )
