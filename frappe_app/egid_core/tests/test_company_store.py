"""Company store: independent review, public projection and quotation requests."""
import frappe
from frappe.tests.utils import FrappeTestCase

from egid_core.api.v1 import requests, store


class TestCompanyStore(FrappeTestCase):
    def setUp(self):
        self.addCleanup(frappe.set_user, "Administrator")
        frappe.set_user("Administrator")
        self.tag = frappe.generate_hash(length=8)
        # Test sites skip the ERPNext setup wizard, which normally creates these masters.
        self.unit = frappe.get_doc({"doctype": "UOM", "uom_name": f"Unit {self.tag}"}).insert().name
        self.group = frappe.get_doc({"doctype": "Item Group", "item_group_name": f"Store {self.tag}"}).insert().name
        self.users = {
            role: self._user(role, kind) for role, kind in (
                ("EGID Project Manager", "System User"), ("EGID Verification Officer", "System User"),
                ("EGID Brokerage Officer", "System User"), ("EGID Client", "Website User"),
            )
        }

    def _user(self, role, user_type):
        user = frappe.get_doc({
            "doctype": "User", "email": f"store-{frappe.scrub(role)}-{self.tag}@example.test",
            "first_name": "Store Test", "user_type": user_type, "send_welcome_email": 0,
            "roles": [{"role": role}],
        }).insert(ignore_permissions=True)
        return user.name

    def _as(self, role):
        frappe.set_user(self.users[role] if role in self.users else role)

    def _draft(self, **values):
        """Everything here runs with the project manager's own permissions."""
        self._as("EGID Project Manager")
        number = frappe.generate_hash(length=6)
        supplier = frappe.get_doc({"doctype": "Supplier", "supplier_name": f"Synthetic Supplier {number}",
                                   "supplier_type": "Company"}).insert()
        item = frappe.get_doc({"doctype": "Item", "item_code": f"STORE-{number}", "stock_uom": self.unit,
                               "item_group": self.group}).insert()
        return frappe.get_doc({
            "doctype": "EGID Store Product", "title_ar": f"منتج تجريبي {self.tag}",
            "title_en": f"Synthetic product {self.tag}", "category": "Industrial Machinery",
            "item": item.name, "supplier": supplier.name, "description_ar": "وصف", "description_en": "Description",
            "stock_status": "In Stock", "lead_time_days": 30, "source_evidence": "Synthetic data sheet", **values,
        }).insert()

    def _published(self, **values):
        doc = self._draft(**values)
        store.submit_product_for_review(doc.name)
        self._as("EGID Verification Officer")
        store.review_product(doc.name, "Approved", supplier_identity_verified=1, stock_status_verified=1)
        store.publish_product(doc.name)
        return doc.reload()

    def _request(self, **values):
        self._as("EGID Client")
        return requests.create_service_request(**{
            "request_type": "Product Quotation", "subject": "Quote", "contact_name": "Test",
            "contact_phone": "01000000001", "contact_data_consent": 1, **values,
        })

    def _listed(self, **filters):
        self._as("Guest")
        return store.list_products(search=self.tag, **filters)["items"]

    def test_product_is_public_only_after_independent_review_and_publication(self):
        doc = self._draft()
        self.assertFalse(self._listed())
        self._as("EGID Verification Officer")
        self.assertRaises(frappe.PermissionError, store.submit_product_for_review, doc.name)
        self.assertRaises(frappe.ValidationError, store.publish_product, doc.name)
        self._as("EGID Project Manager")
        store.submit_product_for_review(doc.name)
        self.assertRaises(frappe.PermissionError, store.review_product, doc.name, "Approved", 1)
        self._as("EGID Verification Officer")
        self.assertRaises(frappe.ValidationError, store.review_product, doc.name, "Approved")
        store.review_product(doc.name, "Approved", supplier_identity_verified=1)
        self.assertFalse(self._listed())
        self._as("EGID Project Manager")
        self.assertRaises(frappe.PermissionError, store.publish_product, doc.name)
        self._as("EGID Verification Officer")
        store.publish_product(doc.name)
        self.assertEqual([row.name for row in self._listed()], [doc.name])

    def test_supplier_is_hidden_and_unverified_claims_are_blank(self):
        doc = self._published()
        row = self._listed()[0]
        self.assertEqual(row.stock_status, "In Stock")
        self.assertIsNone(row.lead_time_days)
        self.assertFalse({"supplier", "item", "source_evidence", "review_notes", "reviewed_by"} & set(row))
        self.assertNotIn(doc.supplier, frappe.as_json(row))
        self.assertFalse(self._listed(category="Energy & Operations"))
        self.assertFalse(store.list_products(search="%")["items"])

    def test_disabled_supplier_removes_the_product(self):
        doc = self._published()
        frappe.db.set_value("Supplier", doc.supplier, "disabled", 1)
        self.assertFalse(self._listed())
        self.assertRaises(frappe.ValidationError, self._request, store_product=doc.name, requested_quantity=1)

    def test_status_and_published_content_cannot_be_edited_directly(self):
        draft = self._draft()
        draft.publication_status = "Published"
        self.assertRaises(frappe.PermissionError, draft.save)
        doc = self._published()
        self._as("EGID Project Manager")
        doc.title_en = "Changed"
        self.assertRaises(frappe.ValidationError, doc.save)
        store.withdraw_product(doc.name, "New data sheet")
        doc.reload()
        self.assertEqual((doc.publication_status, doc.stock_status_verified, doc.reviewed_by), ("Draft", 0, None))
        doc.title_en = "Changed"
        doc.save()

    def test_new_product_cannot_arrive_already_reviewed(self):
        doc = self._draft(publication_status="Published", supplier_identity_verified=1, reviewed_by="Administrator").reload()
        self.assertEqual((doc.publication_status, doc.supplier_identity_verified, doc.reviewed_by), ("Draft", 0, None))

    def test_customers_and_guests_cannot_reach_store_records_or_actions(self):
        doc = self._published()
        for user in ("EGID Client", "Guest"):
            self._as(user)
            for doctype, name in (("EGID Store Product", doc.name), ("Supplier", doc.supplier), ("Item", doc.item)):
                self.assertFalse(frappe.has_permission(doctype, "read", name))
            self.assertRaises(frappe.PermissionError, store.withdraw_product, doc.name, "x")

    def test_store_staff_get_no_wider_erpnext_access(self):
        self._as("EGID Project Manager")
        self.assertTrue(frappe.has_permission("Supplier", "create"))
        self.assertFalse(frappe.has_permission("Supplier", "write"))
        self.assertFalse(frappe.has_permission("Item", "delete"))
        self._as("EGID Verification Officer")
        self.assertFalse(frappe.has_permission("Supplier", "create"))

    def test_quotation_request_reaches_staff_and_survives_withdrawal(self):
        doc = self._published()
        created = self._request(store_product=doc.name, requested_quantity="2.5")
        saved = frappe.get_doc("EGID Service Request", created["name"])
        self.assertEqual((saved.requested_by, saved.store_product, saved.requested_quantity),
                         (self.users["EGID Client"], doc.name, 2.5))
        self._as("EGID Verification Officer")
        store.withdraw_product(doc.name, "Paused")
        self._as("EGID Brokerage Officer")
        self.assertEqual(requests.transition_service_request(saved.name, "Contacting")["status"], "Contacting")

    def test_demo_products_are_labelled_and_freely_managed(self):
        self._as("EGID Verification Officer")
        self.assertRaises(frappe.PermissionError, store.add_demo_products)
        self._as("EGID Project Manager")
        store.add_demo_products()
        self.assertEqual(store.add_demo_products()["added"], 0)
        names = frappe.get_all("EGID Store Product", filters={"is_demo": 1}, pluck="name")
        self.assertGreaterEqual(len(names), 5)

        doc = frappe.get_doc("EGID Store Product", names[0])
        doc.title_en, doc.stock_status = f"Edited {self.tag}", "In Stock"
        # Desk posts the form as JSON, with dates as text.
        frappe.get_doc(frappe.parse_json(doc.as_json())).save()
        forged = frappe.get_doc(frappe.parse_json(doc.reload().as_json()))
        forged.published_on = "2020-01-01 00:00:00"
        self.assertRaises(frappe.PermissionError, forged.save)
        row = self._listed()[0]
        self.assertEqual((row.is_demo, row.stock_status), (1, None))
        self._as("EGID Project Manager")
        doc.reload().is_demo = 0
        self.assertRaises(frappe.ValidationError, doc.save)

        subject = frappe.db.get_value(
            "EGID Service Request", self._request(store_product=names[0], requested_quantity=1)["name"], "subject")
        self.assertTrue(subject.startswith("تجريبي / Demo: "))
        self._as("EGID Project Manager")
        self.assertRaises(frappe.LinkExistsError, frappe.delete_doc, "EGID Store Product", names[0])
        frappe.delete_doc("EGID Store Product", names[1])
        store.remove_demo_products()
        self.assertFalse(frappe.get_all("EGID Store Product", filters={"is_demo": 1, "publication_status": "Published"}))
        self.assertTrue(frappe.db.exists("EGID Store Product", names[0]))

    def test_real_product_needs_its_masters_and_deletes_only_as_draft(self):
        self.assertRaises(frappe.ValidationError, self._draft, supplier=None)
        doc = self._published()
        self.assertRaises(frappe.PermissionError, frappe.delete_doc, "EGID Store Product", doc.name)
        self._as("EGID Project Manager")
        self.assertRaises(frappe.ValidationError, frappe.delete_doc, "EGID Store Product", doc.name)
        store.withdraw_product(doc.name, "Discontinued")
        frappe.delete_doc("EGID Store Product", doc.name)
        self.assertFalse(frappe.db.exists("EGID Store Product", doc.name))

    def test_quotation_request_is_validated(self):
        doc = self._published()
        for values in (
            {"store_product": doc.name, "requested_quantity": 0},
            {"store_product": doc.name, "requested_quantity": -1},
            {"requested_quantity": 1},
            {"store_product": doc.name, "requested_quantity": 1, "request_type": "Service Request"},
        ):
            with self.subTest(values):
                self.assertRaises(frappe.ValidationError, self._request, **values)
        draft = self._draft()
        self.assertRaises(frappe.ValidationError, self._request, store_product=draft.name, requested_quantity=1)
