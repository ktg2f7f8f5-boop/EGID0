"""Every way to pay a supplier, with real ERPNext documents of a synthetic company, over HTTP too, and with two processes at once.

Run with: bench --site <site> execute egid_core.tests.payment_acceptance.run    (disposable sites only, the web server must run)
"""
import multiprocessing
import os
import signal
from unittest.mock import patch

import frappe
from frappe.utils import add_days, now_datetime, nowdate

from egid_core.api.v1 import master_data as api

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
        year = nowdate()[:4]
        if not frappe.db.exists("Fiscal Year", {"year_start_date": ["<=", nowdate()], "year_end_date": [">=", nowdate()]}):
            _new(doctype="Fiscal Year", year=year, year_start_date=f"{year}-01-01", year_end_date=f"{year}-12-31")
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
        self.people = {role: self._user("EGID " + role) for role in ("Finance Officer", "Verification Officer", "Owner")}
        self.people["Accountant"] = self._user("EGID Finance Officer", "Accounts User")  # either role alone cannot record a payment
        self.suppliers = [self._supplier(number) for number in range(3)]
        self.mine, self.theirs = (self.approve(self.change(supplier)) for supplier in self.suppliers[:2])
        with api.preserve_workflow_flags(api.FLAG):  # as it was on file before the guards: nobody approved it
            self.old = _new(doctype="Bank Account", account_name="old " + self.key, bank="T Bank", party_type="Supplier", party=self.suppliers[2], iban=OTHER_IBAN).name
        self.loose = _new(doctype="Bank Account", account_name="loose " + self.key, bank="X Bank", iban=OTHER_IBAN).name
        self.ours = _new(doctype="Bank Account", account_name="ours " + self.key, bank="T Bank", is_company_account=1, company=self.company, account=self.bank_ledger).name
        self.unit = frappe.db.get_value("UOM", {"name": "Nos"})
        self.item = _new(doctype="Item", item_code="SVC " + self.key, item_name="Service", item_group=frappe.db.get_value("Item Group", {"is_group": 0}),
                         stock_uom=self.unit, is_stock_item=0).name
        self.orders = [self._order(supplier) for supplier in self.suppliers]
        frappe.db.commit()

    def _account(self, kind):
        return frappe.db.get_value("Account", {"company": self.company, "account_type": kind, "is_group": 0})

    def _user(self, *roles):
        from frappe.utils.password import update_password

        name = _new(doctype="User", email=f"pay-{frappe.generate_hash(length=8)}@egid.test", first_name=roles[0], send_welcome_email=0,
                    user_type="System User", roles=[{"role": role} for role in roles]).name
        update_password(name, self.password)
        return name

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

    # -- the ways ------------------------------------------------------------------------------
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

        if how == "insert without checks":
            return client.insert({**self.entry(self.theirs), "flags": {"ignore_validate": 1}})
        return client.set_value("Payment Entry", self.make(self.entry(self.mine)).name, "party_bank_account", self.theirs)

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
        yield "entry, approved, submitted", OK, lambda: self.submit(self.entry(mine))
        yield "entry, money back from the supplier, no account", OK, lambda: self.make(self.entry(None, payment_type="Receive", paid_from=self.payable, paid_to=self.cash))
        for kind, build in (("entry", self.entry), ("journal", self.journal), ("request", self.request), ("order", self.order)):
            yield f"{kind}, approved, saved", OK, lambda build=build: self.make(build(mine))
            yield f"{kind}, empty account", NO, lambda build=build: self.make(build(None))
            yield f"{kind}, account of another supplier", NO, lambda build=build: self.make(build(theirs))
            yield f"{kind}, account that belongs to nobody", NO, lambda build=build: self.make(build(loose))
            yield f"{kind}, old account that nobody approved", NO, lambda build=build: self.make(build(old, 2))
            field, row = {"entry": ("party_bank_account", None), "request": ("bank_account", None)}.get(kind, ("bank_account", 0))
            for value, name in ((theirs, "another account"), (None, "an empty one")):
                yield f"{kind}, edited to {name}", NO, lambda b=build, f=field, r=row, v=value: self.edit(b(mine), f, v, r)
                yield f"{kind}, edited to {name} after it was submitted", NO, lambda b=build, f=field, r=row, v=value: self.edit(b(mine), f, v, r, True)
            for field, value in (("disabled", 1), ("iban", OTHER_IBAN), ("bank_account_no", "9"), ("party", self.suppliers[1])):
                yield f"{kind}, {field} of the account changed in the database before submitting", NO, lambda b=build, c=account(field, value): self.behind(c, b(mine))
            yield f"{kind}, approval gone before submitting", NO, lambda b=build: self.behind(
                lambda doc: frappe.db.set_value(api.SUPPLIER, {"applied_account": mine}, "status", "Rejected"), b(mine))
        yield "entry, account emptied in the database before submitting", NO, lambda: self.behind(lambda doc: doc.db_set("party_bank_account", None))
        yield "entry, amended to another account", NO, self.amend
        yield "entry, edited through the API", NO, lambda: self.through_client("set_value")
        yield "entry, API insert that asks to skip checks", NO, lambda: self.through_client("insert without checks")
        yield "entry, submitted with checks switched off", NO, self.unchecked
        yield "journal, approved, submitted", OK, lambda: self.submit(self.journal(mine))
        yield "journal, our own account on the cash row", OK, lambda: self.make(self.journal(mine, second=self.ours))
        yield "journal, a stranger's account on the cash row", NO, lambda: self.make(self.journal(mine, second=loose))
        yield "journal that moves no money, no account", OK, lambda: self.make(self.journal(None, money=False))
        yield "request, approved, submitted", OK, lambda: self.submit(self.request(mine))
        yield "request, number typed by hand", NO, lambda: self.make(self.request(bank_account_no="999"))
        yield "request, IBAN typed by hand", NO, lambda: self.make(self.request(iban=OTHER_IBAN))
        for field, value in (("iban", OTHER_IBAN), ("bank_account_no", "999"), ("bank", "X Bank")):
            yield f"request, approved account with another typed {field}: put back", OK, lambda f=field, v=value: self.put_back(f, v)
        yield "order, approved, submitted", OK, lambda: self.submit(self.order(mine))
        yield "order, a row without its supplier", NO, lambda: self.make(self.order(mine, None))
        yield "order that writes its journal entry", OK, lambda: self.order_writes_journal(mine)
        yield "order that nobody approved writes its journal entry", NO, lambda: self.order_writes_journal(loose)
        yield "invoice, not paid", OK, lambda: self.make(self.invoice())
        yield "invoice, marked as paid", NO, lambda: self.make(self.invoice(is_paid=1, cash_bank_account=self.cash, paid_amount=5, mode_of_payment="Cash"))
        yield "import, approved", OK, lambda: self.imported(mine)
        for name, given in (("another supplier's", (theirs,)), ("an empty", (None,)), ("an old", (old, 2))):
            yield f"import, {name} account", NO, lambda given=given: self.imported(*given)

    def put_back(self, field, value):
        doc = self.make(self.request(self.mine, **{field: value})).reload()
        if (doc.get(field) or None) not in (None, frappe.db.get_value("Bank Account", self.mine, field) or None):
            raise AssertionError(f"{field} kept what was typed")

    # -- results -------------------------------------------------------------------------------
    def check(self, label, wanted, got, why=""):
        self.count += 1
        if got != wanted:
            self.failed.append(label)
        print("ok  " if got == wanted else "OPEN", label, "->", got, why, flush=True)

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

    def over_http(self):
        from egid_core.tests.tenant_acceptance import Actor

        officer = Actor("accountant", self.people["Accountant"], self.password)
        for label, wanted, values in (("approved", OK, self.entry(self.mine)), ("empty", NO, self.entry(None)), ("another supplier's", NO, self.entry(self.theirs)),
                                      ("old, nobody approved it", NO, self.entry(self.old, 2))):
            answer = officer.record("Payment Entry", verb="POST", json=values)
            self.check(f"HTTP, entry with an account: {label}", (200 if wanted == OK else 403), answer.status_code, _raw(answer))
            if wanted == OK:
                name = answer.json()["data"]["name"]
        for label, body in (("edited to another supplier's", {"party_bank_account": self.theirs}), ("submitted with an empty one", {"party_bank_account": None, "docstatus": 1})):
            answer = officer.record("Payment Entry", name, "PUT", json=body)
            self.check(f"HTTP, entry {label}", 403, answer.status_code, _raw(answer))
        frappe.db.rollback()  # read what the server stored since
        self.check("HTTP, the refused ones left nothing in the books", (0, 0, 0), self.traces(name))
        answer = officer.record("Payment Entry", name, "PUT", json={"docstatus": 1})
        self.check("HTTP, submitted", 200, answer.status_code, "" if answer.ok else _raw(answer))
        frappe.db.rollback()  # read what the server stored since
        self.check("HTTP, the submitted one is complete in the books", (1, 2), self.traces(name)[:2])
        answer = officer.record("Bank Account", verb="POST", json={"account_name": "direct", "bank": "T Bank", "party_type": "Supplier", "party": self.suppliers[0], "iban": OTHER_IBAN})
        self.check("HTTP, a new supplier account without a request", 403, answer.status_code, _raw(answer))

    # -- two processes, each with its own database connection --------------------------------------
    def traces(self, name):
        """What a payment leaves in the books, and whether it counts as submitted."""
        return (frappe.db.get_value("Payment Entry", name, "docstatus"), frappe.db.count("GL Entry", {"voucher_no": name}),
                frappe.db.count("Payment Ledger Entry", {"voucher_no": name}))

    def scene(self):
        """A supplier with an approved account, a second change that waits for the owner, and a saved payment to the first account."""
        self.suppliers.append(self._supplier(len(self.suppliers)))
        number = len(self.suppliers) - 1
        account = self.approve(self.change(self.suppliers[number]))
        change = self.change(self.suppliers[number])
        draft = self.make(self.entry(account, number)).name
        frappe.db.commit()
        return number, account, change, draft

    def two_at_once(self):
        supplier = self._supplier("approvals")
        change = self.change(supplier)
        frappe.db.commit()
        results, _order = _processes(lambda note: self.approve(change), lambda note: self.approve(change))
        frappe.db.rollback()
        self.check("two approvals of the same supplier change at the same moment", (1, 1),
                   (results.count(OK), frappe.db.count("Bank Account", {"party": supplier, "disabled": 0})), results)

        # The change comes first. Its transaction holds the row of the account; the payment has already read that account as approved.
        number, account, change, draft = self.scene()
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
                frappe.get_doc("Payment Entry", draft).submit()
            finally:
                note("payment: has its answer")

        results, order = _processes(change_first, pay_second)
        frappe.db.rollback()
        self.check("change first: the payment waits for it", ["change: made, not stored yet", "payment: asks", "change: is stored now", "payment: has its answer"], order)
        self.check("change first: the payment is refused", [OK, NO], results)
        self.check("change first: nothing in the books", (0, 0, 0), self.traces(draft))
        self.check("the closed account stays refused later", NO, _outcome(lambda: frappe.get_doc("Payment Entry", draft).submit()))
        new = self.make(self.entry(frappe.db.get_value(api.SUPPLIER, change, "applied_account"), number))
        new.submit()
        frappe.db.commit()
        self.check("the new account is paid", (1, 2), self.traces(new.name)[:2])

        # The payment comes first and holds the row. The owner's approval waits until the payment is stored.
        number, account, change, draft = self.scene()
        ready = multiprocessing.get_context("fork").Event()

        def pay_first(note):
            frappe.get_doc("Payment Entry", draft).submit()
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
        self.check("payment first: it names the account that was approved then", account, frappe.db.get_value("Payment Entry", draft, "party_bank_account"))
        submitted, books, ledger = self.traces(draft)
        self.check("payment first: it is complete in the books", (1, 2, True), (submitted, books, ledger > 0))
        self.check("payment first: the account is closed only afterwards", 1, frappe.db.get_value("Bank Account", account, "disabled"))

        # One payment, submitted twice at the same moment.
        number, account, change, draft = self.scene()
        results, _order = _processes(*[lambda note: frappe.get_doc("Payment Entry", draft).submit()] * 2)
        frappe.db.rollback()
        self.check("one payment submitted twice at the same moment is booked once", (1, 2), self.traces(draft)[:2], results)

    def broken_off(self):
        """The payment has already written its entries when something fails, or the process dies. Then it is tried again."""
        number, account, _change, draft = self.scene()
        inside = multiprocessing.get_context("fork").Manager().dict()

        def written(how):
            from erpnext.accounts.doctype.payment_entry.payment_entry import PaymentEntry

            submit = PaymentEntry.on_submit

            def fails(doc, *args, **kwargs):
                submit(doc, *args, **kwargs)
                inside[how] = self.traces(draft)
                if how == "killed":
                    os.kill(os.getpid(), signal.SIGKILL)
                frappe.throw("Synthetic failure")

            with patch.object(PaymentEntry, "on_submit", fails):
                frappe.get_doc("Payment Entry", draft).submit()

        for how, ending in (("failed", NO), ("killed", None)):
            results, _order = _processes(lambda note, how=how: written(how))
            frappe.db.rollback()
            self.check(f"{how} after the entries were written: they were there inside the transaction", (1, 2), tuple(inside.get(how) or ())[:2])
            self.check(f"{how} after the entries were written: nothing is left", ([ending], (0, 0, 0)), (results, self.traces(draft)))
        for time, ending in (("first", OK), ("second", NO)):
            results, _order = _processes(lambda note: _submit_again(draft))
            frappe.db.rollback()
            self.check(f"tried again, {time} time", ([ending], (1, 2)), (results, self.traces(draft)[:2]))

    def invariant(self):
        """Every payment that this run stored: its account was approved, and it was not closed before the payment was submitted."""
        mine = (tuple(self.suppliers),)
        rows = frappe.db.sql("""select p.name, p.modified as paid, b.disabled, b.modified as closed, c.name as approval
            from `tabPayment Entry` p left join `tabBank Account` b on b.name = p.party_bank_account and b.party = p.party
            left join `tabEGID Supplier Change` c on c.applied_account = b.name and c.supplier = p.party and c.status = 'Applied'
            where p.docstatus = 1 and p.payment_type = 'Pay' and p.party_type = 'Supplier' and p.party in %s""", mine, as_dict=True)
        wrong = [row.name for row in rows if not row.approval or (row.disabled and row.closed <= row.paid)]
        self.check(f"every stored payment ({len(rows)}) used an account that was approved when it was submitted", (True, []), (len(rows) >= 4, wrong))
        self.check("no refused payment left anything in the books", [], frappe.db.sql_list("""select g.voucher_no from `tabGL Entry` g
            join `tabPayment Entry` p on p.name = g.voucher_no where p.docstatus = 0 and p.party in %s""", mine))


def _raw(answer):
    """What the server really said, so that a refusal for another reason does not pass for the right one."""
    try:
        body = answer.json()
    except ValueError:
        return answer.text[:120]
    said = [frappe.utils.strip_html(frappe.parse_json(row).get("message") or "") for row in frappe.parse_json(body.get("_server_messages") or "[]")]
    return f"{body.get('exc_type', '')}: {' '.join(said)[:220]}"


def _submit_again(name):
    doc = frappe.get_doc("Payment Entry", name)
    if doc.docstatus == 1:
        frappe.throw("Submitted already")
    doc.submit()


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
