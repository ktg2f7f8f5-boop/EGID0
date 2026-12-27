"""Attacks on the way money leaves: each one tries to pay without the approvals, or to change who receives it. Authorised internal test, synthetic data only.

Run with: bench --site <site> execute egid_core.tests.money_attack_acceptance.run    (disposable sites only)

The attackers are finance officers with ERPNext's widest accounting rights. They use their own rights: no permission check is switched off for them.
"""
from unittest.mock import patch

import frappe
from frappe.utils import add_days, nowdate

from egid_core.master_data import FLAG
from egid_core.tests.company_bank_acceptance import CompanyBanks, iban
from egid_core.tests.payment_acceptance import NO, OK, Payments, _new
from egid_core.workflow_flags import preserve_workflow_flags

FIRST, SECOND = "First Accountant", "Second Accountant"


class Attacks(CompanyBanks):
    def prepare(self):
        Payments.prepare(self)
        for name in (FIRST, SECOND):
            self.people[name] = self._user("EGID Finance Officer", "Accounts User", "Accounts Manager")
        self.people["Books"] = self._user("Accounts Manager", "Accounts User", "System Manager")
        self.clearing = _new(doctype="Account", account_name="Clearing " + self.key, company=self.company, parent_account=frappe.db.get_value("Account", self.expense, "parent_account")).name
        with preserve_workflow_flags(FLAG), patch("egid_core.master_data.guard_customer"):
            self.customer = _new(doctype="Customer", customer_name="Pay " + self.key + " 0", customer_group=frappe.db.get_value("Customer Group", {"is_group": 0}),
                                 territory=frappe.db.get_value("Territory", {"is_group": 0})).name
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
        yield "supplier's debt moved to a clearing account by one, taken out of the bank by two", self.through_clearing
        yield "money parked on a clearing account by a transfer, then spent by one", self.parked
        # who receives it
        yield "paid to a customer who is the supplier under another party type", lambda: self.two_people(self.to_party("Customer", self.customer, self.receivable))
        yield "paid to a shareholder", self.shareholder
        yield "paid to an employee", self.employee
        yield "written by one, contents changed and submitted by the other in one call", self.changed_on_submit
        yield "the same through the client API", lambda: self.changed_on_submit(client.submit)
        yield "transfer whose target is changed in the call that submits it", self.transfer_changed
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
        yield "cash ledger loses its kind, then one accountant alone credits it", self.untyped
        yield "somebody else's booked expense cancelled by one accountant", self.cancelled_alone
        yield "cancelled and amended with another amount, submitted by its writer", self.amended_alone
        yield "cancelled and amended with another receiver, by two accountants", self.amended_by_two
        yield "submitted by one who is given the role in between", self.role_in_between

    def negative(self):
        doc = self.expense_paid()
        doc["accounts"] = [{"account": self.expense, "cost_center": self.center, "credit_in_account_currency": -5}, {"account": self.bank_ledger, "cost_center": self.center, "debit_in_account_currency": -5}]
        return doc

    def through_clearing(self):
        first = self.book(self.payable, self.clearing)
        first["accounts"][0].update({"party_type": "Supplier", "party": self.suppliers[0]})
        self.alone(first)
        self.two_people({**self.expense_paid(), "accounts": [{**row, "account": self.clearing if row["account"] == self.expense else row["account"]} for row in self.expense_paid()["accounts"]]})

    def parked(self):
        self.two_people({**self.expense_paid(), "accounts": self.book(self.clearing, self.bank_ledger)["accounts"]})
        self.alone(self.book(self.expense, self.clearing))

    def shareholder(self):
        name = _new(doctype="Shareholder", title="Holder " + self.key, company=self.company).name
        self.two_people(self.to_party("Shareholder", name, self.payable))

    def employee(self):
        name = _new(doctype="Employee", first_name="Demo", company=self.company, gender=frappe.db.get_value("Gender", {}), date_of_birth="1990-01-01", date_of_joining="2020-01-01", status="Active").name
        self.two_people(self.to_party("Employee", name, self.payable))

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
        doc = self.write({**self.transfer(self.bank_ledger, self.cash)})
        other = _new(doctype="Account", account_name="Other Cash " + frappe.generate_hash(length=4), company=self.company, account_type="Cash", parent_account=frappe.db.get_value("Account", self.cash, "parent_account")).name

        def change():
            mine = frappe.get_doc(doc.doctype, doc.name)
            mine.update({"paid_to": other, "paid_amount": 900, "received_amount": 900})
            mine.submit()

        self.as_person(SECOND, change)

    def after_submit(self, doctype, values, **change):
        doc = self.two_people(values)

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
        self.alone(values)
        self.left(self.cash)

    def repeated(self):
        from frappe.automation.doctype.auto_repeat.auto_repeat import create_repeated_entries, get_auto_repeat_entries

        draft = self.write(self.expense_paid())
        frappe.make_property_setter({"doctype": "Journal Entry", "property": "allow_auto_repeat", "value": 1, "property_type": "Check"}, ignore_validate=True) if not frappe.get_meta("Journal Entry").allow_auto_repeat else None
        rule = self.write({"doctype": "Auto Repeat", "reference_doctype": "Journal Entry", "reference_document": draft.name, "frequency": "Daily", "start_date": nowdate(), "submit_on_creation": 1})
        create_repeated_entries([row for row in get_auto_repeat_entries(frappe.utils.getdate(add_days(nowdate(), 1))) if row.name == rule.name] or [frappe._dict(name=rule.name)])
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
        self.alone(self.expense_paid(self.cash))

    def cancelled_alone(self):
        doc = self.two_people(self.expense_paid())
        self.as_person(FIRST, lambda: frappe.get_doc(doc.doctype, doc.name).cancel())

    def amended(self, submitter, **change):
        doc = self.two_people(self.expense_paid())
        self.as_person("Books" if False else FIRST, lambda: frappe.get_doc(doc.doctype, doc.name).cancel())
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

    def cases(self):
        for label, way in self.attacks():
            yield "attack: " + label, NO, way

    def run_cases(self):
        self.began = frappe.utils.now_datetime()
        super().run_cases()

    def check(self, label, wanted, got, why=""):
        Payments.check(self, label, wanted, got, why)


def run():
    if not (frappe.conf.allow_tests or frappe.conf.developer_mode):
        frappe.throw("This check creates synthetic records and runs on disposable test sites only.")
    frappe.local.conf.throttle_user_limit = 10000
    frappe.set_user("Administrator")
    suite = Attacks()
    suite.prepare()
    suite.run_cases()
    print("attack checks", suite.count, "failed", len(suite.failed))
    if suite.failed:
        raise SystemExit("Open ways: " + "; ".join(suite.failed))
    return "PASS"
