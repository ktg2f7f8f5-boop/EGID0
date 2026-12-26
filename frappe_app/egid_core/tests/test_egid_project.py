import json

import frappe
from unittest.mock import patch
from frappe.tests.utils import FrappeTestCase


class TestEGIDProject(FrappeTestCase):
    def _validate_as_project_manager(self, doc):
        doc.is_new = lambda: True
        with (
            patch.dict(frappe.session, {"user": "project-manager-validation@example.test"}),
            patch("frappe.get_roles", return_value={"EGID Project Manager"}),
        ):
            doc.validate()

    def test_project_doctype_and_children_exist(self):
        self.assertTrue(frappe.db.exists("DocType", "EGID Project"))
        self.assertTrue(frappe.db.exists("DocType", "EGID Project Reference"))
        self.assertTrue(frappe.db.exists("DocType", "EGID Project Milestone"))
        self.assertTrue(frappe.db.exists("DocType", "EGID Project Responsibility"))
        meta = frappe.get_meta("EGID Project")
        for fieldname in (
            "project_title", "project_type", "project_stage", "project_status",
            "client_name", "client_phone", "client_email", "client_user", "project_manager",
            "project_owner", "brokerage_officer", "finance_officer",
            "references", "milestones", "responsibilities", "estimated_investment",
        ):
            self.assertIsNotNone(meta.get_field(fieldname), fieldname)
        self.assertEqual(meta.get_field("references").options, "EGID Project Reference")
        self.assertEqual(meta.get_field("milestones").options, "EGID Project Milestone")
        self.assertEqual(meta.get_field("responsibilities").options, "EGID Project Responsibility")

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
            "EGID Project Stage Template",
            "EGID Operating Workflow Template",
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
            "EGID Project Stage Template", "EGID Operating Workflow Template",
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

    def test_project_control_page_is_native_role_scoped_and_uses_server_overview(self):
        from pathlib import Path

        app_root = Path(__file__).resolve().parents[1]
        page_root = app_root / "egid_projects" / "page" / "egid_project_control"
        page = json.loads((page_root / "egid_project_control.json").read_text())
        script = (page_root / "egid_project_control.js").read_text()
        workspace = frappe.get_doc("Workspace", "EGID Projects")

        self.assertEqual(page["doctype"], "Page")
        self.assertEqual(page["name"], "egid-project-control")
        self.assertEqual(page["module"], "EGID Projects")
        self.assertEqual(page["standard"], "Yes")
        self.assertTrue({
            "System Manager", "EGID Project Manager", "EGID Verification Officer",
            "EGID Brokerage Officer", "EGID Finance Officer", "EGID Read Only Auditor",
        }.issubset({row["role"] for row in page["roles"]}))
        self.assertIn("egid_core.api.v1.projects.get_egid_project_overview", script)
        self.assertIn('type: "GET"', script)
        self.assertIn('frappe.new_doc("EGID Project")', script)
        self.assertIn("canCreateProject", script)
        self.assertIn('"EGID Verification Officer"', script)
        self.assertIn("egid-project-control", {
            row.link_to for row in workspace.links
            if row.type == "Link" and row.link_type == "Page"
        })

    def test_read_only_auditor_is_not_granted_project_mutation_role(self):
        from egid_core.api.v1.projects import STAFF_ROLES

        self.assertNotIn("EGID Read Only Auditor", STAFF_ROLES)
        with patch("egid_core.api.v1.projects.frappe.get_roles", return_value={"EGID Read Only Auditor"}):
            with patch.dict(frappe.session, {"user": "auditor@example.test"}):
                from egid_core.api.v1.projects import _require_project_staff
                with self.assertRaises(frappe.PermissionError):
                    _require_project_staff()

    def test_project_dashboard_denies_conflicted_brokerage_and_finance_roles(self):
        from egid_core.api.v1.projects import _get_project_dashboard_filters

        with self.assertRaises(frappe.PermissionError):
            _get_project_dashboard_filters(
                "dual@example.test",
                {"EGID Brokerage Officer", "EGID Finance Officer"},
            )

    def test_project_dashboard_denies_conflicted_roles_even_without_assignments(self):
        from egid_core.api.v1.projects import _get_project_dashboard_filters

        with self.assertRaises(frappe.PermissionError):
            _get_project_dashboard_filters(
                "dual@example.test",
                {"EGID Brokerage Officer", "EGID Finance Officer"},
            )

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
            "add_egid_project_milestone",
            "update_egid_project_milestone",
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
        with (
            patch.dict(frappe.session, {"user": "broker@example.test"}),
            patch("egid_core.security.frappe.get_roles", return_value={"EGID Brokerage Officer"}),
        ):
            _require_project_link_access(
                "Brokerage Deal", project,
                user="broker@example.test", roles={"EGID Brokerage Officer"},
            )
        with (
            patch.dict(frappe.session, {"user": "other-broker@example.test"}),
            patch("egid_core.security.frappe.get_roles", return_value={"EGID Brokerage Officer"}),
        ):
            with self.assertRaises(frappe.PermissionError):
                _require_project_link_access(
                    "Brokerage Deal", project,
                    user="other-broker@example.test", roles={"EGID Brokerage Officer"},
                )
        with (
            patch.dict(frappe.session, {"user": "finance@example.test"}),
            patch("egid_core.security.frappe.get_roles", return_value={"EGID Finance Officer"}),
        ):
            _require_project_link_access(
                "Sales Invoice", project,
                user="finance@example.test", roles={"EGID Finance Officer"},
            )
        with (
            patch.dict(frappe.session, {"user": "other-finance@example.test"}),
            patch("egid_core.security.frappe.get_roles", return_value={"EGID Finance Officer"}),
        ):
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
            self._validate_as_project_manager(doc)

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
            self._validate_as_project_manager(doc)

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
            self._validate_as_project_manager(doc)


    def test_project_milestone_status_flow_is_forward_only(self):
        from egid_core.api.v1.projects import _validate_milestone_transition

        _validate_milestone_transition("Not Started", "In Progress")
        _validate_milestone_transition("In Progress", "Blocked")
        _validate_milestone_transition("Blocked", "In Progress")
        _validate_milestone_transition("In Progress", "Completed")
        with self.assertRaises(frappe.ValidationError):
            _validate_milestone_transition("Completed", "In Progress")
        with self.assertRaises(frappe.ValidationError):
            _validate_milestone_transition("Not Started", "Completed")
        with self.assertRaises(frappe.ValidationError):
            _validate_milestone_transition("Blocked", "Completed")

    def test_project_responsibility_completion_requires_independent_verifier(self):
        from egid_core.api.v1 import projects

        fn = frappe.get_attr("egid_core.api.v1.projects.update_egid_project_responsibility")
        self.assertEqual(
            set(frappe.allowed_http_methods_for_whitelisted_func.get(fn) or []),
            {"POST"},
        )
        with (
            patch.dict(frappe.session, {"user": "pm-responsibility@example.test"}),
            patch("egid_core.api.v1.projects.frappe.get_roles", return_value={"EGID Project Manager"}),
            patch("egid_core.api.v1.projects.frappe.log_error"),
            patch("egid_core.api.v1.projects.frappe.logger"),
            patch("egid_core.api.v1.projects.frappe.throw", side_effect=frappe.PermissionError),
            patch("egid_core.api.v1.projects.frappe.get_doc") as get_doc,
        ):
            with self.assertRaises(frappe.PermissionError):
                projects.update_egid_project_responsibility(
                    "PRJ-RESP-1", "RESP-1", "Completed"
                )
        get_doc.assert_not_called()

    def test_responsibility_status_transition_requires_review_before_completion(self):
        from egid_core.api.v1.projects import _validate_project_responsibility_transition

        _validate_project_responsibility_transition("Under Review", "Completed")
        with self.assertRaises(frappe.ValidationError):
            _validate_project_responsibility_transition("Not Started", "Completed")
        with self.assertRaises(frappe.ValidationError):
            _validate_project_responsibility_transition("Completed", "In Progress")

    def test_project_manager_cannot_complete_project_or_milestone(self):
        from egid_core.api.v1 import projects

        with (
            patch.dict(frappe.session, {"user": "pm-delivery@example.test"}),
            patch("egid_core.api.v1.projects.frappe.get_roles", return_value={"EGID Project Manager"}),
            patch("egid_core.api.v1.projects.frappe.log_error"),
            patch("egid_core.api.v1.projects.frappe.logger"),
            patch("egid_core.api.v1.projects.frappe.throw", side_effect=frappe.PermissionError),
            patch("egid_core.api.v1.projects.frappe.get_doc") as get_doc,
        ):
            with self.assertRaises(frappe.PermissionError):
                projects.transition_egid_project("PRJ-DELIVERY-1", project_status="Completed")
            with self.assertRaises(frappe.PermissionError):
                projects.update_egid_project_milestone(
                    "PRJ-DELIVERY-1", "MILESTONE-1", status="Completed"
                )
        get_doc.assert_not_called()

    def test_direct_project_completion_requires_independent_verifier(self):
        from egid_core.egid_projects.doctype.egid_project.egid_project import EGIDProject

        doc = EGIDProject({
            "doctype": "EGID Project",
            "project_title": "Independent delivery approval test",
            "project_type": "New Industrial Establishment",
            "project_stage": "Closed",
            "project_status": "Completed",
            "actual_completion_date": "2026-12-15",
            "client_name": "Test client",
            "references": [],
            "milestones": [],
        })
        doc.is_new = lambda: False
        doc.get_doc_before_save = lambda: frappe._dict(
            project_status="Active", project_stage="Operation",
            brokerage_officer=None, finance_officer=None, milestones=[],
        )
        with (
            patch.dict(frappe.session, {"user": "pm-direct-delivery@example.test"}),
            patch.dict(frappe.flags, {"egid_project_workflow_action": True}),
            patch("egid_core.security.frappe.get_roles", return_value={"EGID Project Manager"}),
            patch("egid_core.security.frappe.log_error"),
            patch("egid_core.security.frappe.logger"),
        ):
            with self.assertRaises(frappe.PermissionError):
                doc.validate()

    def test_project_milestone_api_methods_are_post_only(self):
        for method in ("add_egid_project_milestone", "update_egid_project_milestone"):
            fn = frappe.get_attr(f"egid_core.api.v1.projects.{method}")
            allowed = frappe.allowed_http_methods_for_whitelisted_func.get(fn)
            self.assertEqual(set(allowed or []), {"POST"}, method)


    def test_project_domain_officers_have_assignment_scoped_read_only_access(self):
        from egid_core.permissions import (
            egid_project_has_permission, egid_project_query,
        )

        assigned = frappe._dict({
            "brokerage_officer": "broker@example.test",
            "finance_officer": "finance@example.test",
        })
        unassigned = frappe._dict({
            "brokerage_officer": "another@example.test",
            "finance_officer": "another@example.test",
        })
        with patch("frappe.get_roles", return_value=["EGID Brokerage Officer"]):
            self.assertTrue(egid_project_has_permission(assigned, "broker@example.test", "read"))
            self.assertFalse(egid_project_has_permission(unassigned, "broker@example.test", "read"))
            self.assertFalse(egid_project_has_permission(assigned, "broker@example.test", "write"))
            self.assertIn("brokerage_officer", egid_project_query("broker@example.test"))
        with patch("frappe.get_roles", return_value=["EGID Finance Officer"]):
            self.assertTrue(egid_project_has_permission(assigned, "finance@example.test", "read"))
            self.assertFalse(egid_project_has_permission(unassigned, "finance@example.test", "read"))
            self.assertFalse(egid_project_has_permission(assigned, "finance@example.test", "write"))
            self.assertIn("finance_officer", egid_project_query("finance@example.test"))
        with (
            patch("frappe.get_roles", return_value=["EGID Brokerage Officer", "EGID Finance Officer"]),
            patch("egid_core.security.frappe.log_error"),
            patch("egid_core.security.frappe.logger"),
        ):
            # Brokerage + Finance is a cross-domain SoD conflict, not a merged read scope.
            self.assertEqual(egid_project_query("dual@example.test"), "1=0")


    def test_only_assigned_finance_officer_can_link_financial_documents_to_project(self):
        from egid_core.api.v1.projects import _require_project_link_access

        project = frappe._dict(finance_officer="finance@example.test")
        for role in ("System Manager", "EGID Project Manager"):
            with (
                patch("egid_core.api.v1.projects.frappe.get_roles", return_value=[role]),
                patch("egid_core.api.v1.projects.frappe.throw", side_effect=frappe.PermissionError),
            ):
                with self.assertRaises(frappe.PermissionError):
                    _require_project_link_access(
                        "Sales Invoice", project, user="staff@example.test", roles={role}
                    )

        with (
            patch.dict(frappe.session, {"user": "finance@example.test"}),
            patch("egid_core.api.v1.projects.frappe.get_roles", return_value={"EGID Finance Officer"}),
        ):
            _require_project_link_access(
                "Sales Invoice", project, user="finance@example.test",
                roles={"EGID Finance Officer"},
            )
        with (
            patch.dict(frappe.session, {"user": "other-finance@example.test"}),
            patch("egid_core.api.v1.projects.frappe.get_roles", return_value={"EGID Finance Officer"}),
        ):
            with self.assertRaises(frappe.PermissionError):
                _require_project_link_access(
                    "Payment Entry", project, user="other-finance@example.test",
                    roles={"EGID Finance Officer"},
                )


    def test_project_domain_permission_hooks_are_registered(self):
        self.assertIn(
            "egid_core.permissions.egid_project_query",
            frappe.get_hooks("permission_query_conditions").get("EGID Project", []),
        )
        self.assertIn(
            "egid_core.permissions.egid_project_has_permission",
            frappe.get_hooks("has_permission").get("EGID Project", []),
        )


    def test_owner_has_read_only_project_scope_including_financial_summary(self):
        from egid_core.permissions import egid_project_has_permission, egid_project_query

        with patch("frappe.get_roles", return_value=["EGID Owner"]):
            self.assertIsNone(egid_project_query("owner@example.test"))
            self.assertIs(egid_project_has_permission(
                frappe._dict(), "owner@example.test", "read"
            ), True)
            self.assertFalse(egid_project_has_permission(
                frappe._dict(), "owner@example.test", "write"
            ))

    def test_project_auditor_keeps_portfolio_read_scope_without_mutation(self):
        from egid_core.permissions import (
            egid_project_has_permission, egid_project_query,
        )

        with patch("frappe.get_roles", return_value=["EGID Read Only Auditor"]):
            self.assertIsNone(egid_project_query("auditor@example.test"))
            self.assertIs(egid_project_has_permission(
                None, "auditor@example.test", "read"
            ), True)
            self.assertIs(egid_project_has_permission(
                None, "auditor@example.test", "write"
            ), True)

        # The hook is deny-only; the actual mutation boundary is the DocPerm.
        auditor_permissions = [
            row for row in frappe.get_meta("EGID Project").permissions
            if row.role == "EGID Read Only Auditor" and row.permlevel == 0
        ]
        self.assertTrue(any(row.read for row in auditor_permissions))
        self.assertFalse(any(
            row.write or row.create or row.delete or row.submit or row.cancel
            for row in auditor_permissions
        ))

    def test_customer_project_access_is_api_only_and_not_direct_doc_read(self):
        from egid_core.permissions import egid_project_has_permission, egid_project_query
        with patch("frappe.get_roles", return_value=["EGID Client"]):
            self.assertEqual(egid_project_query("client@example.test"), "1=0")
            own = frappe._dict({"client_user": "client@example.test"})
            self.assertFalse(egid_project_has_permission(own, "client@example.test", "read"))
            self.assertFalse(egid_project_has_permission(own, "client@example.test", "write"))
        self.assertFalse(any(p.role == "EGID Client" and p.read for p in frappe.get_meta("EGID Project").permissions))

    def test_customer_portal_overview_is_get_only_owner_filtered_and_field_allowlisted(self):
        fn = frappe.get_attr("egid_core.api.v1.projects.get_my_egid_portal_overview")
        self.assertEqual(set(frappe.allowed_http_methods_for_whitelisted_func.get(fn)), {"GET", "QUERY"})
        with (
            patch("egid_core.api.v1.projects.frappe.get_roles", return_value={"EGID Client"}),
            patch("egid_core.api.v1.projects.frappe.get_all", side_effect=[[], [], [], [], [], []]) as get_all,
            patch("egid_core.api.v1.shared_access.shared_with", return_value={"requests": [], "projects": []}),
            patch.dict(frappe.session, {"user": "client@example.test"}),
        ):
            result = fn()
        self.assertEqual(result["scope"], "owner_only")
        self.assertEqual(result["customer"], "client@example.test")
        self.assertEqual(result["total_requests"], 0)
        self.assertEqual(result["total_projects"], 0)
        self.assertEqual(get_all.call_args_list[0].kwargs["filters"], {"requested_by": "client@example.test"})
        request_fields = set(get_all.call_args_list[0].kwargs["fields"])
        financial_fieldnames = {
            "consultation_fee_amount", "consultation_fee_currency",
            "consultation_amount_paid", "consultation_remaining_balance",
            "consultation_payment_status", "consultation_due_date",
        }
        # Raw financial values are deliberately excluded from the initial request query.
        self.assertTrue(request_fields.isdisjoint(financial_fieldnames))
        # The separate approved-financial query is skipped when the customer has no requests.
        self.assertEqual(get_all.call_count, 6)
        self.assertEqual([call.kwargs["filters"] for call in get_all.call_args_list[3:]],
                         [{"requested_by": "client@example.test"}, {"client": "client@example.test"},
                          {"client": "client@example.test", "status": ["in", ["Active", "Completed"]]}])
        self.assertEqual(get_all.call_args_list[1].kwargs["filters"], {"client_user": "client@example.test"})
        milestone_fields = get_all.call_args_list[2].kwargs["fields"]
        self.assertNotIn("milestone_note", milestone_fields)
        self.assertNotIn("responsible_user", milestone_fields)

    def test_customer_portal_rejects_non_client_roles(self):
        fn = frappe.get_attr("egid_core.api.v1.projects.get_my_egid_portal_overview")
        with (
            patch("egid_core.api.v1.projects.frappe.get_roles", return_value={"EGID Finance Officer"}),
            patch.dict(frappe.session, {"user": "finance@example.test"}),
        ):
            with self.assertRaises(frappe.PermissionError):
                fn()


    def test_project_responsibility_requires_vetted_and_contracted_external_provider(self):
        from egid_core.egid_projects.doctype.egid_project_responsibility.egid_project_responsibility import (
            EGIDProjectResponsibility,
        )
        doc = EGIDProjectResponsibility({
            "doctype": "EGID Project Responsibility",
            "service_area": "Engineering & Design",
            "requirement_status": "Required",
            "responsibility": "External Approved Party",
            "external_provider_name": "مكتب هندسي للاختبار",
            "external_provider_verified": 0,
            "external_agreement_signed": 0,
            "status": "Not Started",
        })
        with self.assertRaises(frappe.ValidationError):
            doc.validate()

    def test_project_responsibility_rejects_negative_cost(self):
        from egid_core.egid_projects.doctype.egid_project_responsibility.egid_project_responsibility import (
            EGIDProjectResponsibility,
        )
        doc = EGIDProjectResponsibility({
            "doctype": "EGID Project Responsibility",
            "service_area": "Feasibility & Consulting",
            "requirement_status": "Required",
            "responsibility": "EGID",
            "status": "Not Started",
            "estimated_cost": -1,
        })
        with self.assertRaises(frappe.ValidationError):
            doc.validate()

    def test_project_responsibility_requires_owner_before_execution(self):
        from egid_core.egid_projects.doctype.egid_project_responsibility.egid_project_responsibility import (
            EGIDProjectResponsibility,
        )
        doc = EGIDProjectResponsibility({
            "doctype": "EGID Project Responsibility",
            "service_area": "Licensing & Approvals",
            "requirement_status": "Required",
            "responsibility": "EGID",
            "status": "In Progress",
        })
        with self.assertRaises(frappe.ValidationError):
            doc.validate()

    def test_client_responsibility_requires_named_contact_before_completion(self):
        from egid_core.egid_projects.doctype.egid_project_responsibility.egid_project_responsibility import (
            EGIDProjectResponsibility,
        )
        doc = EGIDProjectResponsibility({
            "doctype": "EGID Project Responsibility",
            "service_area": "Accounting & Tax",
            "requirement_status": "Required",
            "responsibility": "Client Internal Team",
            "status": "Completed",
            "completed_on": "2026-12-13",
        })
        with self.assertRaises(frappe.ValidationError):
            doc.validate()

    def test_deferred_responsibility_cannot_be_in_progress(self):
        from egid_core.egid_projects.doctype.egid_project_responsibility.egid_project_responsibility import (
            EGIDProjectResponsibility,
        )
        doc = EGIDProjectResponsibility({
            "doctype": "EGID Project Responsibility",
            "requirement_status": "Deferred",
            "responsibility": "Deferred / Not Required",
            "status": "In Progress",
        })
        with self.assertRaises(frappe.ValidationError):
            doc.validate()

