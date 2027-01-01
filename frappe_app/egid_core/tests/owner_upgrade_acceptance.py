"""A site from before the binding of the owner is brought to this version. Synthetic data only.

1. with the old code:   bench --site <site> execute egid_core.tests.owner_upgrade_acceptance.before
2. the new code is put in place, then:   bench --site <site> migrate
3. with the new code:   bench --site <site> execute egid_core.tests.owner_upgrade_acceptance.run
"""
import json
from unittest.mock import patch

import frappe

from egid_core import money_seats
from egid_core.tests.owner_identity_acceptance import SEATS, OwnerIdentity
from egid_core.tests.owner_role_acceptance import ROLE, USER
from egid_core.tests.payment_acceptance import _raw
from egid_core.tests.takeover_acceptance import DECIDE
from egid_core.tests.tenant_acceptance import Actor


def _notes():
    return frappe.get_site_path("private", "owner_upgrade_scene.json")


class Upgrade(OwnerIdentity):
    def old_site(self):
        """The owner and an officer were confirmed the ordinary way: asked for by themselves, decided by the owner before. Beside them a row that somebody wrote into the table."""
        first = self.fresh(ROLE)
        frappe.db.commit()
        people = {}
        for name, role in (("owner", ROLE), ("officer", "EGID Finance Officer")):
            account = self.fresh(role)
            frappe.db.delete(money_seats.SEAT, {"account": account})
            frappe.db.commit()
            asked = Actor(name, account, self.password).call(SEATS + "ask_for_money_seat", password=self.password, new_password="Own-" + self.password)
            answer = asked.json()["message"]
            decided = Actor("first", first, self.password).call(SEATS + "decide_money_seat", name=answer["name"], code=answer["code"], decision="Confirmed", note="spoke to them")
            self.check(f"before: the {name} asked and was confirmed", (200, 200), (asked.status_code, decided.status_code), "" if decided.ok else _raw(decided)[:200])
            people[name] = {"account": account, "seat": answer["name"]}
        assert Actor("owner", people["owner"]["account"], "Own-" + self.password).call(SEATS + "close_money_seat", name=frappe.db.get_value(money_seats.SEAT, {"account": first, "status": "Confirmed"}), note="left the company").ok
        frappe.db.rollback()
        forged = self.forced("seat switched to Confirmed")
        people["forged"] = {"account": forged, "seat": frappe.db.get_value(money_seats.SEAT, {"account": forged})}
        release = self.waiting()
        owner, taker = Actor("owner", people["owner"]["account"], "Own-" + self.password), Actor("forged", forged, self.password)
        self.check("before: the owner reads and approves", (True, True), (self.sees(owner), owner.call(DECIDE, name=release, decision="Approved", note="ok").ok))
        self.check("before: the forged row works just as well, that is the gap", True, self.sees(taker))
        with open(_notes(), "w") as file:
            json.dump({"people": people, "password": self.password}, file)

    def new_site(self):
        with open(_notes()) as file:
            scene = json.load(file)
        self.password = scene["password"]
        self.check("scene: the payment to read is there", self.secret, frappe.db.get_value("EGID Payment Release", self.paper, "receiver_name"))
        people, own = scene["people"], "Own-" + scene["password"]
        accounts = [people[name]["account"] for name in ("owner", "officer", "forged")]
        from egid_core import owner_identity

        self.check("after the migration nobody is confirmed and the site has no owner", ([False] * 3, None), ([money_seats.confirmed(account) for account in accounts], owner_identity.owner()))
        owner, taker = Actor("owner", accounts[0], own), Actor("forged", accounts[2], self.password)
        self.check("the owner still signs in, and reads no money yet", (accounts[0], False), (owner.call("frappe.auth.get_logged_user", "GET").json().get("message"), self.sees(owner)))
        self.check("attack: the forged row reads and approves", (False, False), (self.sees(taker), taker.call(DECIDE, name=self.waiting(), decision="Approved", note="x").ok))
        code, listed = self.server("candidates", "")
        found = {row["account"]: row for row in listed["waiting"]} if code == 0 else {}
        self.check("the list on the server names all three, and what speaks for each", (True, True, []), tuple(bool(found[a]["in_the_governance_log"] and found[a]["account_unchanged_since"]) for a in accounts[:2]) + (found[accounts[2]]["in_the_governance_log"],), "" if found else str(listed))
        self.check("looking at the list confirmed nobody", [False] * 3, [money_seats.confirmed(account) for account in accounts])
        alone, second = ("--alone", "There is no other person in the company yet"), self.fresh("System Manager")
        reason = "Checked against the list of the owner"
        code, said = self.server("confirm", accounts[2], "--seat", people["forged"]["seat"], "--second", second, typed=(self.admin_password, self.password), reason=reason)
        self.check("attack: the forged row is not confirmed, even by whoever holds the server", (True, True, False), (code != 0, "knows nothing" in str(said), money_seats.confirmed(accounts[2])), str(said)[-160:])
        by_one = lambda name, account: self.server("confirm", account, "--seat", people[name]["seat"], *alone, typed=(self.admin_password,), reason=reason)
        code, said = by_one("owner", accounts[0])
        self.check("one person alone confirms nobody while another one could sign", (True, True, False), (code != 0, "One of them has to" in str(said), money_seats.confirmed(accounts[0])), str(said)[-160:])
        others = self.others_stopped()
        self.check("nobody else: somebody who can sign comes while the backup is written", (True, False), self.somebody_comes(accounts[0], people["owner"]["seat"], others[0], reason))
        for name, account in (("owner", accounts[0]), ("officer", accounts[1])):
            code, done = by_one(name, account) if name == "owner" else self.server("confirm", account, "--seat", people[name]["seat"], "--second", second, typed=(self.admin_password, self.password), reason=reason)
            owner_identity.forget()
            self.check(f"the {name} is confirmed, one by one, by name", (0, True), (code, money_seats.confirmed(account)), "" if code == 0 else self.said[-250:])
            self.enabled(others, 1)
        self.check("the site has its one owner", accounts[0], owner_identity.owner())
        release = self.waiting()
        owner = Actor("owner", accounts[0], own)
        answer = owner.call(DECIDE, name=release, decision="Approved", note="ok")
        frappe.db.rollback()
        self.check("lawful: the owner signs in with the same password, reads and approves", (True, "Approved"), (self.sees(owner), frappe.db.get_value("EGID Payment Release", release, "status")), "" if answer.ok else _raw(answer)[:200])
        self.check("lawful: the officer is confirmed too", "Confirmed", Actor("officer", accounts[1], own).call(SEATS + "my_money_seat", "GET").json()["message"]["status"])
        self.check("attack: the forged row, afterwards", False, self.sees(Actor("forged", accounts[2], self.password)))
        self.check("attack: the administrator takes the role of this owner", 403, self.admin.call(USER + "bulk_remove_roles", users=[accounts[0]], roles=[ROLE]).status_code)


    def others_stopped(self):
        """From here on nobody but the operator could sign."""
        others = frappe.db.sql_list("""select distinct u.name from tabUser u join `tabHas Role` r on r.parent = u.name and r.parenttype = 'User' and r.role = 'System Manager'
                                       where u.enabled = 1 and u.name not in ('Administrator', %s)""", self.admin.email)
        self.enabled(others, 0)
        return others

    @staticmethod
    def enabled(accounts, value):
        frappe.db.sql("update tabUser set enabled = %s where name in %s", (value, tuple(accounts)))
        frappe.db.commit()
        frappe.clear_cache()

    def somebody_comes(self, account, seat, somebody, reason):
        from egid_core import owner_recovery

        def comes():
            self.enabled([somebody], 1)
            return {}

        with patch.object(owner_recovery, "checked_backup", side_effect=comes):
            try:
                owner_recovery.recover("confirm", account, self.admin.email, self.admin_password, reason, alone="There is no other person in the company yet", seat=seat)
                refused = False
            except frappe.PermissionError as error:
                refused = "One of them has to" in str(error)
        frappe.set_user("Administrator")
        self.enabled([somebody], 0)
        return refused, money_seats.confirmed(account)


def _suite():
    if not (frappe.conf.allow_tests or frappe.conf.developer_mode):
        frappe.throw("Attacks run on disposable test sites only.")
    frappe.local.conf.throttle_user_limit = 100000  # synthetic accounts, in this process only
    suite = Upgrade()
    suite.prepare()
    suite.admin_password = suite.password
    return suite


def _finish(suite):
    print(f"upgrade checks {suite.count} failed {len(suite.open)}")
    if suite.open:
        raise SystemExit("Open ways: " + ", ".join(suite.open))
    return "PASS"


def before():
    suite = _suite()
    suite.old_site()
    return _finish(suite)


def run():
    from egid_core import owner_identity

    found = owner_identity.owner()  # before anything of ours names one
    suite = _suite()
    owner_identity.set_owner(None)  # the people of the other suites came with an owner of their own
    suite.check("the migration named no owner", None, found)
    suite.new_site()
    return _finish(suite)
