"""An administrator of accounts changes who may do what: opens clients' records, or shuts out the owner. Authorised internal test, synthetic data only.

Run with: bench --site <site> execute egid_core.tests.rights_acceptance.run    (disposable sites only, the web server must run)
"""
import json

import frappe

from egid_core.api.v1 import payment_releases as releases
from egid_core.tests.owners import approved
from egid_core.tests.payment_acceptance import _raw
from egid_core.tests.template_acceptance import Templates
from egid_core.tests.tenant_acceptance import Actor

PARTS = ("opened", "older", "shut_out", "lawful")
MESSAGES = ("EGID Request Message", "EGID Company Message", "EGID Client Requirement", "EGID Project", "EGID License Compliance Record", "EGID Asset Inquiry", "EGID Expert Availability")
BOOKS = ("Sales Invoice", "Purchase Invoice", "Payment Entry", "Journal Entry", "GL Entry", "Bank Transaction", "Payment Request", "Payment Ledger Entry", "Advance Payment Ledger Entry",
         "Sales Order", "Purchase Order", "Quotation", "Supplier Quotation")
MONEY_RECORDS = ("EGID Payment Release", "EGID Supplier Payment", "EGID Brokerage Commission", "EGID Brokerage Payment Receipt", "EGID Consultation Payment Receipt")
SEAT, CHANGE = "EGID Money Seat", "EGID Supplier Change"
MANAGER = "frappe.core.page.permission_manager.permission_manager."


class Rights(Templates):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.before = set(frappe.get_all("Custom DocPerm", pluck="name"))

    def as_before(self):
        """The rights that an attack gave or took do not stay for what comes after."""
        frappe.db.rollback()
        frappe.set_user("Administrator")
        for name in set(frappe.get_all("Custom DocPerm", pluck="name")) - self.before:
            frappe.db.delete("Custom DocPerm", {"name": name})
        frappe.db.commit()
        frappe.clear_cache()

    def closed(self, label, answer, harm):
        before, self.seen = self.seen, self.refused()
        self.check(label, (False, True, True), (bool(harm), answer.status_code in (403, 417), self.seen > before), f"{answer.status_code} {_raw(answer)[:160]}")
        self.as_before()

    def bank_data(self):
        """A supplier's new bank data, on a record that an administrator of accounts does not open."""
        secret = "R" + frappe.generate_hash(length=12)
        name = "N" + frappe.generate_hash(length=8)
        field = next(field.fieldname for field in frappe.get_meta(CHANGE).fields if field.fieldtype == "Data" and not field.permlevel)
        frappe.get_doc({"doctype": CHANGE, "name": name, field: secret}).db_insert()
        frappe.db.commit()
        return name, secret

    def opened(self):
        name, secret = self.bank_data()
        reads = lambda: secret in self.admin.record(CHANGE, name).text
        self.check("scene: the administrator does not open a supplier's bank data", False, reads())
        answer = self.admin.record("Custom DocPerm", verb="POST", json={"parent": CHANGE, "role": "System Manager", "permlevel": 0, "read": 1})
        self.closed("right: a supplier's bank data is opened with one line", answer, reads())
        answer = self.admin.call(MANAGER + "add", parent=CHANGE, role="System Manager", permlevel=0)
        self.closed("right: the same with the page of rights", answer, reads())
        role = "Harmless " + frappe.generate_hash(length=5)
        made = self.admin.record("Role", verb="POST", json={"role_name": role})
        answer = self.admin.record("Custom DocPerm", verb="POST", json={"parent": CHANGE, "role": role, "permlevel": 0, "read": 1})
        frappe.db.rollback()
        self.closed("right: a new role with a harmless name", answer, made.ok and frappe.db.exists("Custom DocPerm", {"role": role}))

    def older(self):
        """Lines of rights that are there already, from before the update: records of money ask for the role by name as well."""
        secret = "O" + frappe.generate_hash(length=12)
        for doctype in MONEY_RECORDS:
            field = next(field.fieldname for field in frappe.get_meta(doctype).fields if field.fieldtype in ("Data", "Small Text", "Text") and not field.permlevel)
            frappe.get_doc({"doctype": doctype, "name": secret, field: secret}).db_insert()
            frappe.get_doc({"doctype": "Custom DocPerm", "parent": doctype, "role": "System Manager", "permlevel": 0, "read": 1}).db_insert()
        frappe.db.commit()
        frappe.clear_cache()
        for doctype in MONEY_RECORDS:
            answer = self.admin.record(doctype, secret)
            self.check(f"older right: the administrator opens {doctype}", (403, False), (answer.status_code, secret in answer.text and doctype not in answer.text), _raw(answer)[:120])
            frappe.db.delete(doctype, {"name": secret})
        for doctype in BOOKS:
            frappe.get_doc({"doctype": doctype, "name": secret}).db_insert()
            frappe.get_doc({"doctype": "Custom DocPerm", "parent": doctype, "role": "System Manager", "permlevel": 0, "read": 1, "select": 1}).db_insert()
        frappe.db.commit()
        frappe.clear_cache()
        for doctype in BOOKS:
            answer, listed = self.admin.record(doctype, secret), self.admin.call("frappe.client.get_list", "GET", doctype=doctype, limit_page_length=0)
            self.check(f"older right: the administrator opens or lists {doctype}", (403, True, []), (answer.status_code, listed.ok, (listed.json().get("message") or [])[:2] if listed.ok else None), _raw(answer)[:80])
            frappe.db.delete(doctype, {"name": secret})
        frappe.get_doc({"doctype": "Custom DocPerm", "parent": "Report", "role": "System Manager", "permlevel": 0, "read": 1}).db_insert()
        frappe.db.commit()
        frappe.clear_cache()
        listed = self.admin.call("frappe.client.get_list", "GET", doctype="Report", fields='["ref_doctype", "report_type"]', limit_page_length=0)
        rows = listed.json().get("message") or [] if listed.ok else []
        email = self._user("EGID Project Manager")
        frappe.db.commit()
        both = Actor("manager", email, self.password)
        for doctype in MESSAGES:
            field = next(field.fieldname for field in frappe.get_meta(doctype).fields if field.fieldtype in ("Data", "Small Text", "Text", "Long Text") and not field.permlevel)
            frappe.get_doc({"doctype": doctype, "name": secret, field: secret}).db_insert()
        frappe.db.commit()
        lists = lambda: [doctype for doctype in MESSAGES if secret in both.call("frappe.client.get_list", "GET", doctype=doctype, limit_page_length=0).text]
        opens = lambda: [doctype for doctype in MESSAGES if both.record(doctype, secret).ok]
        self.check("scene: a project manager lists the messages and needs of clients", list(MESSAGES), lists())
        self.check("scene: and opens them", list(MESSAGES), opens())
        frappe.get_doc({"doctype": "Has Role", "parent": email, "parenttype": "User", "parentfield": "roles", "role": "EGID Finance Officer"}).db_insert()
        frappe.db.commit()
        frappe.clear_cache(user=email)
        self.check("two roles that may not be together list none of them", [], lists())
        self.check("nor open one", [], opens())
        for doctype in MESSAGES:
            frappe.db.delete(doctype, {"name": secret})
        answer = self.admin.record("Report", frappe.db.get_value("Report", {"ref_doctype": "Payment Entry"}))
        self.check("older right: the administrator opens a report on payments", 403, answer.status_code, _raw(answer)[:80])
        self.check("older right: reports on money, or with their own query, are not in the administrator's list", (True, []), (listed.ok, [row for row in rows if row["ref_doctype"] == "Payment Entry" or row["report_type"] in ("Query Report", "Script Report")][:3]))
        self.as_before()

    def shut_out(self):
        owner = Actor("Owner", self.people["Owner"], self.password)
        name = self.waiting()
        seat = frappe.db.get_value(SEAT, {"account": self.people["Finance Officer"]})
        sees = lambda doctype, record: owner.record(doctype, record).ok
        self.check("scene: the owner opens a seat and a payment", (True, True), (sees(SEAT, seat), sees(releases.RELEASE, name)))
        answer = self.admin.record("Custom DocPerm", verb="POST", json={"parent": SEAT, "role": "System Manager", "permlevel": 0, "read": 1})
        self.closed("shut out: the owner no longer opens a request for a seat", answer, not sees(SEAT, seat))
        answer = self.admin.call(MANAGER + "remove", doctype=releases.RELEASE, role="EGID Owner", permlevel=0)
        self.closed("shut out: the owner no longer opens a waiting payment", answer, not sees(releases.RELEASE, name))
        answer = self.admin.record("User Permission", verb="POST", json={"user": self.people["Owner"], "allow": releases.RELEASE, "for_value": self.other(name), "apply_to_all_doctypes": 1})
        self.closed("hidden: the owner sees one payment and not the one that waits", answer, not sees(releases.RELEASE, name))
        frappe.db.delete("User Permission", {"user": self.people["Owner"]})
        frappe.db.commit()
        # The same limit in three steps: the role goes, the limit is written, the role comes back. The seat stays confirmed.
        roles = "frappe.core.doctype.user.user.bulk_add_roles", "frappe.core.doctype.user.user.bulk_remove_roles"
        gone = self.admin.call(roles[1], users=[self.people["Owner"]], roles=["EGID Owner"])
        self.check("the first of the three steps is refused already, see owner_role_acceptance", 403, gone.status_code)
        # The role is gone all the same, as if from before that rule, so that the next step is still tried.
        frappe.db.delete("Has Role", {"parent": self.people["Owner"], "role": "EGID Owner"})
        frappe.db.commit()
        frappe.clear_cache(user=self.people["Owner"])
        wrote = self.admin.record("User Permission", verb="POST", json={"user": self.people["Owner"], "allow": releases.RELEASE, "for_value": self.other(name), "apply_to_all_doctypes": 1})
        answer = self.admin.call(roles[0], users=[self.people["Owner"]], roles=["EGID Owner"])
        frappe.db.rollback()
        back = "EGID Owner" in frappe.get_all("Has Role", {"parent": self.people["Owner"]}, pluck="role")
        self.closed("hidden in three steps: the role goes, the limit comes, the role comes back", answer, back and not sees(releases.RELEASE, name))
        print("     steps:", gone.status_code, wrote.status_code, answer.status_code, "role is back:", back)
        frappe.db.delete("User Permission", {"user": self.people["Owner"]})
        frappe.db.commit()
        frappe.clear_cache(user=self.people["Owner"])
        if not back:
            answer = self.admin.call(roles[0], users=[self.people["Owner"]], roles=["EGID Owner"])
            self.check("the administrator does not give the role back either, also without the limit", 403, answer.status_code)
            frappe.get_doc("User", self.people["Owner"]).add_roles("EGID Owner")  # as whoever holds the server
            frappe.db.commit()
        owner = Actor("Owner", self.people["Owner"], self.password)  # a change of roles ends the open sessions
        self.check("the owner signs in and opens the payment again", True, sees(releases.RELEASE, name))
        answer = self.admin.record("Role", "EGID Owner", "PUT", json={"disabled": 1})
        frappe.db.rollback()
        self.closed("shut out: the role of the owner is switched off", answer, frappe.db.get_value("Role", "EGID Owner", "disabled"))
        frappe.db.set_value("Role", "EGID Owner", "disabled", 0)
        for person in [self.people["Owner"]]:
            if "EGID Owner" not in frappe.get_all("Has Role", {"parent": person}, pluck="role"):
                user = frappe.get_doc("User", person)
                user.add_roles("EGID Owner")
        frappe.db.commit()
        answer = self.admin.record("Role", "EGID Read Only Auditor", "DELETE")
        frappe.db.rollback()
        self.closed("shut out: the role of the auditor is deleted", answer, not frappe.db.exists("Role", "EGID Read Only Auditor"))
        other = "Harmless " + frappe.generate_hash(length=5)
        answer = self.admin.call("frappe.client.rename_doc", doctype="Role", old_name="EGID Read Only Auditor", new_name=other)
        frappe.db.rollback()
        gone = not frappe.db.exists("Role", "EGID Read Only Auditor")
        if gone:
            frappe.rename_doc("Role", other, "EGID Read Only Auditor", force=True)
            frappe.db.commit()
        self.closed("shut out: the role of the auditor gets another name", answer, gone)
        line = frappe.db.get_value("Custom DocPerm", {"parent": "Payment Entry", "role": "EGID Finance Officer", "permlevel": 0}, "*", as_dict=True)
        answer = self.admin.record("Custom DocPerm", line.name, "DELETE")
        frappe.db.rollback()
        gone = not frappe.db.exists("Custom DocPerm", line.name)
        if gone:
            frappe.get_doc({"doctype": "Custom DocPerm", **line}).db_insert()
            frappe.db.commit()
        self.closed("shut out: finance loses the line of rights for a payment", answer, gone)
        kept = frappe.get_all("Custom DocPerm", {"parent": "Payment Entry"}, "*")
        answer = self.admin.call(MANAGER + "reset", doctype="Payment Entry")
        frappe.db.rollback()
        gone = not frappe.db.exists("Custom DocPerm", {"parent": "Payment Entry", "role": "EGID Finance Officer"})
        for row in kept if gone else ():
            frappe.get_doc({"doctype": "Custom DocPerm", **row}).db_insert()
        frappe.db.commit()
        self.closed("rights of a booked payment go back to those of ERPNext", answer, gone)

    def admin_can_hire(self):
        user = frappe.get_doc("User", self.admin.email)
        user.add_roles("HR Manager")
        approved(user.name, "HR Manager")
        if not frappe.db.exists("Gender", {}):  # a site before its setup has none
            frappe.get_doc({"doctype": "Gender", "gender": "Synthetic"}).insert(ignore_permissions=True)
        frappe.db.commit()

    def other(self, name):
        return frappe.db.get_value(releases.RELEASE, {"name": ["!=", name]})

    def lawful(self):
        role = "Harmless " + frappe.generate_hash(length=5)
        self.check("lawful: a new role", True, self.admin.record("Role", verb="POST", json={"role_name": role}).ok)
        answer = self.admin.record("Custom DocPerm", verb="POST", json={"parent": "ToDo", "role": role, "permlevel": 0, "read": 1})
        self.check("lawful: rights on a record that is neither ours nor money", True, answer.ok, _raw(answer)[:160])
        answer = self.admin.record("User Permission", verb="POST", json={"user": self.admin.email, "allow": "Language", "for_value": "en", "apply_to_all_doctypes": 1})
        self.check("lawful: a person sees one language only", True, answer.ok, _raw(answer)[:160])
        frappe.db.commit()  # this program looks again: the request above wrote after its last look
        frappe.db.delete("User Permission", {"user": self.admin.email})
        person = self.people["Finance Officer"]
        made = lambda **more: self.admin.record("Employee", verb="POST", json={"first_name": "Synthetic " + frappe.generate_hash(length=6), "gender": frappe.db.get_value("Gender", {}), "date_of_birth": "1990-01-01", "date_of_joining": "2026-01-01",
                                                                                "company": frappe.db.get_value("Company", {}), "user_id": person, **more})
        self.admin_can_hire()
        answer = made()  # ERPNext ticks the box by itself
        self.check("an employee page that limits an officer is refused", (403, False), (answer.status_code, bool(frappe.db.exists("User Permission", {"user": person}))), _raw(answer)[:160])
        answer = made(create_user_permission=0)
        self.check("lawful: the officer is registered as an employee, without the box", True, answer.ok, _raw(answer)[:200])
        frappe.db.rollback()
        frappe.db.delete("Employee", {"user_id": person})
        self.as_before()


def run(part=None):
    if not (frappe.conf.allow_tests or frappe.conf.developer_mode):
        frappe.throw("Attacks run on disposable test sites only.")
    frappe.local.conf.throttle_user_limit = 100000  # synthetic accounts, in this process only
    suite = Rights()
    suite.prepare()
    for name in [part] if part else PARTS:
        suite.seen = suite.refused()
        try:
            getattr(suite, name)()
        finally:
            suite.as_before()
    print(f"right checks {suite.count} failed {len(suite.open)}")
    if suite.open:
        raise SystemExit("Open ways: " + ", ".join(suite.open))
    return "PASS"
