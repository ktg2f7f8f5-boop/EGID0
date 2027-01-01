"""Customers and supplier data in ERPNext follow the owner's decisions of 27 December 2026."""
import threading
from unittest.mock import patch

import frappe
from frappe.tests.utils import FrappeTestCase
from frappe.utils import add_days, now_datetime

from egid_core.api.v1 import master_data as api
from egid_core.egid_finance.doctype.egid_supplier_change.egid_supplier_change import is_iban
from egid_core.master_data import PAYING, RELEASING, guard_payment
from egid_core.workflow_flags import preserve_workflow_flags

IBAN = "EG380019000500000000263180002"
OLD_IBAN = "EG800002000156789012345180002"


class MasterDataCase(FrappeTestCase):
    def setUp(self):
        self.addCleanup(frappe.set_user, "Administrator")
        frappe.set_user("Administrator")
        limit = patch.dict(frappe.local.conf, {"throttle_user_limit": 10000})
        limit.start()
        self.addCleanup(limit.stop)
        self.key = frappe.generate_hash(length=8)
        self.users = []
        self.client = self._user("EGID Client")
        self.manager, self.finance = self._user("EGID Project Manager"), self._user("EGID Finance Officer")
        self.verifier, self.owner = self._user("EGID Verification Officer"), self._user("EGID Owner")

    def _user(self, role):
        name = f"md-{role.split()[1].lower()}-{frappe.generate_hash(length=6)}@egid.test"
        self.users.append(name)
        return frappe.get_doc({"doctype": "User", "email": name, "first_name": role, "send_welcome_email": 0, "roles": [{"role": role}],
                               "user_type": "Website User" if role == "EGID Client" else "System User"}).insert(ignore_permissions=True).name

    def _as(self, user, call, *args, **kwargs):
        frappe.set_user(user)
        try:
            return call(*args, **kwargs)
        finally:
            frappe.set_user("Administrator")

    def _refused(self, user, call, *args, **kwargs):
        with self.assertRaises((frappe.ValidationError, frappe.PermissionError)):
            self._as(user, call, *args, **kwargs)
        frappe.clear_messages()

    # Customers

    def _project(self, client=None):
        return self._as(self.manager, lambda: frappe.get_doc({"doctype": "EGID Project", "project_title": "Demo " + self.key, "project_type": "Other",
                        "client_name": "Demo", "client_user": client or self.client}).insert().name)

    def _customer_request(self, submit=True, **values):
        data = {"doctype": api.CUSTOMER, "customer_name": "Demo Factory " + self.key, "client_user": self.client, "source_type": "EGID Project",
                "accounting_need": "Invoice for the study", **values}
        data.setdefault("source_name", self._project())
        name = self._as(self.manager, lambda: frappe.get_doc(data).insert().name)
        if submit:
            self._as(self.manager, api.submit_customer, name)
        return name


class TestMasterData(MasterDataCase):
    def test_a_customer_needs_a_dealing_a_need_and_another_persons_approval(self):
        self._refused(self.manager, self._customer_request, accounting_need="")
        self._refused(self.manager, self._customer_request, source_name=self._project(self._user("EGID Client")))
        name = self._customer_request()
        before = frappe.db.count("Customer")
        for user in (self.manager, self.owner, self.verifier, self.client):
            self._refused(user, api.decide_customer, name, "Approved", "ok")
        self._refused(self.finance, api.decide_customer, name, "Approved", "")
        self.assertEqual(frappe.db.count("Customer"), before)
        self._as(self.finance, api.decide_customer, name, "Approved", "Contract checked")
        doc = frappe.get_doc(api.CUSTOMER, name)
        self.assertEqual((doc.status, doc.decided_by, frappe.db.get_value("Customer", doc.erpnext_customer, "customer_name")),
                         ("Approved", self.finance, doc.customer_name))
        self._refused(self.finance, api.decide_customer, name, "Approved", "again")
        self._refused(self.manager, self._customer_request)

    def test_a_customer_with_the_same_name_is_linked_and_not_repeated(self):
        first = self._customer_request()
        self._as(self.finance, api.decide_customer, first, "Approved", "ok")
        customer = frappe.db.get_value(api.CUSTOMER, first, "erpnext_customer")
        other = self._user("EGID Client")
        second = self._customer_request(client_user=other, source_name=self._project(other))
        self.assertEqual([row.name for row in self._as(self.finance, api.similar_customers, second)], [customer])
        self._refused(self.finance, api.decide_customer, second, "Approved", "ok")
        self._refused(self.finance, api.decide_customer, second, "Approved", "ok", existing_customer=customer)
        self._as(self.finance, api.decide_customer, second, "Approved", "Another person", not_the_same=1)
        self.assertNotEqual(frappe.db.get_value(api.CUSTOMER, second, "erpnext_customer"), customer)

    def test_no_other_way_creates_a_customer(self):
        with self.assertRaises(frappe.PermissionError):
            frappe.get_doc({"doctype": "Customer", "customer_name": "Direct " + self.key, "customer_type": "Company"}).insert(ignore_permissions=True)
        name = self._customer_request(submit=False)
        doc = frappe.get_doc(api.CUSTOMER, name)
        doc.status = "Approved"
        self._refused(self.manager, doc.save)

    def test_two_customers_are_not_joined(self):
        """One name would then stand on the payments of both. A new name for one of them is no join."""
        with api.preserve_workflow_flags(api.FLAG):
            one, two = (frappe.get_doc({"doctype": "Customer", "customer_name": f"Demo {half} {self.key}", "customer_type": "Company"}).insert(ignore_permissions=True).name for half in ("one", "two"))
        with self.assertRaises(frappe.PermissionError):
            frappe.rename_doc("Customer", one, two, merge=True, force=True)
        self.assertTrue(frappe.db.exists("Customer", one))
        self.assertEqual(frappe.rename_doc("Customer", one, one + " B", force=True), one + " B")

    # Suppliers

    def _supplier(self, contact_age=60, phone="+20 100 000 0001", account=True):
        for doctype, field, value in (("Supplier Group", "supplier_group_name", "EGID Test"), ("Bank", "bank_name", "EGID Test Bank")):
            if not frappe.db.exists(doctype, value):
                frappe.get_doc({"doctype": doctype, field: value}).insert(ignore_permissions=True)
        supplier = frappe.get_doc({"doctype": "Supplier", "supplier_name": "Demo Supplier " + frappe.generate_hash(length=6), "supplier_group": "EGID Test"}).insert(ignore_permissions=True).name
        if account:
            with api.preserve_workflow_flags(api.FLAG):
                frappe.get_doc({"doctype": "Bank Account", "account_name": supplier, "bank": "EGID Test Bank", "party_type": "Supplier", "party": supplier,
                                "iban": OLD_IBAN, "is_default": 1}).insert(ignore_permissions=True)
        if phone:
            contact = frappe.get_doc({"doctype": "Contact", "first_name": "Demo", "links": [{"link_doctype": "Supplier", "link_name": supplier}],
                                      "phone_nos": [{"phone": phone}]}).insert(ignore_permissions=True)
            frappe.db.set_value("Contact", contact.name, "modified", add_days(now_datetime(), -contact_age), update_modified=False)
        return supplier

    def _change(self, supplier, submit=True, **values):
        data = {"doctype": api.SUPPLIER, "supplier": supplier, "change_type": "Bank Account", "reason": "New bank", "evidence_reference": "Letter 1",
                "new_bank": "EGID Test Bank", "new_account_name": "Demo", "new_iban": IBAN, **values}
        name = self._as(self.finance, lambda: frappe.get_doc(data).insert().name)
        if submit:
            self._as(self.finance, api.submit_supplier_change, name)
        return name

    def _accounts(self, supplier):
        return dict(frappe.get_all("Bank Account", {"party": supplier}, ["iban", "disabled"], as_list=True))

    def test_a_bank_change_passes_three_people_and_the_old_number(self):
        supplier = self._supplier()
        name = self._change(supplier)
        numbers = self._as(self.verifier, api.trusted_numbers, name)
        self.assertEqual([row["number"] for row in numbers], ["+20 100 000 0001"])
        self._refused(self.finance, api.trusted_numbers, name)
        self._refused(self.verifier, api.review_supplier_change, name, "Confirmed", "Called", number="+20 111 111 1111")
        self._refused(self.verifier, api.review_supplier_change, name, "Confirmed", "Called")
        self._refused(self.owner, api.decide_supplier_change, name, "Approved", "Skip the call")
        self._as(self.verifier, api.review_supplier_change, name, "Confirmed", "The accountant confirmed", number=numbers[0]["number"])
        for user in (self.finance, self.verifier, self.manager):
            self._refused(user, api.decide_supplier_change, name, "Approved", "ok")
        self.assertEqual(self._accounts(supplier), {OLD_IBAN: 0})
        self._as(self.owner, api.decide_supplier_change, name, "Approved", "ok")
        self.assertEqual(self._accounts(supplier), {OLD_IBAN: 1, IBAN: 0})
        doc = frappe.get_doc(api.SUPPLIER, name)
        self.assertEqual((doc.old_iban, doc.new_iban, doc.submitted_by, doc.reviewed_by, doc.decided_by, doc.verified_through, doc.status),
                         (OLD_IBAN, IBAN, self.finance, self.verifier, self.owner, "Recorded Number", "Applied"))
        self.assertTrue(doc.submitted_on and doc.reviewed_on and doc.decided_on and doc.reason)
        log = frappe.as_json(frappe.get_all("EGID Governance Log", {"record_name": name}, ["*"]))
        self.assertIn("Applied", log)
        self.assertNotIn(IBAN, log)

    def test_a_number_that_changed_lately_is_not_trusted(self):
        name = self._change(self._supplier(contact_age=5))
        self.assertEqual(self._as(self.verifier, api.trusted_numbers, name), [])
        self._refused(self.verifier, api.review_supplier_change, name, "Confirmed", "Called", number="+20 100 000 0001")

    def test_the_exception_needs_a_reason_evidence_and_a_second_person(self):
        supplier = self._supplier(phone=None)
        name = self._change(supplier)
        self._refused(self.verifier, api.review_supplier_change, name, "Number Unreachable", "No answer")
        self._refused(self.verifier, api.review_supplier_change, name, "Number Unreachable", "No answer", exception_reason="Line cut")
        self._as(self.verifier, api.review_supplier_change, name, "Number Unreachable", "No answer", exception_reason="Line cut", exception_evidence="Visit report 4")
        self._refused(self.owner, api.decide_supplier_change, name, "Approved", "ok")
        self._refused(self.verifier, api.confirm_supplier_exception, name, "Approved", "ok")
        self._as(self.manager, api.confirm_supplier_exception, name, "Approved", "Visited the office")
        self._as(self.owner, api.decide_supplier_change, name, "Approved", "ok")
        self.assertEqual(self._accounts(supplier)[IBAN], 0)

    def test_the_guards_close_every_other_way(self):
        supplier, other = self._supplier(), self._supplier()
        account = frappe.get_doc("Bank Account", {"party": supplier})
        tries = [lambda: account.update({"iban": IBAN}).save(ignore_permissions=True),
                 lambda: frappe.get_doc("Bank Account", account.name).update({"party": other}).save(ignore_permissions=True),
                 lambda: frappe.get_doc("Bank Account", account.name).update({"party_type": None, "party": None}).save(ignore_permissions=True),
                 lambda: frappe.delete_doc("Bank Account", account.name, ignore_permissions=True),
                 lambda: frappe.get_doc({"doctype": "Bank Account", "account_name": "X" + self.key, "bank": "EGID Test Bank", "party_type": "Supplier",
                                         "party": supplier, "iban": IBAN}).insert(ignore_permissions=True),
                 lambda: frappe.get_doc("Supplier", supplier).update({"tax_id": "123"}).save(ignore_permissions=True),
                 lambda: frappe.rename_doc("Supplier", other, supplier, merge=True, force=True)]
        for index, attempt in enumerate(tries):
            with self.subTest(index), self.assertRaises(frappe.PermissionError):
                attempt()
        supplier_doc = frappe.get_doc("Supplier", supplier)
        supplier_doc.website = "example.test"
        supplier_doc.save(ignore_permissions=True)
        self.assertEqual(self._accounts(supplier), {OLD_IBAN: 0})

    def _approved(self, supplier):
        """A bank account that passed the three people."""
        name = self._change(supplier)
        self._as(self.verifier, api.review_supplier_change, name, "Confirmed", "Called", number="+20 100 000 0001")
        self._as(self.owner, api.decide_supplier_change, name, "Approved", "ok")
        return frappe.db.get_value(api.SUPPLIER, name, "applied_account")

    def _payments(self, supplier, account):
        party = {"party_type": "Supplier", "party": supplier}
        cash = frappe._dict(name="Demo Cash " + self.key)
        if not frappe.db.exists("Account", cash.name):
            doc = frappe.new_doc("Account")
            doc.update({"name": cash.name, "account_name": cash.name, "account_type": "Cash"})
            doc.db_insert()
        yield frappe.get_doc({"doctype": "Payment Entry", **party, "payment_type": "Pay", "party_bank_account": account})
        yield frappe.get_doc({"doctype": "Payment Request", **party, "payment_request_type": "Outward", "bank_account": account})
        yield frappe.get_doc({"doctype": "Payment Order", "references": [{"supplier": supplier, "bank_account": account}]})

    def _journal(self, supplier, account):
        return frappe.get_doc({"doctype": "Journal Entry", "accounts": [
            {"party_type": "Supplier", "party": supplier, "bank_account": account, "debit_in_account_currency": 5},
            {"account": "Demo Cash " + self.key, "credit_in_account_currency": 5}]})

    def _all_refused(self, supplier, account):
        with preserve_workflow_flags(PAYING):  # as the server books an approved payment
            for doc in self._payments(supplier, account):
                with self.subTest(doc.doctype), self.assertRaises(frappe.PermissionError):
                    guard_payment(doc)

    def test_a_payment_names_only_an_approved_account_of_that_supplier(self):
        supplier, other = self._supplier(), self._supplier()
        old = frappe.db.get_value("Bank Account", {"party": supplier})
        self._all_refused(supplier, old)  # on file since before the guards, and nobody approved it
        mine, theirs = self._approved(supplier), self._approved(other)
        loose = frappe.get_doc({"doctype": "Bank Account", "account_name": "Loose " + self.key, "bank": "EGID Test Bank", "iban": IBAN}).insert(ignore_permissions=True).name
        with self.assertRaisesRegex(frappe.PermissionError, "bank account of ours"):  # a payment order that names none of our accounts
            guard_payment(list(self._payments(supplier, mine))[-1])
        # From here only the supplier's side decides. Our side has its own check: company_bank_acceptance.
        ours = patch("egid_core.master_data.require_our_account")
        ours.start()
        self.addCleanup(ours.stop)
        with preserve_workflow_flags(PAYING):
            for doc in self._payments(supplier, mine):
                guard_payment(doc)
        for doc in (*self._payments(supplier, mine), self._journal(supplier, mine)):
            for moment in ("validate", "on_submit", "before_update_after_submit"):
                self.assertIn("egid_core.master_data.guard_payment", frappe.get_doc_hooks()[doc.doctype][moment])
        for account in (old, theirs, loose, None, "", "No such account"):
            self._all_refused(supplier, account)
        self._all_refused(None, mine)
        for field, value in (("iban", OLD_IBAN), ("bank_account_no", "9"), ("party", other), ("disabled", 1)):
            before = frappe.db.get_value("Bank Account", mine, field)
            frappe.db.set_value("Bank Account", mine, field, value)
            self._all_refused(supplier, mine)
            frappe.db.set_value("Bank Account", mine, field, before)

    def test_only_the_server_writes_a_payment_to_a_supplier(self):
        supplier = self._supplier()
        account = self._approved(supplier)
        entry = next(self._payments(supplier, account))
        self.assertRaises(frappe.PermissionError, guard_payment, entry)
        entry.flags[PAYING] = entry.flags.ignore_validate = True
        entry.set(PAYING, 1)
        self.assertRaises(frappe.PermissionError, guard_payment, entry)
        self.assertRaises(frappe.PermissionError, guard_payment, self._journal(supplier, account))
        with preserve_workflow_flags(PAYING):
            self.assertRaises(frappe.PermissionError, guard_payment, self._journal(supplier, account))
        granted = {row.role: row for row in frappe.get_all("Custom DocPerm", {"parent": "Payment Entry", "permlevel": 0, "role": ["like", "EGID %"]}, ["role", "read", "write", "create", "submit", "cancel"])}
        for role, row in granted.items():
            self.assertEqual([row.write, row.create, row.submit, row.cancel], [0, 0, 0, 0], role)
        self.assertFalse(frappe.get_all("Custom DocPerm", {"parent": "Account", "role": ["like", "EGID %"]}))

    def test_money_that_leaves_needs_the_release_of_the_owner(self):
        supplier = self._supplier()
        list(self._payments(supplier, None))
        entry = self._journal(None, None)
        entry.name, entry.accounts[0].party_type = "JV-" + self.key, None
        entry.update({"owner": self.finance})
        entry._doc_before_save = frappe.copy_doc(entry)
        self._as(self.finance, guard_payment, entry, "validate")
        for person in (self.finance, self.verifier):
            self._refused(person, guard_payment, entry, "on_submit")
        with preserve_workflow_flags(RELEASING, values={RELEASING: ("Journal Entry", "JV-another")}):  # the server submits another one
            self._refused(self.verifier, guard_payment, entry, "on_submit")
        with preserve_workflow_flags(RELEASING, values={RELEASING: ("Journal Entry", entry.name)}):
            self._as(self.verifier, guard_payment, entry, "on_submit")

    def test_what_lowers_a_suppliers_debt_needs_a_second_person(self):
        supplier = self._supplier()
        list(self._payments(supplier, None))
        entry = self._journal(supplier, None)
        entry.accounts[1].account = None  # no money leaves
        entry.update({"owner": self.finance})
        entry._doc_before_save = frappe.copy_doc(entry)
        self._refused(self.finance, guard_payment, entry, "on_submit")
        self._as(self.verifier, guard_payment, entry, "on_submit")
        entry.accounts[0].debit_in_account_currency = 900  # changed in the call that submits it
        self._refused(self.verifier, guard_payment, entry, "on_submit")

    def test_a_refused_payment_leaves_a_line_that_outlives_the_rollback(self):
        entry = self._journal(None, None)
        entry.name, entry.owner = "JV-" + self.key, self.finance
        list(self._payments(self._supplier(), None))
        lines = []
        with patch("egid_core.security.security_log") as log:
            log.return_value.warning = lines.append
            self._refused(self.finance, guard_payment, entry, "on_submit")
        self.assertEqual(len(lines), 1)
        event = frappe.parse_json(lines[0])
        self.assertEqual((event["action"], event["actor"], event["record"]), ("guard_payment", self.finance, f"Journal Entry JV-{self.key}"))
        self.assertEqual(set(event), {"event", "action", "actor", "roles", "reason", "record", "occurred_at"})  # no amounts, no accounts

    def test_other_ways_to_pay_a_supplier(self):
        supplier = self._supplier()
        account = self._approved(supplier)
        request = frappe.get_doc({"doctype": "Payment Request", "party_type": "Supplier", "party": supplier, "bank_account": account, "bank_account_no": "typed"})
        guard_payment(request)
        self.assertFalse(request.bank_account_no)
        self.assertRaises(frappe.PermissionError, guard_payment, frappe.get_doc({"doctype": "Purchase Invoice", "supplier": supplier, "is_paid": 1}))
        guard_payment(frappe.get_doc({"doctype": "Purchase Invoice", "supplier": supplier}))
        guard_payment(frappe.get_doc({"doctype": "Payment Entry", "party_type": "Supplier", "party": supplier, "payment_type": "Receive"}))
        list(self._payments(supplier, None))
        entry = self._journal(supplier, None)
        entry.accounts[1].account = None  # no money leaves, so no bank account is needed
        guard_payment(entry)

    def test_the_report_tells_which_supplier_accounts_nobody_approved(self):
        from egid_core.egid_finance.report.egid_supplier_accounts.egid_supplier_accounts import execute

        supplier = self._supplier()
        old = frappe.db.get_value("Bank Account", {"party": supplier})
        states = lambda: {row["account"]: row["state"] for row in execute()[1] if row["supplier"] == supplier}
        with patch("egid_core.egid_finance.report.egid_supplier_accounts.egid_supplier_accounts._", lambda text: text):
            self.assertEqual(states(), {old: "Never Approved"})
            new = self._approved(supplier)
            self.assertEqual(states(), {old: "Closed", new: "Approved"})
            frappe.db.set_value("Bank Account", new, "iban", OLD_IBAN)
            self.assertEqual(states()[new], "Changed After Approval")

    def test_a_decision_on_old_data_is_refused(self):
        supplier = self._supplier()
        name = self._change(supplier)
        self._refused(self.finance, self._change, supplier)
        self._as(self.verifier, api.review_supplier_change, name, "Confirmed", "Called", number="+20 100 000 0001")
        frappe.db.set_value("Bank Account", {"party": supplier}, "bank_account_no", "77")
        self._refused(self.owner, api.decide_supplier_change, name, "Approved", "ok")
        self._as(self.owner, api.decide_supplier_change, name, "Rejected", "Data moved")
        doc = frappe.get_doc(api.SUPPLIER, name)
        doc.new_iban = OLD_IBAN
        self._refused(self.finance, doc.save)
        self._refused(self.finance, doc.delete)

    def test_a_tax_number_follows_the_same_steps(self):
        supplier = self._supplier(account=False)
        name = self._change(supplier, change_type="Tax Number", new_tax_id="100-200-300")
        self._as(self.verifier, api.review_supplier_change, name, "Confirmed", "Called", number="+20 100 000 0001")
        self._as(self.owner, api.decide_supplier_change, name, "Approved", "ok")
        self.assertEqual(frappe.db.get_value("Supplier", supplier, "tax_id"), "100-200-300")
        self.assertEqual(self._accounts(supplier), {})

    def test_an_iban_with_a_wrong_digit_is_refused(self):
        self.assertTrue(is_iban(IBAN) and is_iban("GB82WEST12345698765432"))
        for wrong in (IBAN[:-1] + "3", IBAN[:-1], "", "EG", "GB82WEST12345698765433"):
            self.assertFalse(is_iban(wrong), wrong)
        self._refused(self.finance, self._change, self._supplier(), new_iban=IBAN[:-1] + "3")

    # Two deals, two records

    def test_a_deal_link_changes_neither_deal_and_exists_once(self):
        broker = self._user("EGID Brokerage Officer")
        crm = [frappe.get_doc({"doctype": "CRM Deal", "organization_name": f"Demo {self.key} {i}", "first_name": "Demo"}).insert(ignore_permissions=True) for i in (1, 2)]
        deals = []
        for i, status in ((1, "Pending"), (2, "Pending"), (3, "Cancelled")):
            deal = frappe.get_doc({"doctype": "EGID Brokerage Deal", "deal_reference": f"D-{self.key}-{i}", "status": status, "agreed_amount": 5})
            deal.db_insert()
            deals.append(deal.name)

        def link(user, deal, target):
            return self._as(user, lambda: frappe.get_doc({"doctype": "EGID Deal Link", "brokerage_deal": deal, "crm_deal": target, "note": "Same sale"}).insert().name)

        for user in (self.manager, self.finance, self.owner):
            with self.assertRaises((frappe.ValidationError, frappe.PermissionError)):
                link(user, deals[0], crm[0].name)
        name = link(broker, deals[0], crm[0].name)
        for deal, target in ((deals[0], crm[1].name), (deals[1], crm[0].name), (deals[2], crm[1].name)):
            with self.assertRaises(frappe.ValidationError):
                link(broker, deal, target)
        doc = frappe.get_doc("EGID Deal Link", name)
        doc.crm_deal = crm[1].name
        self._refused(broker, doc.save)
        self.assertEqual(frappe.db.get_value("EGID Brokerage Deal", deals[0], ["status", "agreed_amount"]), ("Pending", 5))
        self.assertEqual(str(frappe.db.get_value("CRM Deal", crm[0].name, "modified")), str(crm[0].modified))
        self._as(broker, frappe.delete_doc, "EGID Deal Link", name)
        self.assertEqual(set(frappe.get_all("EGID Governance Log", {"record_name": name}, pluck="action")), {"Created", "Deleted"})


class TestTwoDecisionsAtTheSameMoment(MasterDataCase):
    """Two real connections need stored records. They live in a class of their own, so nothing else is stored with them."""

    def test_two_requests_for_one_client_make_one_customer(self):
        other = self._user("EGID Finance Officer")
        project = self._project()
        names = [self._customer_request(source_name=project, customer_name=f"Race {self.key} {i}") for i in (1, 2)]
        frappe.db.commit()
        self.addCleanup(self._forget, names, project)
        site, answers, start = frappe.local.site, [], threading.Barrier(2)

        def decide(user, name):
            frappe.init(site)
            frappe.connect()
            try:
                frappe.set_user(user)
                start.wait(20)
                api.decide_customer(name, "Approved", "ok")
                frappe.db.commit()
                answers.append("made")
            except Exception as error:
                frappe.db.rollback()
                answers.append(type(error).__name__)
            finally:
                frappe.destroy()

        threads = [threading.Thread(target=decide, args=pair) for pair in zip((self.finance, other), names, strict=True)]
        [thread.start() for thread in threads]
        [thread.join(60) for thread in threads]
        frappe.db.commit()
        self.assertEqual(sorted(answers), ["ValidationError", "made"])
        self.assertEqual(frappe.db.count("Customer", {"customer_name": ["like", f"Race {self.key}%"]}), 1)

    def _forget(self, names, project):
        frappe.set_user("Administrator")
        customers = [row for row in frappe.get_all(api.CUSTOMER, {"name": ["in", names]}, pluck="erpnext_customer") if row]
        frappe.db.delete(api.CUSTOMER, {"name": ["in", names]})
        for doctype, name in [*(("Customer", row) for row in customers), ("EGID Project", project), *(("User", row) for row in self.users)]:
            frappe.delete_doc(doctype, name, force=True, ignore_permissions=True)
        frappe.db.commit()
