import json
from pathlib import Path
from unittest.mock import Mock, patch

import frappe
from frappe.tests.utils import FrappeTestCase


class TestEGIDPlot18Reference(FrappeTestCase):
    def test_plot18_doctype_has_separate_pin_and_boundary_evidence_fields(self):
        app_root = Path(__file__).resolve().parents[1]
        schema_path = (
            app_root
            / "egid_core"
            / "doctype"
            / "egid_industrial_asset"
            / "egid_industrial_asset.json"
        )
        schema = json.loads(schema_path.read_text())
        fields = {field["fieldname"]: field for field in schema["fields"]}

        for fieldname in (
            "asset_reference_code",
            "google_plus_code",
            "apple_maps_url",
            "coordinate_reference_note",
            "boundary_review_status",
            "coordinate_reference_system",
            "boundary_vertices_local",
            "boundary_area_calculated_sqm",
            "boundary_area_reference_sqm",
            "boundary_provenance_note",
        ):
            self.assertIn(fieldname, fields)

        self.assertEqual(fields["boundary_review_status"]["default"], "Not Provided")
        self.assertEqual(fields["boundary_vertices_local"]["fieldtype"], "Code")
        self.assertEqual(fields["asset_reference_code"]["unique"], 1)

    def test_plot18_seed_is_internal_unpublished_and_never_preverified(self):
        from egid_core.install import ensure_plot18_reference_draft

        inserted = Mock()
        doc = frappe._dict(name="EGID-AST-00018", insert=inserted)
        with (
            patch("egid_core.install.frappe.db.exists", side_effect=[True, False]),
            patch("egid_core.install.frappe.get_doc", return_value=doc) as get_doc,
        ):
            result = ensure_plot18_reference_draft()

        self.assertEqual(result, "EGID-AST-00018")
        inserted.assert_called_once_with(ignore_permissions=True)
        payload = get_doc.call_args.args[0]
        self.assertEqual(payload["asset_reference_code"], "AST-18")
        self.assertEqual(payload["latitude"], 30.2045514)
        self.assertEqual(payload["longitude"], 31.7491324)
        self.assertEqual(payload["coordinate_status"], "Submitted")
        self.assertEqual(payload["verification_status"], "Pending Review")
        self.assertEqual(payload["publication_status"], "Unpublished")
        self.assertEqual(payload["boundary_review_status"], "Pending CRS Confirmation")
        self.assertEqual(payload["coordinate_reference_system"].split(" — ")[0], "UNKNOWN")
        self.assertNotIn("polygon", payload)

    def test_plot18_seed_is_idempotent(self):
        from egid_core.install import ensure_plot18_reference_draft

        with (
            patch("egid_core.install.frappe.db.exists", side_effect=[True, "EGID-AST-00018"]),
            patch("egid_core.install.frappe.get_doc") as get_doc,
        ):
            result = ensure_plot18_reference_draft()

        self.assertEqual(result, "EGID-AST-00018")
        get_doc.assert_not_called()

    def test_after_migrate_calls_plot18_seed(self):
        from egid_core.install import after_migrate

        settings = frappe._dict(sync_menu=lambda: None)
        with (
            patch("egid_core.install.ensure_roles"),
            patch("egid_core.install.ensure_plot18_reference_draft") as seed,
            patch("egid_core.install.frappe.db.exists", return_value=True),
            patch("egid_core.install.frappe.get_single", return_value=settings),
        ):
            after_migrate()

        seed.assert_called_once_with()
