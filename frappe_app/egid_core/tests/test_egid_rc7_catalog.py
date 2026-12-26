import json
from pathlib import Path
from unittest.mock import patch

import frappe
from frappe.tests.utils import FrappeTestCase


class TestEGIDRC7Catalog(FrappeTestCase):
    def test_reference_content_has_complete_rc7_counts_and_explicit_draft_status(self):
        from egid_core.api.v1.rc7_content import (
            CONTENT_STATUS, OPERATING_WORKFLOWS, OPTIONAL_STAGES,
            PROJECT_STAGES, SERVICE_CATEGORIES,
        )

        self.assertEqual(CONTENT_STATUS, "Draft - EGID Review Required")
        self.assertEqual(len(PROJECT_STAGES), 13)
        self.assertEqual(len(OPTIONAL_STAGES), 5)
        self.assertEqual(len(SERVICE_CATEGORIES), 13)
        self.assertEqual(len(OPERATING_WORKFLOWS), 7)
        self.assertEqual([item["number"] for item in PROJECT_STAGES], list(range(1, 14)))
        self.assertTrue(all(item.get("tasks") and item.get("documents") for item in PROJECT_STAGES))
        self.assertTrue(all(item.get("steps") for item in OPERATING_WORKFLOWS))

    def test_guest_reference_catalog_never_exposes_unverified_cost_or_duration_fields(self):
        from egid_core.api.v1 import rc7_catalog

        with patch.dict(frappe.session, {"user": "Guest"}):
            result = rc7_catalog.get_reference_catalog(include_internal_fields=1)

        self.assertEqual(len(result["project_stages"]), 13)
        self.assertEqual(len(result["optional_project_stages"]), 5)
        self.assertEqual(len(result["service_categories"]), 13)
        self.assertEqual(len(result["operating_workflows"]), 7)
        self.assertTrue(all("reference_cost" not in stage for stage in result["project_stages"]))
        self.assertTrue(all("reference_duration" not in stage for stage in result["project_stages"]))
        self.assertIn("do not represent an operational status", result["notice"])

    def test_internal_reference_catalog_can_show_source_values_only_as_reference(self):
        from egid_core.api.v1 import rc7_catalog

        with (
            patch.dict(frappe.session, {"user": "reviewer@example.test"}),
            patch("egid_core.api.v1.rc7_catalog.frappe.get_roles", return_value=["EGID Project Manager"]),
        ):
            result = rc7_catalog.get_reference_catalog(include_internal_fields=1)

        self.assertIn("reference_duration", result["project_stages"][0])
        self.assertIn("reference_cost", result["project_stages"][0])
        self.assertEqual(result["content_status"], "Draft - EGID Review Required")

    def test_conflicted_or_administrator_identities_never_receive_internal_reference_fields(self):
        from egid_core.api.v1 import rc7_catalog

        cases = (
            ("mixed-client-finance@example.test", ["EGID Client", "EGID Finance Officer"]),
            ("mixed-expert-project@example.test", ["EGID Expert", "EGID Project Manager"]),
            ("Administrator", ["System Manager"]),
        )
        for user, roles in cases:
            with self.subTest(user=user):
                with (
                    patch.dict(frappe.session, {"user": user}),
                    patch("egid_core.api.v1.rc7_catalog.frappe.get_roles", return_value=roles),
                ):
                    result = rc7_catalog.get_reference_catalog(include_internal_fields=1)
                    for stage in result["project_stages"]:
                        self.assertNotIn("reference_duration", stage)
                        self.assertNotIn("reference_cost", stage)
                        self.assertNotIn("reference_risk", stage)


    def test_service_public_projection_is_published_only_and_omits_private_fields(self):
        from egid_core.api.v1 import rc7_catalog

        rows = [{
            "name": "SRV-001", "service_code": "RC7-SRV-01",
            "title_ar": "خدمة منشورة", "title_en": "Published Service",
            "category_ar": "اختبار", "category_en": "Test",
            "description_ar": "<p>وصف</p>", "description_en": "<p>Description</p>",
            "deliverables_ar": "<b>مخرج</b>", "limitations_ar": "<i>حدود</i>",
            "availability_status": "متاحة", "availability_reason": "public reason",
            "slug_ar": "service", "slug_en": "service", "modified": "2026-12-13",
        }]
        with (
            patch("egid_core.api.v1.rc7_catalog.frappe.db.exists", return_value=True),
            patch("egid_core.api.v1.rc7_catalog.frappe.get_all", return_value=rows) as get_all,
        ):
            result = rc7_catalog.get_published_service_catalog()

        self.assertEqual(len(result["items"]), 1)
        self.assertEqual(result["items"][0]["description_ar"], "وصف")
        self.assertNotIn("review_notes", result["items"][0])
        self.assertNotIn("published_by", result["items"][0])
        self.assertEqual(get_all.call_args.kwargs["filters"], {
            "publication_status": "Published",
            "availability_status": ["in", ["متاحة", "متاحة بشروط", "إحالة إلى مقدم خارجي معتمد"]],
        })

    def test_service_draft_import_is_system_manager_only_and_never_publishes(self):
        from egid_core.api.v1 import rc7_catalog

        with (
            patch.dict(frappe.session, {"user": "manager@example.test"}),
            patch("egid_core.api.v1.rc7_catalog.frappe.get_roles", return_value=["EGID Project Manager"]),
        ):
            with self.assertRaises(frappe.PermissionError):
                rc7_catalog.seed_rc7_service_catalog_drafts()

        fake_doc = frappe._dict(name="EGID-SRV-NEW", insert=lambda **kwargs: None)
        with (
            patch.dict(frappe.session, {"user": "admin@example.test"}),
            patch("egid_core.api.v1.rc7_catalog.frappe.get_roles", return_value=["System Manager"]),
            patch("egid_core.api.v1.rc7_catalog.frappe.db.get_value", return_value=None),
            patch("egid_core.api.v1.rc7_catalog.frappe.get_doc", return_value=fake_doc) as get_doc,
        ):
            result = rc7_catalog.seed_rc7_service_catalog_drafts()

        self.assertEqual(result["created_count"], 13)
        self.assertEqual(result["publication_status"], "Draft")
        self.assertEqual(result["availability_status"], "قيد الإعداد")
        first_doc = get_doc.call_args_list[0].args[0]
        self.assertEqual(first_doc["publication_status"], "Draft")
        self.assertEqual(first_doc["indexing_status"], "Noindex")
        self.assertEqual(first_doc["availability_status"], "قيد الإعداد")

    def test_native_portal_catalog_assets_are_registered_and_role_neutral(self):
        app_root = Path(__file__).resolve().parents[1]
        hooks = (app_root / "hooks.py").read_text()
        js = (app_root / "public" / "js" / "egid-portal-rc7-catalog.js").read_text()
        css = (app_root / "public" / "css" / "egid-portal-rc7-catalog.css").read_text()

        self.assertIn("egid-portal-rc7-catalog.js", hooks)
        self.assertIn("egid-portal-rc7-catalog.css", hooks)
        self.assertIn("egid_core.api.v1.assets.list_published", js)
        self.assertIn("egid_core.api.v1.rc7_catalog.get_published_service_catalog", js)
        self.assertIn("egid_core.api.v1.rc7_catalog.get_reference_catalog", js)
        self.assertIn('a.cad_calibration_status === "Approved"', js)
        self.assertIn('a.cad_boundary_review_status === "Verified"', js)
        self.assertIn("Calibrated parcel boundary approved", js)
        self.assertIn("grid-template-columns:repeat(auto-fit", css)
        self.assertNotIn("localStorage", js)
        self.assertNotIn("service_role", js)


    def test_stage_and_workflow_template_doctypes_are_installed_and_governed(self):
        self.assertTrue(frappe.db.exists("DocType", "EGID Project Stage Template"))
        self.assertTrue(frappe.db.exists("DocType", "EGID Operating Workflow Template"))
        stage_meta = frappe.get_meta("EGID Project Stage Template")
        workflow_meta = frappe.get_meta("EGID Operating Workflow Template")
        for fieldname in (
            "template_code", "sequence", "is_optional", "title_ar", "title_en",
            "required_documents_json", "tasks_json", "mapped_lifecycle_stage",
            "mapping_status", "publication_status", "review_status",
        ):
            self.assertIsNotNone(stage_meta.get_field(fieldname), fieldname)
        for fieldname in (
            "workflow_code", "title_ar", "title_en", "participants_reference",
            "scope_reference", "steps_json", "publication_status", "review_status",
        ):
            self.assertIsNotNone(workflow_meta.get_field(fieldname), fieldname)
        self.assertEqual(stage_meta.get_field("reference_cost").permlevel, 1)
        self.assertEqual(stage_meta.get_field("reference_duration").permlevel, 1)

    def test_optional_stage_templates_include_bilingual_descriptions(self):
        from egid_core.api.v1.rc7_content import OPTIONAL_STAGES

        self.assertEqual(len(OPTIONAL_STAGES), 5)
        for stage in OPTIONAL_STAGES:
            self.assertTrue(stage.get("description_ar"), stage.get("id"))
            self.assertTrue(stage.get("description_en"), stage.get("id"))

    def test_project_template_import_creates_18_stages_and_7_workflows_as_drafts(self):
        from egid_core.api.v1 import rc7_catalog

        with (
            patch.dict(frappe.session, {"user": "project-manager@example.test"}),
            patch("egid_core.api.v1.rc7_catalog.frappe.get_roles", return_value=["EGID Project Manager"]),
        ):
            with self.assertRaises(frappe.PermissionError):
                rc7_catalog.seed_rc7_project_templates()

        fake_doc = frappe._dict(name="RC7-TEMPLATE", insert=lambda **kwargs: None)
        with (
            patch.dict(frappe.session, {"user": "admin@example.test"}),
            patch("egid_core.api.v1.rc7_catalog.frappe.get_roles", return_value=["System Manager"]),
            patch("egid_core.api.v1.rc7_catalog.frappe.db.get_value", return_value=None),
            patch("egid_core.api.v1.rc7_catalog.frappe.get_doc", return_value=fake_doc) as get_doc,
        ):
            result = rc7_catalog.seed_rc7_project_templates()

        self.assertEqual(result["stage_templates_created_count"], 18)
        self.assertEqual(result["workflow_templates_created_count"], 7)
        self.assertEqual(result["publication_status"], "Draft")
        self.assertEqual(result["indexing_status"], "Noindex")
        self.assertEqual(result["mapping_status"], "Pending Review")
        self.assertEqual(get_doc.call_count, 25)
        first_stage = get_doc.call_args_list[0].args[0]
        self.assertEqual(first_stage["doctype"], "EGID Project Stage Template")
        self.assertEqual(first_stage["publication_status"], "Draft")
        self.assertEqual(first_stage["mapping_status"], "Pending Review")
        self.assertEqual(first_stage["indexing_status"], "Noindex")

    def test_stage_template_cannot_be_approved_before_v16_mapping_is_approved(self):
        from egid_core.api.v1 import rc7_catalog

        stage = frappe._dict(
            name="RC7-STAGE-01",
            publication_status="Draft",
            review_status="Pending Review",
            mapping_status="Pending Review",
            save=lambda **kwargs: None,
        )
        with (
            patch.dict(frappe.session, {"user": "admin@example.test"}),
            patch("egid_core.api.v1.rc7_catalog.frappe.get_roles", return_value=["System Manager"]),
            patch("egid_core.api.v1.rc7_catalog.frappe.get_doc", return_value=stage),
        ):
            with self.assertRaises(frappe.ValidationError):
                rc7_catalog.review_rc7_reference_template(
                    "EGID Project Stage Template", stage.name, "Approved"
                )

    def test_stage_mapping_approval_does_not_change_canonical_project_lifecycle(self):
        from egid_core.api.v1 import rc7_catalog

        saved = []
        stage = frappe._dict(
            name="RC7-STAGE-01",
            publication_status="Draft",
            mapped_lifecycle_stage="Opportunity",
            mapping_status="Pending Review",
            review_notes="",
            save=lambda **kwargs: saved.append(True),
        )
        with (
            patch.dict(frappe.session, {"user": "admin@example.test"}),
            patch("egid_core.api.v1.rc7_catalog.frappe.get_roles", return_value=["System Manager"]),
            patch("egid_core.api.v1.rc7_catalog.frappe.get_doc", return_value=stage),
        ):
            result = rc7_catalog.approve_rc7_stage_mapping(stage.name, "Approved")

        self.assertEqual(result["mapping_status"], "Approved")
        self.assertTrue(result["project_lifecycle_unchanged"])
        self.assertEqual(saved, [True])


    def test_stage_template_publication_requires_both_content_and_mapping_approval(self):
        from egid_core.api.v1 import rc7_catalog

        stage = frappe._dict(
            name="RC7-STAGE-01",
            publication_status="Approved",
            review_status="Approved",
            mapping_status="Pending Review",
            indexing_status="Noindex",
            save=lambda **kwargs: None,
            add_comment=lambda *args, **kwargs: None,
        )
        with (
            patch.dict(frappe.session, {"user": "admin@example.test"}),
            patch("egid_core.api.v1.rc7_catalog.frappe.get_roles", return_value=["System Manager"]),
            patch("egid_core.api.v1.rc7_catalog.frappe.get_doc", return_value=stage),
        ):
            with self.assertRaises(frappe.ValidationError):
                rc7_catalog.publish_rc7_reference_template(
                    "EGID Project Stage Template", stage.name
                )

            stage.mapping_status = "Approved"
            result = rc7_catalog.publish_rc7_reference_template(
                "EGID Project Stage Template", stage.name
            )

        self.assertEqual(result["publication_status"], "Published")
        self.assertEqual(result["indexing_status"], "Noindex")
