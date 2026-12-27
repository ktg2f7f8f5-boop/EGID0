"""Standalone Stage 4 CRM & Opportunities gap-verification suite.

Covers ONLY the three verified gaps not already tested by the 31 existing
CRM/brokerage tests (test_crm_integration, test_egid_brokerage_workflow,
test_egid_brokerage_owner_approval), without modifying any app files:
    bench --site egid.local run-tests --module egid_core.tests.test_stage4_crm_opportunities
"""
import hashlib
import unittest

import frappe
from frappe.tests.utils import FrappeTestCase
from frappe.utils import add_days, nowdate

from egid_core.api.v1 import assets as assets_api
from egid_core.api.v1 import brokerage as brokerage_api
from egid_core.permissions import (
    asset_inquiry_has_permission,
    asset_inquiry_query,
    egid_comment_has_permission,
)
from egid_core.privacy import PRIVACY_POLICY_VERSION, build_contact_data_consent_snapshot
from egid_core.tests.asset_approval import approve


def _ensure_test_user(email, first_name, role):
    if frappe.db.exists("User", email):
        user = frappe.get_doc("User", email)
    else:
        user = frappe.get_doc({
            "doctype": "User",
            "email": email,
            "first_name": first_name,
            "enabled": 1,
            "send_welcome_email": 0,
            "user_type": "Website User" if role == "EGID Client" else "System User",
        }).insert(ignore_permissions=True)
    if role not in {r.role for r in user.roles}:
        user.append("roles", {"role": role})
        user.save(ignore_permissions=True)
    return email


class TestStage4CRMOpportunities(FrappeTestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        previous_user = frappe.session.user
        try:
            frappe.set_user("Administrator")
            cls.client_a = _ensure_test_user(
                "stage4.crm.client_a@egid.test", "Stage4 CRM Client A", "EGID Client"
            )
            cls.client_b = _ensure_test_user(
                "stage4.crm.client_b@egid.test", "Stage4 CRM Client B", "EGID Client"
            )
            cls.broker_user = _ensure_test_user(
                "stage4.crm.broker@egid.test", "Stage4 CRM Broker", "EGID Brokerage Officer"
            )
            cls.verifier_user = _ensure_test_user(
                "stage4.crm.verifier@egid.test", "Stage4 CRM Verifier", "EGID Verification Officer"
            )
            cls.sysmgr_user = _ensure_test_user(
                "stage4.crm.sysmgr@egid.test", "Stage4 CRM SysMgr", "System Manager"
            )
        finally:
            frappe.set_user(previous_user)

    def setUp(self):
        super().setUp()
        self._previous_user = frappe.session.user

    def tearDown(self):
        frappe.set_user(self._previous_user)
        super().tearDown()

    # ------------------------------------------------------------------
    # Minimal local fixtures (unique per test call; zero DB side-effects)
    # ------------------------------------------------------------------
    def _create_published_asset(self, suffix):
        frappe.set_user(self.client_a)
        asset_name = assets_api.submit_asset(
            asset_title=f"Stage4 CRM Asset {suffix}",
            asset_type="Factory",
            city="10th of Ramadan City",
            area_sqm=2000,
        )["name"]
        frappe.set_user(self.verifier_user)
        assets_api.review_asset(asset=asset_name, decision="Verified", notes="Stage4 CRM fixture")
        approve(asset_name)
        assets_api.publish_asset(asset=asset_name)
        return asset_name

    def _create_inquiry(self, asset_name, owner=None, consent_overrides=None):
        owner = owner or self.client_a
        payload = {
            "doctype": "EGID Asset Inquiry",
            "subject": f"Stage4 Inquiry {frappe.generate_hash(length=6)}",
            "asset": asset_name,
            "contact_name": "Stage4 Investor",
            "contact_email": owner,
            "contact_phone": "+201000000000",
            "message": "Interested in industrial facility.",
        }
        payload.update(build_contact_data_consent_snapshot())
        if consent_overrides:
            payload.update(consent_overrides)
        frappe.set_user(owner)
        return frappe.get_doc(payload).insert(ignore_permissions=True)

    def _create_case(self, inquiry_name, asset_name, client=None):
        client = client or self.client_a
        frappe.set_user(self.broker_user)
        return frappe.get_doc({
            "doctype": "EGID Brokerage Case",
            "subject": f"Stage4 Case {frappe.generate_hash(length=6)}",
            "source_inquiry": inquiry_name,
            "industrial_asset": asset_name,
            "client": client,
            "request_type": "Purchase",
            "status": "New",
        }).insert()

    def _create_mandate(self, case_name, asset_name, client=None, status="Draft"):
        client = client or self.client_a
        frappe.set_user(self.broker_user)
        mandate = frappe.get_doc({
            "doctype": "EGID Brokerage Mandate",
            "mandate_reference": f"MAN-{frappe.generate_hash(length=8)}",
            "brokerage_case": case_name,
            "industrial_asset": asset_name,
            "client": client,
            "mandate_type": "Sale",
            "exclusivity": "Exclusive",
            "commission_basis": "Percentage",
            "commission_payer": "Owner or Lessor", "disposal_right_checked": 1, "disposal_right_note": "Synthetic check",
            "commission_value": 2.5,
            "currency": "EGP",
            "start_date": nowdate(),
            "end_date": add_days(nowdate(), 90),
            "status": "Draft",
        }).insert()
        if status == "Active":
            brokerage_api.submit_mandate(mandate.name)
            frappe.set_user(self.sysmgr_user)
            brokerage_api.approve_mandate(mandate.name)
            mandate.reload()
        return mandate

    def _create_offer(self, case_name, mandate_name, asset_name, amount=5000000, currency="EGP", status="Submitted"):
        frappe.set_user(self.broker_user)
        offer = frappe.get_doc({
            "doctype": "EGID Brokerage Offer",
            "offer_reference": f"OFR-{frappe.generate_hash(length=8)}",
            "brokerage_case": case_name,
            "mandate": mandate_name,
            "industrial_asset": asset_name,
            "submitted_by": self.broker_user,
            "amount": amount,
            "currency": currency,
            "status": "Submitted",
        }).insert()
        if status == "Accepted":
            brokerage_api.transition_offer(offer.name, "Accepted")
            offer.reload()
        return offer

    def _build_deal_doc(self, case_name, mandate_name, offer_name, asset_name, client=None, amount=5000000, currency="EGP"):
        return frappe.get_doc({
            "doctype": "EGID Brokerage Deal",
            "deal_reference": f"DEAL-{frappe.generate_hash(length=8)}",
            "brokerage_case": case_name,
            "mandate": mandate_name,
            "accepted_offer": offer_name,
            "industrial_asset": asset_name,
            "client": client or self.client_a,
            "agreed_amount": amount,
            "currency": currency,
            "status": "Pending",
        })

    # ------------------------------------------------------------------
    # 1. EGID Asset Inquiry: individual consent fields + immutability
    # ------------------------------------------------------------------
    def test_asset_inquiry_consent_fields_and_immutability(self):
        asset_name = self._create_published_asset("Consent")
        consent_fields = {
            "contact_data_consent": 0,
            "consent_text": "",
            "consent_timestamp": None,
            "privacy_policy_version": "",
            "consent_purpose": "",
        }
        # Each consent field missing individually must fail validation
        for fieldname, empty_value in consent_fields.items():
            with self.assertRaises(frappe.ValidationError, msg=f"Missing {fieldname} must fail"):
                self._create_inquiry(asset_name, consent_overrides={fieldname: empty_value})

        # Outdated privacy policy version must be rejected on create
        with self.assertRaises(frappe.ValidationError, msg="Outdated privacy policy version must fail"):
            self._create_inquiry(asset_name, consent_overrides={"privacy_policy_version": "2020-01-01"})

        # Valid inquiry succeeds with current PRIVACY_POLICY_VERSION
        inquiry = self._create_inquiry(asset_name)
        self.assertEqual(inquiry.privacy_policy_version, PRIVACY_POLICY_VERSION)
        self.assertEqual(inquiry.status, "New")
        self.assertEqual(inquiry.requested_by, self.client_a)

        # Updating any original consent field after submission must raise PermissionError
        frappe.set_user(self.broker_user)
        tampered_values = {
            "contact_data_consent": 0,
            "consent_text": "tampered",
            "consent_timestamp": add_days(nowdate(), -1),
            "privacy_policy_version": "2099-01-01",
            "consent_purpose": "marketing",
        }
        for fieldname, new_value in tampered_values.items():
            doc = frappe.get_doc("EGID Asset Inquiry", inquiry.name)
            doc.set(fieldname, new_value)
            expected_exc = frappe.ValidationError if fieldname == "contact_data_consent" else frappe.PermissionError
            with self.assertRaises(expected_exc, msg=f"Mutating {fieldname} must fail"):
                doc.save()

        # Deleting inquiry records is permanently forbidden
        doc = frappe.get_doc("EGID Asset Inquiry", inquiry.name)
        with self.assertRaises(frappe.PermissionError):
            doc.on_trash()

    # ------------------------------------------------------------------
    # 2. EGID Asset Inquiry: Guest/client/comment isolation
    # ------------------------------------------------------------------
    def test_asset_inquiry_client_and_comment_isolation(self):
        asset_name = self._create_published_asset("Isolation")
        inquiry = self._create_inquiry(asset_name, owner=self.client_a)

        # List query scoping
        self.assertEqual(asset_inquiry_query("Guest"), "1=0")
        client_a_cond = asset_inquiry_query(self.client_a)
        self.assertIn("requested_by =", client_a_cond)
        self.assertIn(self.client_a, client_a_cond)

        # Document-level permission isolation
        self.assertFalse(asset_inquiry_has_permission(inquiry, user="Guest", ptype="read"))
        self.assertFalse(asset_inquiry_has_permission(inquiry, user=self.client_b, ptype="read"))
        self.assertTrue(asset_inquiry_has_permission(inquiry, user=self.client_a, ptype="read"))
        self.assertFalse(asset_inquiry_has_permission(None, user=self.client_a, ptype="read"))
        self.assertFalse(asset_inquiry_has_permission(inquiry, user=self.client_a, ptype="write"))

        # Internal timeline comment on inquiry must be hidden from owning client
        frappe.set_user(self.broker_user)
        comment = frappe.get_doc({
            "doctype": "Comment",
            "comment_type": "Comment",
            "reference_doctype": "EGID Asset Inquiry",
            "reference_name": inquiry.name,
            "content": "Internal brokerage screening note",
        }).insert(ignore_permissions=True)
        self.assertFalse(egid_comment_has_permission(comment, ptype="read", user=self.client_a))
        self.assertFalse(egid_comment_has_permission(comment, ptype="read", user="Guest"))
        self.assertTrue(egid_comment_has_permission(comment, ptype="read", user=self.broker_user))

    # ------------------------------------------------------------------
    # 3. EGID Brokerage Case: inquiry match + actual API transitions
    # ------------------------------------------------------------------
    def test_brokerage_case_inquiry_match_and_transition_flow(self):
        asset_1 = self._create_published_asset("CaseA")
        asset_2 = self._create_published_asset("CaseB")
        inquiry = self._create_inquiry(asset_1, owner=self.client_a)

        # Mismatched industrial asset or client must be rejected
        with self.assertRaises(frappe.ValidationError):
            self._create_case(inquiry.name, asset_2, client=self.client_a)
        with self.assertRaises(frappe.ValidationError):
            self._create_case(inquiry.name, asset_1, client=self.client_b)

        # Valid case transitions via real whitelisted APIs
        case = self._create_case(inquiry.name, asset_1, client=self.client_a)
        self.assertEqual(case.status, "New")

        frappe.set_user(self.broker_user)
        qualified = brokerage_api.qualify_brokerage_case(case.name, "Investor budget verified")
        self.assertEqual(qualified["status"], "Qualified")

        assigned = brokerage_api.assign_brokerage_case(case.name, self.broker_user)
        self.assertEqual(assigned["status"], "Assigned")
        self.assertEqual(frappe.db.get_value("EGID Brokerage Case", case.name, "assigned_broker"), self.broker_user)

        viewing = brokerage_api.transition_brokerage_case(case.name, "Viewing", "Scheduled visit")
        self.assertEqual(viewing["status"], "Viewing")

        # Invalid transition from Viewing -> Qualified must fail without mutating stored status
        with self.assertRaises(frappe.ValidationError):
            brokerage_api.transition_brokerage_case(case.name, "Qualified")
        self.assertEqual(frappe.db.get_value("EGID Brokerage Case", case.name, "status"), "Viewing")

    # ------------------------------------------------------------------
    # 4. EGID Brokerage Deal: separate mandate & offer state checks
    # ------------------------------------------------------------------
    def test_brokerage_deal_requires_active_mandate_and_accepted_offer(self):
        asset_name = self._create_published_asset("DealState")
        inquiry = self._create_inquiry(asset_name)
        case = self._create_case(inquiry.name, asset_name)
        frappe.set_user(self.broker_user)
        brokerage_api.qualify_brokerage_case(case.name, "Stage4 DealState qualified fixture")

        # (a) Non-active mandate (Suspended after offer acceptance) must block deal creation
        active_mandate = self._create_mandate(case.name, asset_name, status="Active")
        accepted_offer = self._create_offer(
            case.name, active_mandate.name, asset_name, status="Accepted"
        )
        frappe.db.set_value("EGID Brokerage Mandate", active_mandate.name, "status", "Suspended")
        frappe.set_user(self.broker_user)
        with self.assertRaises(frappe.ValidationError, msg="Suspended mandate must block deal creation"):
            self._build_deal_doc(
                case.name, active_mandate.name, accepted_offer.name, asset_name
            ).insert()

        # (b) Active mandate with non-accepted offer (Submitted) must block deal creation
        frappe.db.set_value("EGID Brokerage Mandate", active_mandate.name, "status", "Active")
        submitted_offer = self._create_offer(
            case.name, active_mandate.name, asset_name, status="Submitted"
        )
        frappe.set_user(self.broker_user)
        with self.assertRaises(frappe.ValidationError, msg="Submitted offer must block deal creation"):
            self._build_deal_doc(
                case.name, active_mandate.name, submitted_offer.name, asset_name
            ).insert()

    # ------------------------------------------------------------------
    # 5. EGID Brokerage Deal: link, client, amount & currency integrity
    # ------------------------------------------------------------------
    def test_brokerage_deal_rejects_mismatched_links_amount_and_currency(self):
        asset_1 = self._create_published_asset("DealLinkA")
        asset_2 = self._create_published_asset("DealLinkB")
        inq_1 = self._create_inquiry(asset_1, owner=self.client_a)
        inq_2 = self._create_inquiry(asset_2, owner=self.client_b)
        case_1 = self._create_case(inq_1.name, asset_1, client=self.client_a)
        case_2 = self._create_case(inq_2.name, asset_2, client=self.client_b)
        frappe.set_user(self.broker_user)
        brokerage_api.qualify_brokerage_case(case_1.name, "Stage4 DealLinkA qualified fixture")
        brokerage_api.qualify_brokerage_case(case_2.name, "Stage4 DealLinkB qualified fixture")

        mandate_1 = self._create_mandate(case_1.name, asset_1, client=self.client_a, status="Active")
        mandate_2 = self._create_mandate(case_2.name, asset_2, client=self.client_b, status="Active")
        offer_1 = self._create_offer(
            case_1.name, mandate_1.name, asset_1, amount=5000000, currency="EGP", status="Accepted"
        )

        mismatches = [
            ("wrong brokerage_case", dict(case_name=case_2.name, mandate_name=mandate_1.name, asset_name=asset_1, client=self.client_a, amount=5000000, currency="EGP")),
            ("wrong mandate", dict(case_name=case_1.name, mandate_name=mandate_2.name, asset_name=asset_1, client=self.client_a, amount=5000000, currency="EGP")),
            ("wrong industrial_asset", dict(case_name=case_1.name, mandate_name=mandate_1.name, asset_name=asset_2, client=self.client_a, amount=5000000, currency="EGP")),
            ("wrong client", dict(case_name=case_1.name, mandate_name=mandate_1.name, asset_name=asset_1, client=self.client_b, amount=5000000, currency="EGP")),
            ("wrong agreed_amount", dict(case_name=case_1.name, mandate_name=mandate_1.name, asset_name=asset_1, client=self.client_a, amount=4999999, currency="EGP")),
            ("wrong currency", dict(case_name=case_1.name, mandate_name=mandate_1.name, asset_name=asset_1, client=self.client_a, amount=5000000, currency="USD")),
        ]
        frappe.set_user(self.broker_user)
        for label, kwargs in mismatches:
            with self.assertRaises(frappe.ValidationError, msg=f"Mismatch ({label}) must be rejected"):
                self._build_deal_doc(offer_name=offer_1.name, **kwargs).insert()

    # ------------------------------------------------------------------
    # 6. Frappe CRM DocType & record-level Guest / EGID Client isolation
    # ------------------------------------------------------------------
    def _create_synthetic_crm_doc(self, doctype, org_name=None):
        """Create a minimal synthetic Frappe CRM record as Administrator."""
        suffix = frappe.generate_hash(length=6)
        meta = frappe.get_meta(doctype)
        payload = {"doctype": doctype}
        if doctype == "CRM Organization":
            payload["organization_name"] = f"Stage4 CRM Org {suffix}"
        elif doctype == "CRM Lead":
            payload["first_name"] = f"Stage4Lead{suffix}"
            if meta.has_field("email"):
                payload["email"] = f"stage4.lead.{suffix}@egid.test"
            if meta.has_field("status"):
                payload["status"] = "New"
            if org_name and meta.has_field("organization"):
                payload["organization"] = org_name
        elif doctype == "CRM Deal":
            if org_name and meta.has_field("organization"):
                payload["organization"] = org_name
            if meta.has_field("deal_owner"):
                payload["deal_owner"] = self.sysmgr_user
            if meta.has_field("status"):
                status_field = meta.get_field("status")
                if status_field.fieldtype == "Link" and status_field.options:
                    existing_status = frappe.db.get_value(status_field.options, {"name": ["!=", "Lost"]}, "name")
                    if existing_status:
                        payload["status"] = existing_status
                elif status_field.fieldtype == "Select":
                    status_opts = [
                        opt.strip()
                        for opt in (status_field.options or "").splitlines()
                        if opt.strip()
                    ]
                    if status_opts:
                        payload["status"] = status_opts[0]
        if meta.has_field("internal_notes"):
            payload["internal_notes"] = f"INTERNAL-CRM-SECRET-{suffix}"
        frappe.set_user("Administrator")
        return frappe.get_doc(payload).insert(ignore_permissions=True)

    def test_frappe_crm_guest_and_client_isolation(self):
        crm_doctypes = ("CRM Organization", "CRM Lead", "CRM Deal")
        existing = [dt for dt in crm_doctypes if frappe.db.exists("DocType", dt)]
        if not existing:
            self.skipTest("Frappe CRM DocTypes are not installed in this environment.")

        # 1. DocType-level permissions check
        for dt in existing:
            for user in ("Guest", self.client_a):
                for ptype in ("read", "write", "create", "delete"):
                    self.assertFalse(
                        frappe.has_permission(dt, ptype=ptype, user=user),
                        f"{user} must not have {ptype} permission on {dt}",
                    )

        # 2. Record-level CRUD & internal notes/comment isolation
        created_docs = {}
        org_doc = None
        if "CRM Organization" in existing:
            org_doc = self._create_synthetic_crm_doc("CRM Organization")
            created_docs["CRM Organization"] = org_doc
        for dt in existing:
            if dt == "CRM Organization":
                continue
            created_docs[dt] = self._create_synthetic_crm_doc(
                dt, org_name=org_doc.name if org_doc else None
            )

        for dt, rec in created_docs.items():
            meta = frappe.get_meta(dt)
            frappe.set_user("Administrator")
            internal_comment = frappe.get_doc({
                "doctype": "Comment",
                "comment_type": "Comment",
                "reference_doctype": dt,
                "reference_name": rec.name,
                "content": "Confidential CRM internal note",
            }).insert(ignore_permissions=True)

            for user in ("Guest", self.client_a):
                frappe.set_user(user)

                # Read existing record via document permission check & list query
                with self.assertRaises(frappe.PermissionError, msg=f"{user} must not read {dt}"):
                    frappe.get_doc(dt, rec.name).check_permission("read")
                try:
                    rows = frappe.get_list(dt, filters={"name": rec.name}, limit_page_length=1)
                    self.assertEqual(rows, [], f"{user} must not see {dt} in get_list")
                except frappe.PermissionError:
                    pass

                # Attempt to modify existing record (including internal_notes when present)
                with self.assertRaises(frappe.PermissionError, msg=f"{user} must not write {dt}"):
                    target = frappe.get_doc(dt, rec.name)
                    if meta.has_field("internal_notes"):
                        target.internal_notes = "tampered"
                    target.save()

                # Attempt to create a new record without ignore_permissions
                create_payload = {"doctype": dt}
                if dt == "CRM Organization":
                    create_payload["organization_name"] = f"Unauthorized Org {frappe.generate_hash(length=5)}"
                elif dt == "CRM Lead":
                    create_payload["first_name"] = "UnauthorizedLead"
                with self.assertRaises(frappe.PermissionError, msg=f"{user} must not create {dt}"):
                    frappe.get_doc(create_payload).insert()

                # Attempt to delete the existing record
                with self.assertRaises(frappe.PermissionError, msg=f"{user} must not delete {dt}"):
                    frappe.delete_doc(dt, rec.name)

                # Verify internal_notes field cannot be fetched directly
                if meta.has_field("internal_notes"):
                    try:
                        val = frappe.get_list(
                            dt,
                            filters={"name": rec.name},
                            fields=["internal_notes"],
                            limit_page_length=1,
                        )
                        self.assertEqual(val, [], f"{user} must not read internal_notes on {dt}")
                    except frappe.PermissionError:
                        pass

                # Verify internal Comment attached to CRM record is not readable
                self.assertFalse(
                    frappe.has_permission("Comment", ptype="read", doc=internal_comment, user=user),
                    f"{user} must not read internal Comment on {dt}",
                )

    # ------------------------------------------------------------------
    # 7. Schema proof: CRM Deal is decoupled from EGID Brokerage Deal
    # ------------------------------------------------------------------
    def test_crm_deal_link_fields_decoupled_from_brokerage_deal(self):
        self.assertTrue(
            frappe.db.exists("DocType", "EGID Brokerage Deal"),
            "EGID Brokerage Deal DocType must exist to verify decoupling.",
        )
        if not frappe.db.exists("DocType", "CRM Deal"):
            self.skipTest(
                "CRM Deal DocType is not installed in this environment; "
                "bidirectional decoupling between EGID Brokerage Deal and CRM Deal "
                "cannot be verified here."
            )

        brokerage_deal_meta = frappe.get_meta("EGID Brokerage Deal")
        brokerage_links = {
            f.fieldname: f.options for f in brokerage_deal_meta.fields if f.fieldtype == "Link"
        }
        for crm_dt in ("CRM Deal", "CRM Lead", "CRM Organization"):
            self.assertNotIn(
                crm_dt,
                brokerage_links.values(),
                f"EGID Brokerage Deal must not have an undocumented Link to {crm_dt}",
            )

        crm_deal_meta = frappe.get_meta("CRM Deal")
        crm_links = {
            f.fieldname: f.options for f in crm_deal_meta.fields if f.fieldtype == "Link"
        }
        self.assertNotIn(
            "EGID Brokerage Deal",
            crm_links.values(),
            "CRM Deal must not have an undocumented Link to EGID Brokerage Deal",
        )


if __name__ == "__main__":
    unittest.main()