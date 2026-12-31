"""Every way to pay a supplier, with real ERPNext documents of a synthetic company, over HTTP too, and with two processes at once.

Run with: bench --site <site> execute egid_core.tests.payment_acceptance.run    (disposable sites only, the web server must run)
"""
import multiprocessing
import os
import signal
import time
from unittest.mock import patch

import frappe
from frappe.utils import add_days, now_datetime, nowdate

from egid_core.api.v1 import company_accounts
from egid_core.api.v1 import master_data as api
from egid_core.api.v1 import payment_releases as releases
from egid_core.api.v1 import supplier_payments as payments
from egid_core.conflicts import SameMoment
from egid_core.master_data import PAYING, needs_release
from egid_core.tests.diagnostics import told
from egid_core.tests.owners import seated
from egid_core.workflow_flags import preserve_workflow_flags

IBAN, OTHER_IBAN = "EG380019000500000000263180002", "EG800002000156789012345180002"
OK, NO = "accepted", "refused"
REFUSALS = (frappe.ValidationError, frappe.PermissionError)
PHONE = "+20 100 000 0001"


def _new(**values):
    return frappe.get_doc(values).insert(ignore_permissions=True)


class Payments:
    def __init__(self):
        self.failed, self.count = [], 0
        self.key = frappe.generate_hash(length=6)

    # -- synthetic company, suppliers and their accounts ---------------------------------------
    def prepare(self):
        if not frappe.db.count("Company"):
            from erpnext.setup.setup_wizard.operations import install_fixtures

            install_fixtures.install("Egypt")
            _new(doctype="Company", company_name="EGID Synthetic Co", abbr="ESC", default_currency="EGP", country="Egypt",
                 create_chart_of_accounts_based_on="Standard Template", chart_of_accounts="Standard")
        for day in (nowdate(), add_days(nowdate(), 1)):  # tomorrow too: a run may begin in one year and end in the next
            if not frappe.db.exists("Fiscal Year", {"year_start_date": ["<=", day], "year_end_date": [">=", day]}):
                _new(doctype="Fiscal Year", year=day[:4], year_start_date=f"{day[:4]}-01-01", year_end_date=f"{day[:4]}-12-31")
        self.company = frappe.db.get_value("Company", {}, "name")
        self.cash, self.payable = (self._account(kind) for kind in ("Cash", "Payable"))
        self.bank_ledger = _new(doctype="Account", account_name="Test Bank " + self.key, company=self.company, account_type="Bank",
                                parent_account=frappe.db.get_value("Account", self.cash, "parent_account")).name
        self.center = frappe.db.get_value("Cost Center", {"company": self.company, "is_group": 0})
        self.expense = frappe.db.get_value("Account", {"company": self.company, "is_group": 0, "root_type": "Expense", "account_type": ["in", ["", None]]})
        for bank in ("T Bank", "X Bank"):
            if not frappe.db.exists("Bank", bank):
                _new(doctype="Bank", bank_name=bank)
        self.password = frappe.generate_hash(length=20)
        self.people = {role: self._user("EGID " + role) for role in (
            "Finance Officer", "Verification Officer", "Owner", "Project Manager", "Brokerage Officer", "Read Only Auditor")}
        self.people["Reviewer"] = self._user("EGID Finance Officer")
        self.people["Accountant"] = self._user("EGID Finance Officer", "Accounts User")  # wider rights in ERPNext do not open another way
        self.suppliers = [self._supplier(number) for number in range(3)]
        self.mine, self.theirs = (self.approve(self.change(supplier)) for supplier in self.suppliers[:2])
        with api.preserve_workflow_flags(api.FLAG):  # as it was on file before the guards: nobody approved it
            self.old = _new(doctype="Bank Account", account_name="old " + self.key, bank="T Bank", party_type="Supplier", party=self.suppliers[2], iban=OTHER_IBAN).name
        self.loose = _new(doctype="Bank Account", account_name="loose " + self.key, bank="X Bank", iban=OTHER_IBAN).name
        self.ours = self.bank_change(use_ledger=self.bank_ledger)
        self.unit = frappe.db.get_value("UOM", {"name": "Nos"})
        self.item = _new(doctype="Item", item_code="SVC " + self.key, item_name="Service", item_group=frappe.db.get_value("Item Group", {"is_group": 0}),
                         stock_uom=self.unit, is_stock_item=0).name
        self.orders = [self._order(supplier) for supplier in self.suppliers]
        frappe.db.commit()

    def _account(self, kind):
        return frappe.db.get_value("Account", {"company": self.company, "account_type": kind, "is_group": 0})

    def _user(self, *roles):
        from frappe.utils.password import update_password

        name = _new(doctype="User", email=f"pay-{frappe.generate_hash(length=8)}@egid.test", first_name=roles[0], send_welcome_email=0, language="en",  # the site may speak either language, the checks compare one
                    user_type="System User", roles=[{"role": role} for role in roles]).name
        update_password(name, self.password)
        self.seat(name)
        return name

    def seat(self, account):
        """As the owner confirmed it. How that happens is tested in takeover_acceptance."""
        seated(account)

    def _supplier(self, number):
        name = _new(doctype="Supplier", supplier_name=f"Pay {self.key} {number}", supplier_group=frappe.db.get_value("Supplier Group", {"is_group": 0})).name
        contact = _new(doctype="Contact", first_name="Demo", links=[{"link_doctype": "Supplier", "link_name": name}], phone_nos=[{"phone": PHONE}])
        frappe.db.set_value("Contact", contact.name, "modified", add_days(now_datetime(), -60), update_modified=False)
        return name

    def _order(self, supplier):
        doc = _new(doctype="Purchase Order", supplier=supplier, company=self.company, transaction_date=nowdate(), schedule_date=nowdate(),
                   items=[{"item_code": self.item, "qty": 1, "rate": 5, "schedule_date": nowdate(), "uom": self.unit, "conversion_factor": 1}])
        doc.submit()
        return doc.name

    def change(self, supplier):
        """A supplier change that waits for the owner, through the real steps."""
        frappe.set_user(self.people["Finance Officer"])
        name = frappe.get_doc({"doctype": api.SUPPLIER, "supplier": supplier, "change_type": "Bank Account", "reason": "New bank", "evidence_reference": "Letter",
                               "new_bank": "T Bank", "new_account_name": "Demo", "new_iban": IBAN}).insert().name
        api.submit_supplier_change(name)
        frappe.set_user(self.people["Verification Officer"])
        api.review_supplier_change(name, "Confirmed", "Called", number=PHONE)
        frappe.set_user("Administrator")
        return name

    def bank_change(self, kind="New Account", account=None, until="Applied", **more):
        """A change of one of our own bank accounts, through its real steps. Answers with the account when it is applied, else with the request."""
        values = {"doctype": company_accounts.CHANGE, "company": self.company, "change_type": kind, "bank_account": account, "reason": "Bank letter", "evidence_reference": "Letter 7", **more}
        if kind in company_accounts.WRITTEN:
            values = {"new_bank": "T Bank", "new_account_name": "Ours", "new_account_no": frappe.generate_hash(length=12), "new_currency": "EGP", **values}
        name = self.as_person("Finance Officer", lambda: frappe.get_doc(values).insert().name)
        return self.move_bank_change(name, until)

    def move_bank_change(self, name, until="Applied"):
        for status, following, role, step, args in (("Draft", "Awaiting Review", "Finance Officer", company_accounts.submit_company_bank_change, ()),
                                                    ("Awaiting Review", "Awaiting Owner", "Verification Officer", company_accounts.review_company_bank_change, ("Approved", "Checked with the letter")),
                                                    ("Awaiting Owner", "Applied", "Owner", company_accounts.decide_company_bank_change, ("Approved", "ok"))):
            if frappe.db.get_value(company_accounts.CHANGE, name, "status") == status != until:
                self.as_person(role, step, name, *args)
        return frappe.db.get_value(company_accounts.CHANGE, name, "applied_account") if until == "Applied" else name

    def release(self, doc, until="Paid", **more):
        """Money for somebody who is no supplier, through the real steps. Answers with the release."""
        values = {"doctype": releases.RELEASE, "company": self.company, "voucher_type": doc.doctype, "voucher_no": doc.name, "receiver_name": "Water company", "receiver_account": "Cash",
                  "reason": "Bill", "evidence_reference": frappe.generate_hash(length=8), **more}
        name = self.as_person("Finance Officer", lambda: frappe.get_doc(values).insert().name)
        return self.move_release(name, until)

    def move_release(self, name, until="Paid"):
        for status, role, step, args in (("Draft", "Finance Officer", releases.submit_payment_release, ()), ("Awaiting Review", "Reviewer", releases.review_payment_release, ("Approved", "Checked")),
                                         ("Awaiting Owner", "Owner", releases.decide_payment_release, ("Approved", "ok")), ("Approved", "Finance Officer", releases.pay_release, ())):
            if frappe.db.get_value(releases.RELEASE, name, "status") == status != until:
                self.as_person(role, step, name, *args)
        return name

    def approve(self, name):
        frappe.set_user(self.people["Owner"])
        try:
            api.decide_supplier_change(name, "Approved", "ok")
        finally:
            frappe.set_user("Administrator")
        return frappe.db.get_value(api.SUPPLIER, name, "applied_account")

    # -- the documents -------------------------------------------------------------------------
    def entry(self, account, supplier=0, **more):
        return {"doctype": "Payment Entry", "payment_type": "Pay", "company": self.company, "posting_date": nowdate(), "party_type": "Supplier",
                "party": self.suppliers[supplier], "party_bank_account": account, "paid_from": self.cash, "paid_to": self.payable, "paid_amount": 5,
                "received_amount": 5, "source_exchange_rate": 1, "target_exchange_rate": 1, "reference_no": "1", "reference_date": nowdate(), **more}

    def journal(self, account, supplier=0, second=None, money=True):
        rows = [{"account": self.payable, "party_type": "Supplier", "party": self.suppliers[supplier], "bank_account": account, "debit_in_account_currency": 5},
                {"account": self.cash if money else self.expense, "cost_center": self.center, "bank_account": second, "credit_in_account_currency": 5}]
        return {"doctype": "Journal Entry", "voucher_type": "Journal Entry", "company": self.company, "posting_date": nowdate(), "accounts": rows}

    def request(self, account=None, supplier=0, **more):
        return {"doctype": "Payment Request", "payment_request_type": "Outward", "company": self.company, "transaction_date": nowdate(), "party_type": "Supplier",
                "party": self.suppliers[supplier], "bank_account": account, "grand_total": 5, "currency": "EGP", "mode_of_payment": "Cash",
                "reference_doctype": "Purchase Order", "reference_name": self.orders[supplier], **more}

    def order(self, account, supplier=0):
        return {"doctype": "Payment Order", "company": self.company, "company_bank_account": self.ours, "payment_order_type": "Payment Request", "references": [
            {"reference_doctype": "Purchase Order", "reference_name": self.orders[supplier or 0], "amount": 5, "bank_account": account,
             "supplier": None if supplier is None else self.suppliers[supplier]}]}

    def invoice(self, **more):
        return {"doctype": "Purchase Invoice", "company": self.company, "supplier": self.suppliers[0], "posting_date": nowdate(), "bill_no": frappe.generate_hash(length=5),
                "items": [{"item_name": "service", "qty": 1, "rate": 5, "uom": "Nos", "conversion_factor": 1, "expense_account": self.expense, "cost_center": self.center}], **more}

    # -- the approved way ------------------------------------------------------------------------
    def as_person(self, role, work, *args, **more):
        frappe.set_user(self.people[role])
        try:
            return work(*args, **more)
        finally:
            frappe.set_user("Administrator")

    def ask(self, supplier=0, until="Approved", **more):
        """A payment request, taken through its real steps as far as asked."""
        values = {"doctype": payments.PAYMENT, "supplier": self.suppliers[supplier], "company": self.company, "amount": 5, "our_account": self.ours,
                  "reason": "Service done", "evidence_reference": frappe.generate_hash(length=8), **more}
        name = self.as_person("Finance Officer", lambda: frappe.get_doc(values).insert().name)
        for status, role, step, args in (("Awaiting Review", "Finance Officer", payments.submit_supplier_payment, ()),
                                         ("Awaiting Owner", "Reviewer", payments.review_supplier_payment, ("Approved", "Checked")),
                                         ("Approved", "Owner", payments.decide_supplier_payment, ("Approved", "ok")),
                                         ("Paid", "Reviewer", payments.pay_supplier, ())):
            if until == "Draft":
                break
            self.as_person(role, step, name, *args)
            if status == until:
                break
        return name

    def pay(self, name, role="Finance Officer"):
        return self.as_person(role, payments.pay_supplier, name)

    def entries(self, name):
        """Every payment entry that belongs to a request, whatever its state."""
        return frappe.get_all("Payment Entry", {"reference_no": name}, pluck="name")

    def traces_of(self, name):
        """The state of a request, its payment entries, and what they left in the books."""
        found = tuple(self.entries(name)) or ("no entry",)  # an empty name would find every row without a voucher
        count = lambda doctype: frappe.db.count(doctype, {"voucher_no": ["in", found]})
        return frappe.db.get_value(payments.PAYMENT, name, "status"), len(self.entries(name)), count("GL Entry"), count("Payment Ledger Entry")

    # -- the ways ------------------------------------------------------------------------------
    def booking(self, work):
        """As the server does while it books an approved payment, so that the checks of the account itself are met."""
        with preserve_workflow_flags(PAYING):
            return work()

    def make(self, values):
        doc = frappe.get_doc(values)
        if doc.doctype == "Payment Order":  # ERPNext's own check of the request behind the order is left out; the hooks run
            for name in ("validate", "on_submit", "before_submit"):
                if hasattr(type(doc), name):
                    patch.object(type(doc), name, lambda *args: None).start()
        return doc.insert(ignore_permissions=True)

    def submit(self, values):
        return self.make(values).submit()

    def edit(self, values, field, value, row=None, submitted=False):
        doc = self.make(values)
        if submitted:
            doc.submit()
        target = doc if row is None else (doc.get("accounts") or doc.get("references"))[row]
        target.set(field, value)
        return doc.save(ignore_permissions=True)

    def behind(self, change, values=None):
        """Something changes in the database between saving and submitting."""
        doc = self.make(values or self.entry(self.mine))
        change(doc)
        return frappe.get_doc(doc.doctype, doc.name).submit()

    def amend(self):
        doc = self.submit(self.entry(self.mine)) or frappe.get_last_doc("Payment Entry")
        doc.cancel()
        again = frappe.copy_doc(doc)
        again.update({"amended_from": doc.name, "party_bank_account": self.theirs})
        return again.insert(ignore_permissions=True)

    def through_client(self, how):
        from frappe import client

        return client.insert({**self.entry(self.mine), **{
            "insert": {}, "insert without checks": {"flags": {"ignore_validate": 1}},
            "insert with the server's mark": {PAYING: 1, "flags": {PAYING: 1}}}[how]})

    def unchecked(self):
        doc = self.make(self.entry(self.mine))
        doc.party_bank_account = self.theirs
        doc.flags.ignore_validate = True
        return doc.submit()

    def imported(self, account, supplier=0):
        """The step of Frappe's file import that stores one row and submits it."""
        from frappe.core.doctype.data_import.importer import Importer

        values = self.entry(account, supplier)
        importer = Importer.__new__(Importer)
        importer.doctype, importer._uses_tree_aliases = values.pop("doctype"), False
        importer.data_import = frappe._dict(submit_after_import=1, mute_emails=1, import_type="Insert New Records")
        return importer.insert_record(frappe._dict(values))

    def order_writes_journal(self, account):
        from erpnext.accounts.doctype.payment_order.payment_order import make_payment_records

        order = frappe.get_doc(self.order(account))
        order.update({"account": self.cash, "name": "PMO-" + frappe.generate_hash(length=6), "docstatus": 1})
        order.db_insert()
        for row in order.references:
            row.update({"parent": order.name, "parenttype": "Payment Order", "parentfield": "references", "idx": 1, "reference_doctype": None, "reference_name": None, "name": None})
            row.db_insert()
        make_payment_records(order.name, self.suppliers[0])
        doc = frappe.get_doc("Journal Entry", {"payment_order": order.name})
        doc.update({"cheque_no": "1", "cheque_date": nowdate()})
        return doc.submit()

    def cases(self):
        mine, theirs, loose, old = self.mine, self.theirs, self.loose, self.old
        account = lambda field, value: lambda doc: frappe.db.set_value("Bank Account", mine, field, value)
        inside = lambda work: lambda: self.booking(work)
        # Written by hand, a payment to a supplier is refused whatever account it names.
        for kind, build in (("entry", self.entry), ("journal", self.journal)):
            for name, given in (("the approved", (mine,)), ("an empty", (None,)), ("another supplier's", (theirs,)), ("nobody's", (loose,)), ("an old", (old, 2))):
                yield f"by hand, {kind} with {name} account", NO, lambda b=build, g=given: self.make(b(*g))
        yield "by hand, entry through the API", NO, lambda: self.through_client("insert")
        yield "by hand, entry through the API that asks to skip checks", NO, lambda: self.through_client("insert without checks")
        yield "by hand, entry through the API that claims to be the server", NO, lambda: self.through_client("insert with the server's mark")
        yield "by hand, order that writes its journal entry", NO, lambda: self.order_writes_journal(mine)
        for name, given in (("the approved", (mine,)), ("another supplier's", (theirs,)), ("an empty", (None,)), ("an old", (old, 2))):
            yield f"by hand, import with {name} account", NO, lambda given=given: self.imported(*given)
        yield "by hand, entry left as a draft by the server, then submitted", NO, lambda: self.booking(lambda: self.make(self.entry(mine))).submit()
        yield "entry, money back from the supplier, no account", OK, lambda: self.make(self.entry(None, payment_type="Receive", paid_from=self.payable, paid_to=self.cash))
        # The server's own booking still checks the account at each step, and so do the ERPNext papers around it.
        for kind, build in (("entry", self.entry), ("request", self.request), ("order", self.order)):
            yield f"{kind}, approved, submitted", OK, inside(lambda build=build: self.submit(build(mine)))
            yield f"{kind}, empty account", NO, inside(lambda build=build: self.make(build(None)))
            yield f"{kind}, account of another supplier", NO, inside(lambda build=build: self.make(build(theirs)))
            yield f"{kind}, account that belongs to nobody", NO, inside(lambda build=build: self.make(build(loose)))
            yield f"{kind}, old account that nobody approved", NO, inside(lambda build=build: self.make(build(old, 2)))
            field, row = {"entry": ("party_bank_account", None), "request": ("bank_account", None)}.get(kind, ("bank_account", 0))
            for value, name in ((theirs, "another account"), (None, "an empty one")):
                yield f"{kind}, edited to {name}", NO, inside(lambda b=build, f=field, r=row, v=value: self.edit(b(mine), f, v, r))
                yield f"{kind}, edited to {name} after it was submitted", NO, inside(lambda b=build, f=field, r=row, v=value: self.edit(b(mine), f, v, r, True))
            for field, value in (("disabled", 1), ("iban", OTHER_IBAN), ("bank_account_no", "9"), ("party", self.suppliers[1])):
                yield f"{kind}, {field} of the account changed in the database before submitting", NO, inside(lambda b=build, c=account(field, value): self.behind(c, b(mine)))
            yield f"{kind}, approval gone before submitting", NO, inside(lambda b=build: self.behind(
                lambda doc: frappe.db.set_value(api.SUPPLIER, {"applied_account": mine}, "status", "Rejected"), b(mine)))
        yield "entry, account emptied in the database before submitting", NO, inside(lambda: self.behind(lambda doc: doc.db_set("party_bank_account", None)))
        yield "entry, amended to another account", NO, inside(self.amend)
        yield "entry, submitted with checks switched off", NO, inside(self.unchecked)
        yield "journal that moves no money, no account", OK, lambda: self.make(self.journal(None, money=False))
        yield "journal that moves no money, a stranger's account", NO, lambda: self.make(self.journal(loose, money=False))
        yield "request, number typed by hand", NO, lambda: self.make(self.request(bank_account_no="999"))
        yield "request, IBAN typed by hand", NO, lambda: self.make(self.request(iban=OTHER_IBAN))
        for field, value in (("iban", OTHER_IBAN), ("bank_account_no", "999"), ("bank", "X Bank")):
            yield f"request, approved account with another typed {field}: put back", OK, lambda f=field, v=value: self.put_back(f, v)
        yield "order, a row without its supplier", NO, lambda: self.make(self.order(mine, None))
        yield "invoice, not paid", OK, lambda: self.make(self.invoice())
        yield "invoice, marked as paid", NO, lambda: self.make(self.invoice(is_paid=1, cash_bank_account=self.cash, paid_amount=5, mode_of_payment="Cash"))
        # Money that leaves without a supplier needs a second person.
        yield "expense paid by journal, submitted by its writer", NO, lambda: self.expense_entry("Finance Officer", "Finance Officer")
        yield "expense paid by journal, submitted by its last editor", NO, lambda: self.expense_entry("Finance Officer", "Reviewer", editor="Reviewer")
        yield "expense paid by journal, submitted by a second person without the owner", NO, lambda: self.expense_entry("Finance Officer", "Reviewer")
        yield "expense paid by journal, released by the owner", OK, lambda: self.expense_entry("Finance Officer", "release")
        yield "transfer between our accounts, submitted by its writer", NO, lambda: self.submit(self.entry(None, payment_type="Internal Transfer", party_type=None, party=None, paid_to=self.bank_ledger))
        yield from self.request_cases()

    def expense_entry(self, writer, submitter, editor=None):
        rows = [{"account": self.expense, "cost_center": self.center, "debit_in_account_currency": 5}, {"account": self.cash, "cost_center": self.center, "credit_in_account_currency": 5}]
        doc = self.as_person(writer, lambda: self.make({"doctype": "Journal Entry", "voucher_type": "Journal Entry", "company": self.company, "posting_date": nowdate(), "accounts": rows}))
        if editor:
            doc.user_remark = "edited"
            self.as_person(editor, lambda: doc.save(ignore_permissions=True))
        if submitter == "release":
            return self.release(doc)
        doc = frappe.get_doc("Journal Entry", doc.name)
        doc.flags.ignore_permissions = True
        self.as_person(submitter, doc.submit)

    def request_cases(self):
        """The request itself: who may do what, and what stops it."""
        steps = {"submit": ("Draft", payments.submit_supplier_payment, ()), "review": ("Awaiting Review", payments.review_supplier_payment, ("Approved", "x")),
                 "decide": ("Awaiting Owner", payments.decide_supplier_payment, ("Approved", "x")), "pay": ("Approved", payments.pay_supplier, ()),
                 "withdraw": ("Approved", payments.withdraw_supplier_payment, ("x",)), "reverse": ("Paid", payments.reverse_supplier_payment, ("x",))}
        may = {"submit": ("Finance Officer", "Reviewer"), "review": ("Reviewer",), "decide": ("Owner",), "pay": ("Finance Officer", "Reviewer"),
               "withdraw": ("Finance Officer", "Reviewer"), "reverse": ("Owner",)}
        for step, (before, method, args) in steps.items():
            for role in [role for role in self.people if role != "Accountant"]:
                yield (f"request step {step} by {role}", OK if role in may[step] else NO,
                       lambda b=before, m=method, a=args, r=role: self.as_person(r, m, self.ask(until=b), *a))
            for wrong in ("Draft", "Awaiting Review", "Awaiting Owner", "Rejected"):
                if step in ("pay", "reverse") and wrong != before:
                    yield f"request step {step} while it is {wrong}", NO, lambda s=wrong, m=method, a=args, r=may[step][0]: self.as_person(r, m, self.at(s), *a)
        yield "request for a supplier with no approved account", NO, lambda: self.ask(2, until="Awaiting Review")
        yield "request for nothing", NO, lambda: self.ask(amount=0)
        yield "request below nothing", NO, lambda: self.ask(amount=-5)
        yield "request from an account that is not ours", NO, lambda: self.ask(our_account=self.mine)
        yield "request, the same paper twice", NO, lambda: [self.ask(evidence_reference="same", until="Awaiting Review") for _time in range(2)]
        yield "request, the same paper again after it was paid", NO, lambda: [self.ask(evidence_reference="same", until="Paid"), self.ask(evidence_reference="same")]
        yield "request that brings its own status and approver", NO, lambda: self.pay(self.as_person("Finance Officer", lambda: frappe.get_doc({
            "doctype": payments.PAYMENT, "supplier": self.suppliers[0], "company": self.company, "amount": 5, "our_account": self.ours, "reason": "x", "evidence_reference": "x",
            "status": "Approved", "decided_by": self.people["Owner"], "payee_account": self.mine}).insert().name))
        yield "request, amount edited after the approval", NO, lambda: self.edit_request("amount", 500)
        yield "request, state edited", NO, lambda: self.edit_request("status", "Paid")
        for field, value in (("disabled", 1), ("iban", OTHER_IBAN)):
            yield f"approved request, {field} of the account changed before paying", NO, lambda f=field, v=value: self.pay_after(lambda: frappe.db.set_value("Bank Account", self.mine, f, v))
        yield "approved request, our own account closed before paying", NO, lambda: self.pay_after(lambda: frappe.db.set_value("Bank Account", self.ours, "disabled", 1))
        yield "approved request, the supplier has a newer approved account", NO, lambda: self.pay_after(lambda: self.approve(self.change(self.suppliers[0])))
        yield "request for an invoice, paid in two parts", OK, self.two_parts
        yield "request for more than the invoice", NO, lambda: self.ask(purchase_invoice=self.owed(), amount=6)
        yield "request for another supplier's invoice", NO, lambda: self.ask(1, purchase_invoice=self.owed())
        yield "paid entry cancelled by hand", NO, lambda: frappe.get_doc("Payment Entry", self.entries(self.ask(until="Paid"))[0]).cancel()
        yield "paid twice in a row books once", OK, self.pay_twice

    def at(self, status):
        name = self.ask(until="Awaiting Review" if status == "Rejected" else status)
        if status == "Rejected":
            self.as_person("Reviewer", payments.review_supplier_payment, name, "Rejected", "x")
        return name

    def edit_request(self, field, value):
        doc = frappe.get_doc(payments.PAYMENT, self.ask())
        doc.set(field, value)
        self.as_person("Finance Officer", doc.save)

    def pay_after(self, change):
        name = self.ask()
        change()
        self.pay(name)

    def owed(self):
        doc = self.make(self.invoice())
        doc.submit()
        return doc.name

    def two_parts(self):
        invoice = self.owed()
        for amount, left in ((2, 3), (3, 0)):
            self.ask(purchase_invoice=invoice, amount=amount, until="Paid")
            if frappe.db.get_value("Purchase Invoice", invoice, "outstanding_amount") != left:
                raise AssertionError("the invoice still owes another amount")

    def pay_twice(self):
        name = self.ask()
        first, second = self.pay(name), self.pay(name, "Reviewer")
        if (first["payment_entry"], self.traces_of(name)[:3]) != (second["payment_entry"], ("Paid", 1, 2)) or not second.get("already_paid"):
            raise AssertionError("booked twice")
        if frappe.db.get_value("Payment Entry", first["payment_entry"], "owner") != self.people["Finance Officer"]:
            raise AssertionError("the books do not name the person")

    def put_back(self, field, value):
        doc = self.make(self.request(self.mine, **{field: value})).reload()
        if (doc.get(field) or None) not in (None, frappe.db.get_value("Bank Account", self.mine, field) or None):
            raise AssertionError(f"{field} kept what was typed")

    # -- results -------------------------------------------------------------------------------
    def check(self, label, wanted, got, why=""):
        self.count += 1
        if got != wanted:
            self.failed.append(label)
        told(got == wanted, label, wanted, got, why)

    def run_cases(self):
        for label, wanted, way in self.cases():
            frappe.db.savepoint("one_way")
            why = ""
            try:
                way()
                got = OK
            except Exception as error:
                got, why = NO, f"{type(error).__name__}: {frappe.utils.strip_html(str(error))[:80]}"
                if wanted == NO and not isinstance(error, REFUSALS):
                    got = "broken"  # a fault of the test itself is no proof of a refusal
            finally:
                patch.stopall()
                frappe.db.rollback(save_point="one_way")
                frappe.set_user("Administrator")
                frappe.clear_messages()
                frappe.clear_document_cache("Bank Account", self.mine)
            self.check(label, wanted, got, why)
        frappe.db.rollback()  # going back to a savepoint keeps the locks, and the web server would wait for them

    # -- over HTTP: a signed-in person, and a program with that person's key --------------------------
    LEDGER = (("list of accounts", "/api/resource/Account"), ("one account", "/api/resource/Account/{cash}"), ("list, version 2", "/api/v2/document/Account"),
              ("the tree", "/api/method/erpnext.accounts.utils.get_children?doctype=Account&parent={root}&company={company}"),
              ("a balance", "/api/method/erpnext.accounts.utils.get_balance_on?account={cash}"))

    def over_http(self):
        from frappe.installer import update_site_config

        from egid_core.tests.tenant_acceptance import Actor

        self.suppliers.append(self._supplier("http"))
        self.approve(self.change(self.suppliers[-1]))
        frappe.db.commit()
        update_site_config("egid_api_users", list(self.people.values()))
        try:
            keys = {role: self._program(role) for role in ("Finance Officer", "Reviewer", "Owner", "Verification Officer", "Books") if role in self.people}
            end = time.time() + 75  # the web server reads its settings again within a minute
            while keys["Owner"].call("frappe.auth.get_logged_user", "GET").status_code != 200 and time.time() < end:
                time.sleep(3)
            self._channel("session", {role: Actor(role, name, self.password) for role, name in self.people.items()})
            self.signed_in = {role: Actor(role, self.people[role], self.password) for role in keys}
            self._channel("key", keys)
            self._stopped_key(keys)
        finally:
            update_site_config("egid_api_users", "None")

    def _program(self, role):
        from frappe.utils.password import set_encrypted_password

        from egid_core.tests.tenant_acceptance import Actor

        key, secret = frappe.generate_hash(length=15), frappe.generate_hash(length=15)
        frappe.db.set_value("User", self.people[role], "api_key", key)
        set_encrypted_password("User", self.people[role], secret, "api_secret")
        self.seat(self.people[role])  # a key made later breaks the seat
        frappe.db.commit()
        program = Actor(role)
        program.http.headers["Authorization"] = f"token {key}:{secret}"
        return program

    READ_WITH_A_PASSWORD = ()  # others than finance whose step reads records about money

    def _by_password(self, channel, actors, right, attempt):
        """The owner and people of finance work in a session that was opened with the password. With a key of the own account it is refused, and the work goes on in such a session."""
        if channel != "key" or right not in ("Owner", *self.finance(), *self.READ_WITH_A_PASSWORD) or actors[right] is self.signed_in[right]:
            return actors
        self._said(f"key, {right} tries it with a key of the own account", 403, attempt())
        return {**actors, right: self.signed_in[right]}

    def finance(self):
        return [role for role in ("Finance Officer", "Reviewer", "Accountant") if role in self.people]

    def _said(self, label, wanted, answer):
        self.check(f"HTTP {label}", wanted, answer.status_code, "" if answer.ok else _raw(answer))
        return answer

    def _channel(self, channel, actors):
        from egid_core.tests.tenant_acceptance import BASE

        books = lambda: (frappe.db.rollback(), frappe.db.count("Payment Entry"), frappe.db.count("Journal Entry"), frappe.db.count("GL Entry"), frappe.db.count("Payment Ledger Entry"))[1:]
        values = {"supplier": self.suppliers[-1], "company": self.company, "amount": 5, "our_account": self.ours, "reason": "Service done"}
        root = frappe.db.get_value("Account", self.cash, "parent_account")
        before = books()
        # Reading the chart of accounts is tested by itself, apart from asking for a payment or approving one.
        for role, actor in actors.items():
            for name, path in self.LEDGER if role != "Accountant" else ():
                answer = actor.http.get(BASE + path.format(cash=self.cash, root=root, company=self.company), timeout=60)
                self._said(f"{channel}, {role} reads the ledger: {name}", 403, answer)
        names = {}
        for role, actor in actors.items():
            answer = actor.record(payments.PAYMENT, verb="POST", json={**values, "evidence_reference": frappe.generate_hash(length=8)})
            finance = role in self.finance()
            self._said(f"{channel}, {role} writes a payment request", 200 if finance and channel != "key" else 403, answer)
            if finance and channel == "key":  # and in a session with the password it goes
                answer = self.signed_in[role].record(payments.PAYMENT, verb="POST", json={**values, "evidence_reference": frappe.generate_hash(length=8)})
                self._said(f"{role} writes it in a session with the password", 200, answer)
            names[role] = answer.json()["data"]["name"] if answer.ok else None
            self._said(f"{channel}, {role} writes a payment entry", 403, actor.record("Payment Entry", verb="POST", json=self.entry(self.mine)))
            self._said(f"{channel}, {role} writes and submits a payment entry", 403, actor.record("Payment Entry", verb="POST", json={**self.entry(self.mine), "docstatus": 1}))
            self._said(f"{channel}, {role} pays a supplier with a journal entry", 403, actor.record("Journal Entry", verb="POST", json=self.journal(self.mine)))
        self.check(f"HTTP {channel}, all of it left nothing in the books", before, books())
        name, call = names["Finance Officer"], lambda role, step, **more: actors[role].call(f"egid_core.api.v1.supplier_payments.{step}_supplier_payment" if step != "pay" else
                                                                                         "egid_core.api.v1.supplier_payments.pay_supplier", name=name, **more)
        for step, right, more in (("submit", "Finance Officer", {}), ("review", "Reviewer", {"decision": "Approved", "note": "x"}), ("decide", "Owner", {"decision": "Approved", "note": "x"})):
            for role in actors:
                if role not in (right, "Accountant") and not (step == "submit" and role == "Reviewer"):
                    self._said(f"{channel}, {role} tries to {step}", 403, call(role, step, **more))
            actors = self._by_password(channel, actors, "Reviewer", lambda: call("Reviewer", "pay"))
            too_early = call("Reviewer", "pay")
            self.check(f"HTTP {channel}, paid before the step {step}", (417, before), (too_early.status_code, books()), _raw(too_early))
            actors = self._by_password(channel, actors, right, lambda: call(right, step, **more))
            self._said(f"{channel}, {right} may {step}", 200, call(right, step, **more))
        for role in actors:
            if role not in ("Finance Officer", "Reviewer", "Accountant"):
                self._said(f"{channel}, {role} tries to pay", 403, call(role, "pay"))
        self._said(f"{channel}, approved request edited", 403, actors["Finance Officer"].record(payments.PAYMENT, name, "PUT", json={"amount": 9000}))
        self.check(f"HTTP {channel}, still nothing in the books", before, books())
        first = self._said(f"{channel}, Finance Officer pays", 200, call("Finance Officer", "pay"))
        again = self._said(f"{channel}, the same request paid again", 200, call("Reviewer", "pay"))
        self.check(f"HTTP {channel}, both answers name one entry", True, first.json()["message"]["payment_entry"] == again.json()["message"]["payment_entry"])
        frappe.db.rollback()
        self.check(f"HTTP {channel}, booked once and complete", ("Paid", 1, 2), self.traces_of(name)[:3])
        self._said(f"{channel}, a new supplier account without a request", 403, actors["Finance Officer"].record("Bank Account", verb="POST", json={
            "account_name": "direct", "bank": "T Bank", "party_type": "Supplier", "party": self.suppliers[0], "iban": OTHER_IBAN}))

    def _stopped_key(self, keys):
        """The same key, before and after its account is stopped, at the step that pays."""
        name = self.ask(len(self.suppliers) - 1)
        frappe.db.commit()
        frappe.db.set_value("User", self.people["Reviewer"], "enabled", 0)
        frappe.db.commit()
        answer = keys["Reviewer"].call("egid_core.api.v1.supplier_payments.pay_supplier", name=name)
        self._said("key, the account of the key was stopped: it pays nothing", 401, answer)
        frappe.db.rollback()
        self.check("HTTP key, nothing in the books", ("Approved", 0, 0, 0), self.traces_of(name))
        frappe.db.set_value("User", self.people["Reviewer"], "enabled", 1)
        frappe.db.commit()
        self._said("somebody else of finance pays it, signed in with the password", 200, self.signed_in["Finance Officer"].call("egid_core.api.v1.supplier_payments.pay_supplier", name=name))

    # -- two processes, each with its own database connection --------------------------------------
    def scene(self):
        """A supplier with an approved account, a second change that waits for the owner, and an approved payment to the first account."""
        self.suppliers.append(self._supplier(len(self.suppliers)))
        number = len(self.suppliers) - 1
        account = self.approve(self.change(self.suppliers[number]))
        name = self.ask(number)
        change = self.change(self.suppliers[number])
        frappe.db.commit()
        return number, account, change, name

    def two_at_once(self):
        supplier = self._supplier("approvals")
        change = self.change(supplier)
        frappe.db.commit()
        results, _order = _processes(lambda note: self.approve(change), lambda note: self.approve(change))
        frappe.db.rollback()
        self.check("two approvals of the same supplier change at the same moment", (1, 1),
                   (results.count(OK), frappe.db.count("Bank Account", {"party": supplier, "disabled": 0})), results)

        # The change comes first. Its transaction holds the row of the account; the payment has already read that account as approved.
        number, account, change, name = self.scene()
        ready = multiprocessing.get_context("fork").Event()

        def change_first(note):
            self.approve(change)
            note("change: made, not stored yet")
            ready.set()
            frappe.db.sql("select sleep(2)")
            note("change: is stored now")

        def pay_second(note):
            frappe.db.get_value("Bank Account", account, "disabled")
            ready.wait(20)
            note("payment: asks")
            try:
                self.pay(name)
            finally:
                note("payment: has its answer")

        results, order = _processes(change_first, pay_second)
        frappe.db.rollback()
        self.check("change first: the payment waits for it", ["change: made, not stored yet", "payment: asks", "change: is stored now", "payment: has its answer"], order)
        self.check("change first: the payment is refused", [OK, NO], results)
        self.check("change first: nothing in the books, and the request stays approved", ("Approved", 0, 0, 0), self.traces_of(name))
        self.check("the closed account stays refused later", NO, _outcome(lambda: self.pay(name)))
        self.as_person("Finance Officer", payments.withdraw_supplier_payment, name, "The account changed")
        new = self.ask(number, until="Paid")
        frappe.db.commit()
        self.check("a new request pays the new account", ("Paid", 1, 2), self.traces_of(new)[:3])

        # The payment comes first and holds the row. The owner's approval waits until the payment is stored.
        number, account, change, name = self.scene()
        ready = multiprocessing.get_context("fork").Event()

        def pay_first(note):
            self.pay(name)
            note("payment: made, not stored yet")
            ready.set()
            frappe.db.sql("select sleep(2)")
            note("payment: is stored now")

        def change_second(note):
            ready.wait(20)
            note("change: asks")
            self.approve(change)
            note("change: has its answer")

        results, order = _processes(pay_first, change_second)
        frappe.db.rollback()
        self.check("payment first: the change waits for it", ["payment: made, not stored yet", "change: asks", "payment: is stored now", "change: has its answer"], order)
        self.check("payment first: both are stored", [OK, OK], results)
        self.check("payment first: it names the account that was approved then", [account], [frappe.db.get_value("Payment Entry", row, "party_bank_account") for row in self.entries(name)])
        state, entries, books, ledger = self.traces_of(name)
        self.check("payment first: it is complete in the books", ("Paid", 1, 2, True), (state, entries, books, ledger > 0))
        self.check("payment first: the account is closed only afterwards", 1, frappe.db.get_value("Bank Account", account, "disabled"))

        # One request, paid twice at the same moment by two people.
        _number, _account, _change, name = self.scene()
        results, _order = _processes(lambda note: self.pay(name), lambda note: self.pay(name, "Reviewer"))
        frappe.db.rollback()
        self.check("one request paid twice at the same moment is booked once", ("Paid", 1, 2), self.traces_of(name)[:3], results)
        # Paid and withdrawn at the same moment: one of the two, never both.
        _number, _account, _change, name = self.scene()
        results, _order = _processes(lambda note: self.pay(name), lambda note: self.as_person("Reviewer", payments.withdraw_supplier_payment, name, "x"))
        frappe.db.rollback()
        self.check("paid and withdrawn at the same moment: only one of them", True, self.traces_of(name)[:3] in (("Paid", 1, 2), ("Withdrawn", 0, 0)) and results.count(OK) == 1, results)
        # The same paper sent for approval twice at the same moment.
        pair = [self.ask(0, until="Draft", evidence_reference="twice " + self.key) for _time in range(2)]
        frappe.db.commit()
        results, _order = _processes(*[lambda note, one=one: self.as_person("Finance Officer", payments.submit_supplier_payment, one) for one in pair])
        self.check("the same paper sent twice at the same moment", [NO, OK], sorted(results, reverse=True))
        frappe.db.rollback()

    def broken_off(self):
        """The payment has already written its entries when something fails, or the process dies. Then it is tried again."""
        _number, _account, _change, name = self.scene()
        inside = multiprocessing.get_context("fork").Manager().dict()

        def written(how):
            from erpnext.accounts.doctype.payment_entry.payment_entry import PaymentEntry

            submit = PaymentEntry.on_submit

            def fails(doc, *args, **kwargs):
                submit(doc, *args, **kwargs)
                inside[how] = self.traces_of(name)
                if how == "killed":
                    os.kill(os.getpid(), signal.SIGKILL)
                frappe.throw("Synthetic failure")

            with patch.object(PaymentEntry, "on_submit", fails):
                self.pay(name)

        for how, ending in (("failed", NO), ("killed", None)):
            results, _order = _processes(lambda note, how=how: written(how))
            frappe.db.rollback()
            self.check(f"{how} after the entries were written: they were there inside the transaction", (1, 2), tuple(inside.get(how) or ())[1:3])
            self.check(f"{how} after the entries were written: nothing is left", ([ending], ("Approved", 0, 0, 0)), (results, self.traces_of(name)))
        for time_ in ("first", "second", "third"):
            results, _order = _processes(lambda note: self.pay(name))
            frappe.db.rollback()
            self.check(f"tried again, {time_} time", ([OK], ("Paid", 1, 2)), (results, self.traces_of(name)[:3]))

    def invariant(self):
        """Every payment that this run stored: an approved account at that moment, one request, and three different people behind it."""
        mine = (tuple(self.suppliers),)
        rows = frappe.db.sql("""select p.name, p.modified as paid, p.paid_amount, b.disabled, b.modified as closed, c.name as approval, r.name as request, r.status, r.amount,
            r.payee_account, p.party_bank_account, r.submitted_by, r.reviewed_by, r.decided_by, r.decided_on, r.paid_on
            from `tabPayment Entry` p left join `tabBank Account` b on b.name = p.party_bank_account and b.party = p.party
            left join `tabEGID Supplier Change` c on c.applied_account = b.name and c.supplier = p.party and c.status = 'Applied'
            left join `tabEGID Supplier Payment` r on r.payment_entry = p.name and r.supplier = p.party
            where p.docstatus = 1 and p.payment_type = 'Pay' and p.party_type = 'Supplier' and p.party in %s""", mine, as_dict=True)
        wrong = [row.name for row in rows if not row.approval or (row.disabled and row.closed <= row.paid)]
        paid = frappe.db.count(payments.PAYMENT, {"supplier": ["in", self.suppliers], "status": "Paid"})
        self.check(f"every stored payment ({len(rows)}) used an account that was approved when it was booked, and there is one for each paid request", (True, paid, []), (paid > 0, len(rows), wrong))
        wrong = [row.name for row in rows if row.status != "Paid" or row.amount != row.paid_amount or row.payee_account != row.party_bank_account
                 or len({row.submitted_by, row.reviewed_by, row.decided_by} - {None}) != 3 or row.decided_on > row.paid_on]
        self.check("every stored payment has its own approved request, with the same amount and account, and three people", (len(rows), []), (len({row.request for row in rows}), wrong))
        self.check("no refused payment left anything in the books", [], frappe.db.sql_list("""select g.voucher_no from `tabGL Entry` g
            left join `tabPayment Entry` p on p.name = g.voucher_no and p.docstatus = 1 where g.party in %s and g.voucher_type = 'Payment Entry' and p.name is null""", mine))
        self.check("no draft of a payment is left", [], frappe.get_all("Payment Entry", {"docstatus": 0, "payment_type": "Pay", "party": ["in", self.suppliers]}, pluck="name"))
        self.check("no journal entry paid any of these suppliers", 0, frappe.db.count("GL Entry", {"voucher_type": "Journal Entry", "party": ["in", self.suppliers]}))

def _raw(answer):
    """What the server really said, so that a refusal for another reason does not pass for the right one."""
    try:
        body = answer.json()
    except ValueError:
        return answer.text[:120]
    said = [frappe.utils.strip_html(frappe.parse_json(row).get("message") or "") for row in frappe.parse_json(body.get("_server_messages") or "[]")]
    return f"{body.get('exc_type', '')}: {' '.join(said)[:220]}"


def _outcome(work):
    frappe.db.savepoint("outcome")
    try:
        work()
        return OK
    except REFUSALS:
        return NO
    finally:
        frappe.db.rollback(save_point="outcome")


def _processes(*works):
    """Start each work in its own process and connection. Returns how each ended, and the order of what they noted."""
    fork = multiprocessing.get_context("fork")
    site, start, manager = frappe.local.site, fork.Barrier(len(works)), fork.Manager()
    results, order = manager.dict(), manager.list()
    kept = frappe.local.db

    def child(number, work):
        parent = (kept, kept._conn)  # stays open here: closing it would end the parent's connection
        try:
            frappe.init(site, force=True)
            frappe.connect()
            start.wait(20)
            work(order.append)
            frappe.db.commit()
            results[number] = OK
        except REFUSALS:
            results[number] = NO
        except SameMoment:  # innodb_snapshot_isolation = ON: the second one does not wait and read again, it loses. That is a refusal only if it is undone whole and on record
            undone, since = not frappe.db.sql("select @@in_transaction")[0][0], now_datetime()
            frappe.db.rollback()
            noted = frappe.db.count("EGID Governance Log", {"action": "Refused", "rule": "same_moment", "user": frappe.session.user, "creation": [">=", since]})
            results[number] = NO if undone and noted == 1 else f"lost, undone {undone}, records {noted}"
        except BaseException as error:
            results[number] = f"{type(error).__name__}: {str(error)[:90]}"
        finally:
            os._exit(0 if parent else 1)

    children = [fork.Process(target=child, args=pair) for pair in enumerate(works)]
    for one in children:
        one.start()
    for one in children:
        one.join(60)
    return [results.get(number) for number in range(len(works))], list(order)


def run():
    if not (frappe.conf.allow_tests or frappe.conf.developer_mode):
        frappe.throw("Payment acceptance creates synthetic records and runs on disposable test sites only.")
    frappe.local.conf.throttle_user_limit = 10000
    frappe.set_user("Administrator")
    suite = Payments()
    suite.prepare()
    suite.run_cases()
    suite.over_http()
    suite.two_at_once()
    suite.broken_off()
    suite.invariant()
    print("payment checks", suite.count, "failed", len(suite.failed))
    if suite.failed:
        raise SystemExit("Payment acceptance failed: " + "; ".join(suite.failed))
    return "PASS"
