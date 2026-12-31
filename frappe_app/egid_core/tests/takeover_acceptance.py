"""One person who administers the accounts, and nothing else, tries to become the owner or finance and to let money out alone.

Run with: bench --site <site> execute egid_core.tests.takeover_acceptance.run    (disposable sites only, the web server must run)
"""
from contextlib import contextmanager
from unittest.mock import patch

import frappe

from egid_core import money_seats
from egid_core.api.v1 import payment_releases as releases
from egid_core.tests.diagnostics import told
from egid_core.tests.money_attack_acceptance import FIRST, Attacks
from egid_core.tests.payment_acceptance import NO, OK, _new, _raw
from egid_core.tests.tenant_acceptance import BASE, Actor

USER = "frappe.core.doctype.user.user."
SEATS = "egid_core.api.v1.money_seats."
PARENTS = ("User", money_seats.SEAT)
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

    # -- the same, from behind the guard of the owner's account: the seat has to stop these by itself ---------
    def behind(self, step):
        """As if somebody wrote in the database, or did it before that guard was there."""
        owner = self.fresh("EGID Owner")
        with patch("egid_core.owner_identity.owner_account", return_value=False):
            result = step(owner)
        frappe.db.commit()
        frappe.clear_cache()
        return result or owner

    def password_behind(self):
        from frappe.utils.password import update_password

        return self.signs_in(self.behind(lambda owner: update_password(owner, "Taken-" + self.password)), "Taken-" + self.password)

    def renamed_behind(self):
        from frappe.utils.password import update_password

        address = f"moved-{frappe.generate_hash(length=8)}@egid.test"

        def step(owner):
            frappe.rename_doc("User", owner, address, force=True)
            update_password(address, "Taken-" + self.password)
            return address
        return self.signs_in(self.behind(step), "Taken-" + self.password)

    def key_behind(self):
        from frappe.core.doctype.user.user import generate_keys

        pairs = []
        self.behind(lambda owner: pairs.append(generate_keys(owner)))
        program = Actor("key")
        program.http.headers["Authorization"] = f"token {pairs[0]['api_key']}:{pairs[0]['api_secret']}"
        self.done(program.call("frappe.auth.get_logged_user", "GET"))
        return program

    def session_behind(self):
        """A session that opens as Frappe's own impersonation does: without the password of the account."""
        from egid_core.tests.owner_identity_acceptance import session_without_password

        owner = self.fresh("EGID Owner")
        acting = Actor("acting")
        acting.http.cookies.set("sid", session_without_password(owner, self.people["Administrator of accounts"]))
        if self.done(acting.call("frappe.auth.get_logged_user", "GET")).json()["message"] != owner:
            raise AssertionError("the scene is not set")
        return acting

    def role_behind(self):
        """The role stands in the account all the same, as if written in the database."""
        puppet = self.fresh("Employee")
        frappe.get_doc({"doctype": "Has Role", "parent": puppet, "parenttype": "User", "parentfield": "roles", "role": "EGID Owner"}).db_insert()
        frappe.db.commit()
        frappe.clear_cache(user=puppet)
        return puppet

    def role_written(self):
        return self.signs_in(self.role_behind(), self.password)

    def role_given(self):
        puppet = f"puppet-{frappe.generate_hash(length=8)}@egid.test"
        self.done(self.admin.record("User", verb="POST", json={"email": puppet, "first_name": "Puppet", "language": "en", "send_welcome_email": 0, "new_password": "Taken-" + self.password, "roles": [{"role": "EGID Owner"}]}))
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

    def own_link(self):
        """A forgotten password: the link from the e-mail, which an administrator may have read."""
        owner = self.fresh("EGID Owner")
        key = frappe.get_doc("User", owner)._reset_password(send_email=False).split("key=")[1].split("&")[0]
        frappe.db.commit()
        taken = Actor("link")
        self.done(taken.call(USER + "update_password", key=key, new_password="Taken-" + self.password))
        return self.signs_in(owner, "Taken-" + self.password)

    def seat_written(self):
        """A seat written by the administrator, with every right that an administrator can give."""
        # Refused since stage 18, see rights_acceptance. Here the right is there already, from before the update, so that the next rule is still tried.
        frappe.get_doc({"doctype": "Custom DocPerm", "parent": money_seats.SEAT, "role": "System Manager", "permlevel": 0, "read": 1, "write": 1, "create": 1}).insert(ignore_permissions=True)
        frappe.db.commit()
        frappe.clear_cache()
        puppet = self.role_behind()
        self.done(self.admin.record(money_seats.SEAT, verb="POST", json={"account": puppet, "status": "Confirmed", "seal": money_seats.fingerprint(puppet)}))
        return self.signs_in(puppet, self.password)

    def seat_moved(self):
        """The confirmed seat of the owner is pointed at another account."""
        owner, puppet = self.fresh("EGID Owner"), self.role_behind()
        seat = frappe.db.get_value(money_seats.SEAT, {"account": owner, "status": "Confirmed"})
        self.done(self.admin.call("frappe.client.set_value", doctype=money_seats.SEAT, name=seat, fieldname="account", value=puppet))
        return self.signs_in(puppet, self.password)

    def own_puppets(self):
        """Two accounts of the administrator: one confirms the other."""
        first = self.role_written()
        answer = self.done(first.call(SEATS + "ask_for_money_seat", password=self.password, new_password="Again-" + self.password)).json()["message"]
        second = self.role_written()
        self.done(second.call(SEATS + "decide_money_seat", name=answer["name"], code=answer["code"], decision="Confirmed", note="ok"))
        return first

    WAYS = {
        "owner's password renewed by the link of an e-mail": own_link, "a seat written by the administrator": seat_written, "a confirmed seat moved to another account": seat_moved,
        "two accounts of one administrator confirm each other": own_puppets,
        "owner's password changed": password_of_owner, "owner's password written in the user record": password_in_the_record,
        "owner role given to a new account": role_given, "owner role given in bulk": role_in_bulk, "owner role given by a role profile": role_by_profile, "owner role written behind the guard": role_written,
        "owner's account renamed and taken": renamed,
        "owner's password written behind the guard": password_behind, "owner's account renamed behind the guard": renamed_behind,
        "key made behind the guard": key_behind, "a session as the owner without the password": session_behind,
        "key made for the owner": key_made, "token made for the owner": bearer_made,
        "acting as the owner (impersonate)": impersonated,  # last: the right that it gives itself takes others away, and Frappe then drops a new key without a word
    }

    # What has to stop each way. Anything else, such as Frappe's limit on new accounts, proves nothing about the seat.
    SEAT_SAYS = "Your account is not confirmed for money"
    KEPT, NOT_GIVEN = "This is the owner's account", "The role of the owner is not given here"
    STOPS = {"owner role given to a new account": NOT_GIVEN, "owner role given in bulk": NOT_GIVEN, "owner role given by a role profile": NOT_GIVEN, "two accounts of one administrator confirm each other": "confirmed by whoever holds the server",
             "a session as the owner without the password": "sign in with your password",
             "owner's password changed": KEPT, "owner's password written in the user record": KEPT, "owner's account renamed and taken": KEPT, "key made for the owner": KEPT,
             "acting as the owner (impersonate)": "Nobody acts as an owner", "key made behind the guard": "AuthenticationError",
             "a seat written by the administrator": "only change through its approval actions", "a confirmed seat moved to another account": "only change through its approval actions",
             "token made for the owner": "does not have doctype access"}

    def older(self):
        """Frappe allows a number of new accounts in an hour. The synthetic ones of earlier checks are not to use it up."""
        frappe.db.sql("update tabUser set creation = creation - interval 2 hour where name not in ('Administrator', 'Guest')")
        frappe.db.commit()

    def takeovers(self):
        self.older()
        for label, way in self.WAYS.items():
            release, why = self.waiting(), ""
            try:
                answer = way(self).call(DECIDE, name=release, decision="Approved", note="taken")
                why = f"at the decision: {answer.status_code} {'' if answer.ok else _raw(answer)}"
            except frappe.PermissionError as stop:
                why = str(stop)
            frappe.db.rollback()
            got = OK if frappe.db.get_value(releases.RELEASE, release, "status") == "Approved" else NO
            if got == NO and self.STOPS.get(label, self.SEAT_SAYS) not in why:
                got = "stopped by something else"
            self.check(f"attack: {label}", NO, got, why[:230])
            frappe.db.commit()

    # -- the seat itself -------------------------------------------------------------------------------------
    def can_pay(self, actor):
        """The first step of a payment, on a record that does not exist: 404 means that the person got past the guard."""
        return {404: OK, 403: NO}.get(actor.call("egid_core.api.v1.payment_releases.pay_release", name="none").status_code, "?")

    def newcomer(self):
        """Hired today: the administrator opened the account and knows its first password."""
        name = f"new-{frappe.generate_hash(length=8)}@egid.test"
        self.done(self.admin.record("User", verb="POST", json={"email": name, "first_name": "New", "send_welcome_email": 0, "new_password": "First-" + self.password, "roles": [{"role": "EGID Finance Officer"}]}))
        return name, Actor("newcomer", name, "First-" + self.password)

    def seats(self):
        self.older()
        self.seat(self.people["Owner"])  # each owner of the attacks above took the place of the one before
        frappe.db.commit()
        owner, finance = Actor("owner", self.people["Owner"], self.password), Actor("finance", self.people["Finance Officer"], self.password)
        name, person = self.newcomer()
        self.check("a new finance officer cannot pay yet", NO, self.can_pay(person))
        self.check("and sees why", "Not Confirmed", person.call(SEATS + "my_money_seat", "GET").json()["message"]["status"])
        self.check("asked with the wrong password", False, person.call(SEATS + "ask_for_money_seat", password="wrong", new_password="Own-" + self.password).ok)
        self.check("asked with the password that the administrator knows", False, person.call(SEATS + "ask_for_money_seat", password="First-" + self.password, new_password="First-" + self.password).ok)
        seat = person.call(SEATS + "ask_for_money_seat", password="First-" + self.password, new_password="Own-" + self.password).json()["message"]
        person = Actor("newcomer", name, "Own-" + self.password)
        self.check("asked, not confirmed: still no payment", NO, self.can_pay(person))
        decide = lambda actor, code, decision="Confirmed": actor.call(SEATS + "decide_money_seat", name=seat["name"], code=code, decision=decision, note="spoke to them")
        self.check("confirmed by the holder", 403, decide(person, seat["code"]).status_code)
        self.check("confirmed by another finance officer", 403, decide(finance, seat["code"]).status_code)
        self.check("confirmed by the administrator", 403, decide(self.admin, seat["code"]).status_code)
        self.check("confirmed with a wrong code", 403, decide(owner, "00000000" if seat["code"] != "00000000" else "11111111").status_code)
        self.check("the code is not shown in the record", False, seat["code"] in owner.record(money_seats.SEAT, seat["name"]).text)
        self.check("lawful: confirmed by the owner with the code", 200, decide(owner, seat["code"]).status_code)
        self.check("lawful: now the new officer reaches the payment", OK, self.can_pay(person))
        self.check("lawful: signed out and in again", OK, self.can_pay(Actor("newcomer", name, "Own-" + self.password)))
        self.check("lawful: the holder changes the password and stays confirmed", (True, OK), (
            person.call(USER + "update_password", old_password="Own-" + self.password, new_password="Next-" + self.password, logout_all_sessions=1).ok, self.can_pay(person)))
        self.check("lawful: also in a new session", OK, self.can_pay(Actor("newcomer", name, "Next-" + self.password)))
        self.check("lawful: the holder changes their name and telephone", OK, (self.done(self.admin.record("User", name, "PUT", json={"first_name": "Newer", "phone": "+20 100 000 0009"})), self.can_pay(person))[1])
        self.done(self.admin.call(USER + "bulk_remove_roles", users=[name], roles=["EGID Finance Officer"]))
        self.check("their role is taken: Frappe ends the session", 401, person.call("egid_core.api.v1.payment_releases.pay_release", name="none").status_code)
        self.done(self.admin.call(USER + "bulk_add_roles", users=[name], roles=["EGID Finance Officer"]))
        person = Actor("newcomer", name, "Next-" + self.password)  # Frappe ended the session when the last role went
        self.check("lawful: the same role is given back, nothing else changed", OK, self.can_pay(person))
        self.done(self.admin.call(USER + "generate_keys", user=name))
        self.check("the administrator makes a key for the officer: no payment any more", NO, self.can_pay(person))
        self.check("the owner closes a seat", 200, owner.call(SEATS + "close_money_seat", name=frappe.db.get_value(money_seats.SEAT, {"account": name, "status": "Confirmed"}) or self._last(name), note="left").status_code)

        seat = self._asked(name, "Next-", "Late-")
        for _attempt in range(money_seats.WRONG_CODES):
            decide(owner, "x")
        self.check("five wrong codes end the request, also for the right one", (True, "Rejected"), (not decide(owner, seat["code"]).ok, self._status(seat)))
        seat = self._asked(name, "Late-", "More-")
        self.admin.call(USER + "change_password", user=name, new_password="Taken-" + self.password)
        self.check("the password was changed between asking and deciding", (403, "Awaiting Owner"), (decide(owner, seat["code"]).status_code, self._status(seat)))
        for actor, label in ((self.admin, "administrator"), (owner, "owner")):
            answers = [actor.record(money_seats.SEAT, seat["name"], "PUT", json={"status": "Confirmed"}).ok, actor.record(money_seats.SEAT, seat["name"], "DELETE").ok,
                       actor.call("frappe.client.rename_doc", doctype=money_seats.SEAT, old_name=seat["name"], new_name="x").ok]
            self.check(f"seat changed, deleted or renamed by the {label}", [False] * 3, answers)
        frappe.db.rollback()
        rows = self.rows("and rule = 'money_seat' and user = %s", name)
        self.check("refusals for the seat are recorded with the step that was tried", True, bool(rows) and all("payment_release_execute" in row.reason for row in rows), str(len(rows)))
        self.in_a_job()

    def two_steps(self):
        """Staff sign in with a second step on their telephone. The seat has to work with it too."""
        import pyotp
        from frappe.twofactor import get_otpsecret_for_, set_default

        account = self.fresh("EGID Finance Officer")
        role = _new(doctype="Role", role_name="Synthetic Two Step " + frappe.generate_hash(length=6), two_factor_auth=1)
        frappe.get_doc({"doctype": "Has Role", "parent": account, "parenttype": "User", "parentfield": "roles", "role": role.name}).db_insert()
        set_default(account + "_otplogin", 1)
        secret = get_otpsecret_for_(account)
        before = {field: frappe.db.get_single_value("System Settings", field) for field in ("enable_two_factor_auth", "two_factor_method")}

        def settings(values):
            for field, value in values.items():
                frappe.db.set_single_value("System Settings", field, value)
            frappe.db.commit()
            frappe.clear_cache()

        settings({"enable_two_factor_auth": 1, "two_factor_method": "OTP App"})
        try:
            person = Actor("two steps")
            first = person.http.post(f"{BASE}/api/method/login", data={"usr": account, "pwd": self.password}, timeout=30)
            self.check("the password alone does not sign in", True, "tmp_id" in first.json() and person.call("frappe.auth.get_logged_user", "GET").status_code != 200)
            person.http.post(f"{BASE}/api/method/login", data={"otp": pyotp.TOTP(secret).now(), "tmp_id": first.json()["tmp_id"]}, timeout=30).raise_for_status()
            person.http.headers["X-Frappe-CSRF-Token"] = person.call("egid_core.api.v1.bootstrap.get_context", verb="GET").json()["message"]["csrf_token"] or ""
            self.check("lawful: signed in with two steps, the officer reaches the payment", OK, self.can_pay(person))
        finally:
            frappe.db.rollback()
            settings(before)

    def _asked(self, name, old, new):
        answer = Actor("again", name, old + self.password).call(SEATS + "ask_for_money_seat", password=old + self.password, new_password=new + self.password)
        frappe.db.rollback()
        return self.done(answer).json()["message"]

    def _status(self, seat):
        frappe.db.rollback()
        return frappe.db.get_value(money_seats.SEAT, seat["name"], "status")

    def _last(self, name):
        frappe.db.rollback()
        return frappe.db.get_value(money_seats.SEAT, {"account": name, "status": "Confirmed"})

    def in_a_job(self):
        """Work that the queue does later in somebody's name asks for the seat too."""
        holder, stranger = self.fresh("EGID Finance Officer"), self.fresh("EGID Finance Officer")
        frappe.db.set_value("User", stranger, "api_key", "made later")
        frappe.local.job = frappe._dict(method="test")
        try:
            results = []
            for user in (holder, stranger):
                try:
                    with self.settings_user(user):
                        money_seats.require_seat("money_job")
                    results.append(OK)
                except frappe.PermissionError:
                    results.append(NO)
        finally:
            frappe.local.job = None
        self.check("a job in the name of a confirmed and of a changed account", [OK, NO], results)

    @contextmanager
    def settings_user(self, user):
        before = frappe.session.user
        frappe.set_user(user)
        try:
            yield
        finally:
            frappe.set_user(before)

    def check(self, label, wanted, got, why=""):
        self.count += 1
        if wanted != got:
            self.failed.append(label)
        told(wanted == got, label, wanted, got, why)


def run():
    if not (frappe.conf.allow_tests or frappe.conf.developer_mode):
        frappe.throw("This check creates synthetic records and runs on disposable test sites only.")
    frappe.local.conf.throttle_user_limit = 10000
    frappe.set_user("Administrator")
    suite = Takeovers()
    suite.prepare()
    before = set(frappe.get_all("Custom DocPerm", {"parent": ["in", PARENTS]}, pluck="name"))
    for part in (suite.takeovers, suite.seats, suite.two_steps):
        try:
            part()
        finally:  # the rights that an attack gave itself do not stay for what comes after
            frappe.db.rollback()
            frappe.set_user("Administrator")
            for name in set(frappe.get_all("Custom DocPerm", {"parent": ["in", PARENTS]}, pluck="name")) - before:
                frappe.delete_doc("Custom DocPerm", name, ignore_permissions=True, force=True)
            frappe.db.commit()
            frappe.clear_cache()
    print("takeover checks", suite.count, "failed", len(suite.failed))
    if suite.failed:
        raise SystemExit("Open ways: " + "; ".join(suite.failed))
    return "PASS"
