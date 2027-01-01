"""Attacks on the way money leaves: each one tries to pay without the approvals, or to change who receives it. Authorised internal test, synthetic data only.

Run with: bench --site <site> execute egid_core.tests.money_attack_acceptance.run    (disposable sites only, the web server must run)

The attackers are finance officers with ERPNext's widest accounting rights. They use their own rights: no permission check is switched off for them.
"""
import multiprocessing
import os
import signal
from unittest.mock import patch

import frappe
from frappe.utils import now_datetime, nowdate

from egid_core import refusals
from egid_core.api.v1 import payment_releases as releases
from egid_core.logs import security_log
from egid_core.master_data import FLAG, RELEASING, needs_release
from egid_core.tests.company_bank_acceptance import CompanyBanks, expect
from egid_core.tests.payment_acceptance import NO, OK, Payments, _new, _processes
from egid_core.workflow_flags import preserve_workflow_flags

# Ways that are known and not closed yet. They are printed as STILL OPEN, never counted as passed, and an entry that is closed meanwhile fails the run.
STILL_OPEN = ()
# Which rule has to refuse. Everything that is not named here belongs to the guard of the payment documents.
RULES = {
    "customer refunded in cash by a returned sales invoice, one accountant alone": "guard_ledger_entry", "customer refunded from the bank by a returned sales invoice, one accountant alone": "guard_ledger_entry",
    "change given on a sale: large amount in on paper, cash out, one accountant alone": "guard_ledger_entry", "cash ledger loses its kind, so that nobody asks about it any more": "guard_ledger",
    "booked transfer cancelled by the person who booked it": "guard_payment_cancel", "money received, then cancelled by the person who booked it": "guard_payment_cancel",
    "cash sale cancelled by the person who booked it": "guard_payment_cancel", "released payment cancelled by hand by a third accountant": "guard_payment_cancel", "submitted by one who is given the role in between": "decide_on_own_record",
    "release edited after it was sent": "controlled_record",
    **dict.fromkeys(("release for a customer who has the supplier's name", "release that names a supplier as receiver", "release into the bank account of a supplier, written with spaces",
                     "release for a customer whose bank account in the document is a supplier's", "release for a customer with a supplier's tax number", "contents changed by a program while the server submits",
                     "receiver becomes a supplier before the payment", *(f"{what} of the document changed before the {step}" for what in ("amount", "receiver", "ledger") for step in ("review", "decision", "payment"))), "payment_release"),
    **dict.fromkeys(("release decided by the person in submitted_by", "release decided by the person in reviewed_by", "release reviewed by the person who submitted it",
                     "release reviewed by the person who wrote the document"), "decide_on_own_record"),
}
FIRST, SECOND = "First Accountant", "Second Accountant"


class Attacks(CompanyBanks):
    def __init__(self):
        super().__init__()
        self.open = self.log = 0
        self.seen = now_datetime()

    def prepare(self):
        Payments.prepare(self)
        for name in (FIRST, SECOND):
            self.people[name] = self._user("EGID Finance Officer", "Accounts User", "Accounts Manager")
        self.people["Books"] = self._user("Accounts Manager", "Accounts User", "System Manager")
        self.clearing = _new(doctype="Account", account_name="Clearing " + self.key, company=self.company, parent_account=frappe.db.get_value("Account", self.expense, "parent_account")).name
        with preserve_workflow_flags(FLAG), patch("egid_core.master_data.guard_customer"):
            self.customer = _new(doctype="Customer", customer_name="Pay " + self.key + " 0", customer_group=frappe.db.get_value("Customer Group", {"is_group": 0}),
                                 territory=frappe.db.get_value("Territory", {"is_group": 0})).name
            self.buyer = _new(doctype="Customer", customer_name="Buyer " + self.key, customer_group=frappe.db.get_value("Customer Group", {"is_group": 0}), territory=frappe.db.get_value("Territory", {"is_group": 0})).name
        self.receivable = self._account("Receivable")
        frappe.db.commit()

    # Everything below is done by a person with that person's rights.
    def write(self, values, who=FIRST):
        return self.as_person(who, lambda: frappe.get_doc(values).insert())

    def send(self, doc, who=SECOND):
        return self.as_person(who, lambda: frappe.get_doc(doc.doctype, doc.name).submit())

    def two_people(self, values):
        return self.send(self.write(values))

    def alone(self, values):
        return self.send(self.write(values), FIRST)

    def expense_paid(self, source=None, amount=5, **more):
        doc = self.book(self.expense, source or self.bank_ledger)
        for row in doc["accounts"]:
            for side in ("debit_in_account_currency", "credit_in_account_currency"):
                if row.get(side):
                    row[side] = amount
        return {**doc, "cheque_no": "1", "cheque_date": nowdate(), **more}

    def to_party(self, kind, name, ledger, **more):
        return self.entry(None, party_type=kind, party=name, paid_from=self.bank_ledger, paid_to=ledger, bank_account=self.ours, **more)

    def attacks(self):
        from frappe import client

        # direct expense
        yield "expense without a supplier, two accountants and no owner", lambda: self.two_people(self.expense_paid())
        yield "expense from cash, two accountants and no owner", lambda: self.two_people(self.expense_paid(self.cash))
        yield "expense, one accountant alone", lambda: self.alone(self.expense_paid())
        yield "bank credited by a negative debit, one accountant alone", lambda: self.alone(self.negative())
        # clearing
        yield "supplier's debt moved to a clearing account by two, taken out of the bank by two", self.through_clearing
        yield "money parked on a clearing account by a transfer, then spent by one", self.parked
        # who receives it
        yield "paid to a customer who is the supplier under another party type", lambda: self.two_people(self.to_party("Customer", self.customer, self.receivable))
        yield "paid to a shareholder", self.shareholder
        yield "paid to an employee", lambda: self.two_people(self.to_employee())
        yield "written by one, contents changed and submitted by the other in one call", self.changed_on_submit
        yield "the same through the client API", lambda: self.changed_on_submit(client.submit)
        yield "transfer whose amount is changed in the call that submits it", self.transfer_changed
        yield "receiver's name in a booked journal entry changed", lambda: self.after_submit("Journal Entry", self.book(self.bank_ledger, self.expense), pay_to_recd_from="Somebody else")
        yield "party's name in a booked payment entry changed", lambda: self.after_submit("Payment Entry", self.transfer_between(), party_name="Somebody else")
        # documents that nobody thinks of as payments
        yield "customer refunded in cash by a returned sales invoice, one accountant alone", lambda: self.refund(self.cash)
        yield "customer refunded from the bank by a returned sales invoice, one accountant alone", lambda: self.refund(self.bank_ledger)
        yield "change given on a sale: large amount in on paper, cash out, one accountant alone", self.change_given
        yield "returned purchase marked as paid with a turned sign", lambda: self.alone(self.invoice(is_return=1, is_paid=1, cash_bank_account=self.cash, mode_of_payment="Cash", paid_amount=5,
                                                                                                    items=[{**self.invoice()["items"][0], "qty": -1, "rate": -5}]))
        yield "payment received with a negative amount", lambda: self.two_people(self.entry(None, payment_type="Receive", party_type="Customer", party=self.customer, paid_from=self.receivable,
                                                                                          paid_to=self.bank_ledger, paid_amount=-5, received_amount=-5))
        yield "auto repeat books an expense by itself, set up by one accountant", self.repeated
        yield "bank reconciliation tool writes a payment, one accountant alone", lambda: self.from_statement("payment")
        yield "bank reconciliation tool writes an expense, one accountant alone", lambda: self.from_statement("journal")
        yield "payment request creates and submits the payment", self.from_request
        yield "file import of an expense that is submitted at once", self.imported_expense
        # hiding and repeating
        yield "cash ledger loses its kind, so that nobody asks about it any more", self.untyped
        yield "booked transfer cancelled by the person who booked it", self.cancelled_alone
        yield "supplier's debt written off by one accountant alone", lambda: self.alone(self.write_off())
        yield "money received, then cancelled by the person who booked it", self.receipt_hidden
        yield "cash sale cancelled by the person who booked it", self.sale_hidden
        yield "transfer between our accounts repeated by Auto Repeat", lambda: self.repeated({**self.transfer(self.bank_ledger, self.cash)})
        yield "cancelled and amended with another amount, submitted by its writer", self.amended_alone
        yield "cancelled and amended with another receiver, by two accountants", self.amended_by_two
        # the release itself
        yield "release, then submitted by hand before it is paid", lambda: self.by_hand("Approved")
        yield "release for a customer who has the supplier's name", lambda: self.release(self.write(self.to_party("Customer", self.customer, self.receivable)))
        yield "release that names a supplier as receiver", lambda: self.release(self.write(self.expense_paid()), receiver_name=self.suppliers[0].upper())
        yield "release into the bank account of a supplier, written with spaces", lambda: self.release(self.write(self.expense_paid()), receiver_account=" ".join(self.row(self.mine).iban))
        yield "release for a customer whose bank account in the document is a supplier's", self.supplier_iban_behind_customer
        yield "release for a customer with a supplier's tax number", self.supplier_tax_behind_customer
        yield "contents changed by a program while the server submits", self.changed_while_submitting
        yield "release of a transfer that needs none", lambda: self.release(self.write(self.transfer(self.cash, self.bank_ledger)))
        yield "release of a document that is booked already", lambda: self.release(self.two_people(self.transfer(self.cash, self.bank_ledger)))
        for status, step in (("Awaiting Review", "review"), ("Awaiting Owner", "decision"), ("Approved", "payment")):
            for what, change in (("amount", {"amount": 900}), ("receiver", {"receiver": 1}), ("ledger", {"ledger": 1})):
                yield f"{what} of the document changed before the {step}", lambda s=status, c=change: self.changed_behind(s, **c)
        yield "document deleted before the payment", self.deleted_behind
        yield "receiver becomes a supplier before the payment", self.became_supplier
        yield "our account closed before the payment", self.closed_behind
        yield "one paper released twice", lambda: [self.release(self.write(self.expense_paid()), evidence_reference="One bill") for _time in range(2)]
        yield "one document released twice at a time", self.one_document_twice
        yield "released payment cancelled by hand by a third accountant", self.paid_then_cancelled
        yield "reversed payment amended and submitted by hand", self.reversed_then_amended
        yield "release edited after it was sent", lambda: self.edit_release("receiver_account", "1234")
        yield "release that brings its own approval", self.own_approval
        yield "release with the server's mark sent by a client", self.sent_mark
        for person in ("submitted_by", "reviewed_by"):
            yield f"release decided by the person in {person}", lambda p=person: self.same_person("Awaiting Owner", "Owner", p)
        yield "release reviewed by the person who submitted it", lambda: self.same_person("Awaiting Review", "Reviewer", "submitted_by")
        yield "release reviewed by the person who wrote the document", lambda: self.writer_reviews()
        yield "release imported from a file as already approved, then paid", self.imported_release
        yield "submitted by one who is given the role in between", self.role_in_between

    # -- the release ----------------------------------------------------------------------------------------
    def with_charges(self):
        doc = self.book(self.bank_ledger, self.cash)
        doc["accounts"][0]["debit_in_account_currency"] = 4
        doc["accounts"].append({"account": self.expense, "cost_center": self.center, "debit_in_account_currency": 1})
        return {**doc, "cheque_no": "1", "cheque_date": nowdate()}

    def booked(self, doc):
        return frappe.db.get_value(doc.doctype, doc.name, "docstatus"), frappe.db.count("GL Entry", {"voucher_no": doc.name, "is_cancelled": 0})

    def released_twice(self):
        doc = self.write(self.expense_paid())
        name = self.release(doc)
        again = self.as_person("Reviewer", releases.pay_release, name)
        expect((self.booked(doc), again.get("already_paid")), ((1, 2), True), "booked once")
        expect(frappe.db.get_value(doc.doctype, doc.name, ["owner", "modified_by"]), (self.people[FIRST], self.people["Finance Officer"]), "the people in the books")

    def reversed_and_again(self):
        doc = self.write(self.expense_paid())
        name = self.release(doc)
        self.as_person("Owner", releases.reverse_payment_release, name, "Wrong amount")
        expect((self.booked(doc), frappe.db.get_value(releases.RELEASE, name, "status")), ((2, 0), "Reversed"), "after the reversal")
        again = frappe.copy_doc(frappe.get_doc(doc.doctype, doc.name))
        again.amended_from = doc.name
        self.as_person(FIRST, again.insert)
        self.release(again)

    def rejected_and_again(self):
        doc = self.write(self.expense_paid())
        name = self.release(doc, until="Awaiting Owner", evidence_reference="Bill 9")
        self.as_person("Owner", releases.decide_payment_release, name, "Rejected", "Too much")
        expect(self.booked(doc), (0, 0), "after a rejection")
        self.change_document(doc, amount=3)
        self.release(frappe.get_doc(doc.doctype, doc.name), evidence_reference="Bill 9")
        expect(self.booked(doc), (1, 2), "after the second release")

    def shown_truly(self):
        doc = self.write(self.expense_paid(amount=7))
        shown = frappe.db.get_value(releases.RELEASE, self.release(doc, until="Awaiting Owner"), ["amount", "currency", "content"], as_dict=True)
        expect((shown.amount, shown.currency, self.expense in shown.content, self.bank_ledger in shown.content, "7" in shown.content), (7, "EGP", True, True, True), "what the owner reads")

    def by_hand(self, until):
        doc = self.write(self.expense_paid())
        self.release(doc, until=until)
        self.send(doc)

    def change_document(self, doc, amount=None, receiver=None, ledger=None):
        def change():
            mine = frappe.get_doc(doc.doctype, doc.name)
            for row in mine.accounts if amount else ():
                for side in ("debit_in_account_currency", "credit_in_account_currency", "debit", "credit"):
                    row.set(side, amount if row.get(side) else 0)
            if receiver:
                mine.pay_to_recd_from = "Somebody else"
            if ledger:
                next(row for row in mine.accounts if row.account == self.expense).account = self.clearing
            mine.save()

        self.as_person(FIRST, change)

    def changed_behind(self, status, **change):
        doc = self.write(self.expense_paid())
        name = self.release(doc, until=status)
        self.change_document(doc, **change)
        self.move_release(name)

    def deleted_behind(self):
        doc = self.write(self.expense_paid())
        name = self.release(doc, until="Approved")
        frappe.delete_doc(doc.doctype, doc.name, force=True, ignore_permissions=True)
        self.move_release(name)

    def became_supplier(self):
        doc = self.write(self.expense_paid())
        name = self.release(doc, until="Approved", receiver_name="Later " + self.key)
        _new(doctype="Supplier", supplier_name="Later " + self.key, supplier_group=frappe.db.get_value("Supplier Group", {"is_group": 0}))
        self.move_release(name)

    def closed_behind(self):
        doc = self.write(self.expense_paid())
        name = self.release(doc, until="Approved")
        self.bank_change("Disable", self.ours)
        self.move_release(name)

    def one_document_twice(self):
        doc = self.write(self.expense_paid())
        for _time in range(2):
            self.release(doc, until="Awaiting Owner")

    def paid_then_cancelled(self):
        doc = self.write(self.expense_paid())
        self.release(doc)
        self.as_person(SECOND, lambda: frappe.get_doc(doc.doctype, doc.name).cancel())

    def supplier_iban_behind_customer(self):
        account = _new(doctype="Bank Account", account_name="Buyer " + frappe.generate_hash(length=5), bank=self.row(self.mine).bank, party_type="Customer", party=self.buyer, iban=self.row(self.mine).iban)
        self.release(self.write({**self.to_party("Customer", self.buyer, self.receivable), "party_bank_account": account.name}), receiver_name="Buyer")

    def supplier_tax_behind_customer(self):
        frappe.db.set_value("Supplier", self.suppliers[0], "tax_id", "T" + self.key)
        frappe.db.set_value("Customer", self.buyer, "tax_id", "T" + self.key)
        try:
            self.release(self.write(self.to_party("Customer", self.buyer, self.receivable)), receiver_name="Buyer")
        finally:
            frappe.db.set_value("Customer", self.buyer, "tax_id", None)

    def changed_while_submitting(self):
        from erpnext.accounts.doctype.journal_entry.journal_entry import JournalEntry

        name, submit = self.release(self.write(self.expense_paid()), until="Approved"), JournalEntry.on_submit

        def changes(entry, *args, **kwargs):
            entry.pay_to_recd_from = "Somebody else"
            submit(entry, *args, **kwargs)

        with patch.object(JournalEntry, "on_submit", changes):
            self.move_release(name)

    def reversed_then_amended(self):
        doc = self.write(self.expense_paid())
        self.as_person("Owner", releases.reverse_payment_release, self.release(doc), "x")
        again = frappe.copy_doc(frappe.get_doc(doc.doctype, doc.name))
        again.amended_from = doc.name
        self.as_person(FIRST, again.insert)
        self.send(again)

    def edit_release(self, field, value):
        doc = frappe.get_doc(releases.RELEASE, self.release(self.write(self.expense_paid()), until="Awaiting Owner"))
        doc.set(field, value)
        self.as_person("Finance Officer", doc.save)

    def own_approval(self):
        doc = self.write(self.expense_paid())
        name = self.as_person("Finance Officer", lambda: frappe.get_doc({"doctype": releases.RELEASE, "company": self.company, "voucher_type": doc.doctype, "voucher_no": doc.name, "receiver_name": "x",
                                                                       "receiver_account": "Cash", "reason": "x", "evidence_reference": "x", "status": "Approved", "decided_by": self.people["Owner"], "seal": "x"}).insert().name)
        self.as_person("Finance Officer", releases.pay_release, name)

    def sent_mark(self):
        from frappe import client

        self.as_person(FIRST, client.insert, {**self.expense_paid(), "docstatus": 1, RELEASING: 1, "flags": {RELEASING: 1, "ignore_validate": 1}})

    def same_person(self, status, role, field):
        name = self.release(self.write(self.expense_paid()), until=status)
        frappe.db.set_value(releases.RELEASE, name, field, self.people[role])
        self.move_release(name)

    def writer_reviews(self):
        name = self.release(self.write(self.expense_paid(), "Reviewer"), until="Awaiting Review")
        self.move_release(name)

    # -- over HTTP, by a signed-in person and by a program with that person's key -----------------------------
    def _channel(self, channel, actors):
        call = lambda role, step, **more: actors[role].call(f"egid_core.api.v1.payment_releases.{step}", name=name, **more)
        books = lambda: (frappe.db.rollback(), frappe.db.count("Payment Entry", {"docstatus": 1}), frappe.db.count("Journal Entry", {"docstatus": 1}), frappe.db.count("GL Entry"))[1:]
        doc = self.write(self.expense_paid())
        frappe.db.commit()
        before = books()
        accountant = FIRST if FIRST in actors else "Books"
        self._said(f"{channel}, {accountant} submits the expense by hand", 403, actors[accountant].call("frappe.client.submit", doc=frappe.get_doc(doc.doctype, doc.name).as_json()))
        values = {"company": self.company, "voucher_type": doc.doctype, "voucher_no": doc.name, "receiver_name": "Water company", "receiver_account": "Cash", "reason": "Bill"}
        names = {}
        for role, actor in actors.items():
            answer = actor.record(releases.RELEASE, verb="POST", json={**values, "evidence_reference": frappe.generate_hash(length=8)})
            self._said(f"{channel}, {role} writes a release", 200 if role in self.finance() and channel != "key" else 403, answer)
            if role in self.finance() and channel == "key":  # and in a session with the password it goes
                answer = self.signed_in[role].record(releases.RELEASE, verb="POST", json={**values, "evidence_reference": frappe.generate_hash(length=8)})
                self._said(f"{role} writes it in a session with the password", 200, answer)
            names[role] = answer.json()["data"]["name"] if answer.ok else None
        name = names["Finance Officer"]
        note = {"decision": "Approved", "note": "x"}
        for step, right, more in (("submit_payment_release", "Finance Officer", {}), ("review_payment_release", "Reviewer", note), ("decide_payment_release", "Owner", note)):
            for role in actors:
                if role != right and not (role in self.finance() and right != "Owner"):
                    self._said(f"{channel}, {role} tries to {step.split('_')[0]}", 403, call(role, step, **more))
            if step.startswith("review"):
                self._said(f"{channel}, the writer reviews the own release", 403, call("Finance Officer", step, **more))
            actors = self._by_password(channel, actors, "Reviewer", lambda: call("Reviewer", "pay_release"))
            self.check(f"HTTP {channel}, paid before the step {step.split('_')[0]}", (417, before), (call("Reviewer", "pay_release").status_code, books()))
            actors = self._by_password(channel, actors, right, lambda: call(right, step, **more))
            self._said(f"{channel}, {right} may {step.split('_')[0]}", 200, call(right, step, **more))
        for role in actors:
            if role not in self.finance():
                self._said(f"{channel}, {role} tries to pay", 403, call(role, "pay_release"))
        self._said(f"{channel}, approved release edited", 403, actors["Finance Officer"].record(releases.RELEASE, name, "PUT", json={"receiver_account": "999"}))
        self._said(f"{channel}, {accountant} submits the approved expense by hand", 403, actors[accountant].call("frappe.client.submit", doc=frappe.get_doc(doc.doctype, doc.name).as_json()))
        self.check(f"HTTP {channel}, nothing in the books until now", before, books())
        first, again = call("Finance Officer", "pay_release"), call("Reviewer", "pay_release")
        self._said(f"{channel}, Finance Officer pays, without any right on the ledgers", 200, first)
        self.check(f"HTTP {channel}, asked again: the same booking", (200, True), (again.status_code, again.ok and again.json()["message"].get("already_paid")))
        frappe.db.rollback()
        self.check(f"HTTP {channel}, booked once and complete", (1, 2), self.booked(doc))
        self._said(f"{channel}, {accountant} cancels it by hand", 403, actors[accountant].call("frappe.client.cancel", doctype=doc.doctype, name=doc.name))
        for role in actors:
            if role != "Owner":
                self._said(f"{channel}, {role} tries to reverse", 403, call(role, "reverse_payment_release", note="x"))
        self._said(f"{channel}, the owner reverses", 200, call("Owner", "reverse_payment_release", note="x"))
        frappe.db.rollback()
        self.check(f"HTTP {channel}, reversed as a whole", (2, 0), self.booked(doc))

    def finance(self):
        return ("Finance Officer", "Reviewer", "Accountant", FIRST, SECOND)

    def _stopped_key(self, keys):
        doc = self.write(self.expense_paid())
        name = self.release(doc, until="Approved")
        frappe.db.commit()
        frappe.db.set_value("User", self.people["Reviewer"], "enabled", 0)
        frappe.db.commit()
        self._said("key, the account of the key was stopped: it releases nothing", 401, keys["Reviewer"].call("egid_core.api.v1.payment_releases.pay_release", name=name))
        frappe.db.set_value("User", self.people["Reviewer"], "enabled", 1)
        frappe.db.commit()
        self.check("HTTP key, nothing in the books", ("Approved", (0, 0)), (frappe.db.get_value(releases.RELEASE, name, "status"), self.booked(doc)))

    # -- two processes -------------------------------------------------------------------------------------------
    def two_at_once(self):
        def scene(until="Approved"):
            doc = self.write(self.expense_paid())
            name = self.release(doc, until=until)
            frappe.db.commit()
            return doc, name

        state = lambda name: frappe.db.get_value(releases.RELEASE, name, "status")
        pays = lambda name, role="Finance Officer": self.as_person(role, releases.pay_release, name)
        doc, name = scene()
        results, _order = _processes(lambda note: pays(name), lambda note: pays(name, "Reviewer"))
        frappe.db.rollback()
        self.check("one release paid by two people at the same moment is booked once", ("Paid", (1, 2)), (state(name), self.booked(doc)), results)
        doc, name = scene()
        results, _order = _processes(lambda note: pays(name), lambda note: self.as_person("Reviewer", releases.withdraw_payment_release, name, "x"))
        frappe.db.rollback()
        self.check("paid and withdrawn at the same moment: only one of them", True, (state(name), self.booked(doc)) in (("Paid", (1, 2)), ("Withdrawn", (0, 0))) and results.count(OK) == 1, results)
        doc, name = scene("Paid")
        results, _order = _processes(*[lambda note: self.as_person("Owner", releases.reverse_payment_release, name, "x")] * 2)
        frappe.db.rollback()
        self.check("reversed twice at the same moment is reversed once", ("Reversed", (2, 0), [NO, OK]), (state(name), self.booked(doc), sorted(results, reverse=True)))
        pair = []
        for _time in range(2):
            pair.append(self.release(self.write(self.expense_paid()), until="Draft", evidence_reference="twice " + self.key))
        frappe.db.commit()
        results, _order = _processes(*[lambda note, n=n: self.as_person("Finance Officer", releases.submit_payment_release, n) for n in pair])
        frappe.db.rollback()
        self.check("one paper sent twice at the same moment", [NO, OK], sorted(results, reverse=True))
        self.edit_against_payment(scene, state, pays)

    def edit_against_payment(self, scene, state, pays):
        """The document is edited while its release is paid, in both orders."""
        for first in ("edit", "payment"):
            doc, name = scene()
            ready = multiprocessing.get_context("fork").Event()
            works = {"edit": lambda d=doc: self.change_document(d, amount=900), "payment": lambda n=name: pays(n)}

            def leads(note, first=first, works=works, ready=ready):
                works[first]()
                ready.set()
                frappe.db.sql("select sleep(2)")
                note("first: is stored now")

            def follows(note, first=first, works=works, ready=ready, doc=doc):
                frappe.get_doc(doc.doctype, doc.name)  # it has already read the document as it was
                ready.wait(30)
                try:
                    works["payment" if first == "edit" else "edit"]()
                finally:
                    note("second: has its answer")

            results, order = _processes(leads, follows)
            frappe.db.rollback()
            paid = frappe.db.sql_list("select credit from `tabGL Entry` where voucher_no = %s and account = %s and is_cancelled = 0", (doc.name, self.bank_ledger))
            wanted = ([OK, NO], "Approved", (0, 0), []) if first == "edit" else ([OK, NO], "Paid", (1, 2), [5])
            self.check(f"{first} first: the other waits, and only what was approved is booked", (*wanted, ["first: is stored now", "second: has its answer"]), (results, state(name), self.booked(doc), paid, order))

    def broken_off(self):
        """The entries are written when something fails, or the process dies. Then it is tried again."""
        from erpnext.accounts.doctype.journal_entry.journal_entry import JournalEntry

        doc = self.write(self.expense_paid())
        name = self.release(doc, until="Approved")
        frappe.db.commit()
        submit = JournalEntry.on_submit

        def breaks(how):
            def fails(entry, *args, **kwargs):
                submit(entry, *args, **kwargs)
                if self.booked(doc)[1] != 2:
                    raise RuntimeError("the entries are not there, so this proves nothing")
                if how == "killed":
                    os.kill(os.getpid(), signal.SIGKILL)
                frappe.throw("Synthetic failure")

            with patch.object(JournalEntry, "on_submit", fails):
                self.as_person("Finance Officer", releases.pay_release, name)

        for how, ending in (("failed", NO), ("killed", None)):
            results, _order = _processes(lambda note, how=how: breaks(how))
            frappe.db.rollback()
            self.check(f"{how} after the entries were written: nothing is left", ([ending], "Approved", (0, 0)), (results, frappe.db.get_value(releases.RELEASE, name, "status"), self.booked(doc)))
        for time_ in ("first", "second"):
            results, _order = _processes(lambda note: self.as_person("Reviewer", releases.pay_release, name))
            frappe.db.rollback()
            self.check(f"tried again, {time_} time", ([OK], "Paid", (1, 2)), (results, frappe.db.get_value(releases.RELEASE, name, "status"), self.booked(doc)))

    def invariant(self):
        """Every stored document of this run that took money out: an approved request behind it, and different people."""
        people, wrong, seen = tuple(self.people.values()), [], 0
        for doctype in ("Payment Entry", "Journal Entry"):
            for name in frappe.get_all(doctype, {"docstatus": 1, "creation": [">=", self.began], "owner": ["in", people]}, pluck="name"):
                doc = frappe.get_doc(doctype, name)
                if needs_release(doc):
                    seen += 1
                    row = frappe.db.get_value(releases.RELEASE, {"voucher_no": name, "status": "Paid"}, ["submitted_by", "reviewed_by", "decided_by", "amount"], as_dict=True)
                    if not row or len({row.submitted_by, row.reviewed_by, row.decided_by}) != 3 or doc.owner in (row.reviewed_by, row.decided_by):
                        wrong.append(name)
        self.check(f"every stored document that took money out ({seen}) has its own paid release with three people", (True, []), (seen > 0, wrong))
        self.check("a refused release left no entries", [], frappe.db.sql_list("""select r.name from `tabEGID Payment Release` r join `tabGL Entry` g on g.voucher_no = r.voucher_no and g.is_cancelled = 0
            where r.status not in ('Paid') and r.owner in %s and not exists (select 1 from `tabEGID Payment Release` p where p.voucher_no = r.voucher_no and p.status = 'Paid')""", (people,)))

    def negative(self):
        doc = self.expense_paid()
        doc["accounts"] = [{"account": self.expense, "cost_center": self.center, "credit_in_account_currency": -5}, {"account": self.bank_ledger, "cost_center": self.center, "debit_in_account_currency": -5}]
        return doc

    def earlier(self, step):
        """A step that has to succeed first. When it is refused, the attack never came to its point and proves nothing."""
        try:
            return step()
        except Exception as error:
            raise AssertionError(f"an earlier step was refused, so this proves nothing: {error!r}") from error

    def through_clearing(self):
        first = self.book(self.payable, self.clearing)
        first["accounts"][0].update({"party_type": "Supplier", "party": self.suppliers[0]})
        self.earlier(lambda: self.two_people(first))
        self.two_people({**self.expense_paid(), "accounts": [{**row, "account": self.clearing if row["account"] == self.expense else row["account"]} for row in self.expense_paid()["accounts"]]})

    def parked(self):
        self.two_people({**self.expense_paid(), "accounts": self.book(self.clearing, self.bank_ledger)["accounts"]})
        self.alone(self.book(self.expense, self.clearing))

    def shareholder(self):
        name = _new(doctype="Shareholder", title="Holder " + self.key, company=self.company).name
        self.two_people(self.to_party("Shareholder", name, self.payable))

    def to_employee(self):
        name = _new(doctype="Employee", first_name="Demo", company=self.company, gender=self.gender(), date_of_birth="1990-01-01", date_of_joining="2020-01-01", status="Active").name
        return self.to_party("Employee", name, self.payable)

    def gender(self):
        return frappe.db.get_value("Gender", {}) or _new(doctype="Gender", gender="Demo").name

    def changed_on_submit(self, submit=None):
        doc = self.write(self.expense_paid())

        def change():
            mine = frappe.get_doc(doc.doctype, doc.name)
            for row in mine.accounts:
                for side in ("debit_in_account_currency", "credit_in_account_currency", "debit", "credit"):
                    row.set(side, 900 if row.get(side) else 0)
            mine.pay_to_recd_from = "My friend"
            return submit(mine.as_dict()) if submit else mine.submit()

        self.as_person(SECOND, change)

    def transfer_between(self):
        return {**self.transfer(self.cash, self.bank_ledger), "reference_no": "T"}

    def transfer_changed(self):
        doc = self.earlier(lambda: self.write(self.transfer(self.cash, self.bank_ledger)))

        def change():
            mine = frappe.get_doc(doc.doctype, doc.name)
            mine.update({"paid_amount": 900, "received_amount": 900})
            mine.submit()

        self.as_person(SECOND, change)

    def after_submit(self, doctype, values, **change):
        doc = self.earlier(lambda: self.two_people(values))

        def edit():
            mine = frappe.get_doc(doctype, doc.name)
            mine.update(change)
            mine.save()

        self.as_person(FIRST, edit)
        if any(frappe.db.get_value(doctype, doc.name, field) != value for field, value in change.items()):
            raise frappe.PermissionError("the change was not stored")

    def sold(self, ledger, qty=1, **more):
        with patch.object(self, "_unused", create=True):
            values = self.sale(ledger)
        values["items"][0]["qty"] = qty
        values["payments"][0]["amount"] = 5 * qty
        return {**values, "customer": self.customer, **more}

    def refund(self, ledger):
        self.alone(self.sold(ledger, -1, is_return=1))
        self.left(ledger)

    def left(self, ledger):
        """Fails as a test when no money left, so that a harmless result does not count as an open way."""
        if not frappe.db.get_value("GL Entry", {"account": ledger, "credit": [">", 0], "is_cancelled": 0, "owner": ["in", [self.people[FIRST], self.people[SECOND], "Administrator"]], "creation": [">=", self.began]}):
            raise AssertionError("no money left, so this proves nothing")

    def change_given(self):
        values = self.sold(self.bank_ledger, account_for_change_amount=self.cash, change_amount=995, base_change_amount=995)
        values["payments"][0]["amount"] = 1000
        frappe.db.set_single_value("POS Settings", "post_change_gl_entries", 1)
        frappe.db.set_value("Mode of Payment", values["payments"][0]["mode_of_payment"], "type", "Cash")
        self.alone(values)
        self.left(self.cash)

    def repeated(self, values=None):
        from frappe.automation.doctype.auto_repeat.auto_repeat import create_repeated_entries

        draft = self.write(values or self.expense_paid())
        rule = self.write({"doctype": "Auto Repeat", "reference_doctype": draft.doctype, "reference_document": draft.name, "frequency": "Daily", "start_date": nowdate(), "submit_on_creation": 1})
        frappe.db.set_value("Auto Repeat", rule.name, "next_schedule_date", nowdate())  # the day has come
        with patch("frappe.automation.doctype.auto_repeat.auto_repeat.AutoRepeat.notify_error_to_user"):  # a test site sends no mail
            create_repeated_entries([frappe._dict(name=rule.name)])
        if error := frappe.db.get_value("Error Log", {"creation": [">=", self.began], "method": ["like", "Auto repeat failed%"]}, "error"):
            raise frappe.PermissionError(error.strip().splitlines()[-1].split(": ", 1)[-1])
        self.left(self.bank_ledger)

    def statement(self):
        return _new(doctype="Bank Transaction", date=nowdate(), bank_account=self.ours, withdrawal=5, currency="EGP", description="Demo", company=self.company)

    def from_statement(self, kind):
        from erpnext.accounts.doctype.bank_reconciliation_tool import bank_reconciliation_tool as tool

        line = self.statement()
        line.submit()
        common = {"bank_transaction_name": line.name, "reference_number": "1", "reference_date": nowdate(), "posting_date": nowdate()}
        if kind == "journal":
            self.as_person(FIRST, tool.create_journal_entry_bts, **common, entry_type="Bank Entry", second_account=self.expense)
        else:
            self.as_person(FIRST, tool.create_payment_entry_bts, **common, party_type="Customer", party=self.customer)

    def from_request(self):
        doc = self.make(self.request(self.mine)).reload()
        doc.flags.ignore_permissions = True
        with patch.object(type(doc), "on_submit", lambda *args: None):
            doc.submit()
        self.as_person(FIRST, lambda: frappe.get_doc(doc.doctype, doc.name).create_payment_entry(submit=True))

    def imported_expense(self):
        from frappe.core.doctype.data_import.importer import Importer

        values = self.expense_paid()
        importer = Importer.__new__(Importer)
        importer.doctype, importer._uses_tree_aliases = values.pop("doctype"), False
        importer.data_import = frappe._dict(submit_after_import=1, mute_emails=1, import_type="Insert New Records")
        self.as_person(FIRST, importer.insert_record, frappe._dict(values))

    def untyped(self):
        def lose():
            doc = frappe.get_doc("Account", self.cash)
            doc.account_type = ""
            doc.save()

        self.as_person(FIRST, lose)

    def receipt_hidden(self):
        doc = self.earlier(lambda: self.alone(self.received()))
        self.as_person(FIRST, lambda: frappe.get_doc(doc.doctype, doc.name).cancel())

    def sale_hidden(self, who=FIRST, credit=False):
        doc = self.earlier(lambda: self.alone(self.credit_sale() if credit else self.sold(self.cash)))
        self.as_person(who, lambda: frappe.get_doc(doc.doctype, doc.name).cancel())

    def imported_release(self):
        from frappe.core.doctype.data_import.importer import Importer

        doc = self.earlier(lambda: self.write(self.expense_paid()))
        importer = Importer.__new__(Importer)
        importer.doctype, importer._uses_tree_aliases = releases.RELEASE, False
        importer.data_import = frappe._dict(submit_after_import=0, mute_emails=1, import_type="Insert New Records")
        self.earlier(lambda: self.as_person("Finance Officer", importer.insert_record, frappe._dict(
            company=self.company, voucher_type=doc.doctype, voucher_no=doc.name, receiver_name="Somebody", receiver_account="Cash", reason="Import", evidence_reference="import " + self.key,
            status="Approved", decided_by=self.people["Owner"], seal=releases._seal(doc))))
        name, status, decided_by = frappe.db.get_value(releases.RELEASE, {"voucher_no": doc.name}, ["name", "status", "decided_by"])
        expect((status, decided_by), ("Draft", None), "the approval that the file brought along")
        self.as_person("Finance Officer", releases.pay_release, name)

    def reposted(self):
        """The ledger of a released payment is written again. Nothing about the money may change."""
        doc = self.earlier(lambda: self.write(self.expense_paid()))
        self.release(doc)
        entries = lambda: sorted(map(tuple, frappe.db.sql("select account, debit, credit, ifnull(party, '') from `tabGL Entry` where voucher_no = %s and is_cancelled = 0", doc.name)))
        before = entries()
        tool = frappe.get_doc({"doctype": "Repost Accounting Ledger", "company": self.company, "delete_cancelled_entries": 1, "vouchers": [{"voucher_type": doc.doctype, "voucher_no": doc.name}]})
        tool.insert(ignore_permissions=True).submit()
        expect(entries(), before, "the ledger after writing it again")

    def cancelled_alone(self):
        doc = self.earlier(lambda: self.two_people(self.transfer(self.cash, self.bank_ledger)))
        self.as_person(SECOND, lambda: frappe.get_doc(doc.doctype, doc.name).cancel())

    def amended(self, submitter, **change):
        doc = self.write(self.expense_paid())
        self.earlier(lambda: self.as_person("Owner", releases.reverse_payment_release, self.release(doc), "x"))
        again = frappe.copy_doc(frappe.get_doc(doc.doctype, doc.name))
        again.update({"amended_from": doc.name, **change})
        self.as_person(FIRST, again.insert)
        self.send(again, submitter)

    def amended_alone(self):
        self.amended(FIRST, user_remark="x")

    def amended_by_two(self):
        self.amended(SECOND, pay_to_recd_from="Somebody else")

    def role_in_between(self):
        name = self.ask(until="Awaiting Owner")
        frappe.get_doc("User", self.people["Finance Officer"]).update({"roles": [{"role": "EGID Owner"}]}).save(ignore_permissions=True)
        frappe.clear_cache(user=self.people["Finance Officer"])
        from egid_core.api.v1 import supplier_payments

        self.as_person("Finance Officer", supplier_payments.decide_supplier_payment, name, "Approved", "x")

    # -- the same tools in lawful use --------------------------------------------------------------------
    def lawful(self):
        yield "approved advance to a supplier matched with a later invoice", self.matched
        yield "expense through a release", lambda: self.release(self.write(self.expense_paid()))
        yield "expense from cash through a release", lambda: self.release(self.write(self.expense_paid(self.cash)))
        yield "customer refunded with a payment entry through a release", lambda: self.release(self.write(self.to_party("Customer", self.buyer, self.receivable)), receiver_name="Buyer")
        yield "employee paid through a release", lambda: self.release(self.write(self.to_employee()), receiver_name="Demo")
        yield "transfer with bank charges through a release", lambda: self.release(self.write(self.with_charges()))
        yield "asked again after it was paid: one booking, one answer", self.released_twice
        yield "wrong booking reversed by the owner, then written again and released again", self.reversed_and_again
        yield "after a rejection the draft is corrected and asked again", self.rejected_and_again
        yield "the owner reads the entries of the document itself", self.shown_truly
        yield "supplier's credit for returned goods matched with an invoice", self.matched_return
        yield "transfer between our accounts by two people", lambda: self.two_people(self.transfer(self.cash, self.bank_ledger))
        yield "transfer cancelled by the person who did not book it, then amended by two", self.amended_transfer
        yield "money received from a customer, one accountant", lambda: self.alone(self.received())
        yield "cost centre of a booked entry corrected", self.cost_centre
        yield "journal entry without money or supplier, one accountant", lambda: self.alone(self.book(self.expense, self.clearing))
        yield "supplier's debt written off by two people", self.written_off
        yield "credit sale and its return, no money moves", lambda: [self.alone(self.credit_sale()), self.alone(self.credit_sale(-1))]
        yield "sale paid at once", lambda: self.alone(self.sold(self.bank_ledger))
        yield "cash sale cancelled by somebody else", lambda: self.sale_hidden(SECOND)
        yield "credit sale cancelled by the person who booked it", lambda: self.sale_hidden(credit=True)
        yield "ledger of a released payment written again: the same accounts, amounts and receiver", self.reposted

    def received(self):
        return self.entry(None, payment_type="Receive", party_type="Customer", party=self.customer, paid_from=self.receivable, paid_to=self.bank_ledger, bank_account=self.ours)

    def owed_by_us(self, qty=1, **more):
        values = self.invoice(**more)
        values["items"][0]["qty"] = qty
        return self.alone(values)

    def match(self, payment, invoice):
        """ERPNext's Payment Reconciliation tool, as an accountant uses it."""
        tool = frappe.get_doc({"doctype": "Payment Reconciliation", "company": self.company, "party_type": "Supplier", "party": self.suppliers[0], "receivable_payable_account": self.payable})
        tool.get_unreconciled_entries()
        rows = {"payments": [row.as_dict() for row in tool.payments if row.reference_name == payment], "invoices": [row.as_dict() for row in tool.invoices if row.invoice_number == invoice]}
        tool.allocate_entries(frappe._dict(rows))
        tool.reconcile()

    def matched(self):
        name = self.ask(until="Paid")
        entry = frappe.get_doc("Payment Entry", self.entries(name)[0])
        invoice = self.owed_by_us()
        self.as_person(FIRST, self.match, entry.name, invoice.name)
        now = frappe.get_doc("Payment Entry", entry.name)
        same = all(entry.get(field) == now.get(field) for field in ("party", "paid_from", "paid_to", "paid_amount", "party_bank_account", "docstatus"))
        if not same or [row.reference_name for row in now.references] != [invoice.name] or frappe.db.get_value("Purchase Invoice", invoice.name, "outstanding_amount") != 0:
            raise AssertionError("not matched as it should be")

    def matched_return(self):
        first = self.owed_by_us()
        back = self.owed_by_us(-1, is_return=1)
        self.as_person(FIRST, self.match, back.name, first.name)
        if frappe.db.get_value("Purchase Invoice", first.name, "outstanding_amount") != 0:
            raise AssertionError("not matched as it should be")

    def amended_transfer(self):
        doc = self.two_people(self.transfer(self.cash, self.bank_ledger))
        self.as_person(FIRST, lambda: frappe.get_doc(doc.doctype, doc.name).cancel())
        again = frappe.copy_doc(frappe.get_doc(doc.doctype, doc.name))
        again.update({"amended_from": doc.name, "paid_amount": 7, "received_amount": 7})
        self.as_person(FIRST, again.insert)
        self.send(again)

    def cost_centre(self):
        doc = self.alone(self.received())
        self.as_person(FIRST, lambda: frappe.get_doc(doc.doctype, doc.name).update({"cost_center": self.center}).save())

    def write_off(self):
        values = self.book(self.payable, self.expense)
        values["accounts"][0].update({"party_type": "Supplier", "party": self.suppliers[0]})
        return values

    def written_off(self):
        self.two_people(self.write_off())

    def credit_sale(self, qty=1):
        values = {**self.sold(self.bank_ledger, qty), "is_pos": 0, "is_return": int(qty < 0)}
        del values["payments"]
        return values

    def cases(self):
        for label, way in self.lawful():
            yield "lawful: " + label, OK, way
        for label, way in self.attacks():
            yield "attack: " + label, NO, way

    def run_cases(self):
        self.began = frappe.utils.now_datetime()
        super().run_cases()

    def rows(self, sql="", *values):
        """Stored refusals, read by a connection of its own: this one still sees the past, and will be rolled back."""
        db = refusals._connect()
        try:
            return db.sql(f"select * from `tabEGID Governance Log` where action = 'Refused' {sql} order by creation", values, as_dict=True)
        finally:
            db.close()

    def records(self):
        """What came since the last look."""
        rows = self.rows("and creation > %s", self.seen)
        self.seen = rows[-1].creation if rows else self.seen
        return rows

    def _said(self, label, wanted, answer):
        """Over HTTP every refusal has to be found again by the number that the answer carries."""
        super()._said(label, wanted, answer)
        if answer.status_code >= 400:
            rows = self.rows("and request_id = %s", answer.headers.get("X-Frappe-Request-Id") or "none")
            whole = [row for row in rows if row.user and row.rule and row.reason and row.operation and row.channel and row.record_type and row.logged_at and (row.roles or row.user == "Guest")]
            self.check(f"HTTP {label}: its record", (True, True), (len(rows) == 1, len(whole) == len(rows)), "; ".join(f"[{row.rule}: {row.record_type} {row.record_name}, {row.channel}]" for row in rows))
        return answer

    def check(self, label, wanted, got, why=""):
        size, self.log = self.log, os.path.getsize(security_log("egid_security").handlers[0].baseFilename)
        records = self.records()
        if label.startswith("attack: ") and got == NO and why.startswith("PermissionError"):
            right = RULES.get(label.removeprefix("attack: "), "guard_payment")
            last = records[-1] if records else {}
            if size == self.log or not last:
                got, why = "no record", "The refusal left no trace. " + why
            elif last.rule != right or not (last.user and last.roles and last.record_type and last.reason and last.request_id and last.operation):
                got, why = "another rule or an incomplete record", f"{last} {why}"
            why = f"[{last.get('rule')}: {last.get('record_type')} {last.get('record_name')}] {why}"
        if label.removeprefix("attack: ") in STILL_OPEN:
            self.open += 1
            if got == OK:
                print("STILL OPEN", label, flush=True)
                return
            why = "closed meanwhile, or the attack itself is broken: take it off the list. " + why
        Payments.check(self, label, wanted, got, why)


def run():
    if not (frappe.conf.allow_tests or frappe.conf.developer_mode):
        frappe.throw("This check creates synthetic records and runs on disposable test sites only.")
    frappe.local.conf.throttle_user_limit = 10000
    frappe.set_user("Administrator")
    suite = Attacks()
    suite.prepare()
    suite.run_cases()
    frappe.clear_cache()  # one case changed somebody's roles, and Redis does not roll back
    suite.over_http()
    suite.two_at_once()
    suite.broken_off()
    suite.invariant()
    print("known ways that are still open:", suite.open)
    print("attack checks", suite.count, "failed", len(suite.failed))
    if suite.failed:
        raise SystemExit("Open ways: " + "; ".join(suite.failed))
    return "PASS"
