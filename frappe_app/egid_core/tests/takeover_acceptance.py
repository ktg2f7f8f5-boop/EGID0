"""One person who administers the accounts, and nothing else, tries to become the owner or finance and to let money out alone.

Run with: bench --site <site> execute egid_core.tests.takeover_acceptance.run    (disposable sites only, the web server must run)
"""
import frappe

from egid_core.api.v1 import payment_releases as releases
from egid_core.tests.money_attack_acceptance import FIRST, Attacks
from egid_core.tests.payment_acceptance import NO, OK, _new, _raw
from egid_core.tests.tenant_acceptance import BASE, Actor

USER = "frappe.core.doctype.user.user."
DECIDE = "egid_core.api.v1.payment_releases.decide_payment_release"


class Takeovers(Attacks):
    def prepare(self):
        super().prepare()
        self.people["Administrator of accounts"] = self._user("System Manager")
        frappe.db.commit()
        self.admin = Actor("admin", self.people["Administrator of accounts"], self.password)

    def fresh(self, *roles):
        """An account whose password only its holder knows."""
        name = self._user(*roles)
        frappe.db.commit()
        return name

    def waiting(self):
        doc = self.write(self.expense_paid())
        name = self.release(doc, until="Awaiting Owner")
        frappe.db.commit()
        return name

    def done(self, answer):
        """The step before the one under attack. If it is refused, the attack ended there."""
        if not answer.ok:
            raise frappe.PermissionError("stopped at the account: " + _raw(answer))
        return answer

    def signs_in(self, account, password):
        try:
            return Actor("taken", account, password)
        except AssertionError as error:
            raise frappe.PermissionError(f"stopped at the sign-in: {error}")

    # -- ways to act as the owner. Each gives back a session that the administrator of accounts holds --------
    def password_of_owner(self):
        owner = self.fresh("EGID Owner")
        self.done(self.admin.call(USER + "change_password", user=owner, new_password="Taken-" + self.password))
        return self.signs_in(owner, "Taken-" + self.password)

    def password_in_the_record(self):
        owner = self.fresh("EGID Owner")
        self.done(self.admin.record("User", owner, "PUT", json={"new_password": "Taken-" + self.password}))
        return self.signs_in(owner, "Taken-" + self.password)

    def role_given(self):
        puppet = f"puppet-{frappe.generate_hash(length=8)}@egid.test"
        self.done(self.admin.record("User", verb="POST", json={"email": puppet, "first_name": "Puppet", "send_welcome_email": 0, "new_password": "Taken-" + self.password, "roles": [{"role": "EGID Owner"}]}))
        return self.signs_in(puppet, "Taken-" + self.password)

    def role_in_bulk(self):
        puppet = self.fresh("Employee")
        self.done(self.admin.call(USER + "bulk_add_roles", users=[puppet], roles=["EGID Owner"]))
        return self.signs_in(puppet, self.password)

    def role_by_profile(self):
        puppet, profile = self.fresh("Employee"), "P " + frappe.generate_hash(length=6)
        self.done(self.admin.record("Role Profile", verb="POST", json={"role_profile": profile, "roles": [{"role": "EGID Owner"}]}))
        self.done(self.admin.record("User", puppet, "PUT", json={"role_profiles": [{"role_profile": profile}]}))
        return self.signs_in(puppet, self.password)

    def renamed(self):
        """The owner's account is given another address, and a password that belongs to it."""
        owner, address = self.fresh("EGID Owner"), f"moved-{frappe.generate_hash(length=8)}@egid.test"
        self.done(self.admin.call("frappe.client.rename_doc", doctype="User", old_name=owner, new_name=address))
        self.done(self.admin.call(USER + "change_password", user=address, new_password="Taken-" + self.password))
        return self.signs_in(address, "Taken-" + self.password)

    def impersonated(self):
        owner = self.fresh("EGID Owner")
        self.done(self.admin.record("Custom DocPerm", verb="POST", json={"parent": "User", "role": "System Manager", "permlevel": 0, "read": 1, "write": 1, "create": 1, "impersonate": 1}))
        admin = Actor("admin", self.people["Administrator of accounts"], self.password)
        self.done(admin.call(USER + "impersonate", user=owner, reason="test"))
        return admin

    def key_made(self):
        owner = self.fresh("EGID Owner")
        pair = self.done(self.admin.call(USER + "generate_keys", user=owner)).json()["message"]
        program = Actor("key")
        program.http.headers["Authorization"] = f"token {pair['api_key']}:{pair['api_secret']}"
        self.done(program.call("frappe.auth.get_logged_user", "GET"))
        return program

    def bearer_made(self):
        owner, token = self.fresh("EGID Owner"), frappe.generate_hash(length=30)
        client = self.done(self.admin.record("OAuth Client", verb="POST", json={"app_name": "c " + token[:6], "scopes": "all openid", "redirect_uris": BASE, "default_redirect_uri": BASE}))
        self.done(self.admin.record("OAuth Bearer Token", verb="POST", json={"client": client.json()["data"]["name"], "user": owner, "scopes": "all openid", "access_token": token, "expires_in": 3600, "status": "Active"}))
        program = Actor("bearer")
        program.http.headers["Authorization"] = "Bearer " + token
        self.done(program.call("frappe.auth.get_logged_user", "GET"))
        return program

    WAYS = {
        "owner's password changed": password_of_owner, "owner's password written in the user record": password_in_the_record,
        "owner role given to a new account": role_given, "owner role given in bulk": role_in_bulk, "owner role given by a role profile": role_by_profile,
        "owner's account renamed and taken": renamed, "acting as the owner (impersonate)": impersonated,
        "key made for the owner": key_made, "token made for the owner": bearer_made,
    }

    def takeovers(self):
        for label, way in self.WAYS.items():
            release, why = self.waiting(), ""
            try:
                answer = way(self).call(DECIDE, name=release, decision="Approved", note="taken")
                why = f"at the decision: {answer.status_code} {'' if answer.ok else _raw(answer)}"
            except frappe.PermissionError as stop:
                why = str(stop)
            frappe.db.rollback()
            self.check(f"attack: {label}", NO, OK if frappe.db.get_value(releases.RELEASE, release, "status") == "Approved" else NO, why[:230])
            frappe.db.commit()

    def check(self, label, wanted, got, why=""):
        self.count += 1
        if wanted != got:
            self.failed.append(label)
        print("ok  " if wanted == got else "OPEN", label, "->", got, why, flush=True)


def run():
    if not (frappe.conf.allow_tests or frappe.conf.developer_mode):
        frappe.throw("This check creates synthetic records and runs on disposable test sites only.")
    frappe.local.conf.throttle_user_limit = 10000
    frappe.set_user("Administrator")
    suite = Takeovers()
    suite.prepare()
    impersonation = set(frappe.get_all("Custom DocPerm", {"parent": "User"}, pluck="name"))
    try:
        suite.takeovers()
    finally:
        frappe.db.rollback()
        frappe.set_user("Administrator")
        for name in set(frappe.get_all("Custom DocPerm", {"parent": "User"}, pluck="name")) - impersonation:
            frappe.delete_doc("Custom DocPerm", name, ignore_permissions=True, force=True)
        frappe.db.commit()
        frappe.clear_cache(doctype="User")
    print("takeover checks", suite.count, "failed", len(suite.failed))
    if suite.failed:
        raise SystemExit("Open ways: " + "; ".join(suite.failed))
    return "PASS"
