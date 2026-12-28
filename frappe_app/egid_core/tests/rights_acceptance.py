"""An administrator of accounts changes who may do what: opens clients' records, or shuts out the owner. Authorised internal test, synthetic data only.

Run with: bench --site <site> execute egid_core.tests.rights_acceptance.run    (disposable sites only, the web server must run)
"""
import json

import frappe

from egid_core.api.v1 import payment_releases as releases
from egid_core.tests.payment_acceptance import _raw
from egid_core.tests.template_acceptance import Templates
from egid_core.tests.tenant_acceptance import Actor

PARTS = ("opened", "shut_out", "lawful")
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
        kept = frappe.get_all("Custom DocPerm", {"parent": "Payment Entry"}, "*")
        answer = self.admin.call(MANAGER + "reset", doctype="Payment Entry")
        frappe.db.rollback()
        gone = not frappe.db.exists("Custom DocPerm", {"parent": "Payment Entry", "role": "EGID Finance Officer"})
        for row in kept if gone else ():
            frappe.get_doc({"doctype": "Custom DocPerm", **row}).db_insert()
        frappe.db.commit()
        self.closed("rights of a booked payment go back to those of ERPNext", answer, gone)

    def other(self, name):
        return frappe.db.get_value(releases.RELEASE, {"name": ["!=", name]})

    def lawful(self):
        role = "Harmless " + frappe.generate_hash(length=5)
        self.check("lawful: a new role", True, self.admin.record("Role", verb="POST", json={"role_name": role}).ok)
        answer = self.admin.record("Custom DocPerm", verb="POST", json={"parent": "ToDo", "role": role, "permlevel": 0, "read": 1})
        self.check("lawful: rights on a record that is neither ours nor money", True, answer.ok, _raw(answer)[:160])
        answer = self.admin.record("User Permission", verb="POST", json={"user": self.admin.email, "allow": "Language", "for_value": "en", "apply_to_all_doctypes": 1})
        self.check("lawful: a person sees one language only", True, answer.ok, _raw(answer)[:160])
        frappe.db.delete("User Permission", {"user": self.admin.email})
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
