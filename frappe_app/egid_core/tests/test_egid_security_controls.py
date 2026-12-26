from itertools import product
from unittest.mock import patch

import frappe
from frappe.tests.utils import FrappeTestCase

from egid_core.permissions import egid_finance_record_has_permission
from egid_core.security import require_finance_operator, require_owner_approver


class TestEGIDSecurityControls(FrappeTestCase):
    def _check(self, helper, user, roles, action, expected):
        with (
            patch("egid_core.security.frappe.get_roles", return_value=set(roles)),
            patch.dict(frappe.session, {"user": user}),
            patch("egid_core.security.frappe.log_error") as log_error,
            patch("egid_core.security.frappe.logger") as security_logger,
            patch("egid_core.security.frappe.throw", side_effect=frappe.PermissionError),
        ):
            if expected:
                self.assertEqual(helper(action), user)
                log_error.assert_not_called()
            else:
                with self.assertRaises(frappe.PermissionError):
                    helper(action)
                log_error.assert_called_once()
                security_logger.return_value.warning.assert_called_once()
                args, kwargs = log_error.call_args
                self.assertEqual(kwargs.get("title"), "EGID security: authorization denied")
                self.assertIn(action, kwargs.get("message", ""))
                self.assertNotIn("amount", kwargs.get("message", "").lower())

    def test_all_owner_finance_system_manager_role_combinations(self):
        # frappe.get_roles() returns effective roles, including roles assigned by Role Profile.
        # Every combination is tested at the central authorization boundary.
        for owner, finance, system_manager in product((False, True), repeat=3):
            roles = set()
            if owner:
                roles.add("EGID Owner")
            if finance:
                roles.add("EGID Finance Officer")
            if system_manager:
                roles.add("System Manager")
            suffix = "".join("1" if flag else "0" for flag in (owner, finance, system_manager))
            user = f"egid-sod-matrix-{suffix}@example.test"

            finance_allowed = finance and not owner and not system_manager
            self._check(require_finance_operator, user, roles, "matrix.finance", finance_allowed)

            owner_allowed = owner and not finance and not system_manager
            self._check(require_owner_approver, user, roles, "matrix.owner", owner_allowed)

    def test_administrator_is_never_a_finance_operator_or_owner_approver(self):
        roles = {"System Manager", "EGID Finance Officer", "EGID Owner"}
        self._check(require_finance_operator, "Administrator", roles, "administrator.finance", False)
        self._check(require_owner_approver, "Administrator", roles, "administrator.owner", False)

    def test_finance_role_cannot_be_combined_with_any_operational_reviewer(self):
        for suffix, extra_role in (
            ("project", "EGID Project Manager"),
            ("verifier", "EGID Verification Officer"),
            ("brokerage", "EGID Brokerage Officer"),
            ("auditor", "EGID Read Only Auditor"),
        ):
            self._check(require_finance_operator, f"finance-conflict-{suffix}@example.test",
                        {"EGID Finance Officer", extra_role},
                        "finance.cross_domain.conflict", False)
        for suffix, extra_role in (
            ("project", "EGID Project Manager"),
            ("verifier", "EGID Verification Officer"),
            ("brokerage", "EGID Brokerage Officer"),
            ("auditor", "EGID Read Only Auditor"),
        ):
            self._check(require_owner_approver, f"owner-conflict-{suffix}@example.test",
                        {"EGID Owner", extra_role},
                        "owner.cross_domain.conflict", False)

    def test_role_profile_combination_is_rejected_as_effective_role_combination(self):
        # Role Profile membership is expanded by Frappe into get_roles(); the guard
        # must evaluate the expanded effective role set, not only direct assignments.
        profile_roles = {"EGID Finance Officer", "EGID Owner", "EGID Project Manager"}
        self._check(require_finance_operator, "profile-user@example.test", profile_roles,
                    "role_profile.finance", False)
        self._check(require_owner_approver, "profile-user@example.test", profile_roles,
                    "role_profile.owner", False)

    def test_lifecycle_audit_records_cannot_be_deleted(self):
        for doctype in (
            "EGID Asset Inquiry", "EGID Industrial Asset",
            "EGID Expert Availability", "EGID Expert Session",
            "EGID Service Catalog Item", "EGID Expert Profile",
        ):
            meta = frappe.get_meta(doctype)
            self.assertFalse(any(permission.delete for permission in meta.permissions), doctype)
            doc = frappe.get_doc({"doctype": doctype})
            with self.assertRaises(frappe.PermissionError, msg=doctype):
                doc.on_trash()

    def test_real_frappe_role_profile_expands_conflicting_roles_and_is_denied(self):
        suffix = frappe.generate_hash(length=8)
        profile_name = f"EGID SoD Profile {suffix}"
        email = f"egid-sod-profile-{suffix}@example.test"
        profile = frappe.get_doc({
            "doctype": "Role Profile",
            "role_profile": profile_name,
            "roles": [
                {"role": "EGID Finance Officer"},
                {"role": "EGID Project Manager"},
            ],
        })
        profile.insert(ignore_permissions=True)
        user = frappe.get_doc({
            "doctype": "User",
            "email": email,
            "first_name": "EGID SoD Role Profile Test",
            "enabled": 1,
            "user_type": "System User",
            "send_welcome_email": 0,
            "role_profiles": [{"role_profile": profile_name}],
        })
        user.insert(ignore_permissions=True)
        frappe.clear_cache(user=email)
        effective_roles = set(frappe.get_roles(email))
        self.assertIn("EGID Finance Officer", effective_roles)
        self.assertIn("EGID Project Manager", effective_roles)

        with (
            patch.dict(frappe.session, {"user": email}),
            patch("egid_core.security.frappe.log_error"),
            patch("egid_core.security.frappe.logger"),
        ):
            with self.assertRaises(frappe.PermissionError):
                require_finance_operator("real_role_profile.finance")

    def test_financial_record_access_matrix_denies_system_manager_and_superuser(self):
        doc = frappe._dict()
        matrix = [
            ("finance-only@example.test", {"EGID Finance Officer"}, True, True),
            ("owner-only@example.test", {"EGID Owner"}, True, False),
            ("owner-finance@example.test", {"EGID Owner", "EGID Finance Officer"}, True, False),
            ("system-finance@example.test", {"System Manager", "EGID Finance Officer"}, False, False),
            ("triple@example.test", {"System Manager", "EGID Owner", "EGID Finance Officer"}, False, False),
            ("system-only@example.test", {"System Manager"}, False, False),
            ("project-only@example.test", {"EGID Project Manager"}, False, False),
            ("finance-project@example.test", {"EGID Finance Officer", "EGID Project Manager"}, False, False),
            ("finance-verifier@example.test", {"EGID Finance Officer", "EGID Verification Officer"}, False, False),
            ("finance-brokerage@example.test", {"EGID Finance Officer", "EGID Brokerage Officer"}, False, False),
        ]
        for user, roles, can_read, can_write in matrix:
            with (
                patch("egid_core.permissions.frappe.get_roles", return_value=roles),
                patch("egid_core.security.frappe.log_error"),
                patch("egid_core.security.frappe.logger"),
            ):
                read = egid_finance_record_has_permission(doc, user, "read")
                write = egid_finance_record_has_permission(doc, user, "write")
                self.assertIs(read, can_read, user)
                self.assertIs(write, can_write, user)
        with (
            patch("egid_core.permissions.frappe.get_roles", return_value={"System Manager", "EGID Finance Officer"}),
            patch("egid_core.security.frappe.log_error"),
        ):
            self.assertFalse(egid_finance_record_has_permission(doc, "Administrator", "read"))

    def test_erpnext_financial_documents_are_owner_finance_only(self):
        from egid_core.install import ensure_erpnext_finance_doc_permissions
        ensure_erpnext_finance_doc_permissions()
        from egid_core.permissions import (
            erpnext_financial_record_has_permission,
            erpnext_financial_record_query,
        )
        hooks = frappe.get_hooks("has_permission")
        query_hooks = frappe.get_hooks("permission_query_conditions")
        protected = tuple(
            doctype for doctype in (
                "Sales Invoice", "Purchase Invoice", "Payment Entry", "Journal Entry",
                "GL Entry", "Bank Transaction", "Payment Request", "Expense Claim",
                "Sales Order", "Purchase Order", "Quotation", "Supplier Quotation",
                "Payment Ledger Entry", "Advance Payment Ledger Entry",
            )
            if frappe.db.exists("DocType", doctype)
        )
        self.assertTrue(protected, "ERPNext financial DocTypes must be installed before testing.")
        for doctype in protected:
            has_permission_hooks = hooks.get(doctype) or []
            query_condition_hooks = query_hooks.get(doctype) or []
            if isinstance(has_permission_hooks, str):
                has_permission_hooks = [has_permission_hooks]
            if isinstance(query_condition_hooks, str):
                query_condition_hooks = [query_condition_hooks]
            self.assertIn("egid_core.permissions.erpnext_financial_record_has_permission",
                          has_permission_hooks, doctype)
            self.assertIn("egid_core.permissions.erpnext_financial_record_query",
                          query_condition_hooks, doctype)

        for doctype in protected:
            owner_perm = frappe.db.get_value(
                "Custom DocPerm",
                {"parent": doctype, "role": "EGID Owner", "permlevel": 0, "if_owner": 0},
                ["read", "write", "create", "delete"],
                as_dict=True,
            )
            finance_perm = frappe.db.get_value(
                "Custom DocPerm",
                {"parent": doctype, "role": "EGID Finance Officer", "permlevel": 0, "if_owner": 0},
                ["read", "write", "create", "delete"],
                as_dict=True,
            )
            self.assertTrue(owner_perm and owner_perm.read, doctype)
            self.assertFalse(owner_perm.write or owner_perm.create or owner_perm.delete, doctype)
            self.assertTrue(finance_perm and finance_perm.read, doctype)
            self.assertFalse(finance_perm.delete, doctype)

        doc = frappe._dict(doctype="Sales Invoice")
        matrix = [
            ("finance-erp@example.test", {"EGID Finance Officer"}, True, True),
            ("owner-erp@example.test", {"EGID Owner"}, True, False),
            ("owner-finance-erp@example.test", {"EGID Owner", "EGID Finance Officer"}, True, False),
            ("system-erp@example.test", {"System Manager"}, False, False),
            ("system-finance-erp@example.test", {"System Manager", "EGID Finance Officer"}, False, False),
            ("pm-finance-erp@example.test", {"EGID Project Manager", "EGID Finance Officer"}, False, False),
            ("broker-finance-erp@example.test", {"EGID Brokerage Officer", "EGID Finance Officer"}, False, False),
        ]
        for user, roles, can_read, can_write in matrix:
            with (
                patch("egid_core.permissions.frappe.get_roles", return_value=roles),
                patch("egid_core.security.frappe.log_error"),
                patch("egid_core.security.frappe.logger"),
            ):
                self.assertEqual(
                    erpnext_financial_record_has_permission(doc, user, "read") is True,
                    can_read, user,
                )
                self.assertEqual(
                    erpnext_financial_record_has_permission(doc, user, "write") is True,
                    can_write, user,
                )
                self.assertEqual(
                    erpnext_financial_record_query(user) is None,
                    can_read, user,
                )

        ledger_perm = frappe.db.get_value(
            "Custom DocPerm",
            {"parent": "GL Entry", "role": "EGID Finance Officer", "permlevel": 0, "if_owner": 0},
            ["read", "write", "create", "delete"],
            as_dict=True,
        )
        self.assertTrue(ledger_perm.read)
        self.assertFalse(ledger_perm.write or ledger_perm.create or ledger_perm.delete)

        ledger_doc = frappe._dict(doctype="GL Entry")
        with patch("egid_core.permissions.frappe.get_roles", return_value={"EGID Finance Officer"}):
            self.assertTrue(erpnext_financial_record_has_permission(ledger_doc, "finance-erp@example.test", "read"))
            self.assertFalse(erpnext_financial_record_has_permission(ledger_doc, "finance-erp@example.test", "write"))

    def test_frappe_permission_engine_enforces_erpnext_finance_custom_docperms(self):
        from egid_core.install import ensure_erpnext_finance_doc_permissions
        ensure_erpnext_finance_doc_permissions()

        cases = [
            ("finance-only@example.test", {"EGID Finance Officer"}, True, True),
            ("owner-only@example.test", {"EGID Owner"}, True, False),
            ("owner-finance@example.test", {"EGID Owner", "EGID Finance Officer"}, True, False),
            ("system-only@example.test", {"System Manager"}, False, False),
            ("system-finance@example.test", {"System Manager", "EGID Finance Officer"}, False, False),
            ("pm-finance@example.test", {"EGID Project Manager", "EGID Finance Officer"}, False, False),
        ]
        invoice_doc = frappe.get_doc({"doctype": "Sales Invoice"})
        for user, roles, can_read, can_write in cases:
            with (
                patch.dict(frappe.session, {"user": user}),
                patch("frappe.permissions.get_roles", return_value=roles),
                patch("egid_core.permissions.frappe.get_roles", return_value=roles),
                patch("egid_core.security.frappe.log_error"),
                patch("egid_core.security.frappe.logger"),
            ):
                self.assertEqual(
                    frappe.has_permission("Sales Invoice", "read", doc=invoice_doc, user=user),
                    can_read, user,
                )
                self.assertEqual(
                    frappe.has_permission("Sales Invoice", "write", doc=invoice_doc, user=user),
                    can_write, user,
                )

        ledger_doc = frappe.get_doc({"doctype": "GL Entry"})
        with (
            patch.dict(frappe.session, {"user": "finance-only@example.test"}),
            patch("frappe.permissions.get_roles", return_value={"EGID Finance Officer"}),
            patch("egid_core.permissions.frappe.get_roles", return_value={"EGID Finance Officer"}),
        ):
            self.assertTrue(frappe.has_permission("GL Entry", "read", doc=ledger_doc, user="finance-only@example.test"))
            self.assertFalse(frappe.has_permission("GL Entry", "write", doc=ledger_doc, user="finance-only@example.test"))

    def test_financial_report_definitions_are_hidden_from_nonfinance_roles(self):
        from egid_core.install import ensure_erpnext_finance_doc_permissions
        ensure_erpnext_finance_doc_permissions()
        from egid_core.permissions import (
            erpnext_financial_report_has_permission,
            erpnext_financial_report_query,
        )
        self.assertIn(
            "egid_core.permissions.erpnext_financial_report_has_permission",
            frappe.get_hooks("has_permission").get("Report", []),
        )
        report = frappe._dict(ref_doctype="Sales Invoice")
        for role in ("EGID Owner", "EGID Finance Officer"):
            permission = frappe.db.get_value(
                "Custom DocPerm",
                {"parent": "Report", "role": role, "permlevel": 0, "if_owner": 0},
                ["read", "write", "create", "delete"],
                as_dict=True,
            )
            self.assertTrue(permission and permission.read, role)
            self.assertFalse(permission.write or permission.create or permission.delete, role)
        with (
            patch("egid_core.permissions.frappe.get_roles", return_value={"EGID Finance Officer"}),
        ):
            self.assertTrue(erpnext_financial_report_has_permission(report, "finance-report@example.test", "read"))
            self.assertIsNone(erpnext_financial_report_query("finance-report@example.test"))
        with (
            patch("egid_core.permissions.frappe.get_roles", return_value={"EGID Owner"}),
        ):
            self.assertTrue(erpnext_financial_report_has_permission(report, "owner-report@example.test", "read"))
            self.assertFalse(erpnext_financial_report_has_permission(report, "owner-report@example.test", "write"))
        raw_sql_report = frappe._dict(ref_doctype="User", report_type="Query Report")
        with (
            patch("egid_core.permissions.frappe.get_roles", return_value={"System Manager"}),
            patch("egid_core.security.frappe.log_error"),
            patch("egid_core.security.frappe.logger"),
        ):
            self.assertFalse(erpnext_financial_report_has_permission(report, "system-report@example.test", "read"))
            self.assertFalse(erpnext_financial_report_has_permission(raw_sql_report, "system-report@example.test", "read"))
            query = erpnext_financial_report_query("system-report@example.test")
            self.assertIn("not in", query)
            self.assertIn("Query Report", query)
            self.assertIn("Script Report", query)

    def test_system_manager_conflicts_are_denied_on_all_financial_parent_records(self):
        from egid_core.permissions import (
            egid_project_has_permission, egid_project_query,
            license_compliance_has_permission, license_compliance_query,
            service_request_has_permission, service_request_query,
        )
        roles = {"System Manager", "EGID Finance Officer"}
        user = "system-finance-matrix@example.test"
        with (
            patch("frappe.get_roles", return_value=roles),
            patch("egid_core.security.frappe.log_error"),
            patch("egid_core.security.frappe.logger"),
        ):
            self.assertEqual(service_request_query(user), "1=0")
            self.assertFalse(service_request_has_permission(frappe._dict(), user, "read"))
            self.assertEqual(egid_project_query(user), "1=0")
            self.assertFalse(egid_project_has_permission(frappe._dict(), user, "read"))
            self.assertEqual(license_compliance_query(user), "1=0")
            self.assertFalse(license_compliance_has_permission(frappe._dict(), user, "read"))

        # Owner + System Manager is also denied so a super-role cannot inherit
        # the Owner's protected field-level read grant.
        roles = {"System Manager", "EGID Owner"}
        with (
            patch("frappe.get_roles", return_value=roles),
            patch("egid_core.security.frappe.log_error"),
            patch("egid_core.security.frappe.logger"),
        ):
            self.assertEqual(service_request_query(user), "1=0")
            self.assertFalse(service_request_has_permission(frappe._dict(), user, "read"))
            self.assertEqual(egid_project_query(user), "1=0")
            self.assertFalse(egid_project_has_permission(frappe._dict(), user, "read"))
            self.assertEqual(license_compliance_query(user), "1=0")
            self.assertFalse(license_compliance_has_permission(frappe._dict(), user, "read"))

    def test_denied_attempt_audit_contains_identity_and_action_not_financial_payload(self):
        roles = {"System Manager", "EGID Finance Officer"}
        with (
            patch("egid_core.security.frappe.get_roles", return_value=roles),
            patch.dict(frappe.session, {"user": "sys-finance@example.test"}),
            patch("egid_core.security.frappe.log_error") as log_error,
            patch("egid_core.security.frappe.logger") as security_logger,
            patch("egid_core.security.frappe.throw", side_effect=frappe.PermissionError),
        ):
            with self.assertRaises(frappe.PermissionError):
                require_finance_operator("commission.receipt.create")
        security_logger.return_value.warning.assert_called_once()
        message = log_error.call_args.kwargs["message"]
        self.assertIn("sys-finance@example.test", message)
        self.assertIn("System Manager", message)
        self.assertIn("EGID Finance Officer", message)
        self.assertIn("commission.receipt.create", message)
        self.assertNotIn("payment_reference", message)
        self.assertNotIn("amount", message.lower())

    def test_brokerage_execution_and_mandate_approval_are_separate(self):
        from egid_core.security import require_brokerage_operator, require_brokerage_mandate_approver

        self._check(require_brokerage_operator, "broker-only@example.test",
                    {"EGID Brokerage Officer"}, "brokerage.execute", True)
        for suffix, conflict in (
            ("system", "System Manager"),
            ("owner", "EGID Owner"),
            ("finance", "EGID Finance Officer"),
            ("project", "EGID Project Manager"),
            ("verifier", "EGID Verification Officer"),
            ("auditor", "EGID Read Only Auditor"),
        ):
            self._check(require_brokerage_operator, f"broker-conflict-{suffix}@example.test",
                        {"EGID Brokerage Officer", conflict}, "brokerage.execute.conflict", False)

        self._check(require_brokerage_mandate_approver, "mandate-approver@example.test",
                    {"System Manager"}, "brokerage.mandate.approve", True)
        for suffix, conflict in (
            ("broker", "EGID Brokerage Officer"),
            ("owner", "EGID Owner"),
            ("finance", "EGID Finance Officer"),
            ("project", "EGID Project Manager"),
            ("verifier", "EGID Verification Officer"),
            ("auditor", "EGID Read Only Auditor"),
        ):
            self._check(require_brokerage_mandate_approver, f"mandate-conflict-{suffix}@example.test",
                        {"System Manager", conflict}, "brokerage.mandate.approve.conflict", False)
        self._check(require_brokerage_mandate_approver, "Administrator",
                    {"System Manager"}, "brokerage.mandate.approve.admin", False)

    def test_project_management_and_verification_roles_are_mutually_exclusive(self):
        from egid_core.security import require_project_manager, require_verification_officer

        project_manager_allowed = {"EGID Project Manager"}
        self._check(require_project_manager, "pm-only@example.test", project_manager_allowed,
                    "project.manager", True)
        for suffix, roles in (
            ("system", {"System Manager", "EGID Project Manager"}),
            ("owner", {"EGID Owner", "EGID Project Manager"}),
            ("finance", {"EGID Finance Officer", "EGID Project Manager"}),
            ("verifier", {"EGID Verification Officer", "EGID Project Manager"}),
            ("brokerage", {"EGID Brokerage Officer", "EGID Project Manager"}),
            ("auditor", {"EGID Read Only Auditor", "EGID Project Manager"}),
        ):
            self._check(require_project_manager, f"pm-conflict-{suffix}@example.test", roles,
                        "project.manager.conflict", False)

        self._check(require_verification_officer, "verifier-only@example.test",
                    {"EGID Verification Officer"}, "verification.approve", True)
        for suffix, roles in (
            ("system", {"System Manager", "EGID Verification Officer"}),
            ("owner", {"EGID Owner", "EGID Verification Officer"}),
            ("finance", {"EGID Finance Officer", "EGID Verification Officer"}),
            ("project", {"EGID Project Manager", "EGID Verification Officer"}),
            ("brokerage", {"EGID Brokerage Officer", "EGID Verification Officer"}),
            ("auditor", {"EGID Read Only Auditor", "EGID Verification Officer"}),
        ):
            self._check(require_verification_officer, f"verifier-conflict-{suffix}@example.test",
                        roles, "verification.approve.conflict", False)

    def test_denial_message_is_generic_and_does_not_disclose_internal_policy_details(self):
        with (
            patch("egid_core.security.frappe.get_roles", return_value={"EGID Owner", "EGID Finance Officer"}),
            patch.dict(frappe.session, {"user": "dual-role@example.test"}),
            patch("egid_core.security.frappe.log_error"),
            patch("egid_core.security.frappe.logger"),
            patch("egid_core.security.frappe.throw", side_effect=frappe.PermissionError) as thrown,
        ):
            with self.assertRaises(frappe.PermissionError):
                require_finance_operator("test.generic.error")
        message = thrown.call_args.args[0]
        self.assertIn("not authorized", message)
        self.assertNotIn("EGID Owner", message)
        self.assertNotIn("EGID Finance Officer", message)

    def test_customer_write_guard_rejects_staff_and_mixed_role_accounts(self):
        from egid_core.security import require_egid_client

        self._check(
            require_egid_client, "client-only@example.test",
            {"EGID Client"}, "client.submission", True,
        )
        denied = (
            ("Guest", set()),
            ("Administrator", {"System Manager", "EGID Client"}),
            ("client-finance@example.test", {"EGID Client", "EGID Finance Officer"}),
            ("client-owner@example.test", {"EGID Client", "EGID Owner"}),
            ("client-staff@example.test", {"EGID Client", "EGID Project Manager"}),
            ("staff-only@example.test", {"EGID Brokerage Officer"}),
        )
        for user, roles in denied:
            self._check(
                require_egid_client, user, roles, "client.submission.denied", False,
            )

    def test_customer_submission_apis_deny_non_customer_accounts_before_writes(self):
        from egid_core.api.v1 import assets, requests

        with (
            patch.dict(frappe.session, {"user": "egid.finance@example.test"}),
            patch("egid_core.security.frappe.get_roles", return_value={"EGID Finance Officer"}),
            patch("egid_core.security.frappe.log_error"),
            patch("egid_core.security.frappe.logger"),
            patch("egid_core.api.v1.assets.frappe.get_doc") as asset_get_doc,
            self.assertRaises(frappe.PermissionError),
        ):
            assets.submit_asset(
                asset_title="Test asset", asset_type="Factory", city="Cairo",
            )
        asset_get_doc.assert_not_called()

        with (
            patch.dict(frappe.session, {"user": "egid.expert@example.test"}),
            patch("egid_core.security.frappe.get_roles", return_value={"EGID Expert"}),
            patch("egid_core.security.frappe.log_error"),
            patch("egid_core.security.frappe.logger"),
            patch("egid_core.api.v1.requests.frappe.get_doc") as request_get_doc,
            self.assertRaises(frappe.PermissionError),
        ):
            requests.create_service_request(
                request_type="Industrial Opportunity", subject="Test",
                contact_name="Test", contact_data_consent=1,
            )
        request_get_doc.assert_not_called()

    def test_project_dashboard_and_reference_link_reject_conflicted_actors(self):
        from egid_core.api.v1.projects import (
            _get_project_dashboard_filters,
            _require_project_link_access,
        )

        for user, roles in (
            ("pm-finance@example.test", {"EGID Project Manager", "EGID Finance Officer"}),
            ("system-finance@example.test", {"System Manager", "EGID Finance Officer"}),
            ("pm-owner@example.test", {"EGID Project Manager", "EGID Owner"}),
        ):
            with (
                patch.dict(frappe.session, {"user": user}),
                patch("egid_core.security.frappe.get_roles", return_value=roles),
                patch("egid_core.security.frappe.log_error"),
                patch("egid_core.security.frappe.logger"),
            ):
                with self.assertRaises(frappe.PermissionError):
                    _get_project_dashboard_filters(user, roles)
                with self.assertRaises(frappe.PermissionError):
                    _require_project_link_access(
                        "EGID Service Request",
                        frappe._dict({"name": "EGID-TEST-PROJECT"}),
                        user=user,
                        roles=roles,
                    )

    def test_asset_inquiry_and_expert_session_requests_reject_non_customer_roles(self):
        from egid_core.api.v1 import assets, expert_sessions

        with (
            patch.dict(frappe.session, {"user": "egid.finance@example.test"}),
            patch("egid_core.security.frappe.get_roles", return_value={"EGID Finance Officer"}),
            patch("egid_core.security.frappe.log_error"),
            patch("egid_core.security.frappe.logger"),
            patch("egid_core.api.v1.assets.frappe.get_doc") as get_doc,
        ):
            with self.assertRaises(frappe.PermissionError):
                assets.submit_inquiry(
                    asset="EGID-AST-1", subject="Test", contact_name="Test",
                    contact_phone="01000000000",
                )
            get_doc.assert_not_called()

        with (
            patch.dict(frappe.session, {"user": "egid.finance@example.test"}),
            patch("egid_core.security.frappe.get_roles", return_value={"EGID Finance Officer"}),
            patch("egid_core.security.frappe.log_error"),
            patch("egid_core.security.frappe.logger"),
        ):
            with self.assertRaises(frappe.PermissionError):
                expert_sessions.request_expert_session(payload={})

    def test_expert_staff_actions_reject_conflicted_staff_roles(self):
        from egid_core.api.v1.expert_sessions import _require_expert_staff

        for user, roles in (
            ("pm-finance@example.test", {"EGID Project Manager", "EGID Finance Officer"}),
            ("owner-pm@example.test", {"EGID Owner", "EGID Project Manager"}),
            ("system-verifier@example.test", {"System Manager", "EGID Verification Officer"}),
        ):
            with (
                patch.dict(frappe.session, {"user": user}),
                patch("egid_core.security.frappe.get_roles", return_value=roles),
                patch("egid_core.security.frappe.log_error"),
                patch("egid_core.security.frappe.logger"),
            ):
                with self.assertRaises(frappe.PermissionError):
                    _require_expert_staff(roles)

    def test_system_manager_governance_guard_rejects_mixed_business_roles(self):
        from egid_core.security import require_system_manager

        self._check(
            require_system_manager, "governance-admin@example.test",
            {"System Manager"}, "governance.approve", True,
        )
        conflicts = (
            "EGID Owner", "EGID Finance Officer", "EGID Project Manager",
            "EGID Verification Officer", "EGID Brokerage Officer",
            "EGID Read Only Auditor", "EGID Client", "EGID Expert",
            "EGID Consultant",
        )
        for role in conflicts:
            self._check(
                require_system_manager, f"system-{role.lower().replace(' ', '-')}@example.test",
                {"System Manager", role}, "governance.approve.conflict", False,
            )
        self._check(
            require_system_manager, "Administrator", {"System Manager"},
            "governance.approve.administrator", False,
        )

    def test_ai_operations_access_rejects_mixed_business_roles(self):
        from egid_core.api.v1.ai_operations import (
            _require_manager_admin, _require_operations_access,
        )

        for user, roles, allowed_operations, allowed_admin in (
            ("ai-manager@example.test", {"EGID AI Operations Manager"}, True, True),
            ("ai-supervisor@example.test", {"EGID AI Agent Supervisor"}, True, False),
            ("ai-finance@example.test", {"EGID AI Operations Manager", "EGID Finance Officer"}, False, False),
            ("system-finance@example.test", {"System Manager", "EGID Finance Officer"}, False, False),
            ("Administrator", {"System Manager"}, False, False),
        ):
            with (
                patch.dict(frappe.session, {"user": user}),
                patch("egid_core.api.v1.ai_operations.frappe.get_roles", return_value=roles),
            ):
                if allowed_operations:
                    self.assertEqual(_require_operations_access(), user)
                else:
                    with self.assertRaises(frappe.PermissionError):
                        _require_operations_access()
                if allowed_admin:
                    self.assertEqual(_require_manager_admin(), user)
                else:
                    with self.assertRaises(frappe.PermissionError):
                        _require_manager_admin()

    def test_compliance_doc_access_is_limited_to_separated_project_and_verification_roles(self):
        from egid_core.permissions import (
            license_compliance_has_permission, license_compliance_query,
        )

        meta = frappe.get_meta("EGID License Compliance Record")
        self.assertFalse(
            any(permission.role == "System Manager" and permission.permlevel == 0
                and (permission.read or permission.write or permission.create)
                for permission in meta.permissions),
            "System Manager must not receive direct compliance DocType access.",
        )
        cases = (
            ("pm-compliance@example.test", {"EGID Project Manager"}, True),
            ("verifier-compliance@example.test", {"EGID Verification Officer"}, True),
            ("system-compliance@example.test", {"System Manager"}, False),
            ("owner-compliance@example.test", {"EGID Owner"}, False),
            ("finance-compliance@example.test", {"EGID Finance Officer"}, False),
            ("auditor-compliance@example.test", {"EGID Read Only Auditor"}, False),
            ("broker-compliance@example.test", {"EGID Brokerage Officer"}, False),
            ("pm-verifier-compliance@example.test",
             {"EGID Project Manager", "EGID Verification Officer"}, False),
            ("pm-finance-compliance@example.test",
             {"EGID Project Manager", "EGID Finance Officer"}, False),
        )
        doc = frappe._dict(doctype="EGID License Compliance Record")
        for user, roles, allowed in cases:
            with (
                patch("egid_core.permissions.frappe.get_roles", return_value=roles),
                patch("egid_core.security.frappe.log_error"),
                patch("egid_core.security.frappe.logger"),
            ):
                result = license_compliance_has_permission(doc, user, "read")
                self.assertIs(result, True if allowed else False, user)
                query = license_compliance_query(user)
                self.assertEqual(query is None, allowed, user)

    def test_expert_session_controller_rejects_mixed_staff_identity(self):
        from egid_core.egid_services.doctype.egid_expert_session.egid_expert_session import (
            EGIDExpertSession,
        )

        doc = EGIDExpertSession({"doctype": "EGID Expert Session"})
        with (
            patch.dict(frappe.session, {"user": "system-finance-expert@example.test"}),
            patch("frappe.get_roles", return_value={"System Manager", "EGID Finance Officer"}),
            patch("egid_core.security.frappe.log_error"),
            patch("egid_core.security.frappe.logger"),
            patch("egid_core.security.frappe.throw", side_effect=frappe.PermissionError),
        ):
            with self.assertRaises(frappe.PermissionError):
                doc.validate()

    def test_finance_policy_controller_rejects_mixed_system_manager_identity(self):
        from egid_core.egid_finance.doctype.egid_finance_policy.egid_finance_policy import (
            EGIDFinancePolicy,
        )

        doc = EGIDFinancePolicy({"doctype": "EGID Finance Policy"})
        with (
            patch.dict(frappe.session, {"user": "system-finance-policy@example.test"}),
            patch("egid_core.security.frappe.get_roles", return_value={"System Manager", "EGID Finance Officer"}),
            patch("egid_core.security.frappe.log_error"),
            patch("egid_core.security.frappe.logger"),
            patch("egid_core.security.frappe.throw", side_effect=frappe.PermissionError),
        ):
            with self.assertRaises(frappe.PermissionError):
                doc.validate()

    def test_project_controller_denies_direct_creation_by_non_project_managers(self):
        from egid_core.egid_projects.doctype.egid_project.egid_project import EGIDProject

        doc = EGIDProject({"doctype": "EGID Project", "project_title": "Blocked direct creation"})
        with (
            patch.dict(frappe.session, {"user": "verifier-project@example.test"}),
            patch("egid_core.security.frappe.get_roles", return_value={"EGID Verification Officer"}),
            patch("egid_core.security.frappe.log_error"),
            patch("egid_core.security.frappe.logger"),
            patch("egid_core.security.frappe.throw", side_effect=frappe.PermissionError),
        ):
            with self.assertRaises(frappe.PermissionError):
                doc.validate()

    def test_project_controller_denies_unflagged_system_manager_direct_updates(self):
        from egid_core.egid_projects.doctype.egid_project.egid_project import EGIDProject

        doc = EGIDProject({"doctype": "EGID Project", "name": "EGID-PRJ-TEST"})
        with (
            patch.dict(frappe.session, {"user": "system-project@example.test"}),
            patch("egid_core.security.frappe.get_roles", return_value={"System Manager"}),
            patch("egid_core.security.frappe.log_error"),
            patch("egid_core.security.frappe.logger"),
            patch("egid_core.security.frappe.throw", side_effect=frappe.PermissionError),
        ):
            with self.assertRaises(frappe.PermissionError):
                doc.validate()

    def test_service_catalog_controller_rejects_conflicted_system_manager(self):
        from egid_core.egid_services.doctype.egid_service_catalog_item.egid_service_catalog_item import (
            EGIDServiceCatalogItem,
        )

        doc = EGIDServiceCatalogItem({
            "doctype": "EGID Service Catalog Item",
            "service_code": "conflicted_catalog_test",
            "availability_status": "قيد الإعداد",
            "publication_status": "Draft",
            "indexing_status": "Noindex",
        })
        with (
            patch.dict(frappe.session, {"user": "system-finance-catalog@example.test"}),
            patch("frappe.get_roles", return_value={"System Manager", "EGID Finance Officer"}),
            patch("egid_core.security.frappe.log_error"),
            patch("egid_core.security.frappe.logger"),
            patch("egid_core.security.frappe.throw", side_effect=frappe.PermissionError),
        ):
            with self.assertRaises(frappe.PermissionError):
                doc.validate()

    def test_expert_availability_controller_rejects_conflicted_staff_identity(self):
        from egid_core.egid_services.doctype.egid_expert_availability.egid_expert_availability import (
            EGIDExpertAvailability,
        )

        doc = EGIDExpertAvailability({"doctype": "EGID Expert Availability"})
        with (
            patch.dict(frappe.session, {"user": "pm-finance-availability@example.test"}),
            patch("frappe.get_roles", return_value={"EGID Project Manager", "EGID Finance Officer"}),
            patch("egid_core.security.frappe.log_error"),
            patch("egid_core.security.frappe.logger"),
            patch("egid_core.security.frappe.throw", side_effect=frappe.PermissionError),
        ):
            with self.assertRaises(frappe.PermissionError):
                doc.validate()

    def test_asset_and_inquiry_doc_controllers_reject_finance_only_creation(self):
        from egid_core.egid_core.doctype.egid_industrial_asset.egid_industrial_asset import (
            EGIDIndustrialAsset,
        )
        from egid_core.egid_core.doctype.egid_asset_inquiry.egid_asset_inquiry import (
            EGIDAssetInquiry,
        )
        from egid_core.privacy import build_contact_data_consent_snapshot

        actors = (
            ("finance-asset@example.test", EGIDIndustrialAsset({
                "doctype": "EGID Industrial Asset", "asset_title": "Blocked asset",
                "asset_type": "Factory",
            })),
            ("finance-inquiry@example.test", EGIDAssetInquiry({
                "doctype": "EGID Asset Inquiry", "asset": "EGID-AST-TEST",
                **build_contact_data_consent_snapshot(),
            })),
        )
        for user, doc in actors:
            with (
                patch.dict(frappe.session, {"user": user}),
                patch("frappe.get_roles", return_value={"EGID Finance Officer"}),
                patch("egid_core.security.frappe.log_error"),
                patch("egid_core.security.frappe.logger"),
                patch("egid_core.security.frappe.throw", side_effect=frappe.PermissionError),
                patch(
                    "egid_core.egid_core.doctype.egid_asset_inquiry.egid_asset_inquiry.frappe.get_doc",
                    return_value=frappe._dict(publication_status="Published", verification_status="Verified"),
                ),
            ):
                with self.assertRaises(frappe.PermissionError):
                    doc.validate()

    def test_mixed_system_manager_cannot_edit_existing_industrial_asset(self):
        from egid_core.egid_core.doctype.egid_industrial_asset.egid_industrial_asset import (
            EGIDIndustrialAsset,
        )

        doc = EGIDIndustrialAsset({
            "doctype": "EGID Industrial Asset", "name": "EGID-AST-TEST",
            "asset_title": "Existing asset",
        })
        with (
            patch.dict(frappe.session, {"user": "system-finance-asset@example.test"}),
            patch("frappe.get_roles", return_value={"System Manager", "EGID Finance Officer"}),
            patch("egid_core.security.frappe.log_error"),
            patch("egid_core.security.frappe.logger"),
            patch("egid_core.security.frappe.throw", side_effect=frappe.PermissionError),
        ):
            with self.assertRaises(frappe.PermissionError):
                doc.validate()

    def test_service_request_doc_controller_rejects_non_customer_creation_and_unflagged_updates(self):
        from egid_core.egid_services.doctype.egid_service_request.egid_service_request import (
            EGIDServiceRequest,
        )

        new_request = EGIDServiceRequest({
            "doctype": "EGID Service Request",
            "contact_name": "Finance Actor",
            "contact_email": "finance@example.test",
            "contact_data_consent": 1,
        })
        with (
            patch.dict(frappe.session, {"user": "finance-request@example.test"}),
            patch("frappe.get_roles", return_value={"EGID Finance Officer"}),
            patch("egid_core.security.frappe.log_error"),
            patch("egid_core.security.frappe.logger"),
            patch("egid_core.security.frappe.throw", side_effect=frappe.PermissionError),
        ):
            with self.assertRaises(frappe.PermissionError):
                new_request.validate()

        existing_request = EGIDServiceRequest({
            "doctype": "EGID Service Request", "name": "EGID-SR-TEST",
        })
        with (
            patch.dict(frappe.session, {"user": "pm-request@example.test"}),
            patch("frappe.get_roles", return_value={"EGID Project Manager"}),
            patch("egid_core.security.frappe.log_error"),
            patch("egid_core.security.frappe.logger"),
            patch("egid_core.security.frappe.throw", side_effect=frappe.PermissionError),
        ):
            with self.assertRaises(frappe.PermissionError):
                existing_request.validate()

    def test_all_egid_actor_domains_are_mutually_separated(self):
        from egid_core.security import has_conflicted_egid_roles

        conflicts = (
            {"System Manager", "EGID Brokerage Officer"},
            {"EGID Owner", "EGID Expert"},
            {"EGID Finance Officer", "EGID Client"},
            {"EGID Project Manager", "EGID Consultant"},
            {"EGID Verification Officer", "EGID AI Operations Manager"},
            {"EGID Brokerage Officer", "EGID Read Only Auditor"},
            {"EGID Client", "EGID Expert"},
        )
        for roles in conflicts:
            self.assertTrue(has_conflicted_egid_roles(roles), sorted(roles))
        self.assertFalse(has_conflicted_egid_roles({"EGID Expert", "EGID Consultant"}))
        self.assertFalse(has_conflicted_egid_roles({"EGID AI Operations Manager"}))

    def test_row_level_queries_deny_conflicted_staff_and_customer_identities(self):
        from egid_core.permissions import (
            asset_inquiry_query, expert_session_query, service_request_query,
        )

        cases = (
            ("mixed-system-broker@example.test", {"System Manager", "EGID Brokerage Officer"}),
            ("mixed-client-expert@example.test", {"EGID Client", "EGID Expert"}),
            ("mixed-pm-finance@example.test", {"EGID Project Manager", "EGID Finance Officer"}),
        )
        for user, roles in cases:
            with patch("egid_core.permissions.frappe.get_roles", return_value=roles):
                self.assertEqual(asset_inquiry_query(user), "1=0")
                self.assertEqual(service_request_query(user), "1=0")
                self.assertEqual(expert_session_query(user), "1=0")

    def test_rc7_stage_template_cannot_be_published_by_direct_project_manager_edit(self):
        from egid_core.egid_projects.doctype.egid_project_stage_template.egid_project_stage_template import (
            EGIDProjectStageTemplate,
        )

        doc = EGIDProjectStageTemplate({
            "doctype": "EGID Project Stage Template",
            "name": "RC7-STAGE-TEST",
            "publication_status": "Published",
            "review_status": "Approved",
            "indexing_status": "Index",
            "mapping_status": "Approved",
        })
        doc.get_doc_before_save = lambda: frappe._dict({
            "publication_status": "Draft",
            "review_status": "Pending Review",
            "indexing_status": "Noindex",
            "mapping_status": "Pending Review",
            "mapped_lifecycle_stage": "Opportunity",
            "review_notes": "",
        })
        with (
            patch.dict(frappe.session, {"user": "pm-rc7@example.test"}),
            patch("frappe.get_roles", return_value={"EGID Project Manager"}),
            patch("egid_core.security.frappe.log_error"),
            patch("egid_core.security.frappe.logger"),
            patch("egid_core.security.frappe.throw", side_effect=frappe.PermissionError),
        ):
            with self.assertRaises(frappe.PermissionError):
                doc.validate()

    def test_rc7_template_governance_rejects_mixed_system_manager_identity(self):
        from egid_core.egid_projects.doctype.egid_operating_workflow_template.egid_operating_workflow_template import (
            EGIDOperatingWorkflowTemplate,
        )

        doc = EGIDOperatingWorkflowTemplate({
            "doctype": "EGID Operating Workflow Template",
            "name": "RC7-WORKFLOW-TEST",
        })
        with (
            patch.dict(frappe.session, {"user": "system-finance-rc7@example.test"}),
            patch("frappe.get_roles", return_value={"System Manager", "EGID Finance Officer"}),
            patch("egid_core.security.frappe.log_error"),
            patch("egid_core.security.frappe.logger"),
            patch("egid_core.security.frappe.throw", side_effect=frappe.PermissionError),
        ):
            with self.assertRaises(frappe.PermissionError):
                doc.validate()

    def test_project_assignee_validators_reject_mixed_and_external_identities(self):
        from egid_core.api.v1.projects import (
            _validate_milestone_assignee, _validate_project_manager,
        )

        for validator, user, roles in (
            (_validate_project_manager, "pm-finance-target@example.test",
             {"EGID Project Manager", "EGID Finance Officer"}),
            (_validate_milestone_assignee, "broker-client-target@example.test",
             {"EGID Brokerage Officer", "EGID Client"}),
        ):
            with (
                patch("egid_core.security.frappe.db.exists", return_value=True),
                patch("egid_core.security.frappe.db.get_value", return_value=1),
                patch("egid_core.security.frappe.get_roles", return_value=roles),
                patch("egid_core.security.frappe.log_error"),
                patch("egid_core.security.frappe.logger"),
                patch("egid_core.security.frappe.throw", side_effect=frappe.PermissionError),
            ):
                with self.assertRaises(frappe.PermissionError):
                    validator(user)

    def test_project_manager_field_cannot_be_changed_outside_assignment_api(self):
        from egid_core.egid_projects.doctype.egid_project.egid_project import EGIDProject

        doc = EGIDProject({
            "doctype": "EGID Project", "name": "EGID-PRJ-ASSIGNMENT-TEST",
            "project_manager": "new-pm@example.test",
        })
        doc.get_doc_before_save = lambda: frappe._dict(
            project_manager="old-pm@example.test", milestones=[], responsibilities=[],
        )
        with (
            patch.dict(frappe.session, {"user": "project-manager@example.test"}),
            patch("frappe.get_roles", return_value={"EGID Project Manager"}),
            patch("egid_core.security.frappe.db.exists", return_value=True),
            patch("egid_core.security.frappe.db.get_value", return_value=1),
            patch("egid_core.security.frappe.log_error"),
            patch("egid_core.security.frappe.logger"),
            patch("egid_core.security.frappe.throw", side_effect=frappe.PermissionError),
        ):
            with self.assertRaises(frappe.PermissionError):
                doc.validate()

    def test_customer_cannot_submit_asset_inquiry_without_explicit_consent(self):
        from egid_core.api.v1.assets import submit_inquiry

        with (
            patch.dict(frappe.session, {"user": "client-no-consent@example.test"}),
            patch("egid_core.security.frappe.get_roles", return_value={"EGID Client"}),
        ):
            with self.assertRaises(frappe.ValidationError):
                submit_inquiry(
                    asset="EGID-AST-1", subject="Inquiry", contact_name="Client",
                    contact_phone="01000000000",
                )

    def test_customer_portal_api_rejects_customer_plus_internal_role(self):
        from egid_core.api.v1.projects import get_my_egid_portal_overview

        with (
            patch.dict(frappe.session, {"user": "client-finance-portal@example.test"}),
            patch("egid_core.security.frappe.get_roles", return_value={"EGID Client", "EGID Finance Officer"}),
            patch("egid_core.security.frappe.log_error"),
            patch("egid_core.security.frappe.logger"),
        ):
            with self.assertRaises(frappe.PermissionError):
                get_my_egid_portal_overview()

    def test_brokerage_case_and_deal_reject_direct_system_manager_writes(self):
        from egid_core.egid_brokerage.doctype.egid_brokerage_case.egid_brokerage_case import (
            EGIDBrokerageCase,
        )
        from egid_core.egid_brokerage.doctype.egid_brokerage_deal.egid_brokerage_deal import (
            EGIDBrokerageDeal,
        )

        case = EGIDBrokerageCase({"doctype": "EGID Brokerage Case"})
        deal = EGIDBrokerageDeal({"doctype": "EGID Brokerage Deal"})
        with (
            patch.dict(frappe.session, {"user": "system-brokerage@example.test"}),
            patch("egid_core.security.frappe.get_roles", return_value={"System Manager"}),
            patch("egid_core.security.frappe.log_error"),
            patch("egid_core.security.frappe.logger"),
            patch("egid_core.security.frappe.throw", side_effect=frappe.PermissionError),
        ):
            with self.assertRaises(frappe.PermissionError):
                case.validate()
            with self.assertRaises(frappe.PermissionError):
                deal.before_insert()

    def test_brokerage_mandate_cannot_be_created_by_governance_actor(self):
        from egid_core.egid_brokerage.doctype.egid_brokerage_mandate.egid_brokerage_mandate import (
            EGIDBrokerageMandate,
        )

        doc = EGIDBrokerageMandate({"doctype": "EGID Brokerage Mandate"})
        with (
            patch.dict(frappe.session, {"user": "system-mandate@example.test"}),
            patch("egid_core.security.frappe.get_roles", return_value={"System Manager"}),
            patch("egid_core.security.frappe.log_error"),
            patch("egid_core.security.frappe.logger"),
            patch("egid_core.security.frappe.throw", side_effect=frappe.PermissionError),
        ):
            with self.assertRaises(frappe.PermissionError):
                doc.validate()



    def test_brokerage_deal_permissions_exclude_finance_officer(self):
        permissions = frappe.get_meta("EGID Brokerage Deal").permissions
        finance_rows = [
            row for row in permissions if row.role == "EGID Finance Officer"
        ]
        self.assertFalse(
            any(row.read or row.write or row.create or row.delete for row in finance_rows),
            "Finance Officer must not receive broad Brokerage Deal DocType access.",
        )
        custom_finance_rows = frappe.get_all(
            "Custom DocPerm",
            filters={"parent": "EGID Brokerage Deal", "role": "EGID Finance Officer"},
            fields=["read", "write", "create", "delete"],
        )
        self.assertFalse(
            any(row.read or row.write or row.create or row.delete for row in custom_finance_rows),
            "No Custom DocPerm may grant Finance Officer Brokerage Deal access.",
        )
        with patch("frappe.permissions.get_roles", return_value={"EGID Finance Officer"}):
            self.assertFalse(
                frappe.has_permission(
                    "EGID Brokerage Deal", "read", user="finance-deal-denied@example.test"
                )
            )
        with patch("frappe.permissions.get_roles", return_value={"EGID Brokerage Officer"}):
            self.assertTrue(
                frappe.has_permission(
                    "EGID Brokerage Deal", "read", user="broker-deal-allowed@example.test"
                )
            )
        with patch("frappe.permissions.get_roles", return_value={"System Manager"}):
            self.assertTrue(
                frappe.has_permission(
                    "EGID Brokerage Deal", "read", user="system-manager-deal-read@example.test"
                )
            )
            self.assertFalse(
                frappe.has_permission(
                    "EGID Brokerage Deal", "write", user="system-manager-deal-write@example.test"
                )
            )
        brokerage_rows = [
            row for row in permissions if row.role == "EGID Brokerage Officer"
        ]
        self.assertTrue(any(row.read and row.write and row.create for row in brokerage_rows))
        system_manager_rows = [
            row for row in permissions if row.role == "System Manager"
        ]
        self.assertTrue(system_manager_rows)
        self.assertTrue(
            all(row.read and not row.write and not row.create for row in system_manager_rows),
            "System Manager must remain read-only at every Brokerage Deal permission level.",
        )
        auditor_rows = [
            row for row in permissions if row.role == "EGID Read Only Auditor"
        ]
        self.assertTrue(any(row.read and not row.write and not row.create for row in auditor_rows))
