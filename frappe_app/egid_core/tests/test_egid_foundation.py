from types import SimpleNamespace
from unittest.mock import Mock, patch

import frappe
from frappe.tests.utils import FrappeTestCase


class TestEGIDFoundation(FrappeTestCase):
    def test_administrator_is_not_filtered_by_egid_list_query_hooks(self):
        from egid_core.permissions import (
            asset_inquiry_query, erpnext_financial_record_query,
            erpnext_financial_report_query, egid_project_query,
            expert_availability_query, expert_session_query,
            license_compliance_query, service_request_query,
        )

        query_hooks = (
            asset_inquiry_query,
            service_request_query,
            egid_project_query,
            license_compliance_query,
            erpnext_financial_report_query,
            erpnext_financial_record_query,
            expert_session_query,
            expert_availability_query,
        )
        for query_hook in query_hooks:
            self.assertIsNone(query_hook("Administrator"), query_hook.__name__)
            self.assertTrue(query_hook("Guest"), query_hook.__name__)

    def test_core_doctypes_are_installed(self):
        self.assertTrue(frappe.db.exists("DocType", "EGID Industrial Asset"))
        self.assertTrue(frappe.db.exists("DocType", "EGID Asset Inquiry"))
        for doctype in (
            "EGID Brokerage Case", "EGID Brokerage Mandate", "EGID Brokerage Viewing",
            "EGID Brokerage Offer", "EGID Brokerage Deal",
            "EGID Brokerage Commission", "EGID Brokerage Payment Receipt",
        ):
            self.assertTrue(frappe.db.exists("DocType", doctype), doctype)

    def test_operational_roles_are_provisioned(self):
        for role in (
            "EGID Client",
            "EGID Verification Officer",
            "EGID Brokerage Officer",
            "EGID Finance Officer",
            "EGID Owner",
            "EGID Read Only Auditor",
            "EGID AI Operations Manager",
            "EGID AI Agent Supervisor",
        ):
            self.assertTrue(frappe.db.exists("Role", role), role)

    def test_internal_asset_notes_are_restricted(self):
        field = frappe.get_meta("EGID Industrial Asset").get_field("internal_notes")
        self.assertIsNotNone(field)
        self.assertEqual(field.permlevel, 1)

    def test_internal_notes_are_scoped_to_responsible_roles(self):
        expected = {
            "EGID Industrial Asset": ("internal_notes", {"System Manager", "EGID Verification Officer"}),
            "EGID Service Request": ("internal_notes", {"System Manager", "EGID Project Manager"}),
            "EGID Brokerage Case": ("qualification_notes", {"System Manager", "EGID Brokerage Officer"}),
            "EGID Brokerage Mandate": ("internal_notes", {"System Manager", "EGID Brokerage Officer"}),
            "EGID Brokerage Commission": ("internal_notes", {"EGID Finance Officer"}),
            "EGID Brokerage Payment Receipt": ("notes", {"EGID Finance Officer"}),
        }
        for doctype, (fieldname, allowed_roles) in expected.items():
            meta = frappe.get_meta(doctype)
            field = meta.get_field(fieldname)
            self.assertIsNotNone(field, f"{doctype}.{fieldname}")
            self.assertEqual(field.permlevel, 1, f"{doctype}.{fieldname}")
            for role in allowed_roles:
                permissions = [
                    p for p in meta.permissions
                    if p.role == role and p.permlevel == 1
                ]
                self.assertTrue(any(p.read and p.write for p in permissions), f"{doctype}: {role}")
            auditor = [
                p for p in meta.permissions
                if p.role == "EGID Read Only Auditor" and p.permlevel == 1
            ]
            self.assertFalse(any(p.read or p.write for p in auditor), doctype)


    def test_brokerage_deal_and_viewing_notes_are_internal(self):
        expected = {
            "EGID Brokerage Deal": ("notes",),
            "EGID Brokerage Viewing": ("notes", "location_notes"),
        }
        for doctype, fieldnames in expected.items():
            meta = frappe.get_meta(doctype)
            for fieldname in fieldnames:
                field = meta.get_field(fieldname)
                self.assertIsNotNone(field, f"{doctype}.{fieldname}")
                self.assertEqual(field.permlevel, 1, f"{doctype}.{fieldname}")
            # Deals are written by the brokerage operator only; System Manager may read them.
            writers = {"EGID Brokerage Officer"}
            if doctype != "EGID Brokerage Deal":
                writers.add("System Manager")
            for role in ("System Manager", "EGID Brokerage Officer"):
                permissions = [p for p in meta.permissions if p.role == role and p.permlevel == 1]
                self.assertTrue(any(p.read for p in permissions), f"{doctype}: {role}")
                self.assertEqual(any(p.write for p in permissions), role in writers, f"{doctype}: {role}")
            auditor = [p for p in meta.permissions if p.role == "EGID Read Only Auditor" and p.permlevel == 1]
            self.assertFalse(any(p.read or p.write for p in auditor), doctype)

    def test_service_request_finance_review_note_has_separate_access_level(self):
        meta = frappe.get_meta("EGID Service Request")
        self.assertEqual(meta.get_field("internal_notes").permlevel, 1)
        self.assertEqual(meta.get_field("consultation_transfer_reference").permlevel, 3)
        self.assertEqual(meta.get_field("consultation_payment_review_note").permlevel, 2)

        finance_base = [p for p in meta.permissions if p.role == "EGID Finance Officer" and p.permlevel == 0]
        self.assertTrue(any(p.read and not p.write and not p.create and not p.delete for p in finance_base))
        finance_review = [p for p in meta.permissions if p.role == "EGID Finance Officer" and p.permlevel == 2]
        self.assertTrue(any(p.read and not p.write for p in finance_review))
        # Finance review notes are finance-only; project managers must not read or write them.
        project_review = [p for p in meta.permissions if p.role == "EGID Project Manager" and p.permlevel == 2]
        self.assertFalse(any(p.read or p.write for p in project_review))
        finance_internal = [p for p in meta.permissions if p.role == "EGID Finance Officer" and p.permlevel == 1]
        self.assertFalse(any(p.read or p.write for p in finance_internal))


    def test_finance_cannot_directly_write_service_requests(self):
        from egid_core.permissions import service_request_has_permission

        doc = frappe._dict({
            "doctype": "EGID Service Request",
            "requested_by": "egid.customer@example.test",
        })
        with patch("frappe.get_roles", return_value=["EGID Finance Officer"]):
            self.assertFalse(service_request_has_permission(
                doc, "egid.finance@example.test", "write"
            ))
            self.assertIs(service_request_has_permission(
                doc, "egid.finance@example.test", "read"
            ), True)
        with patch("frappe.get_roles", return_value=["EGID Project Manager"]):
            self.assertIs(service_request_has_permission(
                doc, "egid.pm@example.test", "write"
            ), True)

    def test_service_request_field_visibility_uses_actual_frappe_permlevels(self):
        meta = frappe.get_meta("EGID Service Request")
        with patch("frappe.get_roles", return_value=["EGID Client"]):
            client_fields = set(meta.get_permitted_fieldnames(
                user="egid.client@example.test", permission_type="read"
            ))
        self.assertNotIn("internal_notes", client_fields)
        self.assertNotIn("consultation_payment_review_note", client_fields)
        self.assertNotIn("consultation_transfer_reference", client_fields)

        with patch("frappe.get_roles", return_value=["EGID Finance Officer"]):
            finance_fields = set(meta.get_permitted_fieldnames(
                user="egid.finance@example.test", permission_type="read"
            ))
        self.assertNotIn("internal_notes", finance_fields)
        self.assertIn("consultation_payment_review_note", finance_fields)
        self.assertIn("consultation_transfer_reference", finance_fields)

        with patch("frappe.get_roles", return_value=["EGID Project Manager"]):
            project_fields = set(meta.get_permitted_fieldnames(
                user="egid.pm@example.test", permission_type="read"
            ))
        self.assertIn("internal_notes", project_fields)
        self.assertNotIn("consultation_payment_review_note", project_fields)
        self.assertNotIn("consultation_transfer_reference", project_fields)

    def test_native_comment_permission_chain_denies_customer_timeline_reads(self):
        from frappe.permissions import has_controller_permissions

        comment = frappe._dict({
            "doctype": "Comment",
            "reference_doctype": "EGID Service Request",
            "reference_name": "EGID-TEST-REQUEST",
            "comment_type": "Edit",
        })
        egid_comment_hooks = {
            "Comment": ["egid_core.permissions.egid_comment_has_permission"],
            "*": [],
        }
        with (
            patch("frappe.get_hooks", return_value=egid_comment_hooks),
            patch("frappe.get_roles", return_value=["EGID Client"]),
        ):
            self.assertFalse(has_controller_permissions(
                comment, "read", user="egid.client@example.test"
            ))

        with (
            patch("frappe.get_hooks", return_value=egid_comment_hooks),
            patch("frappe.get_roles", return_value=["EGID Project Manager"]),
        ):
            self.assertTrue(has_controller_permissions(
                comment, "read", user="egid.pm@example.test"
            ))


        # The EGID hook must not suppress the native CRM comment permission path.
        crm_comment = frappe._dict({
            "doctype": "Comment",
            "reference_doctype": "CRM Lead",
            "reference_name": "CRM-LEAD-TEST",
            "comment_type": "Comment",
        })
        with (
            patch("frappe.get_hooks", return_value=egid_comment_hooks),
            patch("frappe.get_roles", return_value=["System Manager"]),
        ):
            self.assertTrue(has_controller_permissions(
                crm_comment, "read", user="Administrator"
            ))
            self.assertTrue(has_controller_permissions(
                crm_comment, "create", user="Administrator"
            ))

    def test_service_catalog_internal_review_notes_are_available_to_reviewers(self):
        meta = frappe.get_meta("EGID Service Catalog Item")
        self.assertEqual(meta.get_field("review_notes").permlevel, 1)
        for role in ("System Manager", "EGID Project Manager"):
            permissions = [p for p in meta.permissions if p.role == role and p.permlevel == 1]
            self.assertTrue(any(p.read and p.write for p in permissions), role)
        for role in ("EGID Consultant", "EGID Read Only Auditor"):
            permissions = [p for p in meta.permissions if p.role == role and p.permlevel == 1]
            self.assertFalse(any(p.read or p.write for p in permissions), role)

    def test_primary_business_documents_support_native_activity_timeline(self):
        tracked = (
            "EGID Industrial Asset",
            "EGID Asset Inquiry",
            "EGID Service Request",
            "EGID Brokerage Case",
            "EGID Brokerage Mandate",
            "EGID Brokerage Commission",
            "EGID Brokerage Payment Receipt",
        )
        for doctype in tracked:
            self.assertTrue(frappe.get_meta(doctype).track_changes, doctype)
        for native_timeline_doctype in ("Comment", "Version", "Communication", "ToDo", "File"):
            self.assertTrue(
                frappe.db.exists("DocType", native_timeline_doctype),
                native_timeline_doctype,
            )


    def test_internal_timeline_comments_are_hidden_from_customer_accounts(self):
        from egid_core.permissions import egid_comment_has_permission

        hook_methods = frappe.get_hooks("has_permission").get("Comment", [])
        self.assertTrue(
            any("egid_comment_has_permission" in method for method in hook_methods),
            "EGID Comment permission hook must be registered",
        )

        for doctype in ("EGID Asset Inquiry", "EGID Service Request"):
            comment = frappe._dict({
                "doctype": "Comment",
                "reference_doctype": doctype,
                "reference_name": "EGID-TEST-RECORD",
                "comment_type": "Comment",
            })
            for external_role, email in (
                ("EGID Client", "egid.client@example.test"),
                ("EGID Expert", "egid.expert@example.test"),
            ):
                with patch("frappe.get_roles", return_value=[external_role]):
                    self.assertFalse(
                        egid_comment_has_permission(comment, "read", email),
                        f"{doctype}: {external_role}",
                    )
            with patch("frappe.get_roles", return_value=["EGID Project Manager"]):
                self.assertTrue(
                    egid_comment_has_permission(comment, "read", "egid.staff@example.test"),
                    doctype,
                )

        unrelated = frappe._dict({
            "doctype": "Comment",
            "reference_doctype": "EGID Brokerage Case",
            "reference_name": "EGID-TEST-CASE",
            "comment_type": "Comment",
        })
        with patch("frappe.get_roles", return_value=["EGID Client"]):
            self.assertTrue(
                egid_comment_has_permission(unrelated, "read", "egid.client@example.test")
            )

    def test_internal_brokerage_and_finance_notes_use_field_permissions(self):
        protected = {
            "EGID Brokerage Case": ("qualification_notes", "EGID Brokerage Officer"),
            "EGID Brokerage Mandate": ("internal_notes", "EGID Brokerage Officer"),
            "EGID Brokerage Commission": ("internal_notes", "EGID Finance Officer"),
        }
        for doctype, (fieldname, authorized_role) in protected.items():
            meta = frappe.get_meta(doctype)
            field = meta.get_field(fieldname)
            self.assertIsNotNone(field, f"{doctype}.{fieldname}")
            self.assertEqual(field.permlevel, 1, f"{doctype}.{fieldname}")
            allowed = [
                p for p in meta.permissions
                if p.role == authorized_role and p.permlevel == 1
            ]
            self.assertTrue(any(p.read and p.write for p in allowed), doctype)
            auditor = [
                p for p in meta.permissions
                if p.role == "EGID Read Only Auditor" and p.permlevel == 1
            ]
            self.assertFalse(any(p.read or p.write for p in auditor), doctype)

    def test_client_inquiry_reads_are_owner_scoped_by_frappe_permission_engine(self):
        email = "egid.permission.client@example.test"
        if frappe.db.exists("User", email):
            frappe.delete_doc("User", email, force=1, ignore_permissions=True)
        user = frappe.get_doc({
            "doctype": "User",
            "email": email,
            "first_name": "EGID Permission Test Client",
            "enabled": 1,
            "user_type": "Website User",
            "send_welcome_email": 0,
        })
        user.insert(ignore_permissions=True)
        user.add_roles("EGID Client")

        self.assertTrue(frappe.has_permission(
            "EGID Asset Inquiry", "create", user=email
        ))
        # Frappe requires doctype-level read for list queries; the query hook
        # narrows those rows, while if_owner + the controller hook protect forms.
        self.assertTrue(frappe.has_permission(
            "EGID Asset Inquiry", "read", user=email
        ))
        self.assertFalse(frappe.has_permission(
            "EGID Asset Inquiry", "write", user=email
        ))

        own = frappe.get_doc({
            "doctype": "EGID Asset Inquiry",
            "requested_by": email,
            "owner": email,
        })
        other = frappe.get_doc({
            "doctype": "EGID Asset Inquiry",
            "requested_by": "another.client@example.test",
            "owner": "another.client@example.test",
        })
        from egid_core.permissions import (
            asset_inquiry_has_permission, asset_inquiry_query,
        )
        self.assertTrue(asset_inquiry_has_permission(own, email, "read"))
        self.assertFalse(asset_inquiry_has_permission(other, email, "read"))
        self.assertFalse(asset_inquiry_has_permission(own, email, "write"))
        self.assertTrue(frappe.has_permission(
            "EGID Asset Inquiry", "read", doc=own, user=email
        ))
        self.assertFalse(frappe.has_permission(
            "EGID Asset Inquiry", "read", doc=other, user=email
        ))
        self.assertIn(email, asset_inquiry_query(email))

    def test_customer_inquiry_read_is_enabled_for_owner_scoped_access(self):
        meta = frappe.get_meta("EGID Asset Inquiry")
        client_permissions = [p for p in meta.permissions if p.role == "EGID Client"]
        self.assertTrue(client_permissions)
        self.assertTrue(any(p.create and p.read and not p.write for p in client_permissions))


    def test_brokerage_records_have_required_linkage_fields(self):
        expected = {
            "EGID Brokerage Case": ("source_inquiry", "industrial_asset", "client", "assigned_broker", "status"),
            "EGID Brokerage Mandate": ("brokerage_case", "industrial_asset", "client", "commission_basis"),
            "EGID Brokerage Viewing": ("industrial_asset", "client", "scheduled_at"),
            "EGID Brokerage Offer": ("mandate", "industrial_asset", "amount", "parent_offer"),
            "EGID Brokerage Deal": ("mandate", "accepted_offer", "agreed_amount"),
            "EGID Brokerage Commission": ("deal", "commission_amount", "commission_basis", "commission_value_snapshot", "base_amount", "status"),
            "EGID Brokerage Payment Receipt": ("commission", "payment_reference", "evidence_file", "recorded_by"),
        }
        for doctype, fieldnames in expected.items():
            meta = frappe.get_meta(doctype)
            for fieldname in fieldnames:
                self.assertIsNotNone(meta.get_field(fieldname), f"{doctype}.{fieldname}")

    def test_brokerage_auditor_is_read_only_and_finance_is_separated(self):
        for doctype in (
            "EGID Brokerage Mandate", "EGID Brokerage Viewing",
            "EGID Brokerage Offer", "EGID Brokerage Deal",
        ):
            meta = frappe.get_meta(doctype)
            auditor = [p for p in meta.permissions if p.role == "EGID Read Only Auditor"]
            self.assertTrue(auditor, doctype)
            self.assertTrue(all(not p.write and not p.create and not p.delete for p in auditor), doctype)

        for doctype in ("EGID Brokerage Commission", "EGID Brokerage Payment Receipt"):
            meta = frappe.get_meta(doctype)
            auditor = [p for p in meta.permissions if p.role == "EGID Read Only Auditor"]
            self.assertFalse(any(p.read for p in auditor), doctype)
            owner = [p for p in meta.permissions if p.role == "EGID Owner" and p.permlevel == 0]
            self.assertTrue(any(p.read and not p.write and not p.create for p in owner), doctype)

        commission_meta = frappe.get_meta("EGID Brokerage Commission")
        finance = [p for p in commission_meta.permissions if p.role == "EGID Finance Officer"]
        self.assertTrue(finance)
        self.assertTrue(any(p.read and p.write and p.create for p in finance))

        mandate_meta = frappe.get_meta("EGID Brokerage Mandate")
        brokerage = [p for p in mandate_meta.permissions if p.role == "EGID Brokerage Officer"]
        self.assertTrue(brokerage)
        self.assertTrue(any(p.read and p.write and p.create for p in brokerage))

    def test_brokerage_workflow_api_is_registered(self):
        for method in (
            "qualify_brokerage_case", "assign_brokerage_case", "transition_brokerage_case",
            "submit_mandate", "approve_mandate", "transition_viewing",
            "transition_offer", "complete_deal", "confirm_deal", "return_deal", "issue_commission_invoice",
            "record_commission_receipt", "reconcile_commission_receipt",
        ):
            self.assertTrue(
                callable(frappe.get_attr(f"egid_core.api.v1.brokerage.{method}")),
                method,
            )

    def test_brokerage_mutations_are_post_only(self):
        for method in (
            "qualify_brokerage_case", "assign_brokerage_case", "transition_brokerage_case",
            "submit_mandate", "approve_mandate", "transition_viewing",
            "transition_offer", "complete_deal", "confirm_deal", "return_deal", "issue_commission_invoice",
            "record_commission_receipt", "reconcile_commission_receipt",
        ):
            fn = frappe.get_attr(f"egid_core.api.v1.brokerage.{method}")
            allowed = frappe.allowed_http_methods_for_whitelisted_func.get(fn)
            self.assertIsNotNone(allowed, method)
            self.assertEqual(set(allowed), {"POST"}, method)

    def test_reference_only_commission_invoicing_fails_closed(self):
        from egid_core.api.v1.brokerage import issue_commission_invoice

        with (
            patch.dict(frappe.session, {"user": "egid-finance-test@example.test"}),
            patch("frappe.get_roles", return_value=["EGID Finance Officer"]),
        ):
            with self.assertRaises(frappe.ValidationError):
                issue_commission_invoice("EGID-COM-TEST", "INV-REFERENCE-ONLY")

    def test_receipt_reconciliation_fails_closed_without_erpnext_and_owner_approval(self):
        from egid_core.api.v1.brokerage import reconcile_commission_receipt

        with patch("egid_core.api.v1.brokerage._require_finance_operator"):
            with self.assertRaises(frappe.ValidationError):
                reconcile_commission_receipt("EGID-RCP-TEST")

    def test_owner_approval_rechecks_current_locked_receipt_state(self):
        from egid_core.api.v1 import brokerage

        stale_doc = SimpleNamespace(
            commission="EGID-COM-TEST",
            reconciliation_status="Reconciled",
            owner_approval_status="Pending Owner Approval",
            reconciled_by="finance@example.test",
            recorded_by="first-finance@example.test",
            save=Mock(),
        )
        with (
            patch("egid_core.security.require_owner_approver"),
            patch("egid_core.api.v1.brokerage.frappe.get_doc", return_value=stale_doc),
            patch("egid_core.api.v1.brokerage._lock_brokerage_commission") as lock_commission,
            patch(
                "egid_core.api.v1.brokerage._lock_brokerage_receipt",
                return_value=frappe._dict(
                    commission="EGID-COM-TEST",
                    reconciliation_status="Reconciled",
                    owner_approval_status="Approved",
                    reconciled_by="finance@example.test",
                ),
            ),
            self.assertRaises(frappe.ValidationError),
        ):
            brokerage.review_commission_receipt_owner_approval(
                "EGID-RCP-TEST", "Approved"
            )
        lock_commission.assert_called_once_with("EGID-COM-TEST")
        stale_doc.save.assert_not_called()

    def test_finance_reconciliation_rechecks_current_locked_receipt_state(self):
        from egid_core.api.v1 import brokerage

        stale_doc = SimpleNamespace(
            commission="EGID-COM-TEST",
            reconciliation_status="Pending Reconciliation",
            owner_approval_status="Pending Owner Approval",
            reconciled_by=None,
            save=Mock(),
        )
        with (
            patch("egid_core.api.v1.brokerage._require_finance_operator"),
            patch("egid_core.api.v1.brokerage.frappe.get_doc", return_value=stale_doc),
            patch("egid_core.api.v1.brokerage._lock_brokerage_commission") as lock_commission,
            patch(
                "egid_core.api.v1.brokerage._lock_brokerage_receipt",
                return_value=frappe._dict(
                    commission="EGID-COM-TEST",
                    reconciliation_status="Reconciled",
                    owner_approval_status="Pending Owner Approval",
                    reconciled_by="finance@example.test",
                ),
            ),
            self.assertRaises(frappe.ValidationError),
        ):
            brokerage.reconcile_commission_receipt("EGID-RCP-TEST")
        lock_commission.assert_called_once_with("EGID-COM-TEST")
        stale_doc.save.assert_not_called()

    def test_owner_approved_receipt_rollup_uses_locked_current_reads(self):
        from egid_core.api.v1 import brokerage

        commission = SimpleNamespace(
            name="EGID-COM-TEST",
            status="Invoiced",
            currency="EGP",
            commission_amount=100,
            erpnext_sales_invoice="INV-TEST",
            save=Mock(),
        )
        with (
            patch(
                "egid_core.api.v1.brokerage._lock_brokerage_commission",
                return_value=frappe._dict(
                    name="EGID-COM-TEST",
                    status="Invoiced",
                    currency="EGP",
                    commission_amount=100,
                    erpnext_sales_invoice="INV-TEST",
                ),
            ),
            patch(
                "egid_core.api.v1.brokerage.frappe.get_doc",
                return_value=commission,
            ),
            patch(
                "egid_core.api.v1.brokerage.frappe.db.sql",
                return_value=[
                    frappe._dict(amount=25, currency="EGP"),
                    frappe._dict(amount=15, currency="EGP"),
                ],
            ) as sql,
        ):
            result = brokerage._apply_owner_approved_commission_receipts(
                "EGID-COM-TEST"
            )

        self.assertIn("FOR UPDATE", sql.call_args.args[0].upper())
        self.assertEqual(result["amount_reconciled"], 40)
        self.assertEqual(result["remaining_balance"], 60)
        self.assertEqual(result["commission_status"], "Partially Paid")
        commission.save.assert_called_once_with(ignore_permissions=True)

    def test_financial_records_are_restricted_to_owner_and_finance(self):
        from egid_core.permissions import egid_finance_record_has_permission

        with patch("egid_core.permissions.frappe.get_roles", return_value=["EGID Owner"]):
            self.assertIs(egid_finance_record_has_permission(None, "owner@example.test", "read"), True)
            self.assertFalse(egid_finance_record_has_permission(None, "owner@example.test", "write"))
        with patch("egid_core.permissions.frappe.get_roles", return_value=["EGID Finance Officer"]):
            self.assertIs(egid_finance_record_has_permission(None, "finance@example.test", "read"), True)
            self.assertIs(egid_finance_record_has_permission(None, "finance@example.test", "create"), True)
        for role in ("EGID Read Only Auditor", "System Manager", "EGID Brokerage Officer", "EGID Client"):
            with patch("egid_core.permissions.frappe.get_roles", return_value=[role]):
                self.assertFalse(egid_finance_record_has_permission(None, "other@example.test", "read"), role)

    def test_service_catalog_doc_type_and_governed_fields_are_installed(self):
        self.assertTrue(frappe.db.exists("DocType", "EGID Service Catalog Item"))
        meta = frappe.get_meta("EGID Service Catalog Item")
        for fieldname in (
            "service_code", "title_ar", "title_en", "description_ar",
            "description_en", "availability_status", "publication_status",
            "indexing_status", "canonical_path", "meta_description_ar",
            "requires_technical_review", "requires_legal_review",
            "reviewed_by", "published_by", "availability_reason",
        ):
            self.assertIsNotNone(meta.get_field(fieldname), fieldname)
        self.assertEqual(meta.get_field("review_notes").permlevel, 1)

    def test_service_catalog_starts_draft_and_noindex(self):
        item = frappe.get_doc({
            "doctype": "EGID Service Catalog Item",
            "service_code": "egid_test_service_catalog",
            "title_ar": "خدمة اختبار EGID",
            "category_ar": "اختبار",
            "description_ar": "وصف اختباري لا يستخدم في النشر.",
            "limitations_ar": "بيانات اختبار اصطناعية.",
            "availability_status": "قيد الإعداد",
        })
        with (
            patch.dict(frappe.session, {"user": "catalog-project-manager@example.test"}),
            patch("frappe.get_roles", return_value={"EGID Project Manager"}),
        ):
            item.insert(ignore_permissions=True)
        self.assertEqual(item.publication_status, "Draft")
        self.assertEqual(item.indexing_status, "Noindex")
        self.assertEqual(item.written_agreement_required, 1)

    def test_service_catalog_workflow_api_is_registered_and_post_only(self):
        for method in (
            "submit_service_for_review", "review_service_catalog_item",
            "publish_service_catalog_item", "set_service_availability",
        ):
            fn = frappe.get_attr(f"egid_core.api.v1.content.{method}")
            self.assertTrue(callable(fn), method)
            allowed = frappe.allowed_http_methods_for_whitelisted_func.get(fn)
            self.assertIsNotNone(allowed, method)
            self.assertEqual(set(allowed), {"POST"}, method)

    def test_erpnext_invoice_linkage_fields_are_server_managed(self):
        meta = frappe.get_meta("EGID Brokerage Commission")
        expected_links = {
            "erpnext_sales_invoice": "Sales Invoice",
            "invoice_customer": "Customer",
            "invoice_company": "Company",
            "invoice_item": "Item",
        }
        for fieldname, options in expected_links.items():
            field = meta.get_field(fieldname)
            self.assertIsNotNone(field, fieldname)
            self.assertEqual(field.fieldtype, "Link", fieldname)
            self.assertEqual(field.options, options, fieldname)
            self.assertTrue(field.read_only, fieldname)

        for fieldname in (
            "invoice_creation_key", "invoice_created_on", "invoice_status_snapshot",
        ):
            field = meta.get_field(fieldname)
            self.assertIsNotNone(field, fieldname)
            self.assertTrue(field.read_only, fieldname)

        self.assertTrue(meta.get_field("invoice_creation_key").unique)

    def test_commission_snapshot_fields_are_server_managed(self):
        meta = frappe.get_meta("EGID Brokerage Commission")
        for fieldname in ("base_amount", "commission_basis", "commission_value_snapshot"):
            field = meta.get_field(fieldname)
            self.assertIsNotNone(field)
            self.assertTrue(field.read_only, fieldname)

    def test_receipt_records_are_tracked_and_not_deletable_by_roles(self):
        meta = frappe.get_meta("EGID Brokerage Payment Receipt")
        self.assertTrue(meta.track_changes)
        for role in ("EGID Finance Officer", "EGID Owner"):
            permissions = [p for p in meta.permissions if p.role == role]
            self.assertTrue(permissions, role)
            self.assertTrue(all(not p.delete for p in permissions), role)
        with patch("frappe.get_roles", return_value=["EGID Finance Officer"]):
            finance_fields = set(meta.get_permitted_fieldnames(user="finance@example.test", permission_type="read"))
        with patch("frappe.get_roles", return_value=["EGID Read Only Auditor"]):
            auditor_fields = set(meta.get_permitted_fieldnames(user="auditor@example.test", permission_type="read"))
        self.assertIn("evidence_file", finance_fields)
        self.assertNotIn("evidence_file", auditor_fields)

    def test_receipt_reference_defaults_to_generated_receipt_name(self):
        receipt = frappe.new_doc("EGID Brokerage Payment Receipt")
        receipt.name = "EGID-RCP-TEST-0001"
        receipt.commission = "EGID-COM-TEST-0001"
        receipt.amount = 25
        receipt.currency = "EGP"
        receipt.payment_reference = "SETTLEMENT-TEST-0001"
        receipt.confirmation_type = "Settlement Document"
        receipt.evidence_file = "/private/files/receipt-test.pdf"

        commission = SimpleNamespace(
            status="Invoiced", currency="EGP", commission_amount=100
        )
        with (
            patch.dict(frappe.session, {"user": "egid-finance-test@example.test"}),
            patch("frappe.db.get_value", side_effect=lambda doctype, *args, **kwargs: 1 if doctype == "File" else None),  # private file, no twin
            patch("frappe.db.sql", side_effect=lambda query, *args, **kwargs: (
                [frappe._dict(status="Invoiced", currency="EGP", commission_amount=100)] if "EGID Brokerage Commission" in query else [])),
            patch("frappe.get_doc", return_value=commission),
            patch("frappe.get_all", return_value=[]),
            patch("frappe.get_roles", return_value=["EGID Finance Officer"]),
        ):
            receipt.validate()

        self.assertEqual(receipt.receipt_reference, receipt.name)
        self.assertNotEqual(receipt.receipt_reference, receipt.payment_reference)


    def test_service_request_doctype_has_consent_and_lifecycle_controls(self):
        self.assertTrue(frappe.db.exists("DocType", "EGID Service Request"))
        meta = frappe.get_meta("EGID Service Request")
        for fieldname in (
            "request_type", "service_catalog_item", "project_reference", "contact_name",
            "contact_phone", "contact_email", "preferred_channel",
            "preferred_contact_window", "requested_by", "assigned_to", "status",
            "contact_data_consent", "consent_timestamp", "privacy_policy_version",
            "consent_purpose", "external_provider_selected",
            "external_provider_agreement_signed", "provider_agreement_file",
            "provider_agreement_reference", "provider_agreement_signed_on",
            "service_cost_confirmed", "service_cost_confirmation_file", "follow_up_event", "requested_consultation_datetime",
            "consultation_duration_minutes", "consultation_fee_amount", "consultation_fee_currency", "consultation_due_date",
            "consultation_amount_paid", "consultation_remaining_balance",
            "consultation_transfer_reference", "consultation_payment_status",
            "consultation_payment_reviewed_by", "consultation_payment_reviewed_on",
            "consultation_payment_review_note", "consultation_appointment_status",
            "consultation_event",
        ):
            self.assertIsNotNone(meta.get_field(fieldname), fieldname)
        self.assertEqual(meta.get_field("internal_notes").permlevel, 1)

    def test_service_request_workflow_apis_are_post_only(self):
        for method in (
            "create_service_request", "transition_service_request",
            "confirm_external_provider_agreement", "confirm_service_cost",
            "request_consultation_slot", "set_consultation_fee",
            "submit_consultation_transfer_reference", "review_consultation_payment",
            "record_consultation_payment", "confirm_consultation_appointment",
        ):
            fn = frappe.get_attr(f"egid_core.api.v1.requests.{method}")
            self.assertTrue(callable(fn), method)
            allowed = frappe.allowed_http_methods_for_whitelisted_func.get(fn)
            self.assertIsNotNone(allowed, method)
            self.assertEqual(set(allowed), {"POST"}, method)

    def test_service_request_customer_permissions_are_owner_scoped(self):
        from egid_core.permissions import (
            service_request_has_permission, service_request_query,
        )
        owner = "egid.owner@example.test"
        own = frappe._dict({"doctype": "EGID Service Request", "requested_by": owner})
        other = frappe._dict({"doctype": "EGID Service Request", "requested_by": "other@example.test"})
        with patch("frappe.get_roles", return_value=["EGID Client"]):
            self.assertTrue(service_request_has_permission(own, owner, "read"))
            self.assertFalse(service_request_has_permission(other, owner, "read"))
            self.assertFalse(service_request_has_permission(own, owner, "write"))
            self.assertIn(owner, service_request_query(owner))

    def test_service_request_requires_consent_and_blocks_external_start_without_agreement(self):
        from egid_core.egid_services.doctype.egid_service_request.egid_service_request import EGIDServiceRequest
        from egid_core.privacy import build_contact_data_consent_snapshot
        doc = EGIDServiceRequest({
            "doctype": "EGID Service Request",
            "request_type": "Service Request",
            "subject": "طلب اختبار",
            "contact_name": "عميل اختبار",
            "contact_phone": "01000000000",
            "contact_data_consent": 0,
        })
        doc.is_new = lambda: True
        with (
            patch.dict(frappe.session, {"user": "egid-client-consent-test@example.test"}),
            patch("frappe.get_roles", return_value={"EGID Client"}),
        ):
            with self.assertRaises(frappe.ValidationError):
                doc.validate()
            doc.contact_data_consent = 1
            doc.validate()
            self.assertTrue(doc.consent_text)
            self.assertTrue(doc.consent_timestamp)
            self.assertEqual(doc.privacy_policy_version, build_contact_data_consent_snapshot()["privacy_policy_version"])
            self.assertTrue(doc.consent_purpose)
            # Model the subsequent persisted workflow transition. New requests are
            # normalized to "Received" during creation, so testing "In Progress"
            # on the same new document would never exercise the external-provider guard.
            doc.is_new = lambda: False
            doc.get_doc_before_save = lambda: None
            doc.external_provider_selected = 1
            doc.status = "In Progress"
            with (
                patch.dict(frappe.session, {"user": "egid-project-manager-consent-test@example.test"}),
                patch("frappe.get_roles", return_value={"EGID Project Manager"}),
                patch("egid_core.security.require_project_manager"),
                patch.dict(frappe.flags, {"egid_service_request_workflow_action": True}),
            ):
                with self.assertRaises(frappe.ValidationError):
                    doc.validate()


    def test_brokerage_receipt_evidence_requires_erpnext_reconciliation_fields(self):
        meta = frappe.get_meta("EGID Brokerage Payment Receipt")
        self.assertEqual(
            meta.get_field("reconciliation_status").default,
            "Pending Reconciliation",
        )
        self.assertEqual(meta.get_field("payment_reference").reqd, 0)
        self.assertEqual(meta.get_field("evidence_file").reqd, 0)
        self.assertIsNotNone(meta.get_field("confirmation_type"))
        self.assertIsNotNone(meta.get_field("confirmation_note"))
        for fieldname in (
            "payment_entry", "allocation_reference", "reconciled_by", "reconciled_on",
        ):
            field = meta.get_field(fieldname)
            self.assertIsNotNone(field, fieldname)
            self.assertEqual(field.read_only, 1, fieldname)

    def test_unreconciled_brokerage_receipts_do_not_settle_commission(self):
        from egid_core.egid_brokerage.doctype.egid_brokerage_commission.egid_brokerage_commission import (
            EGIDBrokerageCommission,
        )

        commission = EGIDBrokerageCommission({
            "doctype": "EGID Brokerage Commission",
            "name": "EGID-COM-TEST",
            "deal": "EGID-DAL-TEST",
            "status": "Pending",
            "commission_amount": 100,
            "base_amount": 1000,
            "commission_basis": "Fixed",
            "commission_payer": "Owner or Lessor", "disposal_right_checked": 1, "disposal_right_note": "Synthetic check",
            "commission_value_snapshot": 100,
            "currency": "EGP",
        })
        commission.is_new = lambda: False
        commission.get_doc_before_save = lambda: None
        deal = SimpleNamespace(status="Completed", currency="EGP", agreed_amount=1000)

        with (
            patch.dict(frappe.session, {"user": "finance-receipt-test@example.test"}),
            patch("frappe.get_roles", return_value={"EGID Finance Officer"}),
            patch("frappe.get_doc", return_value=deal),
            patch("frappe.db.sql", return_value=[]) as sql,
        ):
            commission.validate()

        self.assertIn("FOR UPDATE", sql.call_args.args[0].upper())
        self.assertEqual(sql.call_args.args[1], "EGID-COM-TEST")

    def test_finance_role_cannot_manually_mark_commission_invoiced(self):
        from egid_core.egid_brokerage.doctype.egid_brokerage_commission.egid_brokerage_commission import (
            EGIDBrokerageCommission,
        )

        commission = EGIDBrokerageCommission({
            "doctype": "EGID Brokerage Commission",
            "name": "EGID-COM-TEST-INVOICE-GUARD",
            "deal": "EGID-DAL-TEST",
            "status": "Invoiced",
            "commission_amount": 100,
            "base_amount": 1000,
            "commission_basis": "Fixed",
            "commission_payer": "Owner or Lessor", "disposal_right_checked": 1, "disposal_right_note": "Synthetic check",
            "commission_value_snapshot": 100,
            "currency": "EGP",
        })
        commission.is_new = lambda: False
        commission.get_doc_before_save = lambda: SimpleNamespace(status="Pending")
        deal = SimpleNamespace(status="Completed", currency="EGP", agreed_amount=1000)

        with (
            patch.dict(frappe.session, {"user": "finance-test@example.test"}),
            patch("frappe.get_roles", return_value=["EGID Finance Officer"]),
            patch("frappe.get_doc", return_value=deal),
            patch("frappe.db.sql", return_value=[]),
        ):
            with self.assertRaises((frappe.ValidationError, frappe.PermissionError)):
                commission.validate()



    def test_plot18_reference_code_is_unique_and_indexed(self):
        field = frappe.get_meta("EGID Industrial Asset").get_field("asset_reference_code")
        self.assertIsNotNone(field)
        self.assertTrue(field.unique)
        self.assertTrue(field.in_list_view)

    def test_default_empty_coordinates_and_explicit_zero_zero_are_distinguished(self):
        from egid_core.egid_core.doctype.egid_industrial_asset.egid_industrial_asset import EGIDIndustrialAsset

        unlocated = EGIDIndustrialAsset({
            "doctype": "EGID Industrial Asset",
            "asset_title": "Unlocated synthetic test asset",
            "asset_type": "Factory",
            "verification_status": "Pending Review",
            "publication_status": "Unpublished",
            "latitude": 0.0,
            "longitude": 0.0,
            "coordinate_status": "Not Provided",
        })
        unlocated.is_new = lambda: True
        from unittest.mock import patch
        with (
            patch.dict(frappe.session, {"user": "asset-client@example.test"}),
            patch("frappe.get_roles", return_value={"EGID Client"}),
        ):
            unlocated.validate()

        explicit_origin = EGIDIndustrialAsset({
            "doctype": "EGID Industrial Asset",
            "asset_title": "Explicit origin synthetic test asset",
            "asset_type": "Factory",
            "verification_status": "Pending Review",
            "publication_status": "Unpublished",
            "latitude": 0.0,
            "longitude": 0.0,
            "coordinate_source": "Owner supplied pin",
            "coordinate_status": "Submitted",
        })
        explicit_origin.is_new = lambda: True
        with (
            patch.dict(frappe.session, {"user": "asset-client@example.test"}),
            patch("frappe.get_roles", return_value={"EGID Client"}),
        ):
            explicit_origin.validate()

    def test_plot18_draft_creation_is_reviewer_only_and_never_publishes(self):
        from unittest.mock import MagicMock
        from egid_core.api.v1 import assets

        draft = MagicMock()
        draft.name = "EGID-AST-00018"
        draft.coordinate_status = "Submitted"
        draft.verification_status = "Pending Review"
        draft.publication_status = "Unpublished"
        with (
            patch.dict(frappe.session, {"user": "egid-verifier-test@example.test"}),
            patch("egid_core.api.v1.assets.frappe.get_roles",
                  return_value=["EGID Verification Officer"]),
            patch("egid_core.api.v1.assets.frappe.db.get_value", return_value=None),
            patch("egid_core.api.v1.assets.frappe.get_doc", return_value=draft) as get_doc,
        ):
            result = assets.create_plot18_reference_draft()

        payload = get_doc.call_args.args[0]
        self.assertEqual(payload["asset_reference_code"], "AST-18")
        self.assertEqual(payload["latitude"], 30.2045514)
        self.assertEqual(payload["longitude"], 31.7491324)
        self.assertEqual(payload["apple_maps_url"], "https://maps.apple.com/?ll=30.2045514,31.7491324&q=AST-18%20reference%20pin")
        self.assertEqual(payload["coordinate_status"], "Submitted")
        self.assertEqual(payload["verification_status"], "Pending Review")
        self.assertEqual(payload["publication_status"], "Unpublished")
        self.assertIn("not represent a verified cadastral boundary", payload["description_en"])
        self.assertIn("CRS, datum, units", payload["internal_notes"])
        draft.insert.assert_called_once_with(ignore_permissions=True)
        self.assertTrue(result["created"])
        self.assertEqual(result["coordinate_status"], "Submitted")
        self.assertEqual(result["verification_status"], "Pending Review")
        self.assertEqual(result["publication_status"], "Unpublished")

    def test_plot18_draft_creation_is_idempotent(self):
        from unittest.mock import MagicMock
        from egid_core.api.v1 import assets

        existing = MagicMock()
        existing.name = "EGID-AST-00018"
        existing.coordinate_status = "Submitted"
        existing.verification_status = "Pending Review"
        existing.publication_status = "Unpublished"
        with (
            patch.dict(frappe.session, {"user": "egid-verifier-test@example.test"}),
            patch("egid_core.api.v1.assets.frappe.get_roles",
                  return_value=["EGID Verification Officer"]),
            patch("egid_core.api.v1.assets.frappe.db.get_value",
                  return_value="EGID-AST-00018"),
            patch("egid_core.api.v1.assets.frappe.get_doc", return_value=existing) as get_doc,
        ):
            result = assets.create_plot18_reference_draft()

        get_doc.assert_called_once_with("EGID Industrial Asset", "EGID-AST-00018")
        self.assertFalse(result["created"])
        existing.insert.assert_not_called()

    def test_plot18_draft_creation_rejects_non_reviewers(self):
        from egid_core.api.v1 import assets

        with (
            patch("egid_core.api.v1.assets.frappe.get_roles", return_value=["EGID Brokerage Officer"]),
            self.assertRaises(frappe.PermissionError),
        ):
            assets.create_plot18_reference_draft()

    def test_system_manager_cannot_perform_asset_review_even_with_verifier_role(self):
        from egid_core.api.v1 import assets

        with (
            patch.dict(frappe.session, {"user": "system-verifier@example.test"}),
            patch("egid_core.api.v1.assets.frappe.get_roles",
                  return_value=["System Manager", "EGID Verification Officer"]),
            patch("egid_core.api.v1.assets.frappe.log_error"),
            patch("egid_core.api.v1.assets.frappe.logger"),
            patch("egid_core.api.v1.assets.frappe.get_doc") as get_doc,
            self.assertRaises(frappe.PermissionError),
        ):
            assets.review_asset("EGID-AST-TEST", "Verified")
        get_doc.assert_not_called()


    def test_industrial_asset_has_governed_cad_calibration_fields(self):
        meta = frappe.get_meta("EGID Industrial Asset")
        for fieldname in (
            "cad_source_file", "cad_source_vertices_json", "cad_source_crs",
            "cad_source_units", "cad_target_crs", "cad_control_points_json",
            "cad_calibration_method", "cad_affine_parameters_json",
            "cad_calibration_status", "cad_control_points_count",
            "cad_rms_error_m", "cad_control_residuals_json", "cad_max_residual_m", "cad_measured_area_sqm",
            "cad_perimeter_m", "cad_transformed_vertices_json",
            "cad_boundary_review_status",
        ):
            self.assertIsNotNone(meta.get_field(fieldname), fieldname)
        self.assertEqual(meta.get_field("cad_affine_parameters_json").read_only, 1)
        self.assertEqual(meta.get_field("cad_calibration_status").read_only, 1)
        self.assertEqual(meta.get_field("cad_transformed_vertices_json").read_only, 1)
        for role in ("System Manager", "EGID Verification Officer"):
            permissions = [
                p for p in meta.permissions
                if p.role == role and p.permlevel == 1
            ]
            self.assertTrue(any(p.read and p.write for p in permissions), role)

    def test_cad_affine_calibration_recovers_known_transform(self):
        from egid_core.api.v1.cad import calibrate_affine, transform_polygon

        controls = [
            {"source_x": 0, "source_y": 0, "target_x": 1000, "target_y": 2000},
            {"source_x": 100, "source_y": 0, "target_x": 1200, "target_y": 2010},
            {"source_x": 0, "source_y": 100, "target_x": 970, "target_y": 2200},
            {"source_x": 100, "source_y": 100, "target_x": 1170, "target_y": 2210},
        ]
        result = calibrate_affine(controls)
        self.assertAlmostEqual(result["rms_error_m"], 0.0, places=8)
        self.assertEqual(result["control_points_count"], 4)
        polygon = transform_polygon(
            [{"x": 0, "y": 0}, {"x": 100, "y": 0},
             {"x": 100, "y": 100}, {"x": 0, "y": 100}],
            result["parameters"],
        )
        self.assertAlmostEqual(polygon["area_sqm"], 40300.0, places=5)
        self.assertAlmostEqual(polygon["perimeter_m"], 804.98, delta=0.1)
        self.assertEqual(polygon["boundary_status"], "Pending Survey Review")

    def test_cad_affine_calibration_rejects_collinear_controls(self):
        from egid_core.api.v1.cad import calibrate_affine

        controls = [
            {"source_x": 0, "source_y": 0, "target_x": 0, "target_y": 0},
            {"source_x": 1, "source_y": 1, "target_x": 2, "target_y": 2},
            {"source_x": 2, "source_y": 2, "target_x": 4, "target_y": 4},
        ]
        with self.assertRaises(ValueError):
            calibrate_affine(controls)

    def test_cad_affine_calibration_rejects_non_finite_coordinates(self):
        from egid_core.api.v1.cad import calibrate_affine

        controls = [
            {"source_x": 0, "source_y": 0, "target_x": 0, "target_y": 0},
            {"source_x": 1, "source_y": 0, "target_x": 1, "target_y": 0},
            {"source_x": 0, "source_y": 1, "target_x": 0, "target_y": 1},
        ]
        controls[1]["target_x"] = float("nan")
        with self.assertRaises(ValueError):
            calibrate_affine(controls)

    def test_cad_calibration_endpoint_is_post_only_and_reviewer_guarded(self):
        from egid_core.api.v1 import assets

        allowed = frappe.allowed_http_methods_for_whitelisted_func.get(
            assets.calculate_asset_cad_calibration
        )
        self.assertEqual(set(allowed), {"POST"})
        with (
            patch("egid_core.api.v1.assets.frappe.get_roles",
                  return_value=["EGID Brokerage Officer"]),
            self.assertRaises(frappe.PermissionError),
        ):
            assets.calculate_asset_cad_calibration(
                "EGID-AST-TEST", "LOCAL", "EPSG:32636", "Meters", "[]", "[]"
            )

    def test_cad_calibration_endpoint_requires_four_redundant_controls(self):
        from egid_core.api.v1 import assets

        controls = [
            {"source_x": 0, "source_y": 0, "target_x": 0, "target_y": 0},
            {"source_x": 1, "source_y": 0, "target_x": 1, "target_y": 0},
            {"source_x": 0, "source_y": 1, "target_x": 0, "target_y": 1},
        ]
        with (
            patch.dict(frappe.session, {"user": "egid-verifier-test@example.test"}),
            patch("egid_core.api.v1.assets.frappe.get_roles",
                  return_value=["EGID Verification Officer"]),
            self.assertRaises(frappe.ValidationError),
        ):
            assets.calculate_asset_cad_calibration(
                "EGID-AST-TEST", "LOCAL", "EPSG:32636", "Meters",
                __import__("json").dumps(controls),
                __import__("json").dumps([
                    {"x": 0, "y": 0}, {"x": 10, "y": 0}, {"x": 10, "y": 10}
                ]),
            )


    def test_consultation_appointment_accepts_paid_and_finance_reviewed_state(self):
        from datetime import timedelta
        from egid_core.egid_services.doctype.egid_service_request.egid_service_request import EGIDServiceRequest

        now = frappe.utils.now_datetime()
        doc = SimpleNamespace(
            contact_phone="01000000000", contact_email=None, contact_data_consent=1,
            consent_text="Approved test consent", consent_timestamp=now,
            consent_purpose="Consultation request", privacy_policy_version="2026-12-12",
            service_catalog_item=None, external_provider_selected=0,
            external_provider_agreement_signed=0, status="Received",
            service_cost_confirmed=0, request_type="Consultation",
            consultation_duration_minutes=60, consultation_fee_currency="EGP",
            consultation_amount_paid=100, consultation_remaining_balance=0,
            consultation_payment_status="Paid", consultation_payment_reviewed_by=None,
            finance_review_status="Approved", finance_reviewed_by="finance@example.test",
            consultation_appointment_status="Confirmed",
            requested_consultation_datetime=now + timedelta(days=1),
            consultation_fee_amount=100, consultation_event="EVT-CONSULT-TEST",
            is_new=lambda: False, get_doc_before_save=lambda: None,
        )
        with (
            patch.dict(frappe.session, {"user": "consultation-project-manager@example.test"}),
            patch("frappe.get_roles", return_value={"EGID Project Manager"}),
            patch.dict(frappe.flags, {"egid_consultation_appointment_action": True}),
        ):
            EGIDServiceRequest.validate(doc)
        self.assertEqual(doc.consultation_duration_minutes, 60)

    def test_consultation_appointment_rejects_paid_without_finance_review(self):
        from datetime import timedelta
        from egid_core.egid_services.doctype.egid_service_request.egid_service_request import EGIDServiceRequest

        now = frappe.utils.now_datetime()
        doc = SimpleNamespace(
            contact_phone="01000000000", contact_email=None, contact_data_consent=1,
            consent_text="Approved test consent", consent_timestamp=now,
            consent_purpose="Consultation request", privacy_policy_version="2026-12-12",
            service_catalog_item=None, external_provider_selected=0,
            external_provider_agreement_signed=0, status="Received",
            service_cost_confirmed=0, request_type="Consultation",
            consultation_duration_minutes=60, consultation_fee_currency="EGP",
            consultation_amount_paid=100, consultation_remaining_balance=0,
            consultation_payment_status="Paid", consultation_payment_reviewed_by=None,
            finance_review_status="Pending Review", finance_reviewed_by=None,
            consultation_appointment_status="Confirmed",
            requested_consultation_datetime=now + timedelta(days=1),
            consultation_fee_amount=100, consultation_event="EVT-CONSULT-TEST",
            is_new=lambda: False, get_doc_before_save=lambda: None,
        )
        with (
            patch.dict(frappe.session, {"user": "consultation-project-manager@example.test"}),
            patch("frappe.get_roles", return_value={"EGID Project Manager"}),
            patch.dict(frappe.flags, {"egid_consultation_appointment_action": True}),
        ):
            with self.assertRaises(frappe.ValidationError):
                EGIDServiceRequest.validate(doc)

    def test_after_migrate_seeds_plot18_as_private_draft(self):
        from egid_core import install

        with (
            patch.object(install, "ensure_roles"),
            patch.object(install, "ensure_configured_owner_roles"),
            patch.object(install, "ensure_erpnext_finance_doc_permissions"),
            patch.object(install, "seed_service_catalog_drafts"),
            patch("egid_core.api.v1.assets.ensure_plot18_reference_draft") as seed,
            patch.object(
                install.frappe.db,
                "exists",
                side_effect=lambda doctype, name=None: (
                    doctype == "DocType" and name == "EGID Industrial Asset"
                ),
            ),
        ):
            install.after_migrate()

        seed.assert_called_once_with()

    def test_apple_maps_reference_field_is_read_only_and_reviewer_scoped(self):
        field = frappe.get_meta("EGID Industrial Asset").get_field("apple_maps_url")
        self.assertIsNotNone(field)
        self.assertEqual(field.read_only, 1)
        self.assertEqual(field.permlevel, 1)


    def test_consultation_payment_receipts_are_private_append_only_and_staff_recorded(self):
        self.assertTrue(frappe.db.exists("DocType", "EGID Consultation Payment Receipt"))
        meta = frappe.get_meta("EGID Consultation Payment Receipt")
        self.assertTrue(meta.track_changes)
        for fieldname in (
            "service_request", "amount", "currency", "paid_on",
            "confirmation_type", "evidence_file", "settlement_reference",
            "confirmation_note", "recorded_by", "recorded_on",
        ):
            self.assertIsNotNone(meta.get_field(fieldname), fieldname)
        finance = [p for p in meta.permissions if p.role == "EGID Finance Officer"]
        self.assertTrue(finance)
        self.assertTrue(any(p.read and p.create and not p.delete for p in finance))
        self.assertEqual(meta.get_field("evidence_file").permlevel, 1)
        self.assertEqual(meta.get_field("settlement_reference").permlevel, 1)
        self.assertEqual(meta.get_field("confirmation_note").permlevel, 1)
        auditor = [p for p in meta.permissions if p.role == "EGID Read Only Auditor"]
        self.assertFalse(auditor, "Financial settlement records are private to Owner and Finance.")
        with patch("frappe.get_roles", return_value=["EGID Finance Officer"]):
            finance_fields = set(meta.get_permitted_fieldnames(user="finance@example.test", permission_type="read"))
        with patch("frappe.get_roles", return_value=["EGID Read Only Auditor"]):
            auditor_fields = set(meta.get_permitted_fieldnames(user="auditor@example.test", permission_type="read"))
        self.assertIn("evidence_file", finance_fields)
        self.assertNotIn("evidence_file", auditor_fields)

    def test_customer_cannot_submit_consultation_payment_reference(self):
        from egid_core.api.v1.requests import (
            record_consultation_payment, submit_consultation_transfer_reference,
        )
        with patch("frappe.get_roles", return_value=["EGID Client"]):
            with self.assertRaises(frappe.PermissionError):
                submit_consultation_transfer_reference("EGID-REQ-TEST", "REFERENCE-123")
            with self.assertRaises(frappe.PermissionError):
                record_consultation_payment(
                    "EGID-REQ-TEST", 100, "Manual Confirmation",
                    confirmation_note="Customer cannot record this.",
                )


    def test_brokerage_manual_settlement_confirmation_requires_a_reason_not_a_file(self):
        from egid_core.egid_brokerage.doctype.egid_brokerage_payment_receipt.egid_brokerage_payment_receipt import (
            EGIDBrokeragePaymentReceipt,
        )
        receipt = frappe.new_doc("EGID Brokerage Payment Receipt")
        receipt.name = "EGID-RCP-MANUAL-0001"
        receipt.commission = "EGID-COM-TEST-0001"
        receipt.amount = 25
        receipt.currency = "EGP"
        receipt.confirmation_type = "Manual Confirmation"
        receipt.confirmation_note = "تم التحقق من السداد بواسطة الإدارة المالية."
        original_get_doc = frappe.get_doc
        def get_doc_for_commission(doctype, *args, **kwargs):
            if doctype == "EGID Brokerage Commission":
                return frappe._dict(status="Invoiced", currency="EGP", commission_amount=100)
            return original_get_doc(doctype, *args, **kwargs)

        with (
            patch.dict(frappe.session, {"user": "egid-finance-test@example.test"}),
            patch.object(EGIDBrokeragePaymentReceipt, "_deal_stands"),  # there is no deal behind these made-up answers; deal_attack_acceptance asks about it
            patch("frappe.db.sql", side_effect=[
                [frappe._dict(status="Invoiced", currency="EGP", commission_amount=100)],
                [],
                [],
            ]),
            patch("frappe.get_doc", side_effect=get_doc_for_commission),
            patch("frappe.get_all", return_value=[]),
            patch("frappe.get_roles", return_value=["EGID Finance Officer"]),
        ):
            receipt.validate()
        receipt.confirmation_note = ""
        with (
            patch.dict(frappe.session, {"user": "egid-finance-test@example.test"}),
            patch("frappe.db.sql", return_value=[]),
            patch("frappe.get_roles", return_value=["EGID Finance Officer"]),
        ):
            with self.assertRaises(frappe.ValidationError):
                receipt.validate()


    def test_consultation_manual_confirmation_requires_staff_and_reason(self):
        receipt = frappe.new_doc("EGID Consultation Payment Receipt")
        receipt.service_request = "EGID-REQ-CONSULT-TEST"
        receipt.amount = 50
        receipt.currency = "EGP"
        receipt.paid_on = frappe.utils.now_datetime()
        receipt.confirmation_type = "Manual Confirmation"
        receipt.confirmation_note = "تم التحقق من السداد بواسطة الإدارة المالية."
        original_get_doc = frappe.get_doc
        def get_doc_for_service_request(doctype, *args, **kwargs):
            if doctype == "EGID Service Request":
                return frappe._dict(
                    request_type="Consultation", consultation_fee_amount=100,
                    consultation_fee_currency="EGP",
                )
            return original_get_doc(doctype, *args, **kwargs)

        with (
            patch.dict(frappe.session, {"user": "egid-finance-test@example.test"}),
            patch("frappe.get_roles", return_value=["EGID Finance Officer"]),
            patch("frappe.db.sql", return_value=[]),
            patch("frappe.db.exists", return_value=False),
            patch("frappe.get_doc", side_effect=get_doc_for_service_request),
            patch("frappe.get_all", return_value=[]),
        ):
            receipt.validate()
        receipt.confirmation_note = ""
        with (
            patch.dict(frappe.session, {"user": "egid-finance-test@example.test"}),
            patch("frappe.get_roles", return_value=["EGID Finance Officer"]),
        ):
            with self.assertRaises(frappe.ValidationError):
                receipt.validate()
        receipt.confirmation_note = "تم التحقق من السداد."
        with (
            patch.dict(frappe.session, {"user": "egid-client-test@example.test"}),
            patch("frappe.get_roles", return_value=["EGID Client"]),
        ):
            with self.assertRaises(frappe.PermissionError):
                receipt.validate()


    def test_consultation_receipt_after_insert_rolls_up_partial_installments(self):
        receipt = frappe.new_doc("EGID Consultation Payment Receipt")
        receipt.name = "EGID-CPR-TEST-0001"
        receipt.service_request = "EGID-REQ-CONSULT-TEST"
        receipt.recorded_by = "finance@example.test"
        receipt.recorded_on = frappe.utils.now_datetime()
        parent = SimpleNamespace(
            consultation_fee_amount=100,
            consultation_amount_paid=0,
            consultation_remaining_balance=100,
            consultation_payment_status="Unpaid",
            consultation_payment_reviewed_by=None,
            consultation_payment_reviewed_on=None,
            save=Mock(),
        )
        with (
            patch("frappe.get_doc", return_value=parent),
            patch("frappe.get_all", return_value=[frappe._dict(amount=20), frappe._dict(amount=25)]),
        ):
            receipt.after_insert()
        self.assertEqual(parent.consultation_amount_paid, 45)
        self.assertEqual(parent.consultation_remaining_balance, 55)
        self.assertEqual(parent.consultation_payment_status, "Partially Paid")
        # A new installment invalidates previous payment and disclosure approvals.
        self.assertIsNone(parent.consultation_payment_reviewed_by)
        self.assertIsNone(parent.consultation_payment_reviewed_on)
        self.assertEqual(parent.finance_review_status, "Pending Review")
        self.assertIsNone(parent.finance_reviewed_by)
        self.assertEqual(parent.owner_approval_status, "Awaiting Finance Review")
        self.assertIsNone(parent.owner_approved_by)
        parent.save.assert_called_once_with(ignore_permissions=True)

    def test_optional_technical_measurements_allow_frappe_zero_defaults_and_reject_negative_values(self):
        from egid_core.egid_core.doctype.egid_industrial_asset.egid_industrial_asset import EGIDIndustrialAsset

        doc = EGIDIndustrialAsset({
            "doctype": "EGID Industrial Asset",
            "asset_title": "Optional measurement validation",
            "asset_type": "Factory",
            "city": "10th of Ramadan",
            "area_sqm": 1000,
            "transaction_type": "Sale",
            "currency": "EGP",
            "land_area_sqm": 0,
            "built_area_sqm": 0,
            "asking_price": 0,
        })
        # Keep this as a new client submission; the test isolates numeric validation,
        # while the separate authorization tests exercise role-conflict denial.
        doc.is_new = lambda: True
        with (
            patch.dict(frappe.session, {"user": "asset-client@example.test"}),
            patch("frappe.get_roles", return_value={"EGID Client"}),
        ):
            # Empty Frappe Float fields materialize as 0.0 and must not block a valid submission.
            doc.validate()
            doc.plot_length_m = -1
            with self.assertRaises(frappe.ValidationError):
                doc.validate()

    def test_site_runs_on_cairo_time_unless_someone_chose_another_zone(self):
        from egid_core.install import ensure_cairo_time

        frappe.set_user("Administrator")
        def set_zone(zone):
            settings = frappe.get_single("System Settings")
            settings.time_zone = zone
            settings.flags.ignore_mandatory = True
            settings.save()
            frappe.get_system_settings("time_zone")  # refill the cache for tests that replace frappe.get_doc

        self.addCleanup(set_zone, frappe.get_single("System Settings").time_zone)
        for zone, expected in (("Asia/Kolkata", "Africa/Cairo"), ("Asia/Dubai", "Asia/Dubai")):
            set_zone(zone)
            ensure_cairo_time()
            self.assertEqual(frappe.get_single("System Settings").time_zone, expected)
