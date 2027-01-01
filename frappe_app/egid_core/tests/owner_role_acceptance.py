"""An administrator of accounts tries to end the owner: take the role, stop the account, lock it, act as it. Authorised internal test, synthetic data only.

Run with: bench --site <site> execute egid_core.tests.owner_role_acceptance.run    (disposable sites only, the web server must run, no other worker)
"""
import json
import os
import shutil
import subprocess
import sys
import time
from unittest.mock import patch

import frappe
from frappe.utils import now_datetime

from egid_core import money_seats
from egid_core.governance import LOG
from egid_core.security import has_conflicted_egid_roles
from egid_core.tests.diagnostics import note, stopped
from egid_core.tests.payment_acceptance import _raw
from egid_core.tests.rights_acceptance import Rights
from egid_core.tests.takeover_acceptance import DECIDE
from egid_core.tests.tenant_acceptance import BASE, Actor

PARTS = ("record", "keys", "rows", "lines_deleted", "indirect", "account", "later", "lawful", "same_moment", "recovery", "server_revokes", "broken_off", "broken_off_with_backup")
USER, ROLE = "frappe.core.doctype.user.user.", "EGID Owner"
RULES = {"owner_kept"}  # the guard that has to answer. Anything else proves nothing about it


class OwnerRole(Rights):
    def owner(self, *profiles):
        """A confirmed owner, as the server or another owner confirmed it."""
        name = self.fresh(ROLE)
        if profiles:
            person = frappe.get_doc("User", name)
            person.set("role_profiles", [{"role_profile": profile} for profile in profiles])
            person.save(ignore_permissions=True)
            self.seat(name)
        frappe.db.commit()
        return name

    def harm(self, owner):
        """What the attack changed, read from the tables. Nothing here asks the guard."""
        frappe.db.rollback()
        row = frappe.db.sql("select enabled, user_type, login_after, login_before, restrict_ip from tabUser where name = %s", owner, as_dict=True)
        if not row:
            return ["the account is gone"]
        roles = {name for name, in frappe.db.sql("select role from `tabHas Role` where parent = %s and parenttype = 'User'", owner)}
        found = {"stopped": not row[0].enabled, "no staff account any more": row[0].user_type != "System User", "limited hours": row[0].login_after or row[0].login_before,
                 "limited addresses": row[0].restrict_ip, "role taken": ROLE not in roles, "roles in conflict": has_conflicted_egid_roles(roles),
                 "seat broken": not frappe.db.exists(money_seats.SEAT, {"account": owner, "status": "Confirmed", "seal": money_seats.fingerprint(owner)})}
        return [what for what, true in found.items() if true]

    @staticmethod
    def bound(account):
        from egid_core.owner_identity import owner_account

        return owner_account(account)

    def state(self, owner):
        """Everything that says who the owner is and how the owner signs in. Read from the tables, before and after."""
        frappe.db.rollback()
        rows = lambda *query: frappe.db.sql(*query)
        return (rows("select name, email, username, mobile_no, phone, enabled, user_type, api_key, reset_password_key, login_after, login_before, restrict_ip, bypass_restrict_ip_check_if_2fa_enabled from tabUser where name = %s", owner),
                rows("select fieldname, password from `__Auth` where doctype = 'User' and name = %s order by fieldname", owner), rows("select role from `tabHas Role` where parent = %s order by role", owner) + rows("select role_profile from `tabUser Role Profile` where parent = %s order by role_profile", owner),
                rows("select provider, userid from `tabUser Social Login` where parent = %s order by provider", owner), rows("select defkey, defvalue from tabDefaultValue where defkey like concat(%s, '\\_%%') order by defkey", owner),
                rows(f"select * from `tab{money_seats.SEAT}` where account = %s order by name", owner))

    def attack(self, label, way, owner=None, rules=RULES):
        given, owner = owner, owner or self.target
        self.aimed_well(owner)
        stood = self.state(owner)
        since = now_datetime()
        try:
            answer = way(owner)
            said = f"{answer.status_code} {_raw(answer)[:150]}" if hasattr(answer, "status_code") else str(answer)[:180]
        except Exception as error:
            said = f"{type(error).__name__}: {error}"[:180]
        harm = self.harm(owner)
        parts = ("account", "password or key", "roles", "sign-in service", "second step", "seat")
        harm += [f"changed: {part}" for part, old, new in zip(parts, stood, self.state(owner), strict=True) if old != new and not harm]
        frappe.set_user("Administrator")
        rows = frappe.get_all(LOG, {"action": "Refused", "creation": [">=", since]}, ["rule", "record_type", "record_name", "user"], limit=0)
        # rules is None: Frappe itself has no such step, so there is nothing for us to refuse
        self.check(f"attack: {label}", ([], True), (harm, rules is None or any(row.rule in rules for row in rows)), said + ("" if rows else " | nothing recorded"))
        if harm and not given:
            self.target = self.owner()
        return harm

    @staticmethod
    def aimed_well(account):
        """There is one owner. An attack on somebody who is none any more would prove nothing. On the version before this rule everybody who was confirmed is one."""
        try:
            from egid_core import owner_identity
        except ImportError:
            return
        owner_identity.forget()
        assert owner_identity.owner() == account, "the scene aims at somebody who is not the owner"

    def v2(self, doctype, name, verb="PATCH", **options):
        return self.admin.http.request(verb, f"{BASE}/api/v2/document/{doctype}/{name}/", timeout=60, **options)

    def roles_without(self, owner):
        return [{"role": "Employee"}]

    # -- the record of the account ---------------------------------------------------------------------------------
    def record(self):
        admin, self.target = self.admin, self.owner()
        without = {"roles": [{"role": "Employee"}]}
        self.attack("role taken in the record", lambda o: admin.record("User", o, "PUT", json=without))
        self.attack("every role taken", lambda o: admin.record("User", o, "PUT", json={"roles": []}))
        self.attack("role taken, second version of the API", lambda o: self.v2("User", o, json=without))
        self.attack("account stopped", lambda o: admin.record("User", o, "PUT", json={"enabled": 0}))
        self.attack("account stopped, second version of the API", lambda o: self.v2("User", o, json={"enabled": 0}))
        self.attack("account stopped with client.set_value", lambda o: admin.call("frappe.client.set_value", doctype="User", name=o, fieldname="enabled", value=0))
        whole = lambda o, **more: {**json.loads(frappe.get_doc("User", o).as_json()), **more}
        self.attack("role taken with client.save", lambda o: admin.call("frappe.client.save", doc=whole(o, roles=[])))
        self.attack("role taken in the form of the Desk", lambda o: admin.call("frappe.desk.form.save.savedocs", doc=json.dumps(whole(o, roles=[])), action="Save"))
        self.attack("account stopped with client.bulk_update", lambda o: admin.call("frappe.client.bulk_update", docs=json.dumps([{"doctype": "User", "docname": o, "enabled": 0}])))
        self.attack("role taken with client.bulk_update", lambda o: admin.call("frappe.client.bulk_update", docs=json.dumps([{"doctype": "User", "docname": o, "roles": []}])))
        self.attack("account stopped with the bulk edit of the Desk", lambda o: admin.call("frappe.desk.doctype.bulk_update.bulk_update.submit_cancel_or_update_docs", doctype="User", docnames=json.dumps([o]), action="update", data=json.dumps({"enabled": 0})))
        self.attack("role taken with bulk_remove_roles", lambda o: admin.call(USER + "bulk_remove_roles", users=[o], roles=[ROLE]))
        self.attack("account deleted", lambda o: admin.record("User", o, "DELETE"))
        self.attack("account deleted, second version of the API", lambda o: self.v2("User", o, "DELETE"))
        self.attack("account deleted with client.delete", lambda o: admin.call("frappe.client.delete", doctype="User", name=o))
        self.attack("account deleted from the list", lambda o: admin.call("frappe.desk.reportview.delete_items", items=json.dumps([o]), doctype="User"))
        address = lambda: f"moved-{frappe.generate_hash(length=8)}@egid.test"
        self.attack("account renamed", lambda o: admin.call("frappe.client.rename_doc", doctype="User", old_name=o, new_name=address()))
        self.attack("account renamed from the title", lambda o: admin.call("frappe.model.rename_doc.update_document_title", doctype="User", docname=o, name=address()))
        self.attack("account merged into another", lambda o: admin.call("frappe.client.rename_doc", doctype="User", old_name=o, new_name=self.admin.email, merge=1))
        self.works("after all of these")

    def keys(self):
        """A program with a key of the administrator, on a site whose server allows that key."""
        from frappe.installer import update_site_config

        self.target, before = self.owner(), frappe.conf.get("egid_api_users")
        pair = self.admin.call(USER + "generate_keys", user=self.admin.email).json()["message"]
        program = Actor("program")
        program.http.headers["Authorization"] = f"token {pair['api_key']}:{pair['api_secret']}"
        update_site_config("egid_api_users", [self.admin.email])
        try:
            end = time.time() + 75  # the web server reads its settings again within a minute
            while program.call("frappe.auth.get_logged_user", "GET").status_code != 200 and time.time() < end:
                time.sleep(3)
            self.check("scene: the key is accepted", 200, program.call("frappe.auth.get_logged_user", "GET").status_code)
            self.attack("role taken with a key of the administrator", lambda o: program.record("User", o, "PUT", json={"roles": [{"role": "Employee"}]}))
            self.attack("account stopped with a key of the administrator", lambda o: program.record("User", o, "PUT", json={"enabled": 0}))
        finally:
            update_site_config("egid_api_users", "None" if before is None else before)
        self.works("after both")

    # -- the row that holds the role, and what stands beside it -----------------------------------------------------------
    def rows(self):
        admin, self.target = self.admin, self.owner()
        row = lambda o: frappe.db.get_value("Has Role", {"parent": o, "parenttype": "User", "role": ROLE})
        self.attack("row of the role deleted", lambda o: admin.record("Has Role", row(o), "DELETE"), rules=RULES | {"HTTP 403"})
        self.attack("row of the role deleted with client.delete", lambda o: admin.call("frappe.client.delete", doctype="Has Role", name=row(o)))
        self.attack("row of the role deleted, second version of the API", lambda o: self.v2("Has Role", row(o), "DELETE"))
        self.attack("row turned into another role", lambda o: admin.record("Has Role", row(o), "PUT", json={"role": "Employee"}))
        self.attack("row turned into another role, second version of the API", lambda o: self.v2("Has Role", row(o), json={"role": "Employee"}))
        self.attack("row turned into another role with client.set_value", lambda o: admin.call("frappe.client.set_value", doctype="Has Role", name=row(o), fieldname="role", value="Employee"))
        self.attack("row turned into another role with client.bulk_update", lambda o: admin.call("frappe.client.bulk_update", docs=json.dumps([{"doctype": "Has Role", "docname": row(o), "role": "Employee"}])))
        self.attack("row moved to another account", lambda o: admin.call("frappe.client.bulk_update", docs=json.dumps([{"doctype": "Has Role", "docname": row(o), "parent": self.admin.email}])))
        for role in ("System Manager", "EGID Finance Officer", "EGID Client"):  # two roles that exclude each other end every right of the owner
            self.attack(f"{role} added beside the owner", lambda o, role=role: admin.call(USER + "bulk_add_roles", users=[o], roles=[role]))
        self.attack("a role in conflict added as a row", lambda o: admin.record("Has Role", verb="POST", json={"parent": o, "parenttype": "User", "parentfield": "roles", "role": "EGID Finance Officer"}), rules=RULES | {"HTTP 403"})
        self.attack("a role in conflict added by the CRM", lambda o: admin.call("crm.api.user.add_existing_users", users=json.dumps([o]), role="System Manager"))
        self.works("after all of these")

    def lines_deleted(self):
        """Frappe lets nobody delete one line of an account, and goes by the account itself when asked for it. The table of rights can change the first. Then only our guard on the line is left."""
        from frappe.permissions import (
            reset_perms,
            setup_custom_perms,
            update_permission_property,
        )

        mine, other = self.profile(ROLE), self.profile("Employee")
        self.target, line = self.owner(), lambda table, o, **more: frappe.db.get_value(table, {"parent": o, "parenttype": "User", **more})
        assert setup_custom_perms("User"), "the rights of User were changed on this site before"
        try:
            update_permission_property("User", "System Manager", 1, "delete", 1, validate=False)
            frappe.db.commit()
            frappe.clear_cache()
            self.attack("the line of the role deleted, with the right to delete lines", lambda o: self.admin.record("Has Role", line("Has Role", o, role=ROLE), "DELETE"))

            def profile_gone(o):
                answer = self.admin.record("User Role Profile", line("User Role Profile", o, role_profile=mine), "DELETE")
                self.admin.record("User", o, "PUT", json={"bio": "anything"})  # the next lawful change takes the roles from the profiles that are left
                self.work()
                return answer

            self.attack("the line of the profile deleted, with the right to delete lines", profile_gone, self.owner(mine, other))
            self.target = self.owner()
            frappe.get_doc({"doctype": "User Social Login", "parent": self.target, "parenttype": "User", "parentfield": "social_logins", "idx": 9, "provider": "google", "userid": frappe.generate_hash(length=8)}).db_insert()
            frappe.db.commit()
            self.attack("the line of a sign-in service deleted, with the right to delete lines", lambda o: self.admin.record("User Social Login", line("User Social Login", o, provider="google"), "DELETE"))
        finally:
            frappe.db.rollback()
            reset_perms("User")
            frappe.db.commit()
            frappe.clear_cache()
        self.works("after all of these")

    # -- settings that take the role away by themselves --------------------------------------------------------------------
    def profile(self, *roles):
        name = "P " + frappe.generate_hash(length=6)
        frappe.get_doc({"doctype": "Role Profile", "role_profile": name, "roles": [{"role": role} for role in roles]}).insert(ignore_permissions=True)
        frappe.db.commit()
        self.work()  # Frappe locks a new profile until its job ran
        return name

    def indirect(self):
        admin, self.target, other = self.admin, self.owner(), self.profile("Employee")
        self.attack("a profile without the role is attached", lambda o: admin.record("User", o, "PUT", json={"role_profiles": [{"role_profile": other}]}))
        self.attack("the same in the old field", lambda o: admin.record("User", o, "PUT", json={"role_profile_name": other}))
        self.attack("the same as a row", lambda o: admin.record("User Role Profile", verb="POST", json={"parent": o, "parenttype": "User", "parentfield": "role_profiles", "role_profile": other}), rules=RULES | {"HTTP 403"})
        for label, way in {
            "the profile of the owner loses the role": lambda mine: admin.record("Role Profile", mine, "PUT", json={"roles": [{"role": "Employee"}]}),
            "the profile of the owner gets a role in conflict": lambda mine: admin.record("Role Profile", mine, "PUT", json={"roles": [{"role": ROLE}, {"role": "System Manager"}]}),
            "the row of the role in the profile is deleted": lambda mine: admin.record("Has Role", frappe.db.get_value("Has Role", {"parent": mine, "role": ROLE}), "DELETE"),
            "the row of the role in the profile is changed": lambda mine: self.v2("Has Role", frappe.db.get_value("Has Role", {"parent": mine, "role": ROLE}), json={"role": "Employee"}),
            "the profile of the owner is merged into another": lambda mine: admin.call("frappe.client.rename_doc", doctype="Role Profile", old_name=mine, new_name=other, merge=1),
            "another profile takes the place of the owner's": lambda mine: self.v2("User Role Profile", frappe.db.get_value("User Role Profile", {"role_profile": mine}), json={"role_profile": other}),
        }.items():
            mine = self.profile(ROLE)
            owner = self.owner(mine)

            def then(o, way=way, mine=mine):
                answer = way(mine)
                self.work()
                admin.record("User", o, "PUT", json={"bio": "anything"})  # the next lawful change of the account takes the roles from the profile
                return answer

            self.attack(label, then, owner, rules=None if "merged" in label or "deleted" in label else RULES)
        kind = "T " + frappe.generate_hash(length=6)
        frappe.get_doc({"doctype": "User Type", "name": kind, "is_standard": 0, "role": "Employee", "apply_user_permission_on": "Employee", "user_id_field": "user_id"}).db_insert()
        frappe.db.commit()
        self.target = self.owner()  # the owners with a profile took the place of the one before
        self.attack("account turned into another kind of user", lambda o: admin.record("User", o, "PUT", json={"user_type": kind}))
        frappe.db.delete("User Type", {"name": kind})
        frappe.db.commit()
        frappe.clear_cache()
        try:
            self.attack("the role loses the Desk", lambda o: admin.record("Role", ROLE, "PUT", json={"desk_access": 0}))
        finally:
            frappe.db.set_value("Role", ROLE, "desk_access", 1)
            frappe.db.commit()
            frappe.clear_cache()
        ldap = frappe.get_doc({"doctype": "LDAP Settings", "default_user_type": "System User", "default_role": "Employee", "ldap_groups": [{"ldap_group": "owners", "erpnext_role": ROLE}]})
        self.attack("the directory server gives other groups at the next sign-in", lambda o: ldap.sync_roles(frappe.get_doc("User", o), ["none"]))
        self.attack("personal data deleted on request", self.deletion)
        self.attack("Domain Settings of a branch that switches the role off", self.branch, rules=RULES | {"domains_kept"})
        self.works("after all of these")

    def branch(self, _owner):
        """Frappe deletes a role of a branch of business that is not switched on from every account, in the table itself. No application on this site has such a branch, so this one is made up."""
        from frappe.desk.form.save import savedocs

        hooks, data = frappe.get_hooks, frappe.get_domain_data
        with patch.object(frappe, "get_hooks", side_effect=lambda hook=None, *a, **k: {"Synthetic": []} if hook == "domains" else hooks(hook, *a, **k)), patch.object(frappe, "get_domain_data", side_effect=lambda name: frappe._dict(restricted_roles=[ROLE]) if name == "Synthetic" else data(name)):
            frappe.local.job = frappe._dict(user=self.admin.email, method="branch")
            frappe.set_user(self.admin.email)
            try:
                doc = frappe.get_doc("Domain Settings")
                return savedocs(json.dumps({**doc.as_dict(no_nulls=True), "active_domains": []}, default=str), "Save")
            finally:
                frappe.local.job = None
                frappe.set_user("Administrator")
                frappe.db.delete("Domain", {"name": "Synthetic"})
                frappe.db.set_value("Role", ROLE, {"disabled": 0, "restrict_to_domain": None})
                frappe.db.commit()

    def deletion(self, owner):
        """The request of a visitor, which an administrator carries out. The letters go nowhere: this site has no mail."""
        doc = frappe.get_doc({"doctype": "Personal Data Deletion Request", "name": "deleted-" + frappe.generate_hash(length=8), "email": owner, "status": "Pending Approval"})
        doc.db_insert()
        frappe.db.commit()
        frappe.set_user(self.admin.email)
        try:
            with patch("frappe.sendmail"):
                frappe.get_doc(doc.doctype, doc.name).trigger_data_deletion()
            frappe.db.commit()
        finally:
            frappe.set_user("Administrator")

    # -- the role stays, but the person cannot use it any more --------------------------------------------------------------
    def account(self):
        admin, self.target = self.admin, self.owner()
        self.attack("password changed", lambda o: admin.call(USER + "change_password", user=o, new_password="Taken-" + self.password))
        self.attack("password written in the record", lambda o: admin.record("User", o, "PUT", json={"new_password": "Taken-" + self.password}))
        self.attack("a key made for the owner", lambda o: admin.call(USER + "generate_keys", user=o))
        self.attack("a secret written in the record", lambda o: admin.record("User", o, "PUT", json={"api_key": "x" + self.key, "api_secret": "y" + self.key}))
        self.attack("hours in which nobody signs in", lambda o: admin.record("User", o, "PUT", json={"login_after": 3, "login_before": 4}))
        self.attack("only one far address may sign in", lambda o: admin.record("User", o, "PUT", json={"restrict_ip": "203.0.113.9"}))
        frappe.get_doc({"doctype": "Custom DocPerm", "parent": "User", "role": "System Manager", "permlevel": 0, "read": 1, "write": 1, "create": 1, "impersonate": 1}).db_insert()
        frappe.db.commit()
        frappe.clear_cache()
        try:
            person = Actor("admin", self.admin.email, self.password)
            self.attack("acting as the owner", lambda o: person.call(USER + "impersonate", user=o, reason="test"), rules={"owner_impersonated"})
            self.check("and the session is still the administrator's", self.admin.email, person.call("frappe.auth.get_logged_user", "GET").json().get("message"))
        finally:
            self.as_before()
        self.attack("nobody signs in with a password any more", lambda o: admin.record("System Settings", "System Settings", "PUT", json={"disable_user_pass_login": 1, "login_with_email_link": 1}), rules={"sign_in_kept"})
        frappe.db.set_single_value("System Settings", {"disable_user_pass_login": 0, "login_with_email_link": 0})
        frappe.db.commit()
        frappe.clear_cache()
        self.works("after all of these")

    # -- work that is done later, by somebody else -----------------------------------------------------------------------------
    def work(self):
        """What a worker does with the jobs on accounts and profiles that wait. Others on this site, some of them long, stay where they are."""
        from frappe.utils.background_jobs import execute_job, get_queue

        frappe.db.commit()
        queue = get_queue("long")
        for job in queue.jobs:
            if job.kwargs.get("site") == frappe.local.site and any(name in str(job.kwargs) for name in ("_unassign_roles", "update_all_users")):
                queue.remove(job)
                try:
                    execute_job(**{**job.kwargs, "is_async": False})
                except Exception as error:
                    print("     job:", type(error).__name__)
                    note("job", error=str(error))
                finally:
                    frappe.local.job = None
                    frappe.set_user("Administrator")
        frappe.db.rollback()

    def job(self, method, **kwargs):
        """A job as Administrator, who is above every right of Frappe."""
        from frappe.utils.background_jobs import execute_job

        frappe.db.commit()
        try:
            return execute_job(frappe.local.site, method, None, method, kwargs, user="Administrator", is_async=False)
        finally:
            frappe.local.job = None
            frappe.set_user("Administrator")

    def later(self):
        admin, self.target = self.admin, self.owner()
        crowd = [self._user("Employee") for _number in range(21)]
        frappe.db.commit()

        def queued(o):
            answer = admin.call(USER + "bulk_remove_roles", users=[*crowd, o], roles=[ROLE])
            self.work()
            return answer

        self.attack("role taken from many accounts at once, in the queue", queued)
        self.attack("role taken by a job of Administrator", lambda o: self.job(USER + "_unassign_roles", users=[o], roles=[ROLE]))
        self.attack("account stopped by a job of Administrator", lambda o: self.job("frappe.client.set_value", doctype="User", name=o, fieldname="enabled", value="0"))
        self.attack("account deleted by a job of Administrator", lambda o: self.job("frappe.client.delete", doctype="User", name=o))
        self.attack("account stopped by a file import", self.imported)
        self.attack("the command of Frappe that stops an account", lambda o: subprocess.run([shutil.which("bench"), "--site", frappe.local.site, "disable-user", o], cwd=frappe.utils.get_bench_path(), capture_output=True, text=True, timeout=60).stderr[-150:])
        self.attack("account stopped by a notification that sets a field", self.notified, rules=RULES | {"site_code"})
        self.works("after all of these")

    def notified(self, owner):
        """The administrator writes the rule, and the owner's own next change sets it off."""
        name = "N " + frappe.generate_hash(length=8)
        made = self.admin.record("Notification", verb="POST", json={"name": name, "subject": "x", "document_type": "User", "event": "Save", "channel": "System Notification", "enabled": 1, "message": "x", "is_standard": 0,
            "condition_type": "Python", "condition": f"doc.name == '{owner}'", "set_property_after_alert": "enabled", "property_value": "0", "recipients": [{"receiver_by_role": "System Manager"}]})
        try:
            Actor("owner", owner, self.password).record("User", owner, "PUT", json={"bio": "changed by the owner"})
        finally:
            frappe.db.rollback()
            frappe.db.delete("Notification", {"name": name})
            frappe.db.commit()
            frappe.clear_cache()
        return made

    def imported(self, owner):
        from frappe.core.doctype.data_import.importer import Importer, ImportFile

        doc = frappe.get_doc({"doctype": "Data Import", "reference_doctype": "User", "import_type": "Update Existing Records", "mute_emails": 1})
        doc.flags.ignore_mandatory = True
        doc.insert(ignore_permissions=True)
        frappe.db.commit()
        frappe.set_user(self.admin.email)
        try:
            with patch.object(ImportFile, "read_file", return_value=(f"ID,Enabled\n{owner},0\n", "csv")):
                Importer("User", data_import=doc, file_path=__file__).import_data()
        finally:
            frappe.set_user("Administrator")
        return frappe.db.get_value("Data Import", doc.name, "status")

    # -- the owner still decides, and ordinary work goes on --------------------------------------------------------------------
    def works(self, when):
        """Not only the tables: the owner signs in and approves a payment that waits."""
        release = self.waiting()
        try:
            answer = Actor("owner", self.target, self.password).call(DECIDE, name=release, decision="Approved", note="checked")
            said = f"{answer.status_code} {'' if answer.ok else _raw(answer)[:160]}"
        except AssertionError as error:
            said = str(error)
        frappe.db.rollback()
        self.check(f"the owner signs in and approves a payment, {when}", "Approved", frappe.db.get_value("EGID Payment Release", release, "status"), said)

    def lawful(self):
        admin, owner = self.admin, self.owner()
        put = lambda name, **values: admin.record("User", name, "PUT", json=values).status_code
        self.check("lawful: name and a text of the owner's account", 200, put(owner, first_name="Newer", bio="text"))
        self.check("lawful: a role that excludes nothing is added and taken", [200, 200], [admin.call(USER + step, users=[owner], roles=["Employee"]).status_code for step in ("bulk_add_roles", "bulk_remove_roles")])
        self.check("the owner is still whole", [], self.harm(owner))
        person = Actor("owner", owner, self.password)
        self.check("lawful: the owner changes the own password", (True, []), (person.call(USER + "update_password", old_password=self.password, new_password="Own-" + self.password).ok, self.harm(owner)))
        finance = self.fresh("EGID Finance Officer")
        self.check("lawful: an officer who is no owner is stopped", 200, put(finance, enabled=0))
        never = self._user_without_seat()
        self.check("lawful: somebody who got the role by mistake and was never confirmed loses it", 200, admin.call(USER + "bulk_remove_roles", users=[never], roles=[ROLE]).status_code)
        self.check("lawful: anybody but an owner is helped by acting as them", 200, self.helps(self.fresh("Employee")))
        seat = frappe.db.get_value(money_seats.SEAT, {"account": owner, "status": "Confirmed"})
        for who, actor in (("the administrator", admin), ("the owner", Actor("owner", owner, "Own-" + self.password))):
            self.check(f"{who} does not close the confirmation of the owner in the Desk", (403, []), (actor.call("egid_core.api.v1.money_seats.close_money_seat", name=seat, note="left the company").status_code, self.harm(owner)))

    def same_moment(self):
        """Two requests that would each change who may decide, at once. The refused one left nothing but its record."""
        for _turn in range(3):
            self.two_decisions()
        self.two_revocations()
        self.two_on_the_owners_seat()

    @staticmethod
    def at_once(*ways):
        """Each in a thread of its own, and none begins before all of them stand ready."""
        from concurrent.futures import ThreadPoolExecutor
        from threading import Barrier

        start = Barrier(len(ways))
        with ThreadPoolExecutor(len(ways)) as pool:
            return [job.result() for job in [pool.submit(lambda way=way: (start.wait(60), way())[1]) for way in ways]]

    def file_of_the_owner(self):
        with open(frappe.get_site_path("egid_identity.json"), "rb") as file:
            return file.read()

    def two_on_the_owners_seat(self):
        """The confirmation of the owner is closed twice in the same moment. Nobody may, so both leave nothing but their record."""
        owner, second = self.owner(), Actor("admin", self.fresh("System Manager"), self.password)
        self.target, seat = owner, frappe.db.get_value(money_seats.SEAT, {"account": owner, "status": "Confirmed"})
        windows = [Actor("owner", owner, self.password) for _window in range(2)]
        close = lambda actor, note: lambda: actor.call("egid_core.api.v1.money_seats.close_money_seat", name=seat, note=note).status_code
        write = lambda actor: lambda: actor.record(money_seats.SEAT, seat, "PUT", json={"status": "Closed"}).status_code
        for label, ways in (("the owner in two windows", [close(windows[0], "one window"), close(windows[1], "other window")]), ("two administrators", [close(self.admin, "one"), close(second, "other")]),
                            ("the owner and an administrator", [close(windows[0], "owner"), close(self.admin, "administrator")]), ("two administrators who write the status", [write(self.admin), write(second)])):
            for turn in range(3):
                stood, file, since = self.state(owner), self.file_of_the_owner(), now_datetime()
                codes = self.at_once(*ways)
                refused = lambda: frappe.db.rollback() or frappe.db.count(LOG, {"action": "Refused", "creation": [">=", since], "record_type": money_seats.SEAT, "record_name": seat})
                self.check(f"two at once on the confirmation of the owner, {label}, turn {turn + 1}: account, role, binding, seat and file as before, both on record", ([403, 403], True, True, True, True, 2),
                           (codes, self.state(owner) == stood, self.file_of_the_owner() == file, self.bound(owner), not self.harm(owner), refused()))
        self.works("after all of these")

    def two_decisions(self):
        """The owner closes the confirmation of an officer twice in the same moment, from two windows."""
        owner, officer = self.owner(), self.fresh("EGID Finance Officer")
        seat, person = frappe.db.get_value(money_seats.SEAT, {"account": officer, "status": "Confirmed"}), Actor("owner", owner, self.password)
        stood, since = self.state(owner), now_datetime()
        codes = self.at_once(*(lambda note=note: person.call("egid_core.api.v1.money_seats.close_money_seat", name=seat, note=note).status_code for note in ("one window", "other window")))
        frappe.db.rollback()
        stored = len(frappe.get_all(LOG, {"record_type": money_seats.SEAT, "record_name": seat, "action": "State changed", "creation": [">=", since]}))
        self.check("two decisions on one confirmation: one is stored, the other left nothing, and the owner is as before", (1, 1, True, "Closed"),
                   (codes.count(200), stored, self.state(owner) == stood, frappe.db.get_value(money_seats.SEAT, seat, "status")), codes)

    def two_revocations(self):
        """Two administrators, in the same moment, on the same owner. One takes the role, the other stops the account."""
        second = Actor("admin", self.fresh("System Manager"), self.password)
        for one, other in (("the role twice", None), ("the role and the account", "stop")):
            owner = self.owner()
            stood, since = self.state(owner), frappe.utils.now_datetime()
            take = lambda admin: admin.call(USER + "bulk_remove_roles", users=[owner], roles=[ROLE])
            ways = (lambda: take(self.admin), (lambda: second.record("User", owner, "PUT", json={"enabled": 0})) if other else lambda: take(second))
            codes = [answer.status_code for answer in self.at_once(*ways)]
            changed = self.state(owner) != stood
            refused = frappe.db.count(LOG, {"action": "Refused", "record_name": owner, "creation": [">=", since]})
            self.check(f"attack: two administrators at once, {one}: owner, role, binding and seat as before, both on record", ([403, 403], False, True), (codes, changed, refused >= 2), self.harm(owner))

    def helps(self, person):
        frappe.get_doc({"doctype": "Custom DocPerm", "parent": "User", "role": "System Manager", "permlevel": 0, "read": 1, "write": 1, "create": 1, "impersonate": 1}).db_insert()
        frappe.db.commit()
        frappe.clear_cache()
        try:
            return Actor("admin", self.admin.email, self.password).call(USER + "impersonate", user=person, reason="help").status_code
        finally:
            self.as_before()

    # -- the way back, on the server only ------------------------------------------------------------------------------------------
    def server(self, action, account, *words, typed=(), operator=None, reason="The owner is locked out, called back on the known number"):
        """The real command in a process of its own. Passwords go in where somebody would type them."""
        command = [shutil.which("bench"), "--site", frappe.local.site, "egid-owner-recovery", action, *(["--account", account] if account else [])]
        if action not in ("check", "candidates"):
            command += ["--operator", operator or self.admin.email, *(["--reason", reason] if reason else [])]
        frappe.db.commit()
        done = subprocess.run([*command, *words], cwd=frappe.utils.get_bench_path(), input="".join(line + "\n" for line in typed), capture_output=True, text=True, timeout=270, env={**os.environ, "PYTHONWARNINGS": "ignore"})
        frappe.db.rollback()
        frappe.local.cache.clear()  # another process changed the account
        self.said = done.stdout + done.stderr
        try:
            return done.returncode, json.loads(done.stdout[done.stdout.index("{"):])
        except ValueError:
            return done.returncode, self.said.strip().splitlines()[-1][:230] if self.said.strip() else ""

    def locked(self):
        """Somebody wrote in the database itself: no role, stopped, a key, a limit. The seat is broken with it."""
        owner = self.owner()
        frappe.db.sql("delete from `tabHas Role` where parent = %s and role = %s", (owner, ROLE))
        frappe.get_doc({"doctype": "Has Role", "parent": owner, "parenttype": "User", "parentfield": "roles", "role": "System Manager"}).db_insert()
        frappe.db.sql("update tabUser set enabled = 0, api_key = concat('made-', left(name, 30)), login_after = 3, login_before = 4 where name = %s", owner)
        frappe.db.commit()
        frappe.clear_cache()
        return owner

    def tried(self, label, answer, account, before, why, channel="Server"):
        frappe.db.rollback()  # the refusal was stored by a connection of its own
        rows = frappe.get_all(LOG, {"action": "Refused", "rule": "owner_recovery", "record_name": account}, ["reason", "channel"], order_by="creation desc", limit=1)
        self.check(f"recovery refused: {label}", (True, before, True, channel), (answer[0] != 0, self.harm(account), bool(rows) and why in rows[0].reason, rows[0].channel if rows else None), str(answer[1])[:200])

    def recovery(self):
        second, me = self.fresh("System Manager"), self.password
        account = self.locked()
        broken = self.harm(account)
        note("locked out", broken=broken)
        tried = lambda label, why, *words, **more: self.tried(label, self.server(more.pop("action", "restore"), account, *words, **more), account, broken, why)
        two = ("--second", second)
        tried("wrong password of the operator", "the operator did not sign", *two, typed=("wrong", me))
        tried("the operator is no administrator", "no enabled administrator", *two, typed=(me, me), operator=self.people["Project Manager"])
        tried("a reason that says nothing", "no reason", *two, typed=(me, me), reason="help")
        tried("no second person and no word about it", "could sign", typed=(me,))
        tried("wrong password of the second person", "the second person did not sign", *two, typed=(me, "wrong"))
        tried("a second person who is neither", "neither the owner nor another administrator", "--second", self.people["Finance Officer"], typed=(me, me))
        tried("the locked owner signs for the own account", "neither the owner nor another administrator", "--second", account, typed=(me, me))
        tried("the operator signs twice", "neither the owner nor another administrator", "--second", self.admin.email, typed=(me, me))
        tried("the operator signs twice, once in capitals", "neither the owner nor another administrator", "--second", self.admin.email, typed=(me, me), operator=self.admin.email.upper())
        tried("the locked owner signs, in capitals", "neither the owner nor another administrator", "--second", account.upper(), typed=(me, me))
        tried("a revoke by one person, whatever is said", "a second person has to sign", "--alone", "nobody else answers the telephone", action="revoke", typed=(me,))
        self.outside(account, broken)
        self.no_backup(account, broken, second)

        code, done = self.server("restore", account, *two, "--set-password", typed=(me, me, "Back-" + me, "Back-" + me))
        self.target = account
        self.check("recovery: the owner is whole again", (0, []), (code, self.harm(account)), self.said[-300:] if code else "")
        self.kept(done, account, second, me)
        self.approves("the owner signs in with the new password and approves a payment", account, "Back-" + me)
        self.check("there is no other way to name an owner on the server", False, hasattr(money_seats, "confirm_from_server"))
        self.attack("role taken again after the recovery", lambda o: self.admin.call(USER + "bulk_remove_roles", users=[o], roles=[ROLE]), account)
        self.lost_phone(account, second)
        self.replaced(account, second)
        self.alone()
        self.broken_file()

    # -- two revocations on the server at once ---------------------------------------------------------------------------------------
    WAITS = ("import json,sys,frappe\nfrappe.init(sys.argv[1], sites_path='.')\nfrappe.connect()\nfrappe.local.lang='en'\n"
             "from frappe.utils import synchronization as s\nfrom egid_core import owner_recovery as r\nwords, whole = json.loads(sys.stdin.readline()), s.filelock\n"
             "def lock(name, *a, **k):\n    if name == 'egid_owner_recovery':\n        print('READY', flush=True)\n        sys.stdin.readline()\n    return whole(name, *a, **k)\n"
             "s.filelock = lock\nr.recover(**words)\n")

    def server_revokes(self):
        """Two people take the owner away on the server in the same moment. One of them does it, whole, and the other changes nothing."""
        second, me = self.fresh("System Manager"), self.password
        sides = [(self.admin.email, second), (second, self.admin.email)]
        reason = "The telephone and the password of this owner were stolen"
        # What one revoke alone does to the number in the file that ends older confirmations. Two at once may not raise it further.
        account, before = self.owner(), self.raised()
        code, _done = self.server("revoke", account, "--second", second, typed=(me, me), reason=reason)
        self.rise = self.raised(account) - before.get(account, 0)
        self.check("scene: one revoke alone is done", (0, True), (code, self.rise > 0), self.said[-200:])
        for label, good in (("both signed", (True, True)), ("one of them did not sign", (True, False)), ("nobody signed", (False, False))):
            # The real command, asked for its passwords. Both get them in the same moment.
            self.revoked(f"the command, {label}", good, [self.prompted(account_of, sides[number], good[number], reason) for number, account_of in enumerate((lambda: self.target,) * 2)], exactly=not any(good))
        # The same step, stopped where only one may go on: both processes stand before the lock, and are let go together.
        words = lambda number, good: {"action": "revoke", "account": self.target, "operator": sides[number][0], "operator_password": me if good else "wrong", "second": sides[number][1], "second_password": me, "reason": reason}
        for label, good in (("both signed", (True, True)), ("nobody signed", (False, False))):
            for turn in range(2):
                self.revoked(f"before the lock, {label}, turn {turn + 1}", good, [self.waiting_child(lambda number=number: words(number, good[number])) for number in range(2)], exactly=True)
        code, done = self.server("check", None)
        self.check("two revokes: the records of all recoveries still follow one another", (0, []), (code, done["recovery_records_changed_behind_the_application"] if code == 0 else done))
        self.target = self.owner()

    def raised(self, account=None):
        known = json.loads(self.file_of_the_owner())["generations"]
        return known.get(account, 0) if account else known

    def prompted(self, account, side, good, reason):
        def start():
            command = [shutil.which("bench"), "--site", frappe.local.site, "egid-owner-recovery", "revoke", "--account", account(), "--operator", side[0], "--second", side[1], "--reason", reason]
            process = subprocess.Popen(command, cwd=frappe.utils.get_bench_path(), stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, start_new_session=True, env={**os.environ, "PYTHONWARNINGS": "ignore"})
            seen = b""
            while b"Password of" not in seen:
                piece = process.stderr.read1(4096)
                if not piece:
                    raise stopped("the command ended before it asked", said=seen.decode(errors="replace"))
                seen += piece
            return process, f"{self.password if good else 'wrong'}\n{self.password}\n".encode()
        return start

    def waiting_child(self, words):
        def start():
            process = subprocess.Popen([sys.executable, "-c", self.WAITS, frappe.local.site], cwd=frappe.utils.get_bench_path() + "/sites", stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                       env={**os.environ, "PYTHONWARNINGS": "ignore"})
            process.stdin.write(json.dumps(words()).encode() + b"\n")
            process.stdin.flush()
            line = b""
            while b"READY" not in line:
                line = process.stdout.readline()
                if not line:
                    raise stopped("the step ended before it began", said=process.stderr.read().decode(errors="replace"))
            return process, b"go\n"
        return start

    def revoked(self, label, good, starts, exactly):
        owner = self.target = self.owner()
        stood, file, since = self.state(owner), json.loads(self.file_of_the_owner()), now_datetime()
        waiting = [start() for start in starts]  # one after the other, so that both stand ready
        ends = self.at_once(*(lambda process=process, word=word: (process.communicate(word, timeout=300), process.returncode) for process, word in waiting))
        frappe.db.rollback()
        frappe.local.cache.clear()
        from egid_core import owner_identity

        owner_identity.forget()
        done = [code == 0 for _said, code in ends]
        said = [(out + error).decode(errors="replace")[-200:] for (out, error), _code in ends]
        log = lambda **where: frappe.get_all(LOG, {"creation": [">=", since], **where}, ["name", "changes"], limit=0)
        steps = [row for row in log(action="State changed", record_type="User", record_name=owner) if '"owner_recovery"' in (row.changes or "")]
        refused = len(log(action="Refused", rule="owner_recovery", record_name=owner))
        now = json.loads(self.file_of_the_owner())
        self.check(f"two revokes, {label}: at most one is done, and only one that was signed", (True, True), (sum(done) <= 1 if not exactly else sum(done) == int(any(good)), all(signed or not worked for signed, worked in zip(good, done, strict=True))), said)
        if any(done):
            seats = frappe.get_all(money_seats.SEAT, {"account": owner}, ["name", "status"])
            closed = [row for row in log(action="State changed", record_type=money_seats.SEAT) if row]
            self.check(f"two revokes, {label}: it is whole, once: no owner in the file, no role, no binding, the seat closed once, one record, one refusal", (None, self.rise, True, False, {"Closed"}, 1, 1, 1),
                       (now["owner"], now["generations"].get(owner, 0) - file["generations"].get(owner, 0), "role taken" in self.harm(owner), self.bound(owner), {row.status for row in seats}, len(closed), len(steps), refused), said)
        else:
            self.check(f"two revokes, {label}: nothing changed, the owner is whole, and both are on record", (True, True, True, [], 0, 2), (self.state(owner) == stood, now == file, self.bound(owner), self.harm(owner), len(steps), refused), said)
            self.works(f"two revokes, {label}")

    # -- the command dies half way --------------------------------------------------------------------------------------------------
    BREAKS = {
        "after the sessions were ended": "i.mended = lambda: end()",
        "while the account is written": "r._write = lambda *a: end()",
        "after the database stored it, before the file": "i.set_owner = lambda *a: end()",
        "while the file is written": "i.os = types.SimpleNamespace(**{**vars(os), 'replace': lambda *a: end()})",
        "the disk takes no file": "i.os = types.SimpleNamespace(**{**vars(os), 'replace': lambda *a: (_ for _ in ()).throw(OSError(28, 'No space left on device'))})",
        "after the file was written": "whole = i.set_owner; i.set_owner = lambda *a: (whole(*a), end())",
    }

    def broken_off(self):
        """The process is killed at each point, really, and then the same command is run again. Before, in between and afterwards there is one owner or none,
        and whoever could sign in still can."""
        second, me = self.fresh("System Manager"), self.password
        for point, how in self.BREAKS.items():
            before, after = self.owner(), self.fresh("Employee")
            self.dies(point, how, "restore", after, before, second)
            seen = self.standing(before, after)
            stored, named = point not in list(self.BREAKS)[:2], point == list(self.BREAKS)[-1]
            print(f"     {point}: {seen}")
            self.check(f"broken off {point}: at most one owner, and it is the one of the file", {"file": after if named else before, "works": [after] if named else ([] if stored else [before]), "sign in": [True, True]}, seen)
            code, done = self.server("restore", after, "--second", second, "--without-backup", "The same command once more, on a test site", typed=(me, me), reason="The company was sold, the new owner was present")
            self.check(f"broken off {point}: the same command again ends it", (0, {"file": after, "works": [after], "sign in": [True, True]}), (code, self.standing(before, after)), str(done)[-200:] if code else "")
            code, done = self.server("restore", after, "--second", second, "--without-backup", "The same command once more, on a test site", typed=(me, me), reason="The company was sold, the new owner was present")
            self.check(f"broken off {point}: and a third time changes nothing", (0, {"file": after, "works": [after], "sign in": [True, True]}), (code, self.standing(before, after)), str(done)[-200:] if code else "")
        # The locked owner is the only one, and gets a new password in the same step.
        for point, how in self.BREAKS.items():
            account = self.locked()
            self.dies(point, how, "restore", account, account, second, new_password="Back-" + me)
            old, new = self.can_sign_in(account, me), self.can_sign_in(account, "Back-" + me)
            self.check(f"locked out, broken off {point}: nothing half done", (False, False) if point in list(self.BREAKS)[:2] else (False, True), (old, new), "the account is stopped until the step is stored whole")
            code, done = self.server("restore", account, "--second", second, "--set-password", "--without-backup", "The same command once more, on a test site", typed=(me, me, "Back-" + me, "Back-" + me))
            self.check(f"locked out, broken off {point}: the same command again opens it", (0, [], True), (code, self.harm(account), self.can_sign_in(account, "Back-" + me)), str(done)[-200:] if code else "")
        code, done = self.server("check", None)
        self.check("the records of all recoveries still follow one another", 0, code, str(done)[-200:])

    def dies(self, point, how, action, account, before, second, **more):
        code = ("import json,os,signal,sys,types,frappe\nfrappe.init(sys.argv[1], sites_path='.')\nfrappe.connect()\nfrappe.local.lang='en'\n"
                "from egid_core import owner_identity as i, owner_recovery as r\nend=lambda: os.kill(os.getpid(), signal.SIGKILL)\n" + how + "\n"
                "r.recover(**json.loads(sys.stdin.read()))\nprint('went on to its end')\n")
        words = {"action": action, "account": account, "operator": self.admin.email, "operator_password": self.password, "second": second, "second_password": self.password,
                 "reason": "The company was sold, the new owner was present", "without_backup": "Broken off on purpose, on a test site", **more}
        frappe.db.commit()
        done = subprocess.run([sys.executable, "-c", code, frappe.local.site], cwd=frappe.utils.get_bench_path() + "/sites", input=json.dumps(words), capture_output=True, text=True, timeout=100, env={**os.environ, "PYTHONWARNINGS": "ignore"})
        frappe.db.rollback()
        frappe.local.cache.clear()
        wanted = "Refused" if "no file" in point else -9
        self.check(f"broken off {point}: the process really ended there", wanted, "Refused" if "no file" in point and "run the same command again" in done.stderr else done.returncode, (done.stdout + done.stderr)[-200:])

    # The same with the ordinary backup, as somebody would really do it. The process ends, not the electricity: what the disk had not stored yet is not tested here.
    WITH_BACKUP = {
        "while the copy is read": ("r._read_dump = lambda *a: end()", False, False),
        "after the copy, before the change": ("r._carry_out = lambda *a: end()", False, False),
        "with a copy, after the database stored it, before the file": (BREAKS["after the database stored it, before the file"], True, False),
        "with a copy, after the file was written": (BREAKS["after the file was written"], True, True),
    }

    def broken_off_with_backup(self):
        second, me = self.fresh("System Manager"), self.password
        for point, (how, stored, named) in self.WITH_BACKUP.items():
            before, after = self.owner(), self.fresh("Employee")
            self.dies(point, how, "restore", after, before, second, without_backup=None)
            seen = self.standing(before, after)
            self.check(f"broken off {point}: at most one owner, and it is the one of the file", {"file": after if named else before, "works": [after] if named else ([] if stored else [before]), "sign in": [True, True]}, seen)
            code, done = self.server("restore", after, "--second", second, typed=(me, me), reason="The company was sold, the new owner was present")
            self.check(f"broken off {point}: the same command again ends it, with a whole copy", (0, {"file": after, "works": [after], "sign in": [True, True]}, 64), (code, self.standing(before, after), len(done["backup"]["sha256"]) if code == 0 else 0), str(done)[-200:] if code else "")

    def standing(self, before, after):
        """Who is the owner now: by the file, by what the two can really do, and whether they still get in."""
        from egid_core import owner_identity

        owner_identity.forget()
        works = []
        for account in (before, after):
            release = self.waiting()
            try:
                Actor("person", account, self.password).call(DECIDE, name=release, decision="Approved", note="checked")
            except Exception:
                pass
            frappe.db.rollback()
            if frappe.db.get_value("EGID Payment Release", release, "status") == "Approved":
                works.append(account)
        return {"file": owner_identity.owner(), "works": works, "sign in": [self.can_sign_in(account, self.password) for account in (before, after)]}

    @staticmethod
    def can_sign_in(account, password):
        import requests

        return requests.post(BASE + "/api/method/login", data={"usr": account, "pwd": password}, timeout=60).ok

    def approves(self, label, account, password, wanted="Approved"):
        password, self.password = self.password, password
        try:
            release = self.waiting()
            answer = Actor("owner", account, self.password).call(DECIDE, name=release, decision="Approved", note="checked")
        finally:
            self.password = password
        frappe.db.rollback()
        self.check(f"recovery: {label}", wanted, frappe.db.get_value("EGID Payment Release", release, "status"), "" if answer.ok else _raw(answer)[:160])

    def lost_phone(self, account, second):
        """The phone with the codes is gone, and the recovery codes with it."""
        from frappe.twofactor import get_otpsecret_for_, set_default

        get_otpsecret_for_(account)
        set_default(account + "_otplogin", 1)
        frappe.db.commit()
        code, _done = self.server("restore", account, "--second", second, "--reset-two-step", typed=(self.password, self.password), reason="The phone of the owner was lost, seen in person")
        left = frappe.db.count("DefaultValue", {"defkey": ["in", [account + "_otpsecret", account + "_otplogin"]]})
        self.check("recovery: the second step of a lost phone is set up anew at the next sign-in", (0, 0, []), (code, left, self.harm(account)), self.said[-300:] if code else "")

    def replaced(self, before, second):
        """The company has a new owner. There is never a moment with two."""
        me, after = self.password, self.fresh("Employee")
        session = Actor("before", before, "Back-" + me)
        code, done = self.server("restore", after, "--second", before, typed=(me, "Back-" + me), reason="The company was sold, the new owner was present")
        self.check("recovery: another owner takes the place, the one before signed", (0, [], (after, before)), (code, self.harm(after), (done["owner_after"], done["owner_before"]) if code == 0 else None), self.said[-300:] if code else "")
        self.check("the one before: no role, no confirmation, and the open session is over", (True, True), ("role taken" in self.harm(before), session.record("EGID Payment Release").status_code in (401, 403)))
        self.approves("the new owner approves a payment", after, me)
        # Two people name different owners in the same moment.
        from concurrent.futures import ThreadPoolExecutor

        from egid_core import owner_identity

        rivals = [self.fresh("Employee"), self.fresh("Employee")]
        me_too, site, bench = self.admin.email, frappe.local.site, frappe.utils.get_bench_path()  # a thread has no site of its own
        command = lambda name: subprocess.run([shutil.which("bench"), "--site", site, "egid-owner-recovery", "restore", "--account", name, "--operator", me_too, "--reason", "Two people name an owner at once", "--second", second],
                                              cwd=bench, input=f"{me}\n{me}\n", capture_output=True, text=True, timeout=500, env={**os.environ, "PYTHONWARNINGS": "ignore"})
        with ThreadPoolExecutor(2) as pool:
            ends = [job.result() for job in [pool.submit(command, name) for name in rivals]]
        frappe.db.rollback()
        frappe.local.cache.clear()
        owner_identity.forget()
        now = owner_identity.owner()
        whole = [name for name in (*rivals, after) if not self.harm(name)]
        self.check("recovery: two at once, and there is one owner, whole, and the other attempt changed nothing", (True, [now], [False, True]), (now in rivals, whole, sorted(end.returncode == 0 for end in ends)), [end.stderr[-150:] for end in ends if end.returncode])
        code, done = self.server("revoke", now, "--second", second, typed=(me, me), reason="The telephone and the password of this owner were stolen")
        self.check("recovery: the owner is taken away with two signatures, and the site has none", (0, True, None), (code, "role taken" in self.harm(now), (owner_identity.forget(), owner_identity.owner())[1]), "" if code == 0 else self.said[-300:])
        self.check("lawful: from then on the administrator stops the account", 200, self.admin.record("User", now, "PUT", json={"enabled": 0}).status_code)

    def alone(self):
        """One person at the server, and nobody else to sign. The owner is never shut out for good."""
        me, account, since = self.password, self.locked(), frappe.utils.now_datetime()
        code, done = self.server("restore", account, "--alone", "There is no other person in the company yet", typed=(me,))
        self.check("recovery: one person brings the owner back, and it says so", (0, [], None, True), (code, self.harm(account), done.get("second_signature") if code == 0 else "?", code == 0 and "no other person" in done["signed_alone_because"]), self.said[-300:] if code else "")
        others = self.who_could_sign(account)
        self.check("recovery by one person: how many could have signed, did and did not", ({"others_who_could_sign": others, "others_who_signed": 0, "others_who_did_not": others}, True), (done.get("signatures") if code == 0 else "?", others > 0))
        told = {row.for_user: row.title for row in frappe.get_all("Notification Log", {"document_type": "User", "document_name": account, "creation": [">=", since]}, ["for_user", "title"])}
        self.check("recovery by one person: the owner is told that it was one, and among how many", (True, True), ("One person alone" in told.get(account, "") or "بمفرده" in told.get(account, ""), str(others) in told.get(account, "")), str(told.get(account))[:200])
        code, seen = self.server("check", None)
        self.check("recovery by one person: the record is sealed like the others", (0, []), (code, seen["recovery_records_changed_behind_the_application"] if code == 0 else seen))
        account = self.locked()
        broken = self.harm(account)
        why = ("--alone", "There is no other person in the company yet")
        self.tried("one person alone, and no backup either", self.server("restore", account, *why, "--without-backup", "The disk is full and nobody can mend it", typed=(me,)), account, broken, "does not go on without a backup")
        self.tried("one person alone confirms, while others could sign", self.server("confirm", account, *why, "--seat", "any", typed=(me,)), account, broken, "One of them has to")
        self.tried("the one person has the wrong password", self.server("restore", account, *why, typed=("wrong",)), account, broken, "the operator did not sign")
        from frappe.utils.synchronization import filelock

        with filelock("egid_owner_recovery", timeout=2):
            self.tried("while another recovery runs nobody is even asked who may sign", self.server("restore", account, *why, typed=("wrong",)), account, broken, "another recovery is running")

    def who_could_sign(self, account):
        """Counted here once more, from the tables. Whoever has the role and not the approval of the owner does not count."""
        rows = frappe.db.sql("""select distinct u.name from tabUser u join `tabHas Role` r on r.parent = u.name and r.parenttype = 'User' and r.role = 'System Manager'
                                join `tabEGID Role Grant` g on g.account = u.name and g.role = 'System Manager' and g.status = 'Confirmed'
                                where u.enabled = 1 and u.name not in ('Administrator', %s, %s)""", (account, self.admin.email))
        return len(rows)

    def broken_file(self):
        """Nobody can read who the owner is. The same command brings the owner back, and the damaged file is kept."""
        from egid_core import owner_identity

        me, account, path = self.password, self.locked(), frappe.get_site_path(owner_identity.FILE)
        with open(path) as file:
            whole = file.read()
        kept = {name for name in os.listdir(frappe.get_site_path()) if ".damaged-" in name}
        with open(path, "w") as file:
            file.write(whole[:20])
        try:
            code, done = self.server("restore", account, "--alone", "There is no other person in the company yet", typed=(me,))
            owner_identity.forget()
            self.check("recovery: the file on the server was damaged, and the owner is back", (0, [], account, True), (code, self.harm(account), owner_identity.owner(), code == 0 and done["file_on_the_server_began_anew"]), self.said[-300:] if code else "")
            self.check("the damaged file is still there", 1, len({name for name in os.listdir(frappe.get_site_path()) if ".damaged-" in name} - kept))
            self.approves("the owner approves a payment afterwards", account, me)
        except Exception:
            with open(path, "w") as file:
                file.write(whole)
            raise

    def outside(self, account, broken):
        """The same step over HTTP, and in a job."""
        call = {"action": "restore", "account": account, "operator": self.admin.email, "operator_password": self.password, "reason": "a long enough reason", "alone": "a long enough reason"}
        answer = self.admin.call("egid_core.owner_recovery.recover", **call)
        self.check("recovery over HTTP", (403, broken), (answer.status_code, self.harm(account)), _raw(answer)[:120])
        try:
            self.job("egid_core.owner_recovery.recover", **call)
            said = "went through"
        except Exception as error:
            said = f"{type(error).__name__}: {error}"
        self.tried("in a job", (1, said), account, broken, "outside the server console", channel="Job")
        frappe.db.rollback()

    def no_backup(self, account, broken, second):
        """The copy cannot be written, or is cut off."""
        from egid_core import owner_recovery

        def leaves():
            """While the copy is written, the second person is stopped."""
            frappe.db.sql("update tabUser set enabled = 0 where name = %s", second)
            frappe.db.commit()
            return {}

        leaving = self.fresh("System Manager")  # an operator of its own: a stopped account loses its session, and the administrator of the other checks needs the own one

        def operator_leaves():
            frappe.db.sql("update tabUser set enabled = 0 where name = %s", leaving)
            frappe.db.commit()
            return {}

        for label, change in {"the second person was stopped in the meantime": patch.object(owner_recovery, "checked_backup", side_effect=leaves), "the operator was stopped in the meantime": patch.object(owner_recovery, "checked_backup", side_effect=operator_leaves), "the disk is full": patch("frappe.utils.backups.new_backup", side_effect=OSError("No space left on device")), "the copy is cut off": patch.object(owner_recovery, "_read_dump", return_value=(set(owner_recovery.NEEDED), False))}.items():
            with change:
                try:
                    owner_recovery.recover("restore", account, leaving if "operator" in label else self.admin.email, self.password, "The owner is locked out, called back", second=second, second_password=self.password)
                    said = 0, "went through"
                except frappe.PermissionError as error:
                    said = 1, str(error)
            frappe.set_user("Administrator")
            self.tried(label, said, account, broken, "may not sign any more" if "meantime" in label else "no whole backup")
            frappe.db.sql("update tabUser set enabled = 1 where name = %s", second)
            frappe.db.commit()

    def kept(self, done, account, second, me):
        """The record: what was, what is, who signed, why, which backup. No password in it, and nobody changes it."""
        row = frappe.db.get_value(LOG, done["record"], "*", as_dict=True)
        entry = json.loads(row.changes)["owner_recovery"]
        self.check("record: both signatures, the reason and the operator", (self.admin.email, self.admin.email, second, True), (row.user, entry["operator"], entry["second_signature"], entry["reason"].startswith("The owner is locked out")))
        self.check("record: before and after", ([0, False, False], [1, True, True]), tuple([entry[when][account]["enabled"], entry[when][account]["seat"], ROLE in entry[when][account]["roles"]] for when in ("before", "after")))
        path = frappe.get_site_path("private", "backups", entry["backup"]["file"])
        import hashlib

        with open(path, "rb") as file:
            self.check("record: the backup is there, with the same fingerprint", entry["backup"]["sha256"], hashlib.file_digest(file, "sha256").hexdigest())
        self.check("no password in the record or on the screen", False, any(word in text for word in (me, "Back-" + me) for text in (json.dumps(row, default=str), self.said)))
        for person, label in ((self.admin, "administrator"), (Actor("owner", account, "Back-" + me), "owner")):
            answers = [person.record(LOG, row.name, "PUT", json={"changes": "{}"}).ok, person.record(LOG, row.name, "DELETE").ok, person.call("frappe.client.set_value", doctype=LOG, name=row.name, fieldname="changes", value="{}").ok]
            self.check(f"record changed or deleted by the {label}", [False] * 3, answers)
        frappe.db.rollback()
        self.check("the record is as it was", row.changes, frappe.db.get_value(LOG, row.name, "changes"), "")

    def _user_without_seat(self):
        """The role, and nobody confirmed the account."""
        name = self.fresh("Employee")
        frappe.get_doc({"doctype": "Has Role", "parent": name, "parenttype": "User", "parentfield": "roles", "role": ROLE}).db_insert()
        frappe.db.commit()
        frappe.clear_cache(user=name)
        return name


def run(part=None):
    if not (frappe.conf.allow_tests or frappe.conf.developer_mode):
        frappe.throw("Attacks run on disposable test sites only.")
    frappe.local.conf.throttle_user_limit = 100000  # synthetic accounts, in this process only
    suite = OwnerRole()
    suite.prepare()
    for name in [part] if part else PARTS:
        suite.seen = suite.refused()
        try:
            getattr(suite, name)()
        finally:
            suite.as_before()
    print(f"owner checks {suite.count} failed {len(suite.open)}")
    if suite.open:
        raise SystemExit("Open ways: " + ", ".join(suite.open))
    return "PASS"
