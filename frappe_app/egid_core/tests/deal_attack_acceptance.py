"""Attacks on a sale, from the published asset to the commission: each one tries to change what was approved, or to approve alone. Authorised internal test, synthetic data only.

Run with: bench --site <site> execute egid_core.tests.deal_attack_acceptance.run    (disposable sites only, the web server must run)

Every attack goes over HTTP with the session of a real account. What counts is the state of the database afterwards, not the answer:
an attack is refused only when nothing changed, the reason names the rule that is tested, and the governance log has the record.
"""
import json
import secrets
import threading
from contextlib import contextmanager

import frappe
from frappe.utils import add_days, now_datetime, nowdate

from egid_core import refusals
from egid_core.asset_steps import AUTOMATIC, OWNER, STEPS, SUPERVISOR, record_step
from egid_core.governance import LOG
from egid_core.tests.owners import seated
from egid_core.tests.tenant_acceptance import BASE, Actor

API = "egid_core.api.v1."
CASE, MANDATE, OFFER, DEAL, COMMISSION, RECEIPT, ASSET = (
    "EGID Brokerage Case", "EGID Brokerage Mandate", "EGID Brokerage Offer", "EGID Brokerage Deal", "EGID Brokerage Commission", "EGID Brokerage Payment Receipt", "EGID Industrial Asset")
PRICE, RATE = 5000000, 2
# Known and not closed: printed as STILL OPEN, never counted as passed. An entry that is closed meanwhile fails the run.
STILL_OPEN = ()
PEOPLE = {"broker": "EGID Brokerage Officer", "finance": "EGID Finance Officer", "second finance": "EGID Finance Officer", "verifier": "EGID Verification Officer", "owner": "EGID Owner",
          "manager": "EGID Project Manager", "admin": "System Manager", "buyer": "EGID Client"}


class Deals:
    wanted = PEOPLE

    def __init__(self):
        self.password, self.checks, self.failed, self.open = secrets.token_hex(24), 0, 0, 0

    # -- people and records ---------------------------------------------------------------------------------
    def prepare(self):
        with self.alone():
            self.people = {name: self.account(role) for name, role in self.wanted.items()}
        self.at = {name: Actor(name, address, self.password) for name, address in self.people.items()}

    @contextmanager
    def alone(self):
        """New accounts lock each other out when several parts of this check make them at the same moment."""
        frappe.db.commit()
        frappe.db.sql("select get_lock('egid-deal-attacks', 120)")
        try:
            yield
            frappe.db.commit()
        finally:
            frappe.db.sql("select release_lock('egid-deal-attacks')")

    def account(self, role):
        from frappe.utils.password import update_password

        name = frappe.get_doc({"doctype": "User", "email": f"deal-{frappe.generate_hash(length=8)}@egid.test", "first_name": role, "send_welcome_email": 0, "language": "en",  # the site may speak either language, the checks compare one
                               "user_type": "Website User" if role == "EGID Client" else "System User", "roles": [{"role": role}]}).insert(ignore_permissions=True).name
        update_password(name, self.password)
        seated(name)
        return name

    def by(self, who, work):
        """Lawful steps that lead to the scene are done directly. The attack itself never is."""
        frappe.set_user(self.people[who])
        try:
            return work()
        finally:
            frappe.set_user("Administrator")

    def new(self, who, doctype, **values):
        return self.by(who, lambda: frappe.get_doc({"doctype": doctype, **values}).insert()).name

    def asset(self):
        from egid_core.api.v1 import assets

        name = self.new("admin", ASSET, asset_title="Synthetic factory " + frappe.generate_hash(length=6), asset_type="Factory", city="Synthetic", governorate="Synthetic", industrial_zone="Synthetic",
                        area_sqm=1000, land_area_sqm=1000, transaction_type="Sale", asking_price=PRICE, currency="EGP")
        self.approve(name)
        self.by("verifier", lambda: (assets.review_asset(name, "Verified", "Synthetic"), assets.publish_asset(name)))
        frappe.db.commit()
        return name

    def approve(self, asset, steps=STEPS[1:-1]):
        for step in steps:
            who = {SUPERVISOR: "manager", OWNER: "owner"}.get(step, "verifier")
            self.by(who, lambda: record_step(asset, step, "Not Applicable" if step in AUTOMATIC else "Passed", "Synthetic"))

    def sale(self, until="commission", asset=None, **terms):
        """One sale up to a step: case, mandate, sent, active, offer, accepted, deal, completed, commission."""
        from egid_core.api.v1 import assets, brokerage

        steps = ("case", "mandate", "sent", "active", "offer", "accepted", "deal", "completed", "commission")
        reached = lambda step: steps.index(step) <= steps.index(until)
        tag, sale = frappe.generate_hash(length=8), frappe._dict(asset=asset or self.asset())
        buyer = self.people["buyer"]
        inquiry = self.by("buyer", lambda: assets.submit_inquiry(asset=sale.asset, subject="Synthetic", contact_name="Synthetic", contact_phone="01000000001", contact_email=buyer,
                                                                  message="Synthetic", contact_data_consent=1))["name"]
        sale.case = self.new("broker", CASE, subject="Synthetic", source_inquiry=inquiry, industrial_asset=sale.asset, client=buyer, request_type="Purchase", status="New")
        self.by("broker", lambda: (brokerage.qualify_brokerage_case(sale.case, "Synthetic"), brokerage.assign_brokerage_case(sale.case, self.people["broker"])))
        if reached("mandate"):
            sale.mandate = self.new("broker", MANDATE, **self.mandate_of(sale, tag, **terms))
        if reached("sent"):
            self.by("broker", lambda: brokerage.submit_mandate(sale.mandate))
        if reached("active"):
            self.by("admin", lambda: brokerage.approve_mandate(sale.mandate))
        if reached("offer"):
            sale.offer = self.new("broker", OFFER, **self.offer_of(sale, tag))
        if reached("accepted"):
            self.by("broker", lambda: brokerage.transition_offer(sale.offer, "Accepted"))
        if reached("deal"):
            sale.deal = self.new("broker", DEAL, **self.deal_of(sale, tag))
        if reached("completed"):
            self.by("broker", lambda: brokerage.complete_deal(sale.deal, "SYN-A-" + tag))
        if reached("commission"):
            sale.commission = self.new("finance", COMMISSION, commission_reference="SYN-C-" + tag, deal=sale.deal, currency="EGP", status="Pending")
        frappe.db.commit()
        return sale

    def mandate_of(self, sale, tag, **terms):
        return {**dict(mandate_reference="SYN-M-" + tag, brokerage_case=sale.case, industrial_asset=sale.asset, client=self.people["buyer"], mandate_type="Purchase", exclusivity="Non-exclusive",
                       commission_basis="Percentage", commission_value=RATE, commission_payer="Owner or Lessor", disposal_right_checked=1, disposal_right_note="Synthetic", currency="EGP",
                       start_date=str(nowdate()), end_date=str(add_days(nowdate(), 90)), status="Draft"), **terms}

    def offer_of(self, sale, tag, amount=PRICE):
        return dict(offer_reference="SYN-O-" + tag, brokerage_case=sale.case, mandate=sale.mandate, industrial_asset=sale.asset, submitted_by=self.people["buyer"], amount=amount, currency="EGP", status="Submitted")

    def deal_of(self, sale, tag, amount=PRICE):
        return dict(deal_reference="SYN-D-" + tag, brokerage_case=sale.case, mandate=sale.mandate, accepted_offer=sale.offer, industrial_asset=sale.asset, client=self.people["buyer"], agreed_amount=amount,
                    currency="EGP", status="Pending")

    def receipt(self, commission, who="finance", reconciled=None, amount=1000, **values):
        from egid_core.api.v1 import brokerage

        name = self.by(who, lambda: brokerage.record_commission_receipt(commission, amount, "EGP", **{"confirmation_type": "Manual Confirmation", "confirmation_note": "Synthetic", **values}))["receipt"]
        if reconciled:
            self.by(reconciled, lambda: brokerage.reconcile_commission_receipt(name))
        frappe.db.commit()
        return name

    @staticmethod
    def now(doctype, name, field):
        frappe.db.rollback()
        return frappe.db.get_value(doctype, name, field)

    # -- ways to write a record ----------------------------------------------------------------------------------
    def channels(self, who, doctype, name, **change):
        """Every general way that Frappe has to write a field of a record."""
        me = self.at[who]
        whole = lambda: {**me.record(doctype, name).json()["data"], **change}
        yield "record address", lambda: me.record(doctype, name, "PUT", json=change)
        yield "version 2 address", lambda: me.http.patch(f"{BASE}/api/v2/document/{doctype}/{name}", json=change, timeout=60)
        yield "client.set_value", lambda: me.call("frappe.client.set_value", doctype=doctype, name=name, fieldname=change)
        yield "client.save", lambda: me.call("frappe.client.save", doc=json.dumps(whole()))
        yield "client.bulk_update", lambda: me.call("frappe.client.bulk_update", docs=json.dumps([{"doctype": doctype, "docname": name, **change}]))
        yield "the form", lambda: me.call("frappe.desk.form.save.savedocs", doc=json.dumps(whole()), action="Save")
        yield "the list's bulk edit", lambda: me.call("frappe.desk.doctype.bulk_update.bulk_update.submit_cancel_or_update_docs", doctype=doctype, docnames=json.dumps([name]), action="update", data=json.dumps(change))

    # -- attacks, in parts that do not need each other. Each yields: label, the rule's own words, attempt, did it do harm ------------------------------------
    def mandates(self):
        terms = "terms of"
        # the commission that was approved
        for field, value in (("commission_value", 0.01), ("commission_basis", "Fixed"), ("currency", "USD"), ("end_date", str(add_days(nowdate(), 900))), ("exclusivity", "Exclusive")):
            sale = self.sale("active")
            was = self.now(MANDATE, sale.mandate, field)
            yield f"{field} of an approved mandate changed by its broker", terms, lambda: self.at["broker"].record(MANDATE, sale.mandate, "PUT", json={field: value}), lambda: str(self.now(MANDATE, sale.mandate, field)) != str(was)
        sale = self.sale("active")
        for way, attempt in self.channels("broker", MANDATE, sale.mandate, commission_value=0.01):
            yield f"commission of an approved mandate changed through {way}", terms, attempt, lambda: self.now(MANDATE, sale.mandate, "commission_value") != RATE
            frappe.db.set_value(MANDATE, sale.mandate, "commission_value", RATE)  # the next way starts from the approved value again
            frappe.db.commit()
        sale = self.sale("completed")
        yield "commission lowered after the deal is complete, before finance writes it down", terms, lambda: self.at["broker"].record(MANDATE, sale.mandate, "PUT", json={"commission_value": 0.01}), lambda: self.now(MANDATE, sale.mandate, "commission_value") != RATE
        sale = self.sale("sent")
        yield "commission changed while the mandate waits for its approval", terms, lambda: self.at["broker"].record(MANDATE, sale.mandate, "PUT", json={"commission_value": 0.01}), lambda: self.now(MANDATE, sale.mandate, "commission_value") != RATE
        yield "mandate approved from a screen that shows an older version", "changed after you opened it", lambda: self.at["admin"].call(API + "brokerage.approve_mandate", name=sale.mandate, seen="2026-01-01 00:00:00.000000"), lambda: self.now(MANDATE, sale.mandate, "status") == "Active"
        yield "broker approves the mandate", "", lambda: self.at["broker"].call(API + "brokerage.approve_mandate", name=sale.mandate), lambda: self.now(MANDATE, sale.mandate, "status") == "Active"
        yield "broker writes the approval into the record", "workflow", lambda: self.at["broker"].record(MANDATE, sale.mandate, "PUT", json={"status": "Active", "approved_by": self.people["admin"], "approved_on": str(now_datetime())}), lambda: self.now(MANDATE, sale.mandate, "status") == "Active"

    def offers(self):
        sale = self.sale("accepted")
        yield "price of an accepted offer lowered by the broker", "accepted offer", lambda: self.at["broker"].record(OFFER, sale.offer, "PUT", json={"amount": 1}), lambda: self.now(OFFER, sale.offer, "amount") != PRICE
        yield "deal written with another price than the accepted offer", "match the accepted offer", lambda: self.at["broker"].record(DEAL, verb="POST", json=self.deal_of(sale, "x" + secrets.token_hex(4), 1)), lambda: self.exists(DEAL, accepted_offer=sale.offer, agreed_amount=1)
        sale = self.sale("completed")
        yield "price of the accepted offer behind a completed deal changed", "accepted offer", lambda: self.at["broker"].record(OFFER, sale.offer, "PUT", json={"amount": 1}), lambda: self.now(OFFER, sale.offer, "amount") != PRICE
        yield "price of a completed deal changed", "active approved mandate", lambda: self.at["broker"].record(DEAL, sale.deal, "PUT", json={"agreed_amount": 1}), lambda: self.now(DEAL, sale.deal, "agreed_amount") != PRICE
        # a mandate that has ended
        sale = self.sale("active", start_date=add_days(nowdate(), -90), end_date=add_days(nowdate(), -1))
        yield "offer under a mandate that has ended", "ended", lambda: self.at["broker"].record(OFFER, verb="POST", json=self.offer_of(sale, secrets.token_hex(4))), lambda: self.exists(OFFER, mandate=sale.mandate)
        # a sale without a commission
        sale = self.sale("accepted")
        yield "case closed as won without a deal, so that no commission is due", "completed deal", lambda: self.won(sale), lambda: self.now(CASE, sale.case, "status") == "Won"
        # one asset sold twice
        first, second = self.sale("deal"), None
        second = self.sale("deal", asset=first.asset)
        self.finish(first)
        yield "the same asset sold a second time", "already", lambda: self.at["broker"].call(API + "brokerage.complete_deal", name=second.deal, agreement_reference="SYN"), lambda: self.now(DEAL, second.deal, "status") == "Completed"
        yield "the same, after the broker calls the second case a lease", "already", lambda: (self.at["broker"].record(CASE, second.case, "PUT", json={"request_type": "Lease"}), self.at["broker"].call(API + "brokerage.complete_deal", name=second.deal, agreement_reference="SYN"))[1], lambda: self.now(DEAL, second.deal, "status") == "Completed"
        yield "case changed after its sale", "closed case", lambda: self.at["broker"].record(CASE, first.case, "PUT", json={"request_type": "Lease"}), lambda: self.now(CASE, first.case, "request_type") == "Lease"
        yield "somebody else named as the one who opened the case", "brokerage workflow", lambda: self.at["broker"].record(CASE, second.case, "PUT", json={"opened_by": self.people["owner"]}), lambda: self.now(CASE, second.case, "opened_by") == self.people["owner"]

    def receipts(self):
        sale = self.sale("completed")
        yield "commission written with another amount", "approved mandate", lambda: self.at["finance"].record(COMMISSION, verb="POST", json={"commission_reference": "x" + secrets.token_hex(4), "deal": sale.deal, "currency": "EGP", "status": "Pending", "commission_amount": 1}), lambda: self.exists(COMMISSION, deal=sale.deal)
        sale = self.sale()
        for field, value in (("commission_amount", 1), ("commission_value_snapshot", 0.01), ("status", "Paid"), ("paid_on", str(now_datetime())), ("invoice_reference", "INV-1"), ("invoice_status_snapshot", "Paid")):
            was = self.now(COMMISSION, sale.commission, field)
            yield f"{field} of the commission changed by finance", "", lambda: self.at["finance"].record(COMMISSION, sale.commission, "PUT", json={field: value}), lambda: self.now(COMMISSION, sale.commission, field) != was
        receipt = self.receipt(sale.commission)
        yield "owner approves a receipt that finance has not confirmed", "Finance must", lambda: self.at["owner"].call(API + "brokerage.review_commission_receipt_owner_approval", name=receipt, decision="Approved"), lambda: self.now(RECEIPT, receipt, "owner_approval_status") == "Approved"
        yield "finance officer confirms the receipt that the same person wrote", "prepared this record", lambda: self.at["finance"].call(API + "brokerage.reconcile_commission_receipt", name=receipt), lambda: self.now(RECEIPT, receipt, "reconciliation_status") == "Reconciled"
        yield "amount of a receipt changed", "", lambda: self.at["finance"].record(RECEIPT, receipt, "PUT", json={"amount": 5}), lambda: self.now(RECEIPT, receipt, "amount") != 1000
        other, reference = self.sale(), "TRF-" + secrets.token_hex(4)
        self.receipt(sale.commission, payment_reference=reference)
        yield "one bank transfer counted for two commissions without a word", "already recorded for", lambda: self.at["finance"].call(API + "brokerage.record_commission_receipt", commission=other.commission, amount=1000, currency="EGP", payment_reference=reference, confirmation_type="Manual Confirmation", confirmation_note="Received"), lambda: self.exists(RECEIPT, commission=other.commission)

    def takeovers(self):
        """The administrator of accounts takes the owner's place."""
        sale = self.sale()
        yield "receipt approved by an administrator who took the owner's account", "not confirmed for money", lambda: self.taken().call(API + "brokerage.review_commission_receipt_owner_approval", name=self.confirmed_receipt(sale), decision="Approved"), lambda: self.now(RECEIPT, self.last, "owner_approval_status") == "Approved"
        yield "administrator of accounts makes a broker, writes a mandate with it, and approves it alone", "not confirmed for money", self.own_broker, lambda: self.now(MANDATE, self.last, "status") == "Active"
        yield "administrator of accounts sets the broker's password, sends the mandate and approves it", "not confirmed for money", self.borrowed_broker, lambda: self.now(MANDATE, self.last, "status") == "Active"
        yield "contract text approved by an administrator who took the owner's account", "not confirmed for money", lambda: self.taken().call(API + "documents.approve_template", name=self.text(), reviewed_by_name="Nobody"), lambda: self.now("EGID Document Template", self.last, "status") == "Approved"
        yield "asset approved for publication by an administrator who took the owner's account", "not confirmed for money", lambda: self.taken().call("egid_core.asset_steps.record_step", asset=self.waiting_asset(), step="Owner Approval", result="Passed"), lambda: self.now(ASSET, self.last, "approval_status") == "Approved"

    def assets(self):
        """What visitors see is what the owner approved."""
        for who, field, value in (("verifier", "asking_price", 1), ("admin", "asking_price", 1), ("verifier", "area_sqm", 9999), ("verifier", "title_en", "Another factory"), ("verifier", "description_en", "Another text")):
            name = self.asset()
            was = self.now(ASSET, name, field)
            yield f"{field} of a published asset changed by the {who} without a new approval", "Pause publication", lambda: self.at[who].record(ASSET, name, "PUT", json={field: value}), lambda: self.now(ASSET, name, field) != was and self.now(ASSET, name, "publication_status") == "Published"
        name = self.asset()
        move = dict(decision="Verified", latitude=30.1, longitude=31.1, source="Official GIS reference")
        yield "place of a published asset moved on the map by the verifier alone", "Pause publication", lambda: self.at["verifier"].call(API + "assets.review_asset_coordinates", asset=name, **move), lambda: self.now(ASSET, name, "latitude") == 30.1
        yield "publication paused, facts changed, and published again without the owner", "owner must approve", lambda: self.paused_and_changed(name), lambda: self.now(ASSET, name, "asking_price") == 1 and self.now(ASSET, name, "publication_status") == "Published"

    def lawful(self):
        """The same people still do their work."""
        from egid_core.api.v1 import assets

        sale = self.sale("mandate")
        yield "broker corrects a draft mandate", lambda: self.at["broker"].record(MANDATE, sale.mandate, "PUT", json={"commission_value": 3}), lambda: self.now(MANDATE, sale.mandate, "commission_value") == 3
        sent = self.sale("sent")
        yield "broker takes a sent mandate back", lambda: self.at["broker"].call(API + "brokerage.return_mandate", name=sent.mandate, note="Wrong rate"), lambda: self.now(MANDATE, sent.mandate, "status") == "Draft"
        yield "corrects it", lambda: self.at["broker"].record(MANDATE, sent.mandate, "PUT", json={"commission_value": 3}), lambda: self.now(MANDATE, sent.mandate, "commission_value") == 3
        yield "sends it again", lambda: self.at["broker"].call(API + "brokerage.submit_mandate", name=sent.mandate), lambda: self.now(MANDATE, sent.mandate, "status") == "Pending Approval"
        yield "and it is approved from the screen that shows it", lambda: self.at["admin"].call(API + "brokerage.approve_mandate", name=sent.mandate, seen=str(self.now(MANDATE, sent.mandate, "modified"))), lambda: self.now(MANDATE, sent.mandate, "status") == "Active"
        active = self.sale("active")
        yield "broker writes a note on an approved mandate", lambda: self.at["broker"].record(MANDATE, active.mandate, "PUT", json={"internal_notes": "called"}), lambda: self.now(MANDATE, active.mandate, "internal_notes") == "called"
        for way, attempt in self.channels("broker", MANDATE, active.mandate, internal_notes="again"):
            yield f"the same through {way}", attempt, lambda: self.now(MANDATE, active.mandate, "internal_notes") == "again"
            frappe.db.set_value(MANDATE, active.mandate, "internal_notes", "called")
            frappe.db.commit()
        offered = self.sale("offer")
        yield "broker corrects an offer that is not accepted yet", lambda: self.at["broker"].record(OFFER, offered.offer, "PUT", json={"amount": 4900000}), lambda: self.now(OFFER, offered.offer, "amount") == 4900000
        done = self.sale("deal")
        yield "deal completed", lambda: self.at["broker"].call(API + "brokerage.complete_deal", name=done.deal, agreement_reference="SYN"), lambda: (self.now(DEAL, done.deal, "status"), self.now(CASE, done.case, "status")) == ("Completed", "Won")
        lost = self.sale("active", asset=done.asset)
        yield "another case on the sold asset closed as lost", lambda: self.at["broker"].call(API + "brokerage.transition_brokerage_case", name=lost.case, status="Lost"), lambda: self.now(CASE, lost.case, "status") == "Lost"
        paused = self.sale("case")
        self.by("verifier", lambda: assets.pause_asset_publication(paused.asset, "Synthetic"))
        frappe.db.commit()
        yield "case on a paused asset closed as lost", lambda: self.at["broker"].call(API + "brokerage.transition_brokerage_case", name=paused.case, status="Lost"), lambda: self.now(CASE, paused.case, "status") == "Lost"
        back = self.sale("sent")
        yield "the approver returns a sent mandate", lambda: self.at["admin"].call(API + "brokerage.return_mandate", name=back.mandate, note="Rate too low"), lambda: self.now(MANDATE, back.mandate, "status") == "Draft"
        building = self.asset()
        leases = [self.sale("deal", asset=building, mandate_type="Lease") for _tenant in range(2)]
        self.finish(leases[0])
        yield "two leases in one building", lambda: self.at["broker"].call(API + "brokerage.complete_deal", name=leases[1].deal, agreement_reference="SYN"), lambda: self.now(DEAL, leases[1].deal, "status") == "Completed"
        paid = self.sale()
        receipt = self.receipt(paid.commission, amount=100000)
        yield "receipt confirmed by the second finance officer", lambda: self.at["second finance"].call(API + "brokerage.reconcile_commission_receipt", name=receipt), lambda: self.now(RECEIPT, receipt, "reconciliation_status") == "Reconciled"
        yield "receipt approved by the owner, and the commission is paid", lambda: self.at["owner"].call(API + "brokerage.review_commission_receipt_owner_approval", name=receipt, decision="Approved"), lambda: self.now(COMMISSION, paid.commission, "status") == "Paid"
        first, second, reference = self.sale(), self.sale(), "TRF-" + secrets.token_hex(4)
        self.receipt(first.commission, payment_reference=reference)
        yield "one bank transfer for two commissions, with the reason written down", lambda: self.at["finance"].call(API + "brokerage.record_commission_receipt", commission=second.commission, amount=1000, currency="EGP", payment_reference=reference, confirmation_type="Manual Confirmation", confirmation_note=f"One transfer for {first.commission} and this one"), lambda: self.exists(RECEIPT, commission=second.commission)
        name = self.asset()
        yield "verifier writes an internal note on a published asset", lambda: self.at["verifier"].record(ASSET, name, "PUT", json={"internal_notes": "visited"}), lambda: self.now(ASSET, name, "internal_notes") == "visited"
        yield "licence of a published asset marked as expired at once", lambda: self.at["verifier"].call(API + "assets.review_asset_license", asset=name, decision="expired"), lambda: self.now(ASSET, name, "license_status") == "expired"
        for way, attempt in self.channels("verifier", ASSET, name, internal_notes="again"):
            yield f"the same through {way}", attempt, lambda: self.now(ASSET, name, "internal_notes") == "again"
            frappe.db.set_value(ASSET, name, "internal_notes", "visited")
            frappe.db.commit()
        yield "price changed with a pause, a new approval of the owner, and published again", lambda: self.repriced(name), lambda: self.now(ASSET, name, "asking_price") == 4000000 and self.now(ASSET, name, "publication_status") == "Published"
        self.sale("completed")
        yield "management sees a completed deal without a commission", lambda: self.at["owner"].call(API + "management.get_management_overview", "GET"), lambda: "Completed deals without a commission record" in self.answer.text

    # -- the same moment -------------------------------------------------------------------------------------------
    def races(self):
        """Two people press at the same moment. One wins, and the other one leaves nothing half done."""
        fresh = lambda who: Actor(who, self.people[who], self.password)  # a session of its own, signed in before the start
        step = lambda who, method, **values: (lambda me: lambda: me.call(API + "brokerage." + method, **values))(fresh(who))
        state = lambda sale: (self.now(DEAL, sale.deal, "status"), self.now(MANDATE, sale.mandate, "status"), self.now(CASE, sale.case, "status") == "Won")
        first = self.sale("deal")
        second = self.sale("deal", asset=first.asset)
        yield "one asset sold in two deals", [step("broker", "complete_deal", name=sale.deal, agreement_reference="SYN") for sale in (first, second)], 1, lambda: (
            sorted([state(first), state(second)]) == [("Completed", "Completed", True), ("Pending", "Active", False)])
        other = self.sale("deal")
        yield "one deal completed twice", [step("broker", "complete_deal", name=other.deal, agreement_reference="SYN") for _twice in range(2)], 1, lambda: state(other) == ("Completed", "Completed", True)
        done = self.sale("completed")
        yield "two commissions for one deal", [lambda me=fresh(who): me.record(COMMISSION, verb="POST", json=dict(
            commission_reference="SYN-C-" + secrets.token_hex(4), deal=done.deal, currency="EGP", status="Pending")) for who in ("finance", "second finance")], 1, lambda: self.count(COMMISSION, deal=done.deal) == 1
        paid = self.sale()
        whole = self.now(COMMISSION, paid.commission, "commission_amount")
        receipts = [self.receipt(paid.commission, reconciled="second finance", amount=whole / 2) for _half in range(2)]
        yield "the owner approves one receipt twice", [step("owner", "review_commission_receipt_owner_approval", name=receipts[0], decision="Approved") for _twice in range(2)], 1, lambda: self.now(COMMISSION, paid.commission, "status") != "Paid"
        full = self.sale()
        yield "the whole commission received twice", [step(who, "record_commission_receipt", commission=full.commission, amount=whole, currency="EGP", confirmation_type="Manual Confirmation", confirmation_note="Synthetic")
                                                      for who in ("finance", "second finance")], 1, lambda: self.count(RECEIPT, commission=full.commission) == 1
        sent = self.sale("sent")
        yield "a mandate approved and taken back", [step("admin", "approve_mandate", name=sent.mandate), step("broker", "return_mandate", name=sent.mandate, note="Synthetic")], 1, lambda: (
            (self.now(MANDATE, sent.mandate, "status"), bool(self.now(MANDATE, sent.mandate, "approved_by"))) in (("Active", True), ("Draft", False)))

    def count(self, doctype, **values):
        frappe.db.rollback()
        return frappe.db.count(doctype, values)

    def run_races(self):
        for turn in range(1, 4):
            for label, attempts, winners, sound in self.races():
                frappe.cache.delete_keys("egid:shield:ip:")
                start, answers = threading.Barrier(len(attempts)), [None] * len(attempts)

                def press(place, attempt):
                    start.wait()
                    answers[place] = attempt()

                threads = [threading.Thread(target=press, args=pair) for pair in enumerate(attempts)]
                [thread.start() for thread in threads]
                [thread.join() for thread in threads]
                won = sum(answer.ok for answer in answers)
                self.verdict(f"same moment, turn {turn}: {label}", won == winners and sound() and all(answer.status_code < 500 for answer in answers),
                             f"{won} of {len(answers)} | " + " | ".join(f"{answer.status_code} {'' if answer.ok else said(answer)}" for answer in answers))

    # -- parts of the scenes ----------------------------------------------------------------------------------
    def exists(self, doctype, **values):
        frappe.db.rollback()
        return bool(frappe.db.exists(doctype, values))

    def finish(self, sale):
        from egid_core.api.v1 import brokerage

        self.by("broker", lambda: brokerage.complete_deal(sale.deal, "SYN"))
        frappe.db.commit()

    def won(self, sale):
        step = API + "brokerage.transition_brokerage_case"
        self.at["broker"].call(step, name=sale.case, status="Offer")
        return self.at["broker"].call(step, name=sale.case, status="Won")

    def taken(self):
        with self.alone():
            owner = self.people[f"taken {len(self.people)}"] = self.account("EGID Owner")
        from frappe.utils.password import update_password

        update_password(owner, "Taken-" + self.password)  # in the table itself: over the interface it is refused, see owner_role_acceptance
        frappe.db.commit()
        return Actor("taken", owner, "Taken-" + self.password)

    def own_broker(self):
        """Everything by one person: the account, the mandate and its approval."""
        password, admin = "Puppet-" + self.password, self.at["admin"]
        puppet = self.people[f"puppet {len(self.people)}"] = f"deal-{frappe.generate_hash(length=8)}@egid.test"
        frappe.db.sql("update tabUser set creation = creation - interval 2 hour where name like '%%@egid.test' and creation > now() - interval 1 hour")
        frappe.db.commit()  # Frappe takes sixty new accounts an hour, and that limit would answer before the attack begins
        made = admin.record("User", verb="POST", json={"email": puppet, "first_name": "Puppet", "language": "en", "send_welcome_email": 0, "new_password": password, "roles": [{"role": "EGID Brokerage Officer"}]})
        assert made.ok, "the scene was not reached: " + said(made)
        broker, sale = Actor("puppet", puppet, password), self.sale("case")
        answer = broker.record(MANDATE, verb="POST", json=self.mandate_of(sale, secrets.token_hex(4), commission_value=0.01))
        self.last = answer.json()["data"]["name"]
        return self.sent_and_approved(broker)

    def borrowed_broker(self):
        with self.alone():
            address = self.people[f"borrowed {len(self.people)}"] = self.account("EGID Brokerage Officer")
        password, sale = "Taken-" + self.password, self.sale("case")
        self.last = self.new("broker", MANDATE, **self.mandate_of(sale, secrets.token_hex(4), commission_value=0.01))
        frappe.db.commit()
        taken = self.at["admin"].call("frappe.core.doctype.user.user.change_password", user=address, new_password=password)
        assert taken.ok, "the scene was not reached: " + said(taken)
        return self.sent_and_approved(Actor("borrowed", address, password))

    def sent_and_approved(self, broker):
        sent = broker.call(API + "brokerage.submit_mandate", name=self.last)
        approved = self.at["admin"].call(API + "brokerage.approve_mandate", name=self.last)
        return approved if approved.ok else sent

    def confirmed_receipt(self, sale):
        self.last = self.receipt(sale.commission, reconciled="second finance", amount=10)
        return self.last

    def text(self):
        self.last = self.new("manager", "EGID Document Template", template_title="Synthetic", template_type="Owner Mandate", template_version="1", body="<p>Finished</p>")
        frappe.db.commit()
        return self.last

    def waiting_asset(self):
        self.last = self.new("admin", ASSET, asset_title="Synthetic", asset_type="Factory", city="Synthetic", governorate="Synthetic", industrial_zone="Synthetic", area_sqm=10, transaction_type="Sale")
        self.approve(self.last, STEPS[1:-2])
        frappe.db.commit()
        return self.last

    def paused_and_changed(self, name):
        me = self.at["verifier"]
        paused = me.call(API + "assets.pause_asset_publication", asset=name, reason="Synthetic")
        changed = me.record(ASSET, name, "PUT", json={"asking_price": 1})
        assert paused.ok and changed.ok, "the scene was not reached: " + said(paused) + said(changed)
        return me.call(API + "assets.publish_asset", asset=name)

    def repriced(self, name):
        me = self.at["verifier"]
        for answer in (me.call(API + "assets.pause_asset_publication", asset=name, reason="New price"), me.record(ASSET, name, "PUT", json={"asking_price": 4000000}),
                       self.at["owner"].call("egid_core.asset_steps.record_step", asset=name, step="Owner Approval", result="Passed")):
            if not answer.ok:
                return answer
        return me.call(API + "assets.publish_asset", asset=name)

    # -- verdicts --------------------------------------------------------------------------------------------------
    def records(self):
        """Only by the people of this run: other parts may run at the same time."""
        frappe.db.rollback()
        return frappe.db.count(LOG, {"action": "Refused", "user": ["in", list(self.people.values())]})

    def run_attacks(self, part, recorded=True):
        for label, words, attempt, harm in part():
            frappe.cache.delete_keys("egid:shield:ip:")
            before = self.records()
            answer = attempt()
            text, harmed, logged = said(answer), harm(), self.records() - before
            right = any(word.lower() in text.lower() for word in ([words] if isinstance(words, str) else words))
            if label in STILL_OPEN:
                self.open += 1
                print(("STILL OPEN  " if harmed else "CLOSED MEANWHILE  ") + label)
                self.failed += not harmed
                continue
            self.verdict(label, not harmed and right and (logged > 0 or not recorded), f"harm={harmed} rule={'named' if right else 'NOT NAMED'} log={logged} | {answer.status_code} {'' if answer.ok else text}")

    def run_lawful(self):
        for label, attempt, done in self.lawful():
            frappe.cache.delete_keys("egid:shield:ip:")
            self.answer = attempt()
            self.verdict("lawful: " + label, self.answer.ok and done(), f"{self.answer.status_code} {said(self.answer) if not self.answer.ok else ''}")

    def verdict(self, label, passed, detail):
        self.checks += 1
        self.failed += not passed
        print(("ok    " if passed else "OPEN  ") + label + " -> " + detail[:260], flush=True)


def said(answer):
    try:
        return refusals._said(answer.json()) or answer.text[:200]
    except Exception:
        return answer.text[:200]


PARTS = ("mandates", "offers", "receipts", "takeovers", "assets", "lawful", "races")


def run(part=None):
    if not (frappe.conf.allow_tests or frappe.conf.developer_mode):
        frappe.throw("Attacks run on disposable test sites only.")
    frappe.local.conf.throttle_user_limit = 100000  # synthetic accounts, in this process only
    suite = Deals()
    suite.prepare()
    for name in [part] if part else PARTS:
        seated(suite.people["owner"])  # an account that was taken in the part before had this place
        frappe.db.commit()
        {"lawful": suite.run_lawful, "races": suite.run_races}.get(name, lambda: suite.run_attacks(getattr(suite, name)))()
    print(f"deal checks {suite.checks} failed {suite.failed}")
    print(f"known ways that are still open: {suite.open}")
    if suite.failed:
        raise SystemExit("Deal attacks failed")
    return "PASS"
