"""Our own bank accounts: every kind of change, every way around it, and every way to pay with an account that the owner did not approve.

Run with: bench --site <site> execute egid_core.tests.company_bank_acceptance.run    (disposable sites only, the web server must run)
"""
import multiprocessing
import os
import signal
from unittest.mock import patch

import frappe
from frappe.utils import nowdate

from egid_core.api.v1 import company_accounts as banks
from egid_core.api.v1 import supplier_payments as payments
from egid_core.egid_finance.doctype.egid_company_bank_change.egid_company_bank_change import is_iban
from egid_core.master_data import FLAG, needs_release, our_state
from egid_core.tests.payment_acceptance import NO, OK, Payments, _new, _outcome, _processes, _raw
from egid_core.workflow_flags import preserve_workflow_flags

REASONS = (
    "Our own bank accounts change only through", "Money moves only through a bank account of ours", "Approved bank accounts name this bank", "The books of a company are never deleted", "segregation-of-duties",
    "The person who prepared this record", "This record can only change through its approval actions", "This action is not available in the current status", "Only a draft can be deleted",
    "Choose an open bank account of our own company", "Choose a bank account of this company", "Choose a bank ledger of this company", "Choose one of the listed decisions",
    "Another open bank account has this IBAN", "This bank account ", "This IBAN is not correct", "The currency of the ledger is", "The bank account changed after this request",
    "Only an approved bank account", "Nothing changes", "Another change for this bank account is waiting", "A reason is required", "Money leaves our accounts with this entry", "Money leaves our accounts only with", ": reason", ": evidence_reference",
    # ERPNext's own rules, which stop these before ours is asked
    "Company is mandatory for company account", "You can disable this Account instead of deleting it", "Account with existing transaction can not be deleted", "because Account Type is selected", "is missing or disabled", "Please check Multi Currency option")
SAID = ("EGID Company Bank Change", "لتغيير حساب بنكي للشركة")  # each refusal of a guard names the record to use instead. A program with a key is answered in the language of the site


def iban():
    """A made-up Egyptian IBAN with right check digits."""
    number = str(int(frappe.generate_hash(length=20), 16)).zfill(25)[-25:]
    made = f"EG{98 - int(number + '141600') % 97:02d}{number}"
    if not is_iban(made):
        raise AssertionError("the test makes wrong numbers")
    return made


def expect(got, wanted, what):
    if got != wanted:
        raise AssertionError(f"{what}: {got!r}, not {wanted!r}")


class CompanyBanks(Payments):
    def prepare(self):
        super().prepare()
        self.people["Books"] = self._user("Accounts Manager", "Accounts User", "System Manager")  # ERPNext's own widest rights
        ledger = lambda name: _new(doctype="Account", account_name=f"{name} {self.key}", company=self.company, account_type="Bank",
                                   parent_account=frappe.db.get_value("Account", self.cash, "parent_account")).name
        self.before_ledger, self.bare_ledger = ledger("Before"), ledger("Bare")
        with preserve_workflow_flags(FLAG):  # as it was on file before this step existed
            self.before = _new(doctype="Bank Account", account_name="before " + self.key, bank="T Bank", is_company_account=1, company=self.company,
                               account=self.before_ledger, bank_account_no="555").name
        self.second = self.bank_change(new_iban=iban())
        self.closed = self.bank_change()
        self.bank_change("Disable", self.closed)
        frappe.db.commit()

    def check(self, label, wanted, got, why=""):
        """A refusal counts only when it comes from the rule that is tested. A fault of the test's own data would refuse as well."""
        if wanted == got == NO and not any(reason in why for reason in REASONS) and not (why == "PermissionError: " and "written by" in label):
            got = "refused for another reason"
        super().check(label, wanted, got, why)

    # -- small helpers ---------------------------------------------------------------------------
    def row(self, account):
        return frappe.db.get_value("Bank Account", account, "*", as_dict=True)

    def state(self, account):
        return our_state(self.row(account))

    def ledger(self, account):
        return frappe.db.get_value("Bank Account", account, "account")

    def save(self, doctype, name, **values):
        doc = frappe.get_doc(doctype, name)
        doc.update(values)
        return doc.save(ignore_permissions=True)

    def second_person(self, values, role="Reviewer"):
        """Money that leaves needs the owner's release, or another person between our own accounts. Those rules are met here, so that only the account decides."""
        doc = self.make(values)
        if needs_release(doc):
            self.release(doc)
            return doc
        doc = frappe.get_doc(doc.doctype, doc.name)
        doc.flags.ignore_permissions = True
        self.as_person(role, doc.submit)
        return doc

    # -- every way to use one of our accounts ----------------------------------------------------
    def transfer(self, source, target, **more):
        return self.entry(None, payment_type="Internal Transfer", party_type=None, party=None, paid_from=source, paid_to=target, **more)

    def book(self, debit, credit, name=None):
        rows = [{"account": debit, "cost_center": self.center, "debit_in_account_currency": 5}, {"account": credit, "cost_center": self.center, "credit_in_account_currency": 5}]
        for row in rows:
            row["bank_account"] = name if row["account"] == name and name else None
        return {"doctype": "Journal Entry", "voucher_type": "Journal Entry", "company": self.company, "posting_date": nowdate(), "accounts": rows}

    def sale(self, ledger):
        income = frappe.db.get_value("Account", {"company": self.company, "is_group": 0, "root_type": "Income"})
        with patch("egid_core.master_data.guard_customer"):
            customer = _new(doctype="Customer", customer_name="Buyer " + frappe.generate_hash(length=5), customer_group=frappe.db.get_value("Customer Group", {"is_group": 0}),
                            territory=frappe.db.get_value("Territory", {"is_group": 0})).name
        mode = _new(doctype="Mode of Payment", mode_of_payment="M" + frappe.generate_hash(length=6), type="Bank", accounts=[{"company": self.company, "default_account": ledger}]).name
        return {"doctype": "Sales Invoice", "company": self.company, "customer": customer, "posting_date": nowdate(), "is_pos": 1, "due_date": nowdate(),
                "currency": "EGP", "conversion_rate": 1, "price_list_currency": "EGP", "plc_conversion_rate": 1, "selling_price_list": self.prices(), "debit_to": self._account("Receivable"), "cost_center": self.center, "payments": [{"mode_of_payment": mode, "account": ledger, "amount": 5}],
                "items": [{"item_name": "service", "item_code": self.item, "qty": 1, "rate": 5, "uom": self.unit, "conversion_factor": 1, "income_account": income, "cost_center": self.center}]}

    def prices(self):
        return frappe.db.get_value("Price List", {"selling": 1, "currency": "EGP"}) or _new(doctype="Price List", price_list_name="Sale " + self.key, selling=1, currency="EGP").name

    def raw_ledger(self, ledger, out=False):
        from erpnext.accounts.general_ledger import make_gl_entries

        voucher = self.make(self.book(self.cash, self.expense)).name
        row = {"company": self.company, "posting_date": nowdate(), "voucher_type": "Journal Entry", "voucher_no": voucher, "cost_center": self.center, "account_currency": "EGP"}
        into, source = (self.expense, ledger) if out else (ledger, self.expense)
        make_gl_entries([frappe._dict(row, account=into, debit=5, debit_in_account_currency=5, credit=0), frappe._dict(row, account=source, credit=5, credit_in_account_currency=5, debit=0)])

    def ways(self):
        """Each takes the account's ledger and its name."""
        return {
            "transfer out": lambda ledger, name: self.second_person(self.transfer(ledger, self.cash, bank_account=name)),
            "transfer out, only the ledger named": lambda ledger, name: self.second_person(self.transfer(ledger, self.cash)),
            "transfer in": lambda ledger, name: self.second_person(self.transfer(self.cash, ledger)),
            "supplier paid by the server's own entry": lambda ledger, name: self.booking(lambda: self.submit(self.entry(self.mine, paid_from=ledger, bank_account=name))),
            "money received from a supplier": lambda ledger, name: self.second_person(self.entry(None, payment_type="Receive", paid_from=self.payable, paid_to=ledger, bank_account=name)),
            "expense by journal": lambda ledger, name: self.second_person(self.book(self.expense, ledger)),
            "money in by journal": lambda ledger, name: self.second_person(self.book(ledger, self.expense)),
            "sale paid at once": lambda ledger, name: self.submit(self.sale(ledger)),
            "entries written straight to the ledger": lambda ledger, name: self.raw_ledger(ledger),
        }

    def named_ways(self):
        return {
            "payment request": lambda name: self.make(self.request(None, payment_request_type="Inward", company_bank_account=None) | {"bank_account": name, "party_type": None, "party": None}),
            "payment order": lambda name: self.make({**self.order(self.mine), "company_bank_account": name}),
            "supplier payment, asked": lambda name: self.ask(until="Awaiting Review", our_account=name),
            "cash entry that names it": lambda name: self.make(self.transfer(self.cash, self.bank_ledger, bank_account=name)),
        }

    def change_in_database(self, doctype, name, field, value):
        frappe.db.set_value(doctype, name, field, value)
        frappe.clear_document_cache(doctype, name)

    def cases(self):
        yield from self.kinds()
        yield from self.people_cases()
        yield from self.around()
        yield from self.payment_cases()

    # -- each kind of change, with what it leaves ----------------------------------------------------
    def kinds(self):
        yield "new account: closed to payments until the owner agrees, then approved", OK, self.new_account
        for field, value in (("new_bank", "X Bank"), ("new_iban", None), ("new_account_no", "99887"), ("new_branch_code", "7"), ("new_currency", "USD")):
            yield f"change of {field[4:]}: a new account opens, the old one closes with its data", OK, lambda f=field, v=value: self.changed_account(f, v or iban())
        yield "account from before is confirmed as it stands", OK, self.confirmed
        yield "another default account", OK, self.new_default
        yield "disabled and enabled again, each through three people", OK, self.closed_and_opened
        yield "an account that nobody used is deleted", OK, self.deleted
        yield "rejected by the reviewer: nothing changes", OK, lambda: self.rejected("Verification Officer", "Awaiting Review", banks.review_company_bank_change)
        yield "rejected by the owner: nothing changes", OK, lambda: self.rejected("Owner", "Awaiting Owner", banks.decide_company_bank_change)
        yield "old payments, entries and the old account keep every value after a change", OK, self.history
        yield "a payment from before is cancelled after its account closed", OK, self.cancelled_later
        yield "old and new data, the people, the times, the reason, the notices and the log", OK, self.recorded
        yield "delete an account that was used", NO, lambda: [self.ways()["transfer in"](self.ledger(self.second), None), self.bank_change("Delete", self.second)]
        yield "delete an account that a request names", NO, lambda: [self.ask(until="Draft", our_account=self.second), self.bank_change("Delete", self.second)]
        yield "change that changes nothing", NO, lambda: self.bank_change("Change Account", self.second, new_bank="T Bank", new_iban=self.row(self.second).iban, new_account_no=self.row(self.second).bank_account_no)
        yield "confirm an account that is approved", NO, lambda: self.bank_change("Confirm Account", self.second)
        yield "make an unapproved account the default one", NO, lambda: self.bank_change("Make Default", self.before)
        yield "disable an account that is closed", NO, lambda: self.bank_change("Disable", self.closed)
        yield "enable an account that is open", NO, lambda: self.bank_change("Enable Again", self.second)
        yield "enable an old account while its IBAN is open elsewhere", NO, self.opened_twice
        yield "wrong check digit in the IBAN", NO, lambda: self.bank_change(new_iban="EG990019000500000000263180002")
        yield "IBAN of another open account", NO, lambda: self.bank_change(new_iban=self.row(self.second).iban)
        yield "a supplier's IBAN as our own", NO, lambda: self.bank_change(new_iban=self.row(self.mine).iban)
        yield "a supplier's account as the subject", NO, lambda: self.bank_change("Disable", self.mine)
        yield "ledger that another bank account uses", NO, lambda: self.bank_change(use_ledger=self.bank_ledger)
        yield "ledger that is not a bank's", NO, lambda: self.bank_change(use_ledger=self.cash)
        yield "ledger in another currency", NO, lambda: self.bank_change(use_ledger=self.bare_ledger, new_currency="USD")
        yield "no reason", NO, lambda: self.bank_change(reason=None)
        yield "no evidence", NO, lambda: self.bank_change(evidence_reference=None)
        yield "a second request for an account while the first one waits", NO, lambda: [self.bank_change("Disable", self.second, until="Awaiting Owner"), self.bank_change("Make Default", self.second)]
        yield "the account changed while the request waited", NO, lambda: self.decided_after(lambda: self.change_in_database("Bank Account", self.second, "branch_code", "changed"))

    def new_account(self):
        name = self.bank_change(until="Awaiting Owner", use_ledger=self.bare_ledger)
        expect(frappe.db.exists("Bank Account", {"account": self.bare_ledger}), None, "an account exists before the owner agreed")
        expect(_outcome(lambda: self.ways()["transfer in"](self.bare_ledger, None)), NO, "its ledger before the owner agreed")
        self.move_bank_change(name)
        account = frappe.db.get_value(banks.CHANGE, name, "applied_account")
        expect((self.state(account), self.ledger(account)), ("Approved", self.bare_ledger), "the new account")
        self.ways()["transfer in"](self.bare_ledger, None)

    def changed_account(self, field, value):
        old = self.row(self.second)
        name = self.bank_change("Change Account", self.second, until="Awaiting Owner", **{
            "new_bank": old.bank, "new_iban": old.iban, "new_account_no": old.bank_account_no, "new_branch_code": old.branch_code, field: value})
        expect((self.state(self.second), self.row(self.second)), ("Approved", old), "the account while the change waits")
        self.move_bank_change(name)
        new, now = frappe.db.get_value(banks.CHANGE, name, "applied_account"), self.row(self.second)
        expect({key for key in old if old[key] != now[key]} - {"modified", "modified_by"}, {"disabled"}, "what changed on the old account")
        expect((self.state(self.second), self.state(new)), ("Closed", "Approved"), "the two states")
        expect(self.ledger(new) != old.account, True, "a ledger of its own")
        saved = frappe.db.get_value("Account", self.ledger(new), "account_currency") if field == "new_currency" else self.row(new)[{"new_account_no": "bank_account_no"}.get(field, field[4:])]
        expect(saved, value, "the new data")
        if field != "new_currency":
            self.ways()["transfer in"](self.ledger(new), None)
        expect(_outcome(lambda: self.ways()["transfer in"](old.account, None)), NO, "money into the old account")

    def confirmed(self):
        old = self.row(self.before)
        expect(self.bank_change("Confirm Account", self.before), self.before, "the same account")
        expect((self.row(self.before), self.state(self.before)), (old, "Approved"), "the account")
        self.ways()["transfer in"](self.before_ledger, None)

    def new_default(self):
        for account in (self.second, self.ours):
            self.bank_change("Make Default", account)
            expect(frappe.get_all("Bank Account", {"company": self.company, "is_company_account": 1, "is_default": 1}, pluck="name"), [account], "default accounts")
            expect((self.state(self.second), self.state(self.ours)), ("Approved", "Approved"), "both stay approved")
        expect(frappe.db.get_value(banks.CHANGE, {"change_type": "Make Default", "bank_account": self.ours}, "old_default_account"), self.second, "the default account before")
        self.bank_change("Disable", self.ours)
        expect(self.row(self.ours).is_default, 0, "a closed default account")

    def closed_and_opened(self):
        self.bank_change("Disable", self.second)
        expect((self.state(self.second), _outcome(lambda: self.ways()["transfer in"](self.ledger(self.second), None))), ("Closed", NO), "disabled")
        name = self.bank_change("Enable Again", self.second, until="Awaiting Owner")
        expect(self.state(self.second), "Closed", "while the request waits")
        self.move_bank_change(name)
        expect(self.state(self.second), "Approved", "enabled again")
        self.ways()["transfer in"](self.ledger(self.second), None)

    def deleted(self):
        name = self.bank_change("Delete", self.second, until="Awaiting Owner")
        expect(bool(self.row(self.second)), True, "the account while the request waits")
        self.move_bank_change(name)
        expect((self.row(self.second), frappe.db.get_value(banks.CHANGE, name, "old_account")), (None, self.second), "the account and its trace")

    def opened_twice(self):
        old = self.row(self.second)
        self.bank_change("Change Account", self.second, new_iban=old.iban, new_branch_code="9")
        self.bank_change("Enable Again", self.second)

    def rejected(self, role, status, step):
        old = self.row(self.second)
        for kind, more in (("Change Account", {}), ("Disable", {}), ("Delete", {}), ("Make Default", {})):
            name = self.bank_change(kind, self.second, until=status, **more)
            self.as_person(role, step, name, "Rejected", "Not proven")
            expect((frappe.db.get_value(banks.CHANGE, name, "status"), self.row(self.second), self.state(self.second)), ("Rejected", old, "Approved"), kind)
            expect(_outcome(lambda one=name: self.as_person("Owner", banks.decide_company_bank_change, one, "Approved", "x")), NO, "approving it afterwards")

    def books(self):
        return [frappe.db.sql(f"select * from `tab{table}` order by name") for table in ("GL Entry", "Payment Ledger Entry", "Payment Entry", "Journal Entry", "EGID Supplier Payment", "Account Closing Balance")]

    def history(self):
        self.ask(until="Paid")
        self.ways()["expense by journal"](self.bank_ledger, None)
        old, before = self.row(self.ours), self.books()
        new = self.bank_change("Change Account", self.ours, new_iban=iban())
        for account in (new, self.second):
            self.bank_change("Disable", account)
        expect(self.books() == before, True, "the books are the same, value by value")
        now = self.row(self.ours)
        expect({key for key in old if old[key] != now[key]} - {"modified", "modified_by", "is_default"}, {"disabled"}, "what changed on the old account")

    def cancelled_later(self):
        doc = self.ways()["transfer in"](self.bank_ledger, None)
        self.bank_change("Disable", self.ours)
        doc = frappe.get_doc(doc.doctype, doc.name)
        doc.flags.ignore_permissions = True
        doc.cancel()

    def recorded(self):
        old = self.row(self.second)
        frappe.db.delete("Notification Log", {"document_type": banks.CHANGE})
        name = self.bank_change("Change Account", self.second, until="Draft", new_iban=iban())
        told = lambda role: frappe.db.count("Notification Log", {"document_type": banks.CHANGE, "document_name": name, "for_user": self.people[role]})
        seen = []
        for status in ("Awaiting Review", "Awaiting Owner", "Applied"):
            with patch.object(frappe, "in_test", True):  # notices follow a commit, and every case here is rolled back
                self.move_bank_change(name, status)
            seen.append(tuple(told(role) for role in ("Finance Officer", "Verification Officer", "Owner")))
        expect([seen[0][1] > 0, seen[1][2] > 0, seen[2][0] > seen[1][0], seen[2][1] > seen[1][1]], [True] * 4, f"who was told {seen}")
        doc = frappe.get_doc(banks.CHANGE, name)
        expect((doc.old_account, doc.old_bank, doc.old_iban, doc.old_account_no or None, doc.old_ledger, doc.old_currency), (old.name, old.bank, old.iban, old.bank_account_no or None, old.account, "EGP"), "old data")
        new = self.row(doc.applied_account)
        expect((doc.new_bank, doc.new_iban, doc.new_account_no, doc.new_ledger), (new.bank, new.iban, new.bank_account_no, new.account), "new data")
        expect((doc.submitted_by, doc.reviewed_by, doc.decided_by), tuple(self.people[role] for role in ("Finance Officer", "Verification Officer", "Owner")), "people")
        expect((doc.submitted_on < doc.reviewed_on < doc.decided_on, bool(doc.reason and doc.review_note and doc.decision_note)), (True, True), "times and reasons")
        log = frappe.db.count("EGID Governance Log", {"record_type": banks.CHANGE, "record_name": name})
        expect(log >= 4, True, f"lines in the log ({log})")

    def decided_after(self, change):
        name = self.bank_change("Disable", self.second, until="Awaiting Owner")
        change()
        self.move_bank_change(name)

    # -- who may do what ------------------------------------------------------------------------------
    def people_cases(self):
        steps = {"submit": ("Draft", banks.submit_company_bank_change, (), ("Finance Officer", "Reviewer")),
                 "review": ("Awaiting Review", banks.review_company_bank_change, ("Approved", "x"), ("Verification Officer",)),
                 "decide": ("Awaiting Owner", banks.decide_company_bank_change, ("Approved", "x"), ("Owner",))}
        for step, (before, method, args, may) in steps.items():
            for role in [role for role in self.people if role != "Accountant"]:
                yield f"step {step} by {role}", OK if role in may else NO, lambda b=before, m=method, a=args, r=role: self.as_person(r, m, self.bank_change(until=b), *a)
            for wrong in {"Draft", "Awaiting Review", "Awaiting Owner", "Applied"} - {before}:
                yield f"step {step} while it is {wrong}", NO, lambda w=wrong, m=method, a=args, r=may[0]: self.as_person(r, m, self.at_status(w), *a)
        for step, who, fields in (("review", "Verification Officer", ("owner", "submitted_by")), ("decide", "Owner", ("owner", "submitted_by", "reviewed_by"))):
            before, method, args, _may = steps[step]
            for field in fields:
                yield f"step {step} by the person in {field}", NO, lambda b=before, m=method, a=args, w=who, f=field: self.own_request(b, m, a, w, f)
        yield "no note with the review", NO, lambda: self.as_person("Verification Officer", banks.review_company_bank_change, self.bank_change(until="Awaiting Review"), "Approved", " ")
        yield "no note with the decision", NO, lambda: self.as_person("Owner", banks.decide_company_bank_change, self.bank_change(until="Awaiting Owner"), "Approved", "")
        yield "an answer that is not on the list", NO, lambda: self.as_person("Owner", banks.decide_company_bank_change, self.bank_change(until="Awaiting Owner"), "Applied", "x")
        for role in ("Verification Officer", "Owner", "Project Manager", "Brokerage Officer", "Read Only Auditor", "Books"):
            yield f"request written by {role}", NO, lambda r=role: self.as_person(r, lambda: frappe.get_doc(self.draft()).insert())
        yield "request that brings its own status and approver", NO, lambda: self.as_person("Owner", banks.decide_company_bank_change, self.as_person("Finance Officer", lambda: frappe.get_doc({
            **self.draft(), "status": "Awaiting Owner", "submitted_by": self.people["Finance Officer"], "reviewed_by": self.people["Verification Officer"]}).insert().name), "Approved", "x")
        for field, value in (("new_iban", iban()), ("status", "Applied"), ("reviewed_by", "Administrator"), ("reason", "other")):
            yield f"waiting request, {field} edited", NO, lambda f=field, v=value: self.edit_waiting(f, v)
        yield "waiting request deleted", NO, lambda: self.as_person("Finance Officer", frappe.delete_doc, banks.CHANGE, self.bank_change(until="Awaiting Owner"))
        yield "applied request deleted", NO, lambda: self.as_person("Finance Officer", frappe.delete_doc, banks.CHANGE, self.at_status("Applied"))

    def draft(self, **more):
        return {"doctype": banks.CHANGE, "company": self.company, "change_type": "New Account", "reason": "x", "evidence_reference": "x", "new_bank": "T Bank", "new_account_name": "Ours",
                "new_account_no": frappe.generate_hash(length=12), "new_currency": "EGP", **more}

    def at_status(self, status):
        if status != "Applied":
            return self.bank_change(until=status)
        return frappe.db.get_value(banks.CHANGE, {"applied_account": self.bank_change()}, "name")

    def own_request(self, before, method, args, who, field):
        name = self.bank_change(until=before)
        frappe.db.set_value(banks.CHANGE, name, field, self.people[who])
        frappe.clear_document_cache(banks.CHANGE, name)
        self.as_person(who, method, name, *args)

    def edit_waiting(self, field, value):
        doc = frappe.get_doc(banks.CHANGE, self.bank_change(until="Awaiting Owner"))
        doc.set(field, value)
        self.as_person("Finance Officer", doc.save)

    # -- ways around it, with every ERPNext right and without its permission checks ----------------------
    def around(self):
        from frappe import client

        account = {"doctype": "Bank Account", "account_name": "x " + self.key, "bank": "T Bank", "is_company_account": 1, "company": self.company, "account": self.bare_ledger}
        for field, value in (("account_name", "x"), ("bank", "X Bank"), ("iban", iban()), ("bank_account_no", "1"), ("branch_code", "1"), ("account", self.bare_ledger), ("is_default", 1), ("disabled", 1),
                             ("is_company_account", 0), ("company", None), ("party_type", "Supplier")):
            yield f"form: {field} of our account", NO, lambda f=field, v=value: self.save("Bank Account", self.second, **{f: v})
        yield "form: a closed account opened again", NO, lambda: self.save("Bank Account", self.closed, disabled=0)
        yield "form: a new account of ours", NO, lambda: _new(**account)
        yield "form: somebody's account made ours", NO, lambda: self.save("Bank Account", self.loose, is_company_account=1, company=self.company, account=self.bare_ledger)
        yield "form: a supplier's account made ours", NO, lambda: self.save("Bank Account", self.mine, is_company_account=1, company=self.company, account=self.bare_ledger)
        yield "form: deleted", NO, lambda: frappe.delete_doc("Bank Account", self.second, ignore_permissions=True, force=True)
        yield "form: renamed", NO, lambda: frappe.rename_doc("Bank Account", self.second, "Other " + self.key, force=True)
        yield "form: joined with another account", NO, lambda: frappe.rename_doc("Bank Account", self.loose, self.second, merge=True, force=True)
        yield "form: joined into another account", NO, lambda: frappe.rename_doc("Bank Account", self.second, self.loose, merge=True, force=True)
        yield "form: an ordinary field that says nothing about the account", OK, lambda: self.save("Bank Account", self.second, integration_id="demo")
        yield "client: insert", NO, lambda: client.insert(dict(account))
        yield "client: insert with the server's mark", NO, lambda: client.insert({**account, FLAG: 1, "flags": {FLAG: 1, "ignore_validate": 1}})
        yield "client: one value", NO, lambda: client.set_value("Bank Account", self.second, "iban", iban())
        yield "client: save", NO, lambda: client.save({**frappe.get_doc("Bank Account", self.second).as_dict(), "iban": iban()})
        yield "client: many at once", NO, lambda: self.bulk(client)
        yield "client: delete", NO, lambda: client.delete("Bank Account", self.second)
        yield "file import: a new account of ours", NO, lambda: self.import_row(account, "Insert New Records")
        yield "file import: a new number for our account", NO, lambda: self.import_row({"doctype": "Bank Account", "name": self.second, "iban": iban()}, "Update Existing Records")
        yield "ERPNext's bank connection adds an account", NO, self.connected
        yield "ERPNext's wipe of all records of a company", NO, self.wiped
        yield "two companies joined", NO, self.companies_joined
        yield "the chart of accounts imported again over ours", NO, self.chart_again
        yield "bank renamed", NO, lambda: frappe.rename_doc("Bank", "T Bank", "Other Bank " + self.key, force=True)
        yield "bank joined with another bank", NO, lambda: frappe.rename_doc("Bank", "T Bank", "X Bank", merge=True, force=True)
        for field, value in (("account_currency", "USD"), ("account_type", "Cash"), ("is_group", 1)):
            yield f"ledger: its {field}", NO, lambda f=field, v=value: self.save("Account", self.ledger(self.second), **{f: v})
        yield "ledger joined with another ledger", NO, lambda: frappe.rename_doc("Account", self.bare_ledger, self.ledger(self.second), merge=True, force=True)
        yield "ledger of ours joined into another ledger", NO, lambda: frappe.rename_doc("Account", self.ledger(self.second), self.bare_ledger, merge=True, force=True)
        yield "ledger renamed: the approval follows it", OK, self.renamed_ledger

    def bulk(self, client):
        answer = client.bulk_update(frappe.as_json([{"doctype": "Bank Account", "docname": self.second, "iban": iban()}]))
        if answer.get("failed_docs"):
            raise frappe.PermissionError(answer["failed_docs"][0]["exc"].strip().splitlines()[-1].split(": ", 1)[-1])

    def import_row(self, values, kind):
        from frappe.core.doctype.data_import.importer import Importer

        values = dict(values)
        importer = Importer.__new__(Importer)
        importer.doctype, importer._uses_tree_aliases = values.pop("doctype"), False
        importer.data_import = frappe._dict(submit_after_import=0, mute_emails=1, import_type=kind)
        return importer.insert_record(frappe._dict(values)) if kind.startswith("Insert") else importer.update_record(frappe._dict(values))

    def connected(self):
        from erpnext.erpnext_integrations.doctype.plaid_settings import plaid_settings

        with patch.object(frappe, "log_error", lambda *args, **more: (_ for _ in ()).throw(frappe.PermissionError(str(frappe.get_traceback()).strip().splitlines()[-1].split(": ", 1)[-1]))):
            plaid_settings.add_bank_accounts(frappe.as_json({"accounts": [{"id": "x", "name": "Plaid " + self.key, "type": "depository", "subtype": "checking", "mask": "0000"}], "institution": {"name": "T Bank"}}), frappe.as_json({"bank_name": "T Bank"}), self.company)

    def wiped(self):
        from erpnext.setup.doctype.company.company import create_transaction_deletion_request

        self.as_person("Books", create_transaction_deletion_request, self.company)

    def companies_joined(self):
        with patch("erpnext.setup.doctype.company.company.Company.on_update"):
            other = _new(doctype="Company", company_name="Other " + self.key, abbr=self.key, default_currency="EGP", country="Egypt").name
        frappe.rename_doc("Company", self.company, other, merge=True, force=True)

    def chart_again(self):
        from erpnext.accounts.doctype.chart_of_accounts_importer.chart_of_accounts_importer import unset_existing_data

        self.as_person("Books", unset_existing_data, self.company)

    def renamed_ledger(self):
        new = frappe.rename_doc("Account", self.ledger(self.second), "Renamed " + self.key, force=True)
        expect((self.ledger(self.second), self.state(self.second)), (new, "Approved"), "after a new name")
        self.ways()["transfer in"](new, None)

    # -- payments with an account that is not approved --------------------------------------------------
    def payment_cases(self):
        subjects = {"approved": (OK, self.second), "never approved": (NO, self.before), "closed": (NO, self.closed)}
        for title, way in self.ways().items():
            for kind, (wanted, name) in subjects.items():
                yield f"{title}, account {kind}", wanted, lambda w=way, n=name: w(self.ledger(n), n)
            yield f"{title}, bank ledger without a bank account", NO, lambda w=way: w(self.bare_ledger, None)
        for kind, name in (("approved", self.second), ("never approved", self.before), ("closed", self.closed)):
            yield f"money out, written straight to the ledger under a journal that does not name it, account {kind}", NO, lambda n=name: self.raw_ledger(self.ledger(n), out=True)
        for title, way in self.named_ways().items():
            for kind, (wanted, name) in subjects.items():
                yield f"{title}, account {kind}", wanted, lambda w=way, n=name: w(n)
        yield "supplier payment, whole way, account approved", OK, lambda: self.ask(until="Paid", our_account=self.second)
        for field, value in (("bank", "X Bank"), ("iban", iban()), ("bank_account_no", "123"), ("branch_code", "1"), ("account", self.bare_ledger), ("company", "Other"), ("disabled", 1), ("is_company_account", 0)):
            yield f"{field} changed in the database, then used", NO, lambda f=field, v=value: self.used_after(lambda: self.change_in_database("Bank Account", self.second, f, v))
        yield "currency of the ledger changed in the database, then used", NO, lambda: self.used_after(lambda: self.change_in_database("Account", self.ledger(self.second), "account_currency", "USD"))
        yield "opened again in the database, then used", NO, lambda: [self.change_in_database("Bank Account", self.closed, "disabled", 0), self.ways()["transfer in"](self.ledger(self.closed), None)]
        for kind in ("Disable", "Change Account"):
            yield f"approved supplier payment, then {kind}, then paid", NO, lambda k=kind: self.paid_after(k)
            yield f"entry saved, then {kind}, then submitted", NO, lambda k=kind: self.submitted_after(k)
        yield "closed account emptied into an approved one", OK, lambda: self.emptied(self.closed, self.second)
        yield "closed account emptied by journal into an approved one", OK, lambda: self.second_person(self.book(self.ledger(self.second), self.ledger(self.closed)))
        yield "closed account emptied by its writer alone", NO, lambda: self.submit(self.transfer(self.ledger(self.closed), self.ledger(self.second)))
        yield "closed account emptied into one that was never approved", NO, lambda: self.emptied(self.closed, self.before)
        yield "approved account emptied into a closed one", NO, lambda: self.emptied(self.second, self.closed)
        yield "account that was never approved emptied into an approved one", NO, lambda: self.emptied(self.before, self.second)

    def emptied(self, source, target):
        self.second_person(self.transfer(self.ledger(source), self.ledger(target)))

    def used_after(self, change):
        ledger = self.ledger(self.second)
        change()
        self.second_person({"doctype": "Journal Entry", **self.book(self.expense, ledger)})

    def paid_after(self, kind):
        name = self.ask(our_account=self.second)
        self.bank_change(kind, self.second)
        self.pay(name)

    def submitted_after(self, kind):
        doc = self.make(self.transfer(self.cash, self.ledger(self.second)))
        self.bank_change(kind, self.second)
        frappe.get_doc(doc.doctype, doc.name).submit()

    # -- over HTTP -----------------------------------------------------------------------------------------
    READ_WITH_A_PASSWORD = ("Verification Officer",)  # the check reads the bank data

    def _channel(self, channel, actors):
        method = lambda role, step, **more: actors[role].call(f"egid_core.api.v1.company_accounts.{step}", **more)
        said = lambda label, answer: self.check(f"HTTP {label}, refused by the guard", (403, True), (answer.status_code, any(text in _raw(answer) for text in SAID)), _raw(answer))
        names = {}
        for role, actor in actors.items():
            answer = actor.record(banks.CHANGE, verb="POST", json=self.draft())
            finance = role in self.finance()
            self._said(f"{channel}, {role} writes a request", 200 if finance and channel != "key" else 403, answer)
            if finance and channel == "key":  # and in a session with the password it goes
                answer = self.signed_in[role].record(banks.CHANGE, verb="POST", json=self.draft())
                self._said(f"{role} writes it in a session with the password", 200, answer)
            names[role] = answer.json()["data"]["name"] if answer.ok else None
            for verb, name, more in (("POST", None, {"account_name": "x " + self.key, "bank": "T Bank", "is_company_account": 1, "company": self.company, "account": self.bare_ledger}),
                                     ("PUT", self.second, {"iban": iban()}), ("DELETE", self.second, {})):
                answer = actor.record("Bank Account", name or "", verb, json=more)
                if role == "Books" and channel != "key" or (role == "Accountant" and answer.status_code == 403 and any(text in _raw(answer) for text in SAID)):
                    said(f"{channel}, {role} {verb} on the account itself", answer)
                else:
                    self._said(f"{channel}, {role} {verb} on the account itself", 403, answer)
        if "Books" in actors:
            by_guard = (lambda label, answer: self._said(label, 403, answer)) if channel == "key" else said  # with a key the role reads nothing, so Frappe says no first
            by_guard(f"{channel}, Books sets one value", actors["Books"].call("frappe.client.set_value", doctype="Bank Account", name=self.second, fieldname="disabled", value=1))
            said(f"{channel}, Books renames it", actors["Books"].call("frappe.client.rename_doc", doctype="Bank Account", old_name=self.second, new_name="Z " + self.key))
            answer = actors["Books"].call("erpnext.accounts.doctype.account.account.merge_account", old=self.bare_ledger, new=self.ledger(self.second))
            self.check(f"HTTP {channel}, Books joins two ledgers", True, not answer.ok, f"{answer.status_code} {_raw(answer)}")
        name = names["Finance Officer"]
        for step, right, more in (("submit_company_bank_change", "Finance Officer", {}), ("review_company_bank_change", "Verification Officer", {"decision": "Approved", "note": "x"}),
                                  ("decide_company_bank_change", "Owner", {"decision": "Approved", "note": "x"})):
            for role in actors:
                if role not in (right, "Accountant") and not (step.startswith("submit") and role == "Reviewer"):
                    self._said(f"{channel}, {role} tries to {step.split('_')[0]}", 403, method(role, step, name=name, **more))
            self._said(f"{channel}, a GET for {step.split('_')[0]}", 403, actors[right].call(f"egid_core.api.v1.company_accounts.{step}", "GET", name=name, **more))
            actors = self._by_password(channel, actors, right, lambda: method(right, step, name=name, **more))
            self._said(f"{channel}, {right} may {step.split('_')[0]}", 200, method(right, step, name=name, **more))
            if step.startswith("submit"):
                self._said(f"{channel}, waiting request edited", 403, actors["Finance Officer"].record(banks.CHANGE, name, "PUT", json={"new_account_no": "1"}))
        frappe.db.rollback()
        account = frappe.db.get_value(banks.CHANGE, name, "applied_account")
        self.check(f"HTTP {channel}, the account is open and approved after three people", "Approved", account and self.state(account))
        for role in actors:
            answer = actors[role].call("egid_core.api.v1.company_accounts.free_ledgers", "GET", company=self.company)
            self._said(f"{channel}, {role} asks for free ledgers", 200 if role in self.finance() and (channel != "key" or actors[role] is self.signed_in[role]) else 403, answer)
            if role not in ("Finance Officer", "Reviewer", "Accountant", "Verification Officer", "Owner", "Read Only Auditor"):
                self._said(f"{channel}, {role} reads the request", 403, actors[role].record(banks.CHANGE, name))

    def _stopped_key(self, keys):
        name = self.bank_change(until="Awaiting Owner")
        frappe.db.commit()
        frappe.db.set_value("User", self.people["Owner"], "enabled", 0)
        frappe.db.commit()
        self._said("key, the owner's account was stopped: it approves nothing", 401, keys["Owner"].call("egid_core.api.v1.company_accounts.decide_company_bank_change", name=name, decision="Approved", note="x"))
        frappe.db.set_value("User", self.people["Owner"], "enabled", 1)
        frappe.db.commit()
        self.check("HTTP key, the request still waits", ("Awaiting Owner", None), frappe.db.get_value(banks.CHANGE, name, ["status", "applied_account"]))

    # -- two processes ---------------------------------------------------------------------------------------
    def two_at_once(self):
        one = lambda until="Awaiting Owner", **more: self.bank_change(until=until, **more)
        name = one()
        frappe.db.commit()
        results, _order = _processes(*[lambda note: self.move_bank_change(name) and None] * 2)
        frappe.db.rollback()
        self.check("one change decided twice at the same moment opens one account", 1, frappe.db.count("Bank Account", {"name": ["like", f"%{name}%"]}), results)

        account = self.bank_change()
        pair = [one("Draft", kind=kind, account=account) for kind in ("Disable", "Make Default")]
        frappe.db.commit()
        results, _order = _processes(*[lambda note, n=n: self.move_bank_change(n, "Awaiting Review") for n in pair])
        frappe.db.rollback()
        self.check("two changes of one account sent at the same moment: one waits, one is refused", [NO, OK], sorted(results, reverse=True))

        number = iban()
        pair = [one("Draft", new_iban=number) for _time in range(2)]
        frappe.db.commit()
        results, _order = _processes(*[lambda note, n=n: self.move_bank_change(n, "Awaiting Review") for n in pair])
        frappe.db.rollback()
        self.check("the same IBAN asked twice at the same moment: one waits, one is refused", [NO, OK], sorted(results, reverse=True))

        both = [self.bank_change(), self.bank_change()]
        pair = [one(kind="Make Default", account=each) for each in both]
        frappe.db.commit()
        results, _order = _processes(*[lambda note, n=n: self.move_bank_change(n) and None for n in pair])
        frappe.db.rollback()
        defaults = frappe.get_all("Bank Account", {"company": self.company, "is_company_account": 1, "is_default": 1, "disabled": 0}, pluck="name")
        self.check("two default accounts at the same moment: one default is left", (1, [NO, OK]), (len(defaults), sorted(results, reverse=True)))

        for kind, before, later in (("Disable", OK, "Closed"), ("Change Account", OK, "Closed"), ("Delete", NO, "Approved")):
            self.against_payment(kind, before, later)

    def against_payment(self, kind, change_after_payment, state_after_payment):
        """The change and a supplier payment from the same account, in both orders. Whoever comes second waits and sees what the first one stored."""
        def scene():
            account = self.bank_change()
            payment = None if kind == "Delete" else self.ask(our_account=account)
            change = self.bank_change(kind, account, until="Awaiting Owner")
            frappe.db.commit()
            return account, payment, change

        def pays(account, payment):
            return self.pay(payment) if payment else self.ways()["transfer in"](self.ledger(account), None)

        for first in ("change", "payment"):
            account, payment, change = scene()
            ledger = self.ledger(account)
            ready = multiprocessing.get_context("fork").Event()
            works = {"change": lambda: self.move_bank_change(change), "payment": lambda a=account, p=payment: pays(a, p)}
            second = "payment" if first == "change" else "change"

            def leads(note, first=first, works=works, ready=ready):
                works[first]()
                note("first: made, not stored yet")
                ready.set()
                frappe.db.sql("select sleep(2)")
                note("first: is stored now")

            def follows(note, second=second, works=works, ready=ready, account=account):
                self.state(account)  # it has already read the account as it was
                ready.wait(30)
                note("second: asks")
                try:
                    works[second]()
                finally:
                    note("second: has its answer")

            results, order = _processes(leads, follows)
            frappe.db.rollback()
            left = frappe.db.count("GL Entry", {"account": ledger, "is_cancelled": 0})
            self.check(f"{kind}, {first} first: the other waits for it", ["first: made, not stored yet", "second: asks", "first: is stored now", "second: has its answer"], order)
            if first == "change":
                self.check(f"{kind}, change first: the payment is refused and leaves nothing", ([OK, NO], 0), (results, left))
            else:
                self.check(f"{kind}, payment first: it is booked, and then the change", ([OK, change_after_payment], 1, state_after_payment), (results, left, self.state(account)))

    def broken_off(self):
        """The process dies, or something fails, after the account was written and before the decision is stored."""
        name = self.bank_change("Change Account", self.second, until="Awaiting Owner", new_iban=iban())
        frappe.db.commit()
        old, apply = self.row(self.second), banks._apply

        def breaks(how):
            def fails(doc):
                apply(doc)
                if how == "killed":
                    os.kill(os.getpid(), signal.SIGKILL)
                frappe.throw("Synthetic failure")

            with patch.object(banks, "_apply", fails):
                self.move_bank_change(name)

        for how, ending in (("failed", NO), ("killed", None)):
            results, _order = _processes(lambda note, how=how: breaks(how))
            frappe.db.rollback()
            self.check(f"{how} in the middle: nothing is left", ([ending], "Awaiting Owner", old, 0), (results, frappe.db.get_value(banks.CHANGE, name, "status"), self.row(self.second), frappe.db.count("Bank Account", {"name": ["like", f"%{name}%"]})))
        results, _order = _processes(lambda note: self.move_bank_change(name) and None)
        frappe.db.rollback()
        self.check("tried again: applied once", ([OK], "Applied", "Closed", 1), (results, frappe.db.get_value(banks.CHANGE, name, "status"), self.state(self.second), frappe.db.count("Bank Account", {"name": ["like", f"%{name}%"]})))

    def invariant(self):
        people = tuple(self.people.values())
        rows = frappe.db.sql("""select g.name, g.creation, c.name as approval from `tabGL Entry` g join `tabAccount` a on a.name = g.account and a.account_type = 'Bank'
            left join `tabEGID Company Bank Change` c on c.status = 'Applied' and c.new_ledger = g.account and c.change_type not in ('Disable', 'Delete') and c.decided_on <= g.creation
            where g.owner in %s group by g.name""", (people,), as_dict=True)
        self.check(f"every stored entry of this run in a bank ledger ({len(rows)}) came after an approval of its account", (True, []), (bool(rows), [row.name for row in rows if not row.approval]))
        applied = frappe.get_all(banks.CHANGE, {"status": "Applied", "owner": ["in", people]}, ["name", "submitted_by", "reviewed_by", "decided_by"], limit=0)
        self.check(f"every applied change ({len(applied)}) has three different people", (True, []), (bool(applied), [row.name for row in applied if len({row.submitted_by, row.reviewed_by, row.decided_by} - {None}) != 3]))
        ours = [row for row in frappe.get_all("Bank Account", {"is_company_account": 1, "company": self.company, "creation": [">=", self.row(self.before).creation]}, "*", limit=0) if row.name != self.before]
        self.check(f"every account of this run ({len(ours)}) says what was approved", [], [row.name for row in ours if our_state(row) not in ("Approved", "Closed")])
        self.check("the account from before is as it was", ("Never Approved", 0), (self.state(self.before), frappe.db.count("GL Entry", {"account": self.before_ledger})))


def run():
    if not (frappe.conf.allow_tests or frappe.conf.developer_mode):
        frappe.throw("This check creates synthetic records and runs on disposable test sites only.")
    frappe.local.conf.throttle_user_limit = 10000
    frappe.set_user("Administrator")
    suite = CompanyBanks()
    suite.prepare()
    suite.run_cases()
    suite.over_http()
    suite.two_at_once()
    suite.broken_off()
    suite.invariant()
    print("company account checks", suite.count, "failed", len(suite.failed))
    if suite.failed:
        raise SystemExit("Company account acceptance failed: " + "; ".join(suite.failed))
    return "PASS"
