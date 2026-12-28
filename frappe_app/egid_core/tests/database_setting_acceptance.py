"""The database server is set up in another way than EGID needs. Steps of money stop, on record, and everything else goes on. Synthetic data only.

Run with: bench --site <site> execute egid_core.tests.database_setting_acceptance.run    (disposable sites only, the web server must run)
It looks at what the server says and expects accordingly. So whoever holds the database runs it three times: with `set global innodb_snapshot_isolation` ON and OFF, where all
works, and with `set global transaction isolation level read committed`, where steps of money stop.
A connection keeps the setting it began with, and Frappe opens one for each request.
"""
import json

import frappe
from frappe.utils import now_datetime

from egid_core import money_seats
from egid_core.governance import LOG
from egid_core.tests.money_attack_acceptance import FIRST
from egid_core.tests.owner_role_acceptance import OwnerRole
from egid_core.tests.payment_acceptance import _raw
from egid_core.tests.takeover_acceptance import DECIDE
from egid_core.tests.tenant_acceptance import Actor

RELEASE = "EGID Payment Release"


class DatabaseSetting(OwnerRole):
    def step(self, label, rule, way, state):
        """Stopped: refused with 403, on record under its rule, nothing changed. Not stopped: it works, and something did change."""
        frappe.db.rollback()
        before, since = state(), now_datetime()
        answer = way()
        frappe.db.rollback()
        kept = frappe.db.count(LOG, {"action": "Refused", "rule": rule, "creation": [">=", since]})
        said = f"{answer.status_code} {_raw(answer)[:170]}"
        if self.wrong:
            self.check(f"{label}: stopped, on record, nothing changed", (403, True, True), (answer.status_code, kept == 1, state() == before), said)
        else:
            self.check(f"{label}: works", (True, 0, True), (answer.ok, kept, state() != before), said)

    def steps(self):
        self.target = self.owner()
        officer = self.fresh("EGID Finance Officer")
        release, paper = self.waiting(), json.loads(frappe.as_json(self.expense_paid()))
        seat = frappe.db.get_value(money_seats.SEAT, {"account": officer, "status": "Confirmed"})
        frappe.db.commit()
        owner, accountant = Actor("owner", self.target, self.password), Actor("accountant", self.people[FIRST], self.password)
        self.step("the owner approves a payment", "database_setting", lambda: owner.call(DECIDE, name=release, decision="Approved", note="checked"), lambda: frappe.db.get_value(RELEASE, release, "status"))
        self.step("an accountant writes a payment", "guard_payment", lambda: accountant.record("Journal Entry", verb="POST", json=paper), lambda: frappe.db.count("Journal Entry"))
        self.step("the owner closes the confirmation of an officer", "database_setting", lambda: owner.call("egid_core.api.v1.money_seats.close_money_seat", name=seat, note="left the company"), lambda: frappe.db.get_value(money_seats.SEAT, seat, "status"))
        listed = owner.call("frappe.client.get_list", doctype=RELEASE, fields=["name"], filters={"name": release})
        self.check("the owner still reads what waits", (200, True), (listed.status_code, release in listed.text))
        self.check("an administrator still works on an account", 200, self.admin.record("User", officer, "PUT", json={"bio": "text"}).status_code)
        done = self.server("restore", self.target, "--alone", "There is nobody else on this test site", "--without-backup", "A test of the setting, on a disposable site", typed=(self.password,))
        self.check("the owner's recovery on the server: " + ("stopped, and it says why" if self.wrong else "is not stopped by this"), self.wrong, "transaction_isolation=" in str(done), str(done)[-200:])


def run():
    if not (frappe.conf.allow_tests or frappe.conf.developer_mode):
        frappe.throw("Attacks run on disposable test sites only.")
    frappe.local.conf.throttle_user_limit = 100000  # synthetic accounts, in this process only
    snapshot, level = frappe.db.sql("select @@global.innodb_snapshot_isolation, @@global.transaction_isolation")[0]
    frappe.db.sql("set session transaction isolation level repeatable read")  # only this process, which makes the scenes
    frappe.local.egid_database_differs = None
    suite = DatabaseSetting()
    suite.wrong = level != "REPEATABLE-READ"
    print(f"the server says innodb_snapshot_isolation = {'ON' if snapshot else 'OFF'}, transaction_isolation = {level}")
    suite.prepare()
    suite.seen = suite.refused()
    suite.steps()
    print(f"setting checks {suite.count} failed {len(suite.open)}")
    if suite.open:
        raise SystemExit("Not as it has to be: " + ", ".join(suite.open))
    return "PASS"
