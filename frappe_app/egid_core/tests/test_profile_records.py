import frappe
from frappe.tests.utils import FrappeTestCase


class TestEGIDProfileRecords(FrappeTestCase):
    def test_investor_capacity_range_is_validated(self):
        doc = frappe.get_doc({
            "doctype": "Investor Profile",
            "investor_name": "Synthetic investor",
            "investor_type": "Individual",
            "investment_capacity_min": 500000,
            "investment_capacity_max": 100000,
        })
        with self.assertRaises(frappe.ValidationError):
            doc.insert(ignore_permissions=True)

    def test_provider_requires_egid_review_before_approval(self):
        doc = frappe.get_doc({
            "doctype": "Expert Provider",
            "provider_name": "Synthetic engineering office",
            "provider_type": "Engineering Firm",
            "service_category": "Engineering",
            "approval_status": "Approved",
        })
        with self.assertRaises(frappe.ValidationError):
            doc.insert(ignore_permissions=True)

    def test_internal_notes_are_not_customer_readable(self):
        protected_fields = {
            "Investor Profile": "internal_notes",
            "Industrial Project": "internal_summary",
            "Project Task": "internal_notes",
        }
        for doctype, fieldname in protected_fields.items():
            field = frappe.get_meta(doctype).get_field(fieldname)
            self.assertEqual(field.permlevel, 1, f"{doctype}.{fieldname} must be internal-only")

            customer_permissions = frappe.get_all(
                "DocPerm",
                filters={"parent": doctype, "role": "EGID Customer", "permlevel": 1},
                fields=["read", "write"],
            )
            self.assertFalse(
                any(row.read or row.write for row in customer_permissions),
                f"EGID Customer must not access {doctype}.{fieldname}",
            )

            operations_permissions = frappe.get_all(
                "DocPerm",
                filters={"parent": doctype, "role": "EGID Operations", "permlevel": 1},
                fields=["read", "write"],
            )
            self.assertTrue(operations_permissions, f"EGID Operations needs {doctype}.{fieldname} access")
            self.assertEqual(operations_permissions[0].read, 1)
            self.assertEqual(operations_permissions[0].write, 1)
