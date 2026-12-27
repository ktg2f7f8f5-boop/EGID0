import json
from pathlib import Path
from unittest.mock import patch

import frappe
from frappe.tests.utils import FrappeTestCase


class TestEGIDCustomerPortalPage(FrappeTestCase):
    def test_customer_portal_route_is_installed_and_authenticated(self):
        app_root = Path(__file__).resolve().parents[1]
        route_root = app_root / "www"
        self.assertTrue((route_root / "egid_portal.py").is_file())
        page = (route_root / "egid-portal.html").read_text()
        controller = (route_root / "egid_portal.py").read_text()
        self.assertIn("get_my_egid_portal_overview", page)
        self.assertIn("require_egid_client", controller)
        self.assertIn('require_egid_client("customer_portal_page_access")', controller)
        self.assertIn('type:"GET"', page)
        self.assertIn('scope !== "owner_only"', page)
        # The portal may render the approved financial_summary projection, but must
        # never embed raw DocType financial field names or fetch them directly in the page.
        for financial_field in (
            "amount_due", "consultation_fee_amount", "consultation_fee_currency",
            "consultation_amount_paid", "consultation_remaining_balance",
            "consultation_payment_status", "consultation_due_date",
        ):
            self.assertNotIn(financial_field, page)
        self.assertIn("request.financial_summary.amount_paid", page)
        self.assertIn("request.financial_summary.remaining_balance", page)

        projects_api = (app_root / "api" / "v1" / "projects.py").read_text()
        portal_api = projects_api.split("def get_my_egid_portal_overview():", 1)[1].split(
            "\n@frappe.whitelist", 1
        )[0]
        self.assertIn("approved_financials(", portal_api)
        gate = projects_api.split("def approved_financials(", 1)[1].split("\ndef ", 1)[0]
        self.assertIn('"finance_review_status": "Approved"', gate)
        self.assertIn('"owner_approval_status": "Approved"', gate)
        self.assertIn('"financial_summary"', portal_api)
        self.assertIn('id="egid-portal-map"', page)
        self.assertIn('egid_core.api.v1.assets.list_published', page)
        self.assertIn('coordinate_status === "Verified"', page)
        self.assertIn('verification_status === "Verified"', page)
        self.assertIn('publication_status === "Published"', page)
        self.assertIn('tileerror', page)
        self.assertIn('font-family:inherit;font-size:12px;line-height:1.5', page)
        self.assertNotIn('font:12px/1.5 inherit', page)
        self.assertNotIn('service_role', page)

    def test_customer_portal_api_projection_excludes_financial_fields(self):
        from egid_core.api.v1 import projects

        with (
            patch.dict(frappe.session, {"user": "client@example.test"}),
            patch("egid_core.api.v1.projects.frappe.get_roles", return_value=["EGID Client"]),
            patch("egid_core.api.v1.projects.frappe.get_all", side_effect=[[frappe._dict(name="REQ-1")], [], [], [], [], [], []]) as get_all,
            patch("egid_core.api.v1.shared_access.shared_with", return_value={"requests": [], "projects": []}),
        ):
            result = projects.get_my_egid_portal_overview()

        self.assertEqual(result["scope"], "owner_only")
        request_fields = set(get_all.call_args_list[0].kwargs["fields"])
        self.assertTrue({
            "name", "request_type", "subject", "status",
            "requested_consultation_datetime", "consultation_appointment_status",
        }.issubset(request_fields))
        self.assertTrue(request_fields.isdisjoint({
            "consultation_fee_amount", "consultation_fee_currency",
            "consultation_amount_paid", "consultation_remaining_balance",
            "consultation_payment_status", "consultation_due_date",
        }))
        self.assertEqual(get_all.call_count, 7)
        financial_filters = get_all.call_args_list[3].kwargs["filters"]
        self.assertEqual(financial_filters["finance_review_status"], "Approved")
        self.assertEqual(financial_filters["owner_approval_status"], "Approved")

    def test_customer_portal_route_context_rejects_guest_and_non_client(self):
        from egid_core.www import egid_portal

        with patch.dict(frappe.session, {"user": "Guest"}):
            with self.assertRaises(frappe.PermissionError):
                egid_portal.get_context(frappe._dict())

        with (
            patch.dict(frappe.session, {"user": "finance@example.test"}),
            patch("egid_core.www.egid_portal.frappe.get_roles", return_value=["EGID Finance Officer"]),
        ):
            with self.assertRaises(frappe.PermissionError):
                egid_portal.get_context(frappe._dict())

    def test_customer_portal_route_context_accepts_egid_client(self):
        from egid_core.www import egid_portal

        egid_portal._arabic_values()  # Loads the form definitions before database reads are replaced.
        with (
            patch.dict(frappe.session, {"user": "client@example.test"}),
            patch("egid_core.www.egid_portal.frappe.get_roles", return_value=["EGID Client"]),
            patch("egid_core.www.egid_portal.frappe.db.get_value", side_effect=lambda _doctype, _name, field, *_args, **_kwargs: {
                "full_name": "Client Name", "email": "client@example.test", "language": "ar"}.get(field)),
        ):
            context = frappe._dict()
            egid_portal.get_context(context)

        self.assertEqual(context.customer_name, "Client Name")
        self.assertEqual(context.customer_email, "client@example.test")
        self.assertEqual(context.language, "ar")
        self.assertEqual(context.show_sidebar, False)


    def test_customer_portal_is_registered_in_native_portal_menu(self):
        items = frappe.get_hooks("standard_portal_menu_items")
        egid_items = [item for item in items if item.get("route") == "/egid-portal"]
        self.assertEqual(len(egid_items), 1)
        self.assertEqual(egid_items[0].get("role"), "EGID Client")
        self.assertEqual(egid_items[0].get("reference_doctype"), "EGID Service Request")

    def test_after_migrate_synchronizes_native_portal_menu(self):
        from egid_core import install

        settings = frappe._dict(sync_menu=lambda: None)
        with (
            patch.object(install, "ensure_cairo_time") as cairo_time,
            patch.object(install, "ensure_roles"),
            patch.object(install, "ensure_configured_owner_roles"),
            patch.object(install, "ensure_erpnext_finance_doc_permissions"),
            patch.object(install, "seed_service_catalog_drafts"),
            patch("egid_core.api.v1.assets.ensure_plot18_reference_draft"),
            patch.object(
                install.frappe.db,
                "exists",
                side_effect=lambda doctype, name=None: (
                    doctype == "DocType" and name in {"EGID Industrial Asset", "Portal Settings"}
                ),
            ),
            patch.object(install.frappe, "get_single", return_value=settings) as get_single,
        ):
            install.after_migrate()

        cairo_time.assert_called_once_with()
        get_single.assert_called_once_with("Portal Settings")
