from unittest.mock import patch

import frappe
from frappe.tests.utils import FrappeTestCase


class TestEGIDFinancePolicy(FrappeTestCase):
    def test_finance_policy_doctype_and_roles_exist(self):
        self.assertTrue(frappe.db.exists("DocType", "EGID Finance Policy"))
        meta = frappe.get_meta("EGID Finance Policy")
        for fieldname in (
            "policy_code", "policy_name", "policy_version", "policy_basis",
            "policy_value", "currency", "effective_from", "effective_to",
            "status", "approved_by", "approved_on",
        ):
            self.assertIsNotNone(meta.get_field(fieldname), fieldname)
        roles = {row.role for row in meta.permissions}
        self.assertIn("System Manager", roles)
        self.assertIn("EGID Finance Officer", roles)
        self.assertIn("EGID Read Only Auditor", roles)

    def test_policy_approval_is_server_controlled_and_post_only(self):
        from egid_core.api.v1.finance import approve_finance_policy, retire_finance_policy
        for fn in (approve_finance_policy, retire_finance_policy):
            self.assertEqual(
                set(frappe.allowed_http_methods_for_whitelisted_func.get(fn) or []),
                {"POST"},
            )
        with patch("egid_core.api.v1.finance.frappe.get_roles", return_value={"EGID Finance Officer"}):
            with patch.dict(frappe.session, {"user": "finance@example.test"}):
                from egid_core.api.v1.finance import _require_policy_admin
                with self.assertRaises(frappe.PermissionError):
                    _require_policy_admin()

    def test_percentage_policy_rejects_values_over_100(self):
        from egid_core.egid_finance.doctype.egid_finance_policy.egid_finance_policy import EGIDFinancePolicy
        with (
            patch.dict(frappe.session, {"user": "policy-admin@example.test"}),
            patch("egid_core.security.frappe.get_roles", return_value={"System Manager"}),
        ):
            doc = EGIDFinancePolicy({
                "doctype": "EGID Finance Policy",
                "policy_code": "VAT",
                "policy_name": "Tax rate test",
                "policy_version": 1,
                "policy_basis": "Percentage",
                "policy_value": 101,
                "effective_from": "2026-01-01",
                "status": "Draft",
            })
            with self.assertRaises(frappe.ValidationError):
                doc.validate()

    def test_fixed_policy_requires_currency(self):
        from egid_core.egid_finance.doctype.egid_finance_policy.egid_finance_policy import EGIDFinancePolicy
        with (
            patch.dict(frappe.session, {"user": "policy-admin@example.test"}),
            patch("egid_core.security.frappe.get_roles", return_value={"System Manager"}),
        ):
            doc = EGIDFinancePolicy({
                "doctype": "EGID Finance Policy",
                "policy_code": "CONSULTATION_FEE",
                "policy_name": "Consultation fee test",
                "policy_version": 1,
                "policy_basis": "Fixed Amount",
                "policy_value": 1000,
                "effective_from": "2026-01-01",
                "status": "Draft",
            })
            with self.assertRaises(frappe.ValidationError):
                doc.validate()

    def test_approved_policy_requires_approval_metadata(self):
        from egid_core.egid_finance.doctype.egid_finance_policy.egid_finance_policy import EGIDFinancePolicy
        with (
            patch.dict(frappe.session, {"user": "policy-admin@example.test"}),
            patch("egid_core.security.frappe.get_roles", return_value={"System Manager"}),
            patch.dict(frappe.flags, {"egid_finance_policy_action": True}),
        ):
            doc = EGIDFinancePolicy({
                "doctype": "EGID Finance Policy",
                "policy_code": "BROKERAGE_COMMISSION",
                "policy_name": "Commission policy test",
                "policy_version": 1,
                "policy_basis": "Percentage",
                "policy_value": 2.5,
                "effective_from": "2026-01-01",
                "status": "Approved",
            })
            with self.assertRaises(frappe.ValidationError):
                doc.validate()

    def test_duplicate_policy_version_is_rejected(self):
        from egid_core.egid_finance.doctype.egid_finance_policy.egid_finance_policy import EGIDFinancePolicy
        with (
            patch.dict(frappe.session, {"user": "policy-admin@example.test"}),
            patch("egid_core.security.frappe.get_roles", return_value={"System Manager"}),
        ):
            doc = EGIDFinancePolicy({
                "doctype": "EGID Finance Policy",
                "policy_code": "BROKERAGE_COMMISSION",
                "policy_name": "Commission policy test",
                "policy_version": 1,
                "policy_basis": "Percentage",
                "policy_value": 2.0,
                "effective_from": "2026-01-01",
                "status": "Draft",
            })
            with patch("egid_core.egid_finance.doctype.egid_finance_policy.egid_finance_policy.frappe.db.exists", return_value="EGID-FPOL-2026-00001"):
                with self.assertRaises(frappe.ValidationError):
                    doc.validate()
