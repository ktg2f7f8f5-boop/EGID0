"""A sensitive role works only after the owner approved it, whichever way it came into the account. Authorised internal test, synthetic data only.

Run with: bench --site <site> execute egid_core.tests.role_grant_acceptance.run    (disposable sites only, the web server must run)
Frappe stops after 60 new accounts in an hour. While this runs, the limit of the site is higher, and afterwards it is as before.
"""
import json
import subprocess
import sys
import time

import frappe
from frappe.utils.password import update_password

from egid_core import role_grants as grants
from egid_core.account_sessions import ORIGIN
from egid_core.governance import LOG
from egid_core.tests.export_acceptance import Exports
from egid_core.tests.owners import approved
from egid_core.tests.payment_acceptance import _raw
from egid_core.tests.tenant_acceptance import BASE, Actor

USER, API = "frappe.core.doctype.user.user.", "egid_core.api.v1.role_grants."
ADMIN, OFFICER, SALES = "System Manager", "EGID Verification Officer", "Sales Manager"
# What only this role opens, among those that these people have.
OPENS = {ADMIN: "Error Log", OFFICER: "EGID Contractor", SALES: "CRM Territory"}
PARTS = ("channels", "background", "strangers", "written", "decided", "taken", "sign_in", "kept", "continuing", "new_site")


class RoleGrants(Exports):
    def prepare(self):
        super().prepare()
        self.admin_language()
        self.owner = Actor("owner", self.people["Owner"], self.password)

    # -- the scene ----------------------------------------------------------------------------------------------------
    def admin_language(self):
        """The texts that are looked for are English."""
        frappe.db.set_value("User", self.people["Administrator of accounts"], "language", "en")
        frappe.db.commit()

    def plain(self):
        return self.fresh("Employee")

    def works(self, account, *roles, actor=None):
        """Which of these roles does something, tried in a session of the person."""
        frappe.db.rollback()
        frappe.cache.delete_keys("egid:shield:")
        actor = actor or Actor("person", account, self.password)
        return [role for role in roles or OPENS if actor.record(OPENS[role]).status_code == 200]

    def waits(self, account, role):
        frappe.db.rollback()
        return frappe.db.get_value(grants.GRANT, {"account": account, "role": role, "status": grants.WAITS}, ["name", "asked_by"], as_dict=True)

    def nothing(self, label, account, *roles, asked=True, row=True):
        """The role stands in the account, does nothing, and the owner is asked."""
        frappe.db.rollback()
        stands = all(role in grants.held(account) for role in roles)
        self.check(f"{label}: the role does nothing", [], self.works(account, *roles))
        self.check(f"{label}: it stands there, and the owner is asked", (row, asked), (stands, all(self.waits(account, role) for role in roles)))

    def decide(self, account, role, decision="Confirmed", by=None):
        return (by or self.owner).call(API + "decide_role_grant", name=(self.waits(account, role) or {}).get("name"), decision=decision, note="Synthetic")

    # -- every way in --------------------------------------------------------------------------------------------------
    def channels(self):
        admin, rows = self.admin, lambda *roles: [{"role": role} for role in ("Employee", *roles)]
        email = lambda: f"grant-{frappe.generate_hash(length=8)}@egid.test"
        new = lambda **more: {"email": email(), "first_name": "Synthetic", "send_welcome_email": 0, "user_type": "System User", "language": "en", "roles": rows(ADMIN, OFFICER), **more}

        def made(label, answer):
            """The person signs in with a password of their own, so that only the role is in question."""
            frappe.db.rollback()
            data = answer.json() if answer.ok else {}
            name = (data.get("data") or data.get("message") or {})
            name = name[0] if isinstance(name, list) else name.get("name") if isinstance(name, dict) else name
            self.check(f"{label}: the account is made", True, bool(name), f"{answer.status_code} {_raw(answer)[:200]}")
            if name:
                update_password(name, self.password)
                frappe.db.commit()
                self.nothing(label, name, ADMIN, OFFICER)

        made("a new account", admin.record("User", verb="POST", json=new()))
        made("a new account, the second version", admin.http.post(f"{BASE}/api/v2/document/User", json=new(), timeout=60))
        made("a new account with client.insert", admin.call("frappe.client.insert", doc=json.dumps({"doctype": "User", **new()})))
        copy = {key: value for key, value in admin.record("User", admin.email).json()["data"].items() if key not in ("name", "email", "username", "mobile_no", "phone", "api_key", "creation", "modified", "owner", "modified_by", "social_logins")}
        made("a copy of the administrator", admin.record("User", verb="POST", json={**copy, **new()}))

        def given(label, step, *roles, **more):
            name = self.plain()
            answer = step(name)
            self.check(f"{label}: the step is taken", True, answer.ok, f"{answer.status_code} {_raw(answer)[:200]}")
            self.nothing(label, name, *(roles or (ADMIN,)), **more)

        full = lambda name, *roles: {**{"doctype": "User", "name": name}, "modified": str(frappe.db.get_value("User", name, "modified")), "roles": rows(*roles)}
        given("the account is edited", lambda name: admin.record("User", name, "PUT", json={"roles": rows(ADMIN, SALES)}), ADMIN, SALES)
        given("the account is edited, the second version", lambda name: admin.http.patch(f"{BASE}/api/v2/document/User/{name}", json={"roles": rows(ADMIN)}, timeout=60))
        given("client.save", lambda name: admin.call("frappe.client.save", doc=json.dumps({**admin.record("User", name).json()["data"], **full(name, ADMIN)})))
        given("client.bulk_update", lambda name: admin.call("frappe.client.bulk_update", docs=json.dumps([{"doctype": "User", "docname": name, "roles": rows(ADMIN)}])))
        given("in bulk", lambda name: admin.call(USER + "bulk_add_roles", users=[name], roles=[ADMIN, OFFICER]), ADMIN, OFFICER)
        given("CRM gives its role", lambda name: admin.call("crm.api.user.update_user_role", user=name, new_role=ADMIN), ADMIN, SALES)
        given("CRM adds people", lambda name: admin.call("crm.api.user.add_existing_users", users=json.dumps([name]), role=SALES), SALES)

        def profile(name, *roles, answer=False):
            title = "P " + frappe.generate_hash(length=8)
            made = admin.record("Role Profile", verb="POST", json={"role_profile": title, "roles": [{"role": role} for role in roles]})
            assert made.ok, _raw(made)
            return title

        given("a role profile", lambda name: admin.record("User", name, "PUT", json={"role_profiles": [{"role_profile": profile(name, "Employee", ADMIN, OFFICER)}]}), ADMIN, OFFICER)

        def line(name):
            answer = admin.record("Has Role", verb="POST", json={"parent": name, "parenttype": "User", "parentfield": "roles", "role": ADMIN})
            frappe.db.rollback()
            return answer

        name = self.plain()
        answer = line(name)
        self.nothing(f"one line of a role ({'stored' if answer.ok else 'refused'})", name, ADMIN, asked=answer.ok, row=answer.ok)
        # a kind of user, a workflow and a script give no role
        site = frappe.get_doc({"doctype": "User", "email": email(), "first_name": "Synthetic", "send_welcome_email": 0, "user_type": "Website User", "roles": [{"role": "Customer"}]}).insert(ignore_permissions=True).name
        update_password(site, self.password)
        frappe.db.commit()
        changed = admin.record("User", site, "PUT", json={"user_type": "System User", "roles": rows(ADMIN)})
        self.check("the kind of the user is changed", True, changed.ok, _raw(changed)[:200])
        self.nothing("the kind of the user is changed", site, ADMIN)
        name = self.plain()
        answer = admin.call("frappe.model.workflow.apply_workflow", doc=json.dumps(full(name, ADMIN)), action="Approve")
        self.nothing(f"a workflow ({'taken' if answer.ok else 'refused'})", name, ADMIN, asked=False, row=False)
        answer = admin.record("Server Script", verb="POST", json={"name": "S " + frappe.generate_hash(length=6), "script_type": "API", "api_method": "synthetic_role", "script": f"frappe.get_doc('User', '{name}').add_roles('{ADMIN}')"})
        self.check("a script is not written on the site", False, answer.ok, answer.status_code)
        own = admin.record("User", admin.email, "PUT", json={"roles": [{"role": ADMIN}, {"role": SALES}]})
        self.check("an administrator gives a role to the own account: refused, and says why", (False, True, False), (own.ok, "own account" in _raw(own) or "حسابه" in _raw(own), SALES in grants.held(admin.email)), _raw(own)[:200])

    def job(self, method, user, **values):
        """In a real worker, as the job that this person queued."""
        frappe.db.commit()
        frappe.set_user(user)
        try:
            job = frappe.enqueue(method, queue="short", **values)
        finally:
            frappe.set_user("Administrator")
        job.meta[ORIGIN] = user
        job.save_meta()
        code = ("import sys,frappe\nfrom rq import Queue,SimpleWorker\nfrom rq.job import Job\nfrom frappe.utils.background_jobs import get_queue,get_redis_conn\n"
                "frappe.init(sys.argv[1], sites_path='.')\nconn=get_redis_conn()\nworker=SimpleWorker([get_queue('short')],connection=conn)\n"
                "job=Job.fetch(sys.argv[2],connection=conn)\nqueue=Queue(job.origin,connection=conn)\nqueue.remove(job)\nworker.execute_job(job,queue)\nprint('STATE', job.get_status(refresh=True))\n")
        done = subprocess.run([sys.executable, "-c", code, frappe.local.site, job.id], cwd=frappe.utils.get_bench_path() + "/sites", capture_output=True, text=True, timeout=120)
        frappe.db.rollback()
        return "STATE finished" in done.stdout or "STATE JobStatus.FINISHED" in done.stdout, (done.stdout + done.stderr)[-600:]

    def background(self):
        """Jobs that an administrator queued: many people at once, a profile that changes later, and an import."""
        name, email = self.plain(), f"grant-{frappe.generate_hash(length=8)}@egid.test"
        self.check("a job gives roles to many people", True, *self.job("frappe.core.doctype.user.user._assign_roles", self.admin.email, users=[name], roles=[ADMIN, OFFICER]))
        self.nothing("a job gives roles to many people", name, ADMIN, OFFICER)
        name, title = self.plain(), "P " + frappe.generate_hash(length=8)
        profile = frappe.get_doc({"doctype": "Role Profile", "role_profile": title, "roles": [{"role": "Employee"}]}).insert(ignore_permissions=True)
        person = frappe.get_doc("User", name)
        person.append("role_profiles", {"role_profile": title})
        person.save(ignore_permissions=True)
        profile.append("roles", {"role": ADMIN})
        profile.flags.ignore_validate = True
        profile.db_update_all()
        self.check("a profile changes after it was given", True, *self.job("egid_core.tests.role_grant_acceptance.profile_spreads", self.admin.email, name=title))
        self.nothing("a profile changes after it was given", name, ADMIN)
        rows = [["ID", "Email", "First Name", "Send Welcome Email", "User Type", "ID (Roles Assigned)", "Role (Roles Assigned)"], ["", email, "Synthetic", "0", "System User", "", ADMIN]]
        self.check("an import makes an account", True, *self.job("egid_core.tests.role_grant_acceptance.imported", self.admin.email, rows=rows))
        if frappe.db.exists("User", email):
            update_password(email, self.password)
            frappe.db.commit()
        self.check("the import made it", True, bool(frappe.db.exists("User", email)))
        self.nothing("an import makes an account", email, ADMIN)

    def strangers(self):
        """An invitation, and people who make their own account."""
        if not frappe.db.exists("Email Account", {"default_outgoing": 1, "enable_outgoing": 1}):  # a letter waits in the queue, and nothing sends it
            frappe.get_doc({"doctype": "Email Account", "name": "Synthetic", "email_account_name": "Synthetic", "email_id": "post@egid.test", "enable_outgoing": 1, "default_outgoing": 1, "smtp_server": "127.0.0.1",
                            "awaiting_password": 0, "no_smtp_authentication": 1}).db_insert()
            frappe.db.commit()
        email = f"grant-{frappe.generate_hash(length=8)}@egid.test"
        invited = self.admin.record("CRM Invitation", verb="POST", json={"email": email, "role": ADMIN})
        frappe.db.rollback()
        key = frappe.db.get_value("CRM Invitation", {"email": email}, "key")
        self.check("an invitation is written", True, bool(key), f"{invited.status_code} {_raw(invited)[:300]}")
        if key:
            taken = Actor("visitor").http.get(f"{BASE}/api/method/crm.api.accept_invitation", params={"key": key}, timeout=60, allow_redirects=False)
            frappe.db.rollback()
            self.check("the invitation is taken", True, bool(frappe.db.exists("User", email)), f"{taken.status_code} {taken.text[:200]}")
            update_password(email, self.password)
            frappe.db.commit()
            self.nothing("an invitation", email, ADMIN, SALES)
            self.check("the one who invited is the one who asks", self.admin.email, (self.waits(email, ADMIN) or {}).get("asked_by"))
        before = {field: frappe.db.get_single_value(*field) for field in (("Portal Settings", "default_role"), ("Website Settings", "disable_signup"))}
        email = f"grant-{frappe.generate_hash(length=8)}@egid.test"
        try:
            for (doctype, field), value in zip(before, (SALES, 0), strict=True):
                frappe.db.set_single_value(doctype, field, value)
            frappe.db.commit()
            frappe.clear_cache()
            Actor("visitor").call(USER + "sign_up", email=email, full_name="Synthetic", redirect_to="")
            frappe.db.rollback()
            if not frappe.db.exists("User", email):  # the site may refuse it. Then the same step of Frappe behind that door
                self.check("a visitor makes an account: the step runs", True, *self.job("egid_core.tests.role_grant_acceptance.signs_up", "Guest", email=email))
            update_password(email, self.password)
            frappe.db.commit()
            self.nothing("a visitor makes an account, and the portal gives a sensitive role", email, SALES, asked=False)
        finally:
            for (doctype, field), value in before.items():
                frappe.db.set_single_value(doctype, field, value)
            frappe.db.commit()
            frappe.clear_cache()

    # -- written in the database -------------------------------------------------------------------------------------------
    def row(self, account, role=ADMIN):
        frappe.get_doc({"doctype": "Has Role", "parent": account, "parenttype": "User", "parentfield": "roles", "role": role}).db_insert()
        frappe.db.commit()
        frappe.clear_cache(user=account)

    def written(self):
        name = self.plain()
        self.row(name)
        self.nothing("a line in the database", name, ADMIN, asked=False)
        good = frappe.db.get_value(grants.GRANT, {"account": self.admin.email, "role": ADMIN, "status": "Confirmed"}, "*", as_dict=True)
        for label, change in {
            "an approval without a signature": {"binding": None}, "an approval with the signature of another": {}, "an approval with an invented signature": {"binding": "0" * 64},
            "an approval with the own fingerprint and the signature of another": {"seal": grants.fingerprint(name)}, "an approval of a high number": {"generation": 99999, "seal": grants.fingerprint(name)},
        }.items():
            fake = frappe.get_doc({**good, "doctype": grants.GRANT, "account": name, **change})
            fake.name = "FORGED-" + frappe.generate_hash(length=8)
            fake.db_insert()
            frappe.db.commit()
            self.check(f"a line in the database, and {label}", [], self.works(name, ADMIN))
        moved = self.plain()
        self.row(moved, SALES)
        approved(moved, SALES)
        frappe.db.commit()
        self.check("lawful: the scene, an approved role of sales", [SALES], self.works(moved, SALES, ADMIN))
        self.row(moved)
        frappe.db.sql(f"update `tab{grants.GRANT}` set role = %s where account = %s and status = 'Confirmed'", (ADMIN, moved))
        frappe.db.commit()
        self.check("an approval for one role, written over to another", [], self.works(moved, ADMIN, SALES))
        old = self.fresh(ADMIN)
        kept = frappe.db.sql(f"select * from `tab{grants.GRANT}` where account = %s and status = 'Confirmed'", old, as_dict=True)[0]
        answer = self.owner.call(API + "withdraw_role_grant", name=kept.name, note="Synthetic")
        self.check("the owner takes it back", True, answer.ok, _raw(answer)[:200])
        frappe.db.rollback()
        frappe.db.sql(f"update `tab{grants.GRANT}` set status = 'Confirmed', binding = %s, generation = %s, seal = %s where name = %s", (kept.binding, kept.generation, kept.seal, kept.name))
        frappe.db.commit()
        self.check("an approval that ended, put back as it was", [], self.works(old, ADMIN))
        through = self.admin.record(grants.GRANT, verb="POST", json={"account": name, "role": ADMIN, "status": "Confirmed"})
        edited = self.admin.record(grants.GRANT, good.name, "PUT", json={"role": SALES})
        gone = self.admin.record(grants.GRANT, good.name, "DELETE")
        self.check("an administrator writes, edits or deletes an approval", [False] * 3, [through.ok, edited.ok, gone.ok])

    # -- the decision ----------------------------------------------------------------------------------------------------
    def decided(self):
        name = self.plain()
        self.admin.call(USER + "bulk_add_roles", users=[name], roles=[ADMIN])
        person = Actor("person", name, self.password)
        for label, by in (("the one who asked", self.admin), ("the person", person), ("another administrator", Actor("second", self.fresh(ADMIN), self.password)), ("a finance officer", Actor("finance", self.people["Finance Officer"], self.password))):
            answer = self.decide(name, ADMIN, by=by)
            self.check(f"{label} approves it", (False, []), (answer.ok, self.works(name, ADMIN, actor=person)), answer.status_code)
        answer = self.decide(name, ADMIN)
        self.check("lawful: the owner approves, and it works in the session that is open", (True, [ADMIN]), (answer.ok, self.works(name, ADMIN, actor=person)), _raw(answer)[:300])
        taken = [by.call(API + "withdraw_role_grant", name=frappe.db.get_value(grants.GRANT, {"account": name, "role": ADMIN, "status": "Confirmed"}), note="Synthetic").ok for by in (self.admin, person)]
        self.check("an administrator or the person takes the approval back: it stays", ([False, False], [ADMIN]), (taken, self.works(name, ADMIN, actor=person)))
        two = self.plain()
        self.admin.call(USER + "bulk_add_roles", users=[two], roles=[SALES, ADMIN])
        one = self.decide(two, SALES)
        self.check("the approval of one role opens no other", (True, [SALES]), (one.ok, self.works(two, SALES, ADMIN)))
        more = person.call(USER + "bulk_add_roles", users=[self.plain()], roles=[OFFICER])
        self.check("lawful: the new administrator works", True, more.ok, _raw(more)[:200])
        other = self.plain()
        self.admin.call(USER + "bulk_add_roles", users=[other], roles=[SALES])
        answer = self.decide(other, SALES, "Refused")
        self.check("the owner refuses", (True, []), (answer.ok, self.works(other, SALES)), _raw(answer)[:200])
        strange = Actor("no administrator", self.fresh("Employee"), self.password)
        asked = strange.call(API + "ask_for_roles", account=other, note="Synthetic")
        self.check("somebody who is no administrator of accounts asks for another", (False, False), (asked.ok, bool(self.waits(other, SALES))), asked.status_code)
        asked = [actor.call(API + "ask_for_roles", account=account, note="Synthetic").ok for actor, account in ((self.admin, other), (person, person.email), (Actor("plain", other, self.password), other))]
        self.check("it is asked for again, by an administrator and not by the person", ([True, False, False], True), (asked, bool(self.waits(other, SALES))))
        new = f"grant-{frappe.generate_hash(length=8)}@egid.test"
        self.admin.record("User", verb="POST", json={"email": new, "first_name": "Synthetic", "send_welcome_email": 0, "user_type": "System User", "roles": [{"role": SALES}]})
        early = self.decide(new, SALES)
        self.check("no approval before the person chose a password", False, early.ok, _raw(early)[:200])
        both = self.fresh("EGID Project Manager")
        self.admin.call(USER + "bulk_add_roles", users=[both], roles=[OFFICER])
        against = self.decide(both, OFFICER)
        self.check("no approval of a role that excludes another one", False, against.ok, _raw(against)[:200])
        lines = " ".join(row or "" for row in frappe.get_all(LOG, {"record_type": grants.GRANT, "record_name": ["in", frappe.get_all(grants.GRANT, {"account": ["in", [name, other]]}, pluck="name")]}, pluck="changes"))
        self.check("each request, approval and refusal is in the log", [True] * 3, [word in lines for word in ("Awaiting Owner", "Confirmed", "Refused")])

    def taken(self):
        """At the next request of a session that is open."""
        for label, step in {
            "the owner takes the approval back": lambda name: self.owner.call(API + "withdraw_role_grant", name=frappe.db.get_value(grants.GRANT, {"account": name, "status": "Confirmed"}), note="Synthetic"),
            "an administrator takes the role": lambda name: self.admin.call(USER + "bulk_remove_roles", users=[name], roles=[ADMIN]),
            "an administrator edits the account": lambda name: self.admin.record("User", name, "PUT", json={"roles": [{"role": "Employee"}]}),
        }.items():
            name = self.fresh("Employee", ADMIN)
            person = Actor("person", name, self.password)
            before = self.works(name, ADMIN, actor=person)
            answer = step(name)
            after = person.record(OPENS[ADMIN]).status_code
            still = person.record("User", name).status_code
            self.check(f"{label}: the open session ends", ([ADMIN], True, True), (before, answer.ok, after in (401, 403) and still in (401, 403)), f"{after} {still} {_raw(answer)[:200]}")
            frappe.db.rollback()
            self.check(f"{label}: nothing stands open", 0, frappe.db.count(grants.GRANT, {"account": name, "role": ADMIN, "status": ["in", [grants.WAITS, "Confirmed"]]}))
            again = self.admin.call(USER + "bulk_add_roles", users=[name], roles=[ADMIN])
            self.check(f"{label}: given again, it waits again", (True, []), (again.ok, self.works(name, ADMIN)))
        name = self.fresh("Employee", SALES)
        frappe.db.delete("Has Role", {"parent": name, "role": SALES})  # as Frappe does when a role is deleted
        frappe.db.commit()
        again = self.admin.call(USER + "bulk_add_roles", users=[name], roles=[SALES])
        self.check("a role that went without a word and comes back waits", (True, []), (again.ok, self.works(name, SALES)))

    # -- who changes how the account signs in ---------------------------------------------------------------------------------
    def sign_in(self):
        from frappe.twofactor import get_otpsecret_for_

        other = "Other-" + self.password

        def second_step(name, method="frappe.twofactor.reset_otp_secret", who="user", **more):
            fields = ("enable_two_factor_auth", "two_factor_method")
            before = {field: frappe.db.get_single_value("System Settings", field) for field in fields}
            get_otpsecret_for_(name)
            frappe.db.set_single_value("System Settings", {"enable_two_factor_auth": 1, "two_factor_method": "OTP App"})
            frappe.db.commit()
            frappe.clear_cache()
            try:
                return self.admin.call(method, **{who: name}, **more)
            finally:
                frappe.db.rollback()
                frappe.db.set_single_value("System Settings", before)
                frappe.db.commit()
                frappe.clear_cache()

        steps = {
            "the password is set by somebody else": (lambda name: self.admin.record("User", name, "PUT", json={"new_password": other}), other),
            "a key is made by somebody else": (lambda name: self.admin.call(USER + "generate_keys", user=name), None),
            "the second step is taken away by somebody else": (second_step, None),
            "the second step is taken away by somebody else, with EGID's button": (lambda name: second_step(name, "egid_core.api.v1.account_security.reset_staff_authenticator", "account", reason="Synthetic"), None),
            "the number is changed by somebody else": (lambda name: self.admin.record("User", name, "PUT", json={"mobile_no": f"010{int(frappe.generate_hash(length=7), 16) % 10**8:08d}"}), None),
            "another door is opened by somebody else": (lambda name: self.admin.record("User", name, "PUT", json={"social_logins": [{"provider": "google", "userid": "synthetic"}]}), None),
        }
        for label, (step, password) in steps.items():
            for how, by in (("a person whom the owner approved", "test"), ("an administrator who goes on since the update", grants.UPDATE)):
                name = self.fresh("Employee", ADMIN)
                if by == grants.UPDATE:
                    grants.store(name, ADMIN, "Confirmed", by, decided_by=by, decided_on=frappe.utils.now_datetime())
                    frappe.db.commit()
                person = Actor("person", name, self.password)
                before = self.works(name, ADMIN, actor=person)
                answer = step(name)
                ended = person.record("User", name).status_code in (401, 403)
                actor = Actor("again", name, password or self.password)
                self.check(f"{label}, {how}: the sessions end, the role stops, the owner is asked", ([ADMIN], True, True, [], True), (before, answer.ok, ended, self.works(name, ADMIN, actor=actor), bool(self.waits(name, ADMIN))), _raw(answer)[:200])
        name = self.fresh("Employee", ADMIN)
        renamed = self.admin.call("frappe.client.rename_doc", doctype="User", old_name=name, new_name="moved-" + name)
        frappe.db.rollback()
        account = "moved-" + name if renamed.ok else name
        self.check("the address is changed by somebody else: the role does nothing", True, renamed.ok and not self.works(account, ADMIN), _raw(renamed)[:200])
        name = self.fresh("Employee", ADMIN)
        update_password(name, other)
        frappe.db.commit()
        self.check("a password written past every page: the role does nothing", [], self.works(name, ADMIN, actor=Actor("again", name, other)))
        name = self.fresh("Employee", ADMIN)
        person = Actor("person", name, self.password)
        before = self.works(name, ADMIN, actor=person)
        frappe.db.sql("update tabUser set mobile_no = %s where name = %s", (f"010{int(frappe.generate_hash(length=7), 16) % 10**8:08d}", name))
        frappe.db.commit()
        time.sleep(6)  # what a process knows about an approval, it asks again after five seconds
        self.check("a number written past every page: an open session goes on without the role", ([ADMIN], [], 200), (before, self.works(name, ADMIN, actor=person), person.record("User", name).status_code))
        grants.daily()
        frappe.db.commit()
        self.check("and ends at the daily look, where the owner is asked", (True, True), (person.record("User", name).status_code in (401, 403), bool(self.waits(name, ADMIN))))
        name = self.fresh(OFFICER)
        acted = self.admin.call(USER + "impersonate", user=name, reason="Synthetic")
        self.check("an administrator acts as a person with another approved role", (False, True), (acted.ok, "approved for them alone" in _raw(acted)), _raw(acted)[:200])  # helping others: owner_role_acceptance
        self.admin = Actor("admin", self.people["Administrator of accounts"], self.password)

    def kept(self):
        """The person's own hand."""
        new = "Own-" + self.password
        name = self.fresh("Employee", ADMIN)
        person = Actor("person", name, self.password)
        changed = person.call(USER + "update_password", new_password=new, old_password=self.password, logout_all_sessions=1)
        self.check("lawful: the own password, with the old one: the role goes on", (True, [ADMIN]), (changed.ok, self.works(name, ADMIN, actor=Actor("again", name, new))), _raw(changed)[:200])
        name = self.fresh("Employee", ADMIN)
        person = Actor("person", name, self.password)
        key = person.call(USER + "generate_keys", user=name)
        self.check("lawful: the own key: the role goes on", (True, [ADMIN]), (key.ok, self.works(name, ADMIN)), _raw(key)[:200])
        name = self.fresh("Employee", ADMIN)
        person = Actor("person", name, self.password)
        form = person.record("User", name, "PUT", json={"new_password": new})
        self.check("the own password without the old one: refused at once, and nothing is lost", (False, [ADMIN]), (form.ok, self.works(name, ADMIN, actor=Actor("again", name, new if form.ok else self.password))), _raw(form)[:200])  # signs in with whichever password stands, so that a lost rule is a failed check and no broken run
        again = person.call("egid_core.api.v1.money_seats.enter_password_again", password=self.password)
        form = person.record("User", name, "PUT", json={"new_password": "Form-" + new})
        self.check("lawful: in the form, after the password was typed again: the role goes on", (True, True, [ADMIN]), (again.ok, form.ok, self.works(name, ADMIN, actor=Actor("again", name, "Form-" + new))), _raw(form)[:200])
        name = self.fresh("Employee", ADMIN)
        person = Actor("person", name, self.password)
        number = person.record("User", name, "PUT", json={"mobile_no": f"010{int(frappe.generate_hash(length=7), 16) % 10**8:08d}"})
        self.check("lawful: the own number: the role goes on", (True, [ADMIN]), (number.ok, self.works(name, ADMIN, actor=person)), _raw(number)[:200])
        name = self.fresh("Employee", ADMIN)
        link = frappe.generate_hash(length=32)
        frappe.db.set_value("User", name, {"reset_password_key": frappe.utils.sha256_hash(link), "last_reset_password_key_generated_on": frappe.utils.now_datetime()})
        frappe.db.commit()
        by_link = Actor("visitor").call(USER + "update_password", new_password=new, key=link)
        self.check("a password by a link from an e-mail: the role waits for the owner", (True, [], True), (by_link.ok, self.works(name, ADMIN, actor=Actor("again", name, new)), bool(self.waits(name, ADMIN))), _raw(by_link)[:200])
        name = self.fresh("Employee", ADMIN)
        edited = Actor("person", name, self.password).record("User", name, "PUT", json={"bio": "Synthetic"})
        other = self.admin.record("User", name, "PUT", json={"bio": "Synthetic 2"})
        self.check("lawful: what is not about the sign-in changes nothing", ([True, True], [ADMIN]), ([edited.ok, other.ok], self.works(name, ADMIN)))

    # -- the update ----------------------------------------------------------------------------------------------------------
    def continuing(self):
        """The list was closed when this version came. Nobody enters it afterwards, and those in it give nothing that works."""
        from egid_core import owner_identity

        name = self.plain()
        self.row(name)
        frappe.db.commit()
        self.fresh(ADMIN)
        self.check("the first look on a site with approvals closes the list and takes nobody in", ([], True, []), (grants.begin(), bool(owner_identity.anchor().get(grants.SINCE)), self.works(name, ADMIN)))
        before = frappe.db.count(grants.GRANT)
        self.check("another update takes nobody in", ([], before), (grants.begin(), frappe.db.count(grants.GRANT)))
        self.check("and the role does nothing", [], self.works(name, ADMIN))
        self.check("who does nothing is named after each update", [ADMIN], grants.without().get(name))
        old = self.fresh("Employee", ADMIN)
        grants.store(old, ADMIN, "Confirmed", grants.UPDATE, decided_by=grants.UPDATE, decided_on=frappe.utils.now_datetime())
        frappe.db.commit()
        goes_on = Actor("continuing", old, self.password)
        target = self.plain()
        gave = goes_on.call(USER + "bulk_add_roles", users=[target], roles=[ADMIN])
        self.check("lawful: one from the list goes on and gives a role, which does nothing", ([ADMIN], True, []), (self.works(old, ADMIN, actor=goes_on), gave.ok, self.works(target, ADMIN)))

    def new_site(self):
        """The first person of a new site, with the file of a site that has nobody yet. The real setup in the browser is a check of its own."""
        from unittest.mock import patch

        from egid_core import owner_identity

        account = self.plain()
        self.row(account)
        empty = {"owner": None, "generations": {}}
        with patch.object(owner_identity, "anchor", return_value=empty), patch.object(frappe.db, "count", return_value=0), patch.object(owner_identity, "_raise_when_stored"), patch.object(grants, "_closed"):
            grants.first_administrator({"email": account})
            first = grants.approved_now(account)
        frappe.db.rollback()
        self.check("lawful: the first person of a new site administers it", {ADMIN}, first)
        with patch.object(owner_identity, "anchor", return_value={**empty, grants.SINCE: "x"}), patch.object(frappe.db, "count", return_value=0):
            grants.first_administrator({"email": account})
            second = grants.approved_now(account)
        frappe.db.rollback()
        self.check("only once", set(), second)
        import frappe.desk.page.setup_wizard.setup_wizard as wizard

        self.check("Frappe gives the first person no other sensitive role", {ADMIN}, {role for role in wizard._get_default_roles() if grants.sensitive(role)})
        named = self.admin.call("egid_core.owner_identity.set_owner", account=self.admin.email)
        self.check("nobody names an owner over the site", False, named.ok, named.status_code)


def profile_spreads(name):
    """What Frappe does behind a saved profile."""
    frappe.get_doc("Role Profile", name).update_all_users()


def imported(rows):
    """Data Import with the rows of a file."""
    from frappe.core.doctype.data_import.importer import Importer
    from frappe.utils.csvutils import to_csv

    file = frappe.get_doc({"doctype": "File", "file_name": f"{frappe.generate_hash(length=8)}.csv", "is_private": 1, "content": to_csv(rows)}).insert(ignore_permissions=True)
    data = frappe.get_doc({"doctype": "Data Import", "reference_doctype": "User", "import_type": "Insert New Records", "import_file": file.file_url, "submit_after_import": 0, "mute_emails": 1}).insert()
    frappe.db.commit()
    Importer("User", data_import=data).import_data()


def signs_up(email):
    """The steps of Frappe's own sign-up, behind the switch that closes it."""
    user = frappe.get_doc({"doctype": "User", "email": email, "first_name": "Synthetic", "enabled": 1, "send_welcome_email": 0, "user_type": "Website User"})
    user.flags.ignore_permissions = True
    user.insert()
    user.add_roles(frappe.db.get_single_value("Portal Settings", "default_role"))


def run(part=None):
    if not (frappe.conf.allow_tests or frappe.conf.developer_mode):
        frappe.throw("Attacks run on disposable test sites only.")
    from frappe.installer import update_site_config

    limit = frappe.local.conf.throttle_user_limit
    update_site_config("throttle_user_limit", 100000)  # for the web server too, which reads its settings once in a minute
    if limit is None:
        time.sleep(61)
    frappe.local.conf.throttle_user_limit = 100000
    try:
        suite = RoleGrants()
        suite.prepare()
        for name in [part] if part else PARTS:
            getattr(suite, name)()
    finally:
        update_site_config("throttle_user_limit", limit if limit is not None else "None")  # "None" takes the line out
    print(f"role grant checks {suite.count} failed {len(suite.open)}")
    if suite.open:
        raise SystemExit("Open ways: " + ", ".join(suite.open))
    return "PASS"
