"""Contractor qualification, bills of quantities, bid comparison, drawing revisions and handover."""
import frappe
from frappe.tests.utils import FrappeTestCase
from frappe.utils import add_days, nowdate

from egid_core.api.v1 import contracting
from egid_core.tests.owners import one_owner


class TestContracting(FrappeTestCase):
    def setUp(self):
        self.addCleanup(frappe.set_user, "Administrator")
        frappe.set_user("Administrator")
        self.manager, self.verifier, self.owner = (self._user(role) for role in ("EGID Project Manager", "EGID Verification Officer", "EGID Owner"))
        frappe.set_user(self.manager)
        self.project = self._new("EGID Project", project_title="Execution", project_type="Other", client_name="Demo").name

    def _user(self, role):
        return frappe.get_doc({
            "doctype": "User", "email": f"build-{frappe.generate_hash(length=10)}@example.test", "first_name": "Build",
            "user_type": "System User", "send_welcome_email": 0, "roles": [{"role": role}]}).insert(ignore_permissions=True).name

    def _new(self, doctype, **values):
        return frappe.get_doc({"doctype": doctype, **values}).insert()

    def _as(self, user, action, *args, **kwargs):
        frappe.set_user(user)
        try:
            return action(*args, **kwargs)
        finally:
            frappe.set_user(self.manager)

    def _contractor(self, qualified=True):
        doc = self._new("EGID Contractor", contractor_name="Synthetic " + frappe.generate_hash(length=8), specialty="Civil", evidence_reference="Folder 1")
        if qualified:
            contracting.submit_for_review("EGID Contractor", doc.name)
            self._as(self.verifier, contracting.review_contractor, doc.name, "Qualified", "Checked", add_days(nowdate(), 90))
        return doc.name

    def _boq(self):
        doc = self._new("EGID BOQ", boq_title="Slab", project=self.project, items=[
            {"item_code": "A", "description": "Concrete", "unit": "m3", "quantity": 10}, {"item_code": "B", "description": "Steel", "unit": "t", "quantity": 2}])
        contracting.issue_boq(doc.name)
        return doc.name

    def _bid(self, boq, a, b, days=100, warranty=12, contractor=None):
        return self._new("EGID Contractor Bid", boq=boq, contractor=contractor or self._contractor(), duration_days=days, warranty_months=warranty,
                         prices=[{"item_code": "A", "unit_price": a, "quantity": 9999}, {"item_code": "B", "unit_price": b}, {"item_code": "X", "unit_price": 1}])

    def test_a_contractor_is_qualified_by_someone_else_and_for_a_period(self):
        name = self._contractor(qualified=False)
        self.assertRaises(frappe.PermissionError, contracting.review_contractor, name, "Qualified", "x", add_days(nowdate(), 9))
        contracting.submit_for_review("EGID Contractor", name)
        self.assertRaises(frappe.ValidationError, self._as, self.verifier, contracting.review_contractor, name, "Qualified", "ok", add_days(nowdate(), -1))
        self._as(self.verifier, contracting.review_contractor, name, "Qualified", "ok", nowdate())
        doc = frappe.get_doc("EGID Contractor", name)
        self.assertTrue(doc.is_qualified)
        doc.qualified_until = add_days(nowdate(), 400)
        self.assertRaises(frappe.PermissionError, doc.save)
        contracting.suspend_contractor(name, "Late work")
        self.assertRaises(frappe.ValidationError, self._bid, self._boq(), 1, 1, contractor=name)

    def test_new_records_start_in_egyptian_pounds(self):
        self.assertEqual(frappe.db.get_default("currency"), "EGP")
        self.assertEqual(frappe.new_doc("EGID Project").currency, "EGP")

    def test_quantities_come_from_the_bill_and_it_is_frozen_once_issued(self):
        boq = self._boq()
        bid = self._bid(boq, 100, 500)
        self.assertEqual((bid.total, bid.unpriced_items, [row.item_code for row in bid.prices]), (2000, 0, ["A", "B"]))
        doc = frappe.get_doc("EGID BOQ", boq)
        doc.items[0].quantity = 1
        self.assertRaises(frappe.PermissionError, doc.save)
        bad = {"doctype": "EGID BOQ", "boq_title": "Bad", "project": self.project, "price_weight": 90,
               "items": [{"item_code": "A", "description": "x", "unit": "m", "quantity": 1}]}
        self.assertRaises(frappe.ValidationError, frappe.get_doc(bad).insert)
        self.assertRaises(frappe.ValidationError, self._bid, boq, 1, 1, contractor=bid.contractor)

    def test_bids_are_scored_and_an_incomplete_one_is_never_ranked(self):
        boq = self._boq()
        cheap, fast, partial = self._bid(boq, 100, 500, days=200), self._bid(boq, 200, 1000, days=100), self._bid(boq, 1, 0)
        result = contracting.compare_bids(boq)
        self.assertEqual([row.name for row in result["bids"]], [cheap.name, fast.name, partial.name])
        self.assertEqual([row.score for row in result["bids"]], [75, 50, None])
        self.assertEqual(result["items"][0]["prices"][cheap.name], 100)
        self.assertRaises(frappe.ValidationError, contracting.propose_award, boq, partial.name, "Cheapest")

    def test_the_manager_proposes_and_the_owner_decides_the_award(self):
        one_owner(self, self.owner)
        role_only = self._as("Administrator", self._user, "EGID Owner")
        boq = self._boq()
        bid = self._bid(boq, 100, 500)
        self.assertRaises(frappe.ValidationError, contracting.propose_award, boq, bid.name, " ")
        contracting.propose_award(boq, bid.name, "Best price")
        self.assertRaises(frappe.PermissionError, contracting.decide_award, boq, "Approved")
        bid.reload()
        bid.duration_days = 1
        self.assertRaises(frappe.ValidationError, bid.save)
        self.assertRaises(frappe.ValidationError, bid.delete)
        self.assertRaises(frappe.ValidationError, self._as, self.owner, contracting.decide_award, boq, "Returned")
        self.assertEqual(self._as(self.owner, contracting.decide_award, boq, "Approved")["status"], "Awarded")
        frappe.set_user("Administrator")
        self.assertTrue(frappe.db.exists("EGID Governance Log", {"record_name": boq, "user": self.owner}))
        self.assertTrue(frappe.db.exists("Notification Log", {"document_name": boq, "for_user": self.owner}))
        self.assertFalse(frappe.db.exists("Notification Log", {"for_user": role_only}))

    def test_a_new_drawing_revision_retires_the_old_one(self):
        def drawing(revision, file="/private/files/a.pdf"):
            return self._new("EGID Project Drawing", project=self.project, drawing_number="a-1", drawing_title="Plan", revision=revision, drawing_file=file).name
        self.assertRaises(frappe.ValidationError, drawing, "0", "/files/public.pdf")
        first, second = drawing("0"), drawing("1")
        self.assertRaises(frappe.ValidationError, drawing, "1")
        for name in (first, second):
            contracting.submit_for_review("EGID Project Drawing", name)
            self.assertRaises(frappe.PermissionError, contracting.review_drawing, name, "Approved")
            self._as(self.verifier, contracting.review_drawing, name, "Approved")
        status = lambda name: frappe.db.get_value("EGID Project Drawing", name, "status")
        self.assertEqual((status(first), status(second)), ("Superseded", "Approved"))

    def test_final_handover_needs_the_first_one_and_no_open_snags(self):
        def certificate(kind, **values):
            return self._new("EGID Handover Certificate", project=self.project, certificate_type=kind, handover_date=nowdate(), scope="Hall", **values)
        paper = {"signed_paper": "/private/files/signed.pdf"}
        submit = lambda doc: contracting.submit_for_review("EGID Handover Certificate", doc.name)
        self.assertRaises(frappe.ValidationError, submit, certificate("Preliminary"))
        final = certificate("Final", snags=[{"description": "Door"}], **paper)
        self.assertRaises(frappe.ValidationError, submit, final)
        final.snags[0].resolved = 1
        final.save()
        self.assertRaises(frappe.ValidationError, submit, final)
        first = certificate("Preliminary", snags=[{"description": "Door"}], **paper)
        submit(first)
        self._as(self.owner, contracting.decide_handover, first.name, "Approved")
        submit(final)
        self.assertRaises(frappe.PermissionError, contracting.decide_handover, final.name, "Approved")
        self.assertEqual(self._as(self.owner, contracting.decide_handover, final.name, "Approved")["status"], "Approved")
        self.assertRaises(frappe.ValidationError, frappe.get_doc("EGID Handover Certificate", first.name).delete)
