import json

import frappe
from frappe.tests.utils import FrappeTestCase


class TestEGIDProject(FrappeTestCase):
    def test_project_doctype_and_children_exist(self):
        self.assertTrue(frappe.db.exists("DocType", "EGID Project"))
        self.assertTrue(frappe.db.exists("DocType", "EGID Project Reference"))
        self.assertTrue(frappe.db.exists("DocType", "EGID Project Milestone"))
        meta = frappe.get_meta("EGID Project")
        for fieldname in (
            "project_title", "project_type", "project_stage", "project_status",
            "client_name", "client_phone", "client_email", "project_manager",
            "project_owner", "brokerage_officer", "finance_officer",
            "references", "milestones", "estimated_investment",
        ):
            self.assertIsNotNone(meta.get_field(fieldname), fieldname)
        self.assertEqual(meta.get_field("references").options, "EGID Project Reference")
        self.assertEqual(meta.get_field("milestones").options, "EGID Project Milestone")

    def test_native_desk_module_exposes_project_lifecycle_records(self):
        from egid_core.config.egid_projects import get_data as get_project_module_data
        from egid_core.config.desktop import get_data as get_desktop_data

        groups = get_project_module_data()
        linked_doctypes = {
            item["name"]
            for group in groups
            for item in group.get("items", [])
            if item.get("type") == "doctype"
        }
        self.assertTrue({
            "EGID Project",
            "EGID Project Milestone",
            "EGID Project Reference",
            "EGID Service Request",
            "EGID License Compliance Record",
            "EGID Brokerage Deal",
        }.issubset(linked_doctypes))
        for doctype in linked_doctypes:
            self.assertTrue(frappe.db.exists("DocType", doctype), doctype)

        modules = {item["module_name"] for item in get_desktop_data()}
        self.assertIn("EGID Projects", modules)

    def test_standard_project_workspace_is_installed_and_links_lifecycle_records(self):
        self.assertTrue(frappe.db.exists("Workspace", "EGID Projects"))
        workspace = frappe.get_doc("Workspace", "EGID Projects")
        self.assertEqual(workspace.module, "EGID Projects")
        self.assertEqual(workspace.type, "Workspace")
        self.assertTrue(workspace.public)
        self.assertTrue(workspace.standard)

        required_roles = {
            "System Manager", "EGID Project Manager", "EGID Verification Officer",
            "EGID Brokerage Officer", "EGID Finance Officer", "EGID Read Only Auditor",
        }
        self.assertTrue(required_roles.issubset({row.role for row in workspace.roles}))

        required_links = {
            "EGID Project", "EGID Project Milestone", "EGID Project Reference",
            "EGID Service Request", "EGID Service Catalog Item",
            "EGID License Compliance Record", "EGID Brokerage Case",
            "EGID Brokerage Mandate", "EGID Brokerage Deal",
            "Sales Invoice", "Purchase Invoice", "Payment Entry", "Task", "Event",
        }
        actual_links = {
            row.link_to for row in workspace.links
            if row.type == "Link" and row.link_type == "DocType"
        }
        self.assertTrue(required_links.issubset(actual_links))

        blocks = json.loads(workspace.content or "[]")
        card_names = {
            block.get("data", {}).get("card_name")
            for block in blocks if block.get("type") == "card"
        }
        card_breaks = {row.label for row in workspace.links if row.type == "Card Break"}
        self.assertEqual(card_names, card_breaks)

    def test_project_workflow_apis_are_post_only(self):
        for method in (
            "get_egid_project_overview",
            "create_egid_project",
            "create_project_from_service_request",
            "create_project_from_brokerage_deal",
            "add_project_reference",
            "transition_egid_project",
            "assign_egid_project_manager",
            "assign_project_domain_owner",
            "add_egid_project_comment",
        ):
            fn = frappe.get_attr(f"egid_core.api.v1.projects.{method}")
            self.assertTrue(callable(fn), method)
            allowed = frappe.allowed_http_methods_for_whitelisted_func.get(fn)
            self.assertIsNotNone(allowed, method)
            expected_methods = {"GET", "QUERY"} if method == "get_egid_project_overview" else {"POST"}
            self.assertEqual(set(allowed), expected_methods, method)

    def test_project_reference_allowlist_includes_brokerage_lifecycle(self):
        from egid_core.egid_projects.doctype.egid_project.egid_project import REFERENCE_DOCTYPES

        self.assertEqual(REFERENCE_DOCTYPES["Service Request"], "EGID Service Request")
        self.assertEqual(REFERENCE_DOCTYPES["Industrial Asset"], "EGID Industrial Asset")
        self.assertEqual(REFERENCE_DOCTYPES["License Compliance Record"], "EGID License Compliance Record")
        self.assertEqual(REFERENCE_DOCTYPES["Brokerage Case"], "EGID Brokerage Case")
        self.assertEqual(REFERENCE_DOCTYPES["Brokerage Mandate"], "EGID Brokerage Mandate")
        self.assertEqual(REFERENCE_DOCTYPES["Brokerage Deal"], "EGID Brokerage Deal")
        self.assertEqual(REFERENCE_DOCTYPES["Asset Inquiry"], "EGID Asset Inquiry")
        self.assertEqual(REFERENCE_DOCTYPES["CRM Lead"], "CRM Lead")
        self.assertEqual(REFERENCE_DOCTYPES["CRM Deal"], "CRM Deal")
        self.assertEqual(REFERENCE_DOCTYPES["CRM Organization"], "CRM Organization")
        self.assertEqual(REFERENCE_DOCTYPES["Sales Invoice"], "Sales Invoice")
        self.assertEqual(REFERENCE_DOCTYPES["Purchase Invoice"], "Purchase Invoice")
        self.assertEqual(REFERENCE_DOCTYPES["Payment Entry"], "Payment Entry")
        self.assertEqual(REFERENCE_DOCTYPES["Task"], "Task")
        self.assertEqual(REFERENCE_DOCTYPES["Event"], "Event")

    def test_project_reference_roles_are_separated_by_domain(self):
        from egid_core.api.v1.projects import PROJECT_LINK_ROLES

        self.assertIn("EGID Brokerage Officer", PROJECT_LINK_ROLES["Brokerage Deal"])
        self.assertNotIn("EGID Finance Officer", PROJECT_LINK_ROLES["Brokerage Deal"])
        self.assertIn("EGID Finance Officer", PROJECT_LINK_ROLES["Sales Invoice"])
        self.assertNotIn("EGID Brokerage Officer", PROJECT_LINK_ROLES["Sales Invoice"])
        self.assertIn("EGID Verification Officer", PROJECT_LINK_ROLES["License Compliance Record"])

    def test_brokerage_and_finance_reference_links_require_project_assignment(self):
        from egid_core.api.v1.projects import _require_project_link_access

        project = frappe._dict({
            "brokerage_officer": "broker@example.test",
            "finance_officer": "finance@example.test",
        })
        _require_project_link_access(
            "Brokerage Deal", project,
            user="broker@example.test", roles={"EGID Brokerage Officer"},
        )
        with self.assertRaises(frappe.PermissionError):
            _require_project_link_access(
                "Brokerage Deal", project,
                user="other-broker@example.test", roles={"EGID Brokerage Officer"},
            )
        _require_project_link_access(
            "Sales Invoice", project,
            user="finance@example.test", roles={"EGID Finance Officer"},
        )
        with self.assertRaises(frappe.PermissionError):
            _require_project_link_access(
                "Sales Invoice", project,
                user="other-finance@example.test", roles={"EGID Finance Officer"},
            )

    def test_project_rejects_negative_investment(self):
        from egid_core.egid_projects.doctype.egid_project.egid_project import EGIDProject
        doc = EGIDProject({
            "doctype": "EGID Project",
            "project_title": "مشروع اختبار",
            "project_type": "New Industrial Establishment",
            "project_stage": "Opportunity",
            "project_status": "Draft",
            "client_name": "عميل اختبار",
            "estimated_investment": -1,
        })
        with self.assertRaises(frappe.ValidationError):
            doc.validate()

    def test_project_requires_completion_date_before_completed_status(self):
        from egid_core.egid_projects.doctype.egid_project.egid_project import EGIDProject
        doc = EGIDProject({
            "doctype": "EGID Project",
            "project_title": "مشروع اختبار",
            "project_type": "New Industrial Establishment",
            "project_stage": "Opportunity",
            "project_status": "Completed",
            "client_name": "عميل اختبار",
        })
        with self.assertRaises(frappe.ValidationError):
            doc.validate()

    def test_project_reference_type_is_allowlisted(self):
        from egid_core.egid_projects.doctype.egid_project.egid_project import EGIDProject
        doc = EGIDProject({
            "doctype": "EGID Project",
            "project_title": "مشروع اختبار",
            "project_type": "New Industrial Establishment",
            "project_stage": "Opportunity",
            "project_status": "Draft",
            "client_name": "عميل اختبار",
            "references": [{
                "reference_type": "User",
                "reference_name": "Administrator",
                "relationship": "Supporting Record",
            }],
        })
        with self.assertRaises(frappe.ValidationError):
            doc.validate()
