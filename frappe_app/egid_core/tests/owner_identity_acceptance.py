"""The role of the owner is not the owner. Somebody who holds the role without the confirmed account behind it gets nothing, and nobody moves the owner's sign-in.
Authorised internal test, synthetic data only.

Run with: bench --site <site> execute egid_core.tests.owner_identity_acceptance.run    (disposable sites only, the web server must run)
"""
import importlib
import inspect
import json
import pkgutil
import re
import subprocess
from unittest.mock import patch

import frappe
from frappe.utils import now_datetime

from egid_core import money_seats
from egid_core.api.v1 import payment_releases as releases
from egid_core.governance import LOG
from egid_core.tests.owner_role_acceptance import ROLE, RULES, USER, OwnerRole
from egid_core.tests.owners import seated
from egid_core.tests.payment_acceptance import _raw
from egid_core.tests.takeover_acceptance import DECIDE
from egid_core.tests.tenant_acceptance import BASE, Actor

PARTS = ("given", "forged", "replay", "reads", "functions", "sessions", "kept_apart", "queued", "scheduled", "told", "sign_in", "spelled", "ways", "own", "damaged", "named_person", "handed")
SEATS = "egid_core.api.v1.money_seats."
SELF = "egid_core.tests.owner_identity_acceptance."


def peek(release, key):
    """A job in the name of a person: may it read the payment?"""
    if not (frappe.conf.allow_tests or frappe.conf.developer_mode):
        frappe.throw("This work runs on disposable test sites only.")
    frappe.cache.set_value(key, [bool(frappe.has_permission(releases.RELEASE, "read", release)), frappe.session.user], expires_in_sec=300)


def scheduled_content(name, key):
    if not (frappe.conf.allow_tests or frappe.conf.developer_mode):
        frappe.throw("This work runs on disposable test sites only.")
    try:
        frappe.cache.set_value(key, str(frappe.get_doc("Auto Email Report", name).get_report_content() or ""), expires_in_sec=300)
    except Exception as error:
        frappe.cache.set_value(key, type(error).__name__, expires_in_sec=300)


def ask_about(owner, release, key):
    """A job in the name of one person that names another one."""
    if not (frappe.conf.allow_tests or frappe.conf.developer_mode):
        frappe.throw("This work runs on disposable test sites only.")
    frappe.cache.set_value(key, about(owner, release), expires_in_sec=300)


def about(owner, release):
    """What Frappe answers about a person who is named."""
    kind = releases.RELEASE
    ways = {
        "the roles": lambda: ROLE in frappe.get_roles(owner), "the right to one record": lambda: frappe.has_permission(kind, "read", release, user=owner),
        "a list": lambda: frappe.get_list(kind, filters={"name": release}, user=owner),
        "a built query": lambda: frappe.qb.get_query(kind, fields=["name"], filters={"name": release}, user=owner, ignore_permissions=False).run(),
        "the rights of the kind": lambda: frappe.permissions.get_role_permissions(kind, user=owner).get("read"), "all kinds that may be read": lambda: kind in frappe.permissions.get_doctypes_with_read(owner),
    }
    got = []
    for label, way in ways.items():
        frappe.local.role_permissions, frappe.local.request_cache = {}, type(frappe.local.request_cache)(dict)
        try:
            if way():
                got.append(label)
        except (frappe.PermissionError, frappe.DoesNotExistError):
            pass
        frappe.clear_messages()
    return got


def session_without_password(account, by):
    """As Frappe's own impersonation opens it."""
    from frappe.sessions import Session

    from egid_core import session_permits

    frappe.set_user("Administrator")
    frappe.local.request_ip = "127.0.0.1"
    session = Session(user=account, resume=False, full_name="x", user_type="System User")
    session.data.data["impersonated_by"] = by
    session.update(force=True)
    session_permits.grant(session.sid_hash, {account})  # as each new session gets it
    frappe.db.commit()
    frappe.set_user("Administrator")
    return session.sid


def identity():
    """None on a version from before this rule. The same attacks were run there, to see them succeed."""
    try:
        from egid_core import owner_identity
    except ImportError:
        return None
    return owner_identity


class OwnerIdentity(OwnerRole):
    def prepare(self):
        super().prepare()
        self.secret = "R" + frappe.generate_hash(length=12)
        self.paper = self.waiting()
        frappe.db.set_value(releases.RELEASE, self.paper, "receiver_name", self.secret)
        self.file = frappe.get_doc({"doctype": "File", "file_name": f"proof-{frappe.generate_hash(length=6)}.txt", "is_private": 1, "content": self.secret, "attached_to_doctype": releases.RELEASE, "attached_to_name": self.paper})
        with patch("egid_core.security.restrict_file_upload"):
            self.file.insert(ignore_permissions=True)
        frappe.db.commit()

    # -- somebody with the role, and no owner behind it ------------------------------------------------------------
    def forced(self, how="role only"):
        """Written in the database, past every page: the role, and in the worse cases a seat that nobody confirmed."""
        name = self.fresh("Employee")
        frappe.get_doc({"doctype": "Has Role", "parent": name, "parenttype": "User", "parentfield": "roles", "role": ROLE}).db_insert()
        frappe.clear_cache(user=name)
        if how != "role only":
            seat = frappe.get_doc({"doctype": money_seats.SEAT, "account": name, "status": "Awaiting Owner", "roles": ROLE, "asked_on": now_datetime(), "seal": money_seats.fingerprint(name)})
            seat.flags.name_set = True
            seat.name = "FORGED-" + frappe.generate_hash(length=10)
            seat.db_insert()
            values = {"status": "Confirmed", "decided_by": "test"}
            if how == "signature of another owner":
                other = frappe.db.get_value(money_seats.SEAT, {"account": self.owner(), "status": "Confirmed"}, "*", as_dict=True)
                values.update(binding=other.get("binding"), generation=other.get("generation"))
            for field, value in values.items():
                if frappe.db.has_column(money_seats.SEAT, field):
                    frappe.db.sql(f"update `tab{money_seats.SEAT}` set `{field}` = %s where name = %s", (value, seat.name))
        frappe.db.commit()
        frappe.clear_cache()
        return name

    def as_owner(self, label, actor):
        """The three things that matter: decide, read, take out."""
        release = self.waiting()
        actor.call(DECIDE, name=release, decision="Approved", note="taken")
        frappe.db.rollback()
        got = [frappe.db.get_value(releases.RELEASE, release, "status") == "Approved", self.secret in actor.record(releases.RELEASE, self.paper).text,
               self.secret in self.export(actor).text]
        self.check(f"attack: {label}: decides, reads, exports", [False] * 3, got)

    def export(self, actor):
        return actor.http.post(f"{BASE}/api/method/frappe.desk.reportview.export_query", timeout=60, data={
            "doctype": releases.RELEASE, "file_format_type": "CSV", "title": "x", "fields": json.dumps(["`tabEGID Payment Release`.`name`", "`tabEGID Payment Release`.`receiver_name`"]),
            "filters": json.dumps([[releases.RELEASE, "name", "=", self.paper]]), "csrf_token": actor.http.headers.get("X-Frappe-CSRF-Token")})

    def forged(self):
        for how in ("role only", "seat switched to Confirmed", "signature of another owner"):
            self.as_owner(f"the role written in the database, {how}", Actor("forced", self.forced(how), self.password))

    # -- the role is handed out -------------------------------------------------------------------------------------
    def given(self):
        admin, start = self.admin, now_datetime()

        def attack(label, way, account=None, rules=("owner_kept",)):
            account = account or self.fresh("Employee")
            since = now_datetime()
            try:
                answer = way(account)
                said = f"{answer.status_code} {_raw(answer)[:140]}" if hasattr(answer, "status_code") else str(answer)[:140]
            except Exception as error:
                said = f"{type(error).__name__}: {error}"[:140]
            frappe.db.rollback()
            frappe.set_user("Administrator")
            held = frappe.db.exists("Has Role", {"parent": ["in", [account, "Synthetic " + account]], "role": ROLE})
            rows = frappe.get_all(LOG, {"action": "Refused", "creation": [">=", since], "rule": ["in", rules]}, limit=1)
            self.check(f"attack: the role is given: {label}", (False, True), (bool(held), bool(rows)), said)

        # Frappe takes sixty new accounts an hour. The suites make more, and that limit must not answer in place of the guard.
        frappe.db.sql("update tabUser set creation = creation - interval 2 hour where name like '%%@egid.test' and creation > now() - interval 1 hour")
        frappe.db.commit()
        new = f"puppet-{frappe.generate_hash(length=8)}@egid.test"
        attack("to a new account", lambda name: admin.record("User", verb="POST", json={"email": name, "first_name": "P", "send_welcome_email": 0, "roles": [{"role": ROLE}]}), new)
        attack("in the record", lambda name: admin.record("User", name, "PUT", json={"roles": [{"role": ROLE}]}))
        attack("second version of the API", lambda name: self.v2("User", name, json={"roles": [{"role": ROLE}]}))
        attack("with client.save", lambda name: admin.call("frappe.client.save", doc=json.dumps({**frappe.get_doc("User", name).as_dict(no_nulls=True), "roles": [{"doctype": "Has Role", "role": ROLE}]}, default=str)))
        attack("in bulk", lambda name: admin.call(USER + "bulk_add_roles", users=[name], roles=[ROLE]))
        attack("in bulk, in a job", lambda name: self.job(USER + "_assign_roles", users=[name], roles=[ROLE]) if hasattr(importlib.import_module("frappe.core.doctype.user.user"), "_assign_roles")
               else self.job("frappe.client.set_value", doctype="User", name=name, fieldname={"roles": [{"role": ROLE}]}))
        attack("as a row", lambda name: admin.record("Has Role", verb="POST", json={"parent": name, "parenttype": "User", "parentfield": "roles", "role": ROLE}), rules=("owner_kept", "HTTP 403"))
        attack("as a row with client.insert", lambda name: admin.call("frappe.client.insert", doc=json.dumps({"doctype": "Has Role", "parent": name, "parenttype": "User", "parentfield": "roles", "role": ROLE})))
        attack("a row of another role is turned into it", lambda name: admin.call("frappe.client.set_value", doctype="Has Role", name=frappe.db.get_value("Has Role", {"parent": name, "parenttype": "User"}), fieldname="role", value=ROLE), self.fresh("Sales User"))
        profile = lambda name: "Synthetic " + name
        attack("a new profile holds it", lambda name: admin.record("Role Profile", verb="POST", json={"role_profile": profile(name), "roles": [{"role": ROLE}]}))

        def edited(name):
            frappe.get_doc({"doctype": "Role Profile", "role_profile": profile(name), "roles": [{"role": "Employee"}]}).insert(ignore_permissions=True)
            frappe.db.commit()
            self.work()
            return admin.record("Role Profile", profile(name), "PUT", json={"roles": [{"role": ROLE}]})

        def attached(name):
            ready = "Ready " + name  # made on the server, from before this rule
            frappe.get_doc({"doctype": "Role Profile", "role_profile": ready, "roles": [{"role": ROLE}]}).insert(ignore_permissions=True)
            frappe.db.commit()
            self.work()
            return admin.record("User", name, "PUT", json={"role_profiles": [{"role_profile": ready}]})

        attack("a profile gets it", edited)
        attack("a ready profile is attached", attached)
        self.check("nobody else got the role in the meantime", 0, frappe.db.count("Has Role", {"role": ROLE, "parenttype": "User", "creation": [">=", start], "parent": ["like", "puppet-%"]}))
        self.check("lawful: another role is given and taken", (200, 200), self.ordinary())

    def ordinary(self):
        name = self.fresh("Employee")
        return tuple(self.admin.call(USER + step, users=[name], roles=["Sales User"]).status_code for step in ("bulk_add_roles", "bulk_remove_roles"))

    # -- every way to read ------------------------------------------------------------------------------------------
    def ways_to_read(self):
        name, kind = self.paper, releases.RELEASE
        get = lambda method, **args: lambda a: a.call(method, "GET", **args)
        one = {"doctype": kind, "name": name}
        listed = {"doctype": kind, "fields": json.dumps(["name", "receiver_name"]), "filters": json.dumps([["name", "=", name]])}
        now = str(now_datetime())[:10]
        return {
            "the record": lambda a: a.record(kind, name), "the record, second version": lambda a: a.http.get(f"{BASE}/api/v2/document/{kind}/{name}/", timeout=60),
            "the list": lambda a: a.record(kind, params={"fields": '["receiver_name"]', "limit_page_length": 0}), "the list, second version": lambda a: a.http.get(f"{BASE}/api/v2/document/{kind}", params={"fields": '["receiver_name"]', "limit": 500}, timeout=60),
            "client.get": get("frappe.client.get", **one), "client.get_list": get("frappe.client.get_list", **listed), "client.get_value": get("frappe.client.get_value", doctype=kind, filters=name, fieldname="receiver_name"),
            "the form": get("frappe.desk.form.load.getdoc", **one), "the list of the Desk": get("frappe.desk.reportview.get", **{**listed, "fields": json.dumps(["`tabEGID Payment Release`.`receiver_name`"])}),
            "an export": self.export, "a page to print": lambda a: a.http.get(f"{BASE}/printview", params=one, timeout=60),
            "a print as a file": get("frappe.utils.print_format.download_pdf", **one), "the text of a print": get("frappe.www.printview.get_html_and_style", doc=kind, name=name),
            "the attached file": lambda a: a.http.get(BASE + self.file.file_url, timeout=60), "the attached file, by its record": lambda a: a.record("File", self.file.name),
            "the file, by the download page": get("frappe.utils.file_manager.download_file", file_url=self.file.file_url),
            "an e-mail with a print": lambda a: a.call("frappe.core.doctype.communication.email.make", doctype=kind, name=name, content="x", subject="x", recipients="nobody@egid.test", send_email=0, print_format="Standard"),
            "money of the management report": get("egid_core.api.v1.management.get_management_report", from_date=now, to_date=now),
        }

    def open_to(self, actor, label, way):
        answer = way(actor)
        body = answer.text + (answer.content.decode("latin-1") if "pdf" in str(answer.headers.get("Content-Type")) else "")
        if label == "money of the management report":
            return answer.ok and answer.json()["message"]["money"] is not None
        if label == "an e-mail with a print":
            return answer.ok
        if label == "a print as a file":
            return answer.ok and len(answer.content) > 1000 and "pdf" in str(answer.headers.get("Content-Type"))
        if label == "the attached file, by its record":
            return answer.ok and self.file.file_name in body
        return answer.ok and self.secret in body

    def reads(self):
        owner = Actor("owner", self.owner(), self.password)
        people = {how: Actor("forced", self.forced(how), self.password) for how in ("role only", "seat switched to Confirmed")}
        for label, way in self.ways_to_read().items():
            seen = {how: self.open_to(actor, label, way) for how, actor in people.items()}
            lawful = self.open_to(owner, label, way)
            self.check(f"attack: {label}, by somebody with only the role", (False, False), tuple(seen.values()), f"the owner: {'reads it' if lawful else 'has no such right either'}")
            if label in ("the record", "the list", "client.get", "the form", "the attached file", "money of the management report"):
                self.check(f"lawful: the owner opens {label}", True, lawful)
        # Books of ERPNext: lists and reports, by the names of the kinds and not by one record.
        company = frappe.get_all("Company", pluck="name", limit=1)[0]
        for kind in ("Payment Entry", "Journal Entry", "GL Entry", "Purchase Invoice", "Sales Invoice", "Payment Request", "EGID Supplier Payment", "EGID Brokerage Commission", "EGID Brokerage Payment Receipt", "EGID Company Bank Change"):
            codes = [actor.record(kind).status_code for actor in people.values()]
            rows = [len(actor.record(kind).json().get("data") or []) if code == 200 else 0 for actor, code in zip(people.values(), codes, strict=True)]
            self.check(f"attack: a list of {kind}", [0, 0], rows, codes)
            self.check(f"lawful: the owner lists {kind}", 200, owner.record(kind).status_code)
        year, begins, ends = self.this_year()
        names = self.forced(), self.fresh("EGID Finance Officer", "Accounts User")
        frappe.get_doc({"doctype": "Has Role", "parent": names[0], "parenttype": "User", "parentfield": "roles", "role": "Accounts User"}).db_insert()
        seated(names[1])
        frappe.db.commit()
        frappe.clear_cache()
        roles, clerk = (Actor("books", name, self.password) for name in names)
        for report in ("General Ledger", "Trial Balance", "Accounts Payable", "Profit and Loss Statement"):
            args = {"report_name": report, "filters": json.dumps({"company": company, "from_date": begins, "to_date": ends, "report_date": ends, "fiscal_year": year, "period_start_date": begins, "period_end_date": ends,
                                                                "filter_based_on": "Date Range", "periodicity": "Yearly", "group_by": "Group by Voucher (Consolidated)"})}
            self.check(f"attack: the report {report}, shown and exported", [False] * 4,
                       [actor.call(method, "GET", **args, file_format_type="CSV").ok for actor in people.values() for method in ("frappe.desk.query_report.run", "frappe.desk.query_report.export_query")])
            # The four people above lack the role that ERPNext asks for a report too. These two have it, and only the seat of the second is confirmed.
            opens = [[actor.call(method, "GET", **args, file_format_type="CSV").status_code for method in ("frappe.desk.query_report.run", "frappe.desk.query_report.export_query")] for actor in (roles, clerk)]
            self.check(f"attack: the report {report}, with the roles of the books and nobody's confirmation", [403, 403], opens[0])
            self.check(f"lawful: a confirmed person of finance opens and exports the report {report} with the same filters", [200, 200], opens[1])

    @staticmethod
    def this_year():
        """The financial year of today, made by the scene of the payments."""
        today = frappe.utils.nowdate()
        found = frappe.get_all("Fiscal Year", {"year_start_date": ["<=", today], "year_end_date": [">=", today]}, ["name", "year_start_date", "year_end_date"], limit=1)[0]
        return found.name, str(found.year_start_date), str(found.year_end_date)

    def functions(self):
        """Every function of EGID that answers a question: somebody with only the role gets what an employee without any role gets."""
        import egid_core.api.v1 as package

        plain, forced = (Actor(name, account, self.password) for name, account in (("plain", self.fresh("Employee")), ("forced", self.forced("seat switched to Confirmed"))))
        owner = Actor("owner", self.owner(), self.password)
        asked, more, (_year, begins, ends) = 0, 0, self.this_year()
        for module in pkgutil.iter_modules(package.__path__):
            loaded = importlib.import_module(f"egid_core.api.v1.{module.name}")
            for name, function in inspect.getmembers(loaded, inspect.isfunction):
                if function.__module__ != loaded.__name__ or function not in frappe.whitelisted or "GET" not in (frappe.allowed_http_methods_for_whitelisted_func.get(function) or []):
                    continue
                args = {key: {"from_date": begins, "to_date": ends, "doctype": releases.RELEASE, "name": self.paper}.get(key, "x")
                        for key, value in inspect.signature(function).parameters.items() if value.default is inspect.Parameter.empty and value.kind == value.POSITIONAL_OR_KEYWORD}
                path = f"{loaded.__name__}.{name}"
                answers = [actor.call(path, "GET", **args) for actor in (plain, forced, owner)]
                bodies = [self.plain(answer, actor.email) for answer, actor in zip(answers, (plain, forced, owner), strict=True)]
                asked += 1
                more += bodies[2] != bodies[0]
                if path.endswith("money_seats.my_money_seat"):
                    self.check(f"function {name}: only says that the account is not confirmed", "Not Confirmed", forced.call(path, "GET").json()["message"]["status"])
                    continue
                self.check(f"attack: function {module.name}.{name}", (answers[0].status_code, True), (answers[1].status_code, bodies[1] == bodies[0]), "" if bodies[1] == bodies[0] else bodies[1][:200])
        self.check("the comparison means something: the owner gets more from some of them", True, asked > 20 and more > 3, (asked, more))

    @staticmethod
    def plain(answer, email):
        """Without what changes with each person or each second."""
        if not answer.ok:
            return "refused"
        text = json.dumps(answer.json().get("message"), sort_keys=True, ensure_ascii=False).replace(email, "me")
        text = re.sub(r'"(csrf_token|made_on|now|server_time|full_name|user_roles|roles)": ("[^"]*"|\[[^\]]*\])', '""', text)
        return re.sub(r"\d{4}-\d\d-\d\d[ T]\d\d:\d\d(:\d\d(\.\d+)?)?", "", text)

    # -- a session, or a job, that is older than the change -----------------------------------------------------------
    def sees(self, actor):
        return self.secret in actor.record(releases.RELEASE, self.paper).text

    def sessions(self):
        def closed(_account):
            self.owner()  # there is one, so the one before is none any more

        def written(account):
            from frappe.utils.password import update_password

            update_password(account, "Other-" + self.password)
            frappe.db.commit()

        def switched(account):
            frappe.db.sql(f"update `tab{money_seats.SEAT}` set status = 'Closed' where account = %s and status = 'Confirmed'", account)
            frappe.db.commit()

        def email(account):
            frappe.db.sql("update tabUser set email = concat('t', name) where name = %s", account)
            frappe.db.commit()

        for label, change in {"another owner was named": closed, "the password was written in the database": written, "the seat was closed in the database": switched, "the address was written in the database": email}.items():
            account = self.owner()
            actor = Actor("owner", account, self.password)
            before = self.sees(actor), self.export(actor).ok and self.secret in self.export(actor).text
            change(account)
            after = [self.sees(actor), self.secret in self.export(actor).text, self.secret in actor.http.get(BASE + self.file.file_url, timeout=60).text, actor.call("frappe.desk.query_report.run", "GET", report_name="General Ledger", filters="{}").ok]
            self.check(f"attack: a session from before: {label}", (True, [False] * 4), (before[0], after))
        # A session that did not begin with the password.
        account = self.owner()
        acting = Actor("acting")
        acting.http.cookies.set("sid", session_without_password(account, self.admin.email))
        answer = acting.call("frappe.auth.get_logged_user", "GET")
        self.check("scene: a session of the owner without the password, which opens nothing now", True, answer.json().get("message") == account or "sign in with your password" in answer.text, _raw(answer)[:120])
        self.check("attack: it reads and exports", (False, False), (self.sees(acting), self.secret in self.export(acting).text))
        # A link out of an e-mail, which somebody else may have read.
        key = frappe.get_doc("User", account)._reset_password(send_email=False).split("key=")[1].split("&")[0]
        frappe.db.commit()
        open_one = Actor("owner", account, self.password)
        link = Actor("link")
        link.call(USER + "update_password", key=key, new_password="Taken-" + self.password)
        later = Actor("taken", account, "Taken-" + self.password)
        self.check("attack: a password from the link in an e-mail: that session, a new one, and the owner's open one", (False, False, False), (self.sees(link), self.sees(later), self.sees(open_one)))

    def queued(self):
        """Real jobs, done by a real worker."""
        from egid_core.account_sessions import ORIGIN

        def queue(account, meta):
            key = "peek-" + frappe.generate_hash(length=10)
            frappe.db.commit()
            frappe.set_user(account)
            try:
                job = frappe.enqueue(SELF + "peek", queue="short", release=self.paper, key=key)
                job.meta.update(meta)
                job.save_meta()
            finally:
                frappe.set_user("Administrator")
            return key, job

        def runs(label, account, meta, before=lambda: None):
            key, job = queue(account, meta)
            before()
            self.one_job(job.id)
            got = frappe.cache.get_value(key)
            return got and got[0]

        def good(account):
            """The note as a real session with the password writes it."""
            module = identity()
            if not module:
                return {ORIGIN: account}
            frappe.set_user(account)
            with patch.object(module, "by_password", return_value=True):
                note = module.job_note(account)
            frappe.set_user("Administrator")
            return {ORIGIN: account, **note}

        owner = self.owner()
        self.check("lawful: a job that the owner queued after signing in with the password", True, runs("own", owner, good(owner)))
        self.check("attack: a job from a session without the password", False, bool(runs("link", owner, {ORIGIN: owner})))
        self.check("attack: a job whose note somebody wrote by hand", False, bool(runs("by hand", owner, {ORIGIN: owner, "egid_by_password": True})))
        forced = self.forced("seat switched to Confirmed")
        self.check("attack: a job with the note of somebody else", False, bool(runs("borrowed", forced, {**good(owner), ORIGIN: forced})))
        self.check("attack: a job of somebody with only the role", False, bool(runs("forced", forced, good(forced))))
        again = good(owner)
        self.seat(owner)
        frappe.db.commit()
        self.check("attack: a job from before the last confirmation", False, bool(runs("old", owner, again)))

        def closed():
            frappe.db.sql(f"update `tab{money_seats.SEAT}` set status = 'Closed', closing_note = 'left' where account = %s", owner)
            frappe.db.commit()

        self.check("attack: a job that waits while the owner's confirmation ends", False, bool(runs("late", owner, good(owner), closed)))
        # Two jobs in the same process, the owner's and somebody else's: nothing stays behind from one to the next.
        owner, forced = self.owner(), self.forced("role only")
        for first, last in ((owner, forced), (forced, owner)):
            keys, ids = [], []
            for account in (first, last):
                key, job = queue(account, good(account))
                keys.append(key)
                ids.append(job.id)
            self.one_job(*ids)
            self.check(f"two jobs in one process, the owner's {'first' if first == owner else 'last'}", [account == owner for account in (first, last)], [bool((frappe.cache.get_value(key) or [0])[0]) for key in keys])

    @staticmethod
    def one_job(*ids):
        """Only these jobs, in one process. Others that wait on this site stay where they are."""
        code = ("import sys,frappe\nfrom rq import Queue,SimpleWorker\nfrom rq.job import Job\nfrom frappe.utils.background_jobs import get_queue,get_redis_conn\n"
                "frappe.init(sys.argv[1], sites_path='.')\nconn=get_redis_conn()\nworker=SimpleWorker([get_queue('short')],connection=conn)\n"
                "for name in sys.argv[2:]:\n    job=Job.fetch(name,connection=conn)\n    queue=Queue(job.origin,connection=conn)\n    queue.remove(job)\n    worker.execute_job(job,queue)\n")
        import sys

        subprocess.run([sys.executable, "-c", code, frappe.local.site, *ids], cwd=frappe.utils.get_bench_path() + "/sites", capture_output=True, text=True, timeout=90)
        frappe.db.rollback()

    # -- rows from yesterday ------------------------------------------------------------------------------------------
    KEEP = (("User", "name"), ("Has Role", "parent"), ("EGID Money Seat", "account"))

    def rows_of(self, account):
        frappe.db.commit()
        rows = {doctype: frappe.db.sql(f"select * from `tab{doctype}` where `{field}` = %s", account, as_dict=True) for doctype, field in self.KEEP}
        return rows, frappe.db.sql("select * from `__Auth` where doctype = 'User' and name = %s", account, as_dict=True)

    def put_back(self, account, copy):
        """Whoever holds the database puts the account, its password, its roles and its confirmation back as they were, to the last field."""
        rows, passwords = copy
        frappe.db.rollback()
        for table, field, old in [(f"tab{doctype}", field, rows[doctype]) for doctype, field in self.KEEP] + [("__Auth", "name", passwords)]:
            frappe.db.sql(f"delete from `{table}` where `{field}` = %s", account)
            for row in old:
                frappe.db.sql(f"insert into `{table}` ({', '.join(f'`{name}`' for name in row)}) values ({', '.join(['%s'] * len(row))})", list(row.values()))
        frappe.db.commit()
        frappe.clear_cache()

    def replay(self):
        def seat_of(account):
            frappe.db.rollback()
            return frappe.db.get_value(money_seats.SEAT, {"account": account, "status": "Confirmed"})

        # The owner before. Named away on the server, then every row is put back.
        before = self.owner()
        old = self.rows_of(before)
        after = self.owner()
        if not identity():  # there, an owner ends when another one closes the confirmation
            assert Actor("owner", after, self.password).call(SEATS + "close_money_seat", name=seat_of(before), note="left").ok
        self.put_back(before, old)
        self.as_owner("the owner before, with every row put back into the database", Actor("before", before, self.password))
        self.works_again("while the old rows lie there", after)
        # An officer whose confirmation the owner closed.
        officer = self.fresh("EGID Finance Officer")
        old = self.rows_of(officer)
        assert Actor("owner", after, self.password).call(SEATS + "close_money_seat", name=seat_of(officer), note="left").ok
        self.put_back(officer, old)
        self.check("attack: an officer whose confirmation was closed, with every row put back", "Not Confirmed", Actor("officer", officer, self.password).call(SEATS + "my_money_seat", "GET").json()["message"]["status"])
        # The old password, after the owner changed it.
        old = self.rows_of(after)
        assert Actor("owner", after, self.password).call(USER + "update_password", old_password=self.password, new_password="New-" + self.password).ok
        self.put_back(after, old)
        self.as_owner("the password from before the owner changed it, with every row put back", Actor("old password", after, self.password))
        # A new password by a link from an e-mail, and then the state from before.
        owner = self.owner()
        old = self.rows_of(owner)
        key = frappe.get_doc("User", owner)._reset_password(send_email=False).split("key=")[1].split("&")[0]
        frappe.db.commit()
        Actor("link").call(USER + "update_password", key=key, new_password="Link-" + self.password)
        self.check("scene: the link set the new password", True, bool(Actor("new password", owner, "Link-" + self.password)))
        self.put_back(owner, old)
        self.as_owner("the password from before a link from an e-mail, with every row put back", Actor("old password", owner, self.password))
        # The status alone, on a confirmation that ended.
        owner = self.owner()
        name = seat_of(owner)
        whole = frappe.db.sql(f"select * from `tab{money_seats.SEAT}` where name = %s", name, as_dict=True)[0]
        self.owner()
        frappe.db.sql(f"update `tab{money_seats.SEAT}` set status = 'Confirmed'{', binding = %(binding)s, generation = 999999' if 'binding' in whole else ''} where name = %(name)s", whole)
        frappe.db.commit()
        frappe.clear_cache()
        self.as_owner("status, signature and a higher generation written by hand", Actor("before", owner, self.password))

    def damaged(self):
        """The file on the server is gone, or somebody left it half written. Nobody is the owner then, and nobody takes the owner's account either."""
        import os

        module, account = identity(), self.owner()
        if not module:
            return
        path = frappe.get_site_path(module.FILE)
        with open(path) as file:
            whole = file.read()
        for label, change in {"gone": lambda: os.remove(path), "half written": lambda: open(path, "w").write(whole[: len(whole) // 2]), "of another shape": lambda: open(path, "w").write("[]")}.items():
            try:
                change()
                actor = Actor("owner", account, self.password)
                self.check(f"attack: the file on the server is {label}: reads, exports, and the role is taken", (False, False, 403),
                           (self.sees(actor), self.secret in self.export(actor).text, self.admin.call(USER + "bulk_remove_roles", users=[account], roles=[ROLE]).status_code))
            finally:
                with open(path, "w") as file:
                    file.write(whole)
                module.forget()
        self.check("scene: the file is for the site alone", True, bool(whole))
        self.works_again("with the file back in its place", account)

    # -- what Frappe keeps for each person ------------------------------------------------------------------------------
    def kept_apart(self):
        """Menus, allowed pages and the start page are kept for each person. None of it is built in one session and used in another that is worth less, or more."""
        account = self.owner()
        start = lambda actor: actor.call("frappe.client.get_count", "GET", doctype=releases.RELEASE)
        page = lambda actor: re.findall(r"EGID Owner(?: Unconfirmed)?", actor.http.get(f"{BASE}/desk", timeout=60).text)[:1]
        for order in ("the password first", "the password last"):
            frappe.clear_cache(user=account)
            good, bare = (lambda: Actor("owner", account, self.password)), Actor("acting")
            bare.http.cookies.set("sid", session_without_password(account, self.admin.email))
            seen = {}
            for name in ("good", "bare") if order.endswith("first") else ("bare", "good"):
                actor = good() if name == "good" else bare
                seen[name] = (page(actor), start(actor).status_code, self.sees(actor))
            self.check(f"attack: a session without the password beside one with it, {order}", (([], 403, False), (["EGID Owner"], 200, True)), (seen["bare"], seen["good"]))
        actor = Actor("owner", account, self.password)
        page(actor)
        frappe.db.sql("update tabUser set email = concat('m', name) where name = %s", account)
        frappe.db.commit()
        self.check("attack: what was kept while the confirmation held brings nothing afterwards", (False, False), (self.sees(actor), self.secret in self.export(actor).text))

    # -- what the scheduler does for the owner -----------------------------------------------------------------------------
    def scheduled(self):
        """The owner's own report by e-mail. It is made by the scheduler, without any session."""
        def content(user, name):
            """In a real job, as the scheduler queues it: nobody asked for it."""
            key = "content-" + frappe.generate_hash(length=10)
            frappe.db.commit()
            job = frappe.enqueue(SELF + "scheduled_content", queue="short", name=name, key=key)
            assert not job.meta.get("egid_origin"), "somebody asked for this job"
            self.one_job(job.id)
            return frappe.cache.get_value(key) or ""

        report = "Payments " + frappe.generate_hash(length=6)
        frappe.get_doc({"doctype": "Report", "report_name": report, "ref_doctype": releases.RELEASE, "report_type": "Report Builder", "is_standard": "No",
                        "json": json.dumps({"fields": [["name", releases.RELEASE], ["receiver_name", releases.RELEASE]], "filters": [[releases.RELEASE, "name", "=", self.paper]]})}).insert(ignore_permissions=True)

        def own(user):
            doc = frappe.get_doc({"doctype": "Auto Email Report", "report": report, "report_type": "Report Builder", "user": user, "email_to": user, "format": "CSV", "frequency": "Daily", "enabled": 1, "no_of_rows": 10})
            doc.flags.ignore_permissions = doc.flags.ignore_validate = True
            frappe.set_user(user)
            try:
                doc.insert(ignore_permissions=True)
            finally:
                frappe.set_user("Administrator")
            frappe.db.commit()
            return doc.name

        try:
            forced = self.forced("seat switched to Confirmed")
            stolen = own(forced)
            account = self.owner()
            mine = own(account)
            self.check("lawful: the owner's own report is still made", True, self.secret in str(content(account, mine)))
            self.check("attack: the report of somebody with only the role", False, self.secret in str(content(forced, stolen)))
            frappe.db.sql("update tabUser set email = concat('m', name) where name = %s", account)
            frappe.db.commit()
            frappe.clear_cache()
            self.check("attack: the report of the owner whose confirmation is broken", False, self.secret in str(content(account, mine)))
            module = identity()
            if module:
                since = now_datetime()
                module.forget()
                module.daily()
                frappe.db.commit()
                titles = frappe.get_all("Notification Log", {"for_user": account, "document_name": account, "creation": [">=", since]}, pluck="subject") or frappe.get_all("Notification Log", {"for_user": account, "document_name": account, "creation": [">=", since]}, pluck="title")
                self.check("it does not stop in silence: the owner and the administrators are told, with the number of reports", (True, True), (bool(titles) and "1" in str(titles[0]), bool(frappe.db.count("Notification Log", {"for_user": self.admin.email, "document_name": account, "creation": [">=", since]}))), titles[:1])
        finally:
            frappe.db.rollback()
            frappe.db.delete("Auto Email Report", {"report": report})
            frappe.db.delete("Report", {"name": report})
            frappe.db.commit()

    # -- the owner's own session -----------------------------------------------------------------------------------------
    def named_person(self):
        """The owner's rights work in the owner's own session only, and leave nothing behind for the next one."""
        account, kind, name = self.owner(), releases.RELEASE, self.paper
        owner = Actor("owner", account, self.password)
        people = {"System Manager": self.admin, "Finance Officer": Actor("finance", self.fresh("EGID Finance Officer"), self.password), "no role": Actor("plain", self.fresh("Employee"), self.password)}
        before, entry = self.what_the_owner_sees(owner), frappe.get_all("GL Entry", pluck="name", order_by="creation desc", limit=1)[0]
        run, documents, company = "frappe.desk.query_report.run", "Permitted Documents For User", frappe.get_all("Company", pluck="name", limit=1)[0]
        _name, begins, ends = self.this_year()
        year, asked = {"company": company, "from_date": begins, "to_date": ends}, lambda **more: json.dumps({"user": account, **more})
        # What the page is, how it is asked, and what stands in the answer only with the owner's rights.
        named = {
            "report 1": (lambda a: a.call(run, "GET", report_name=documents, filters=asked(doctype=kind, show_permissions=1)), name),
            "report 1, as a file": (lambda a: a.call("frappe.desk.query_report.export_query", "GET", report_name=documents, filters=asked(doctype=kind), file_format_type="CSV"), name),
            "report 1, another kind": (lambda a: a.call(run, "GET", report_name=documents, filters=asked(doctype="GL Entry")), entry),
            "search 1": (lambda a: a.call("frappe.core.report.permitted_documents_for_user.permitted_documents_for_user.query_doctypes", "GET", doctype="DocType", txt="EGID", searchfield="name", start=0, page_len=500, filters=asked()), f'"{kind}"'),
            "report 2": (lambda a: a.call(run, "GET", report_name="User Doctype Permissions", filters=asked()), f'"{kind}"'),
            "list 1": (lambda a: a.record(kind, params={"user": account, "filters": json.dumps([["name", "=", name]])}), name),
            "list 2": (lambda a: a.call("frappe.desk.reportview.get", "GET", doctype=kind, user=account, fields=json.dumps(["`tabEGID Payment Release`.`name`"]), filters=json.dumps([["name", "=", name]])), name),
            "report 3": (lambda a: a.call(run, "GET", report_name="General Ledger", user=account, filters=json.dumps(year)), '"result":['),
            "page 1": (lambda a: a.http.post(f"{BASE}/api/method/run_doc_method", timeout=60, json=dict(method="debug", docs=json.dumps({"doctype": "Permission Inspector", "name": "Permission Inspector", "ref_doctype": kind, "docname": name, "user": account, "permission_type": "read"}))), "has_permission: True"),
        }
        got = lambda label, person: (lambda answer: (bool(answer.ok and named[label][1] in answer.text), f"{answer.status_code} {answer.text[:150]}"))(named[label][0](person))
        for label in named:
            for who, person in people.items():
                found, said = got(label, person)
                if found and label in ("list 1", "list 2", "report 3"):
                    found = not self.has_the_right_already(person, "GL Entry" if label == "report 3" else kind)  # the person's own right, and not the owner's
                self.check(f"attack: {label}, the owner named by {who}", False, found, said)
        for who, person in {**{label: actor.email for label, actor in people.items()}, "Administrator": "Administrator"}.items():
            self.check(f"attack: a job of {who} that names the owner", [], self.told_in_a_job(person, account))
        self.check("the questions mean something: the owner's own job gets every answer", 6, len(self.told_in_a_job(account, account, by_password=True)))
        self.check("lawful: afterwards the owner sees all that was there before", before, self.what_the_owner_sees(owner))
        self.check("what was kept for the owner is kept for nobody else", [False] * 4, [got(label, people["no role"])[0] for label in list(named)[:3]] + [self.has_the_right_already(people["no role"], kind)])

    def has_the_right_already(self, person, kind):
        return person.record(kind).ok

    def told_in_a_job(self, person, owner, by_password=False):
        from egid_core.account_sessions import ORIGIN

        key = "about-" + frappe.generate_hash(length=10)
        frappe.db.commit()
        frappe.set_user(person)
        try:
            job = frappe.enqueue(SELF + "ask_about", queue="short", owner=owner, release=self.paper, key=key)
            note = {}
            if by_password and identity():
                with patch.object(identity(), "by_password", return_value=True):
                    note = identity().job_note(person)
            job.meta.update({ORIGIN: person, **note})
            job.save_meta()
        finally:
            frappe.set_user("Administrator")
        self.one_job(job.id)
        return frappe.cache.get_value(key)

    def what_the_owner_sees(self, owner):
        info = owner.call("frappe.desk.desktop.get_desktop_page", page=json.dumps({"name": "Home", "title": "Home"})).status_code
        allowed = owner.call("frappe.utils.user.get_user_info", "GET").status_code
        reports = sorted(frappe.db.sql_list("select name from tabReport where ref_doctype = %s", releases.RELEASE))
        return [info, allowed, reports, self.sees(owner), owner.record("GL Entry").status_code, owner.call("frappe.desk.query_report.get_script", report_name="General Ledger").status_code]

    # -- notices ----------------------------------------------------------------------------------------------------
    def told(self):
        owner, forced = self.owner(), self.forced("seat switched to Confirmed")
        now = frappe.db.get_single_value("System Settings", "enable_scheduler")
        frappe.db.set_single_value("System Settings", "enable_scheduler", 1)
        frappe.db.commit()
        frappe.clear_cache()
        since = now_datetime()
        answer = self.admin.record("System Settings", "System Settings", "PUT", json={"enable_scheduler": 0, "language": frappe.db.get_single_value("System Settings", "language") or "en", "time_zone": frappe.db.get_single_value("System Settings", "time_zone") or "Africa/Cairo"})
        frappe.db.rollback()
        got = [bool(frappe.db.count("Notification Log", {"for_user": name, "creation": [">=", since]})) for name in (owner, forced)]
        frappe.db.set_single_value("System Settings", "enable_scheduler", now)
        frappe.db.commit()
        self.check("a notice for the owner reaches the owner, and nobody who only holds the role", [True, False], got, answer.status_code)

    # -- how the owner signs in -------------------------------------------------------------------------------------
    def sign_in(self):
        admin, self.target = self.admin, self.owner()
        put = lambda **values: lambda o: self.admin.record("User", o, "PUT", json=values)
        self.attack("the address for links and codes", put(email=f"taken-{frappe.generate_hash(length=6)}@egid.test"))
        self.attack("the address, with client.set_value", lambda o: self.admin.call("frappe.client.set_value", doctype="User", name=o, fieldname="email", value=f"taken-{frappe.generate_hash(length=6)}@egid.test"))
        self.attack("the mobile that receives codes", put(mobile_no="010" + str(frappe.utils.random_string(1) and int(frappe.generate_hash(length=7), 16))[:8].rjust(8, "1")))
        self.attack("the telephone that receives codes", put(phone="01000000001"))
        self.attack("the name for signing in", put(username="taken" + frappe.generate_hash(length=6)))
        self.attack("a link for a new password, written by hand", put(reset_password_key=frappe.utils.sha256_hash("known")))
        self.attack("an account of another sign-in service", put(social_logins=[{"provider": "google", "userid": "taken" + frappe.generate_hash(length=6)}]))
        self.attack("the same as a row", lambda o: self.admin.call("frappe.client.insert", doc=json.dumps({"doctype": "User Social Login", "parent": o, "parenttype": "User", "parentfield": "social_logins", "provider": "google", "userid": "t" + frappe.generate_hash(length=6)})))
        with self.two_step():
            self.attack("the second step taken away by Frappe's button", lambda o: self.admin.call("frappe.twofactor.reset_otp_secret", user=o))
            self.attack("the second step taken away by EGID's button", lambda o: self.admin.call("egid_core.api.v1.account_security.reset_staff_authenticator", account=o, reason="lost"))
            from frappe.twofactor import get_otpsecret_for_

            def aimed(label, way):  # Frappe answers 404 or an error to everybody: it looks for the record that this line belongs to, and there is none
                get_otpsecret_for_(self.target)  # there, also when the attack before took it away
                frappe.db.commit()
                name = frappe.db.get_value("DefaultValue", {"defkey": self.target + "_otpsecret"})
                self.attack(label, lambda _owner: way(name), rules=None)
            aimed("the second step written in the defaults", lambda name: admin.record("DefaultValue", name, "PUT", json={"defvalue": "x"}))
            aimed("the same, second version of the API", lambda name: self.v2("DefaultValue", name, json={"defvalue": "x"}))
            aimed("the second step deleted from the defaults", lambda name: admin.record("DefaultValue", name, "DELETE"))
            aimed("the same with client.delete", lambda name: admin.call("frappe.client.delete", doctype="DefaultValue", name=name))
        self.works("after all of these")

    def spelled(self):
        """MariaDB takes PAY-1@EGID.TEST, páy-1@egid.test and "pay-1@egid.test " for the same name. A guard that compares letter by letter does not."""
        admin, self.target, other = self.admin, self.owner(), self.profile("Employee")
        for how, name in {"in capitals": str.upper, "with an accent": lambda o: o.replace("a", "\u00e1", 1), "with a space behind it": lambda o: o + " "}.items():
            self.attack(f"a role in conflict as a row, the account {how}", lambda o, name=name: admin.record("Has Role", verb="POST", json={"parent": name(o), "parenttype": "User", "parentfield": "roles", "role": "EGID Finance Officer"}), rules=RULES | {"HTTP 403"})
            self.attack(f"the same with client.insert, the account {how}", lambda o, name=name: admin.call("frappe.client.insert", doc=json.dumps({"doctype": "Has Role", "parent": name(o), "parenttype": "User", "parentfield": "roles", "role": "System Manager"})))
            self.attack(f"a profile without the role as a row, the account {how}", lambda o, name=name: admin.call("frappe.client.insert", doc=json.dumps({"doctype": "User Role Profile", "parent": name(o), "parenttype": "User", "parentfield": "role_profiles", "role_profile": other})))
            self.attack(f"another sign-in service as a row, the account {how}", lambda o, name=name: admin.call("frappe.client.insert", doc=json.dumps({"doctype": "User Social Login", "parent": name(o), "parenttype": "User", "parentfield": "social_logins", "provider": "google", "userid": "t" + frappe.generate_hash(length=6)})))
            self.attack(f"a role in conflict in bulk, the account {how}", lambda o, name=name: admin.call("frappe.core.doctype.user.user.bulk_add_roles", users=[name(o)], roles=["System Manager"]))
            self.attack(f"account stopped, the account {how}", lambda o, name=name: admin.call("frappe.client.set_value", doctype="User", name=name(o), fieldname="enabled", value=0))
            self.attack(f"account deleted, the account {how}", lambda o, name=name: admin.call("frappe.client.delete", doctype="User", name=name(o)))
            self.attack(f"account renamed, the account {how}", lambda o, name=name: admin.call("frappe.client.rename_doc", doctype="User", old_name=name(o), new_name=f"moved-{frappe.generate_hash(length=8)}@egid.test"))
            with self.two_step():
                self.attack(f"the second step taken away by Frappe's button, the account {how}", lambda o, name=name: admin.call("frappe.twofactor.reset_otp_secret", user=name(o)))
                self.attack(f"the second step taken away by EGID's button, the account {how}", lambda o, name=name: admin.call("egid_core.api.v1.account_security.reset_staff_authenticator", account=name(o), reason="lost"))
            answer = admin.call("frappe.core.doctype.user.user.impersonate", user=name(self.target), reason="help")
            self.check(f"attack: somebody acts as the owner, the account {how}", admin.email, frappe.parse_json(admin.call("frappe.auth.get_logged_user", "GET").text).get("message"), str(answer.status_code))
        self.works("after all of these")

    def two_step(self):
        """The target has an authenticator. The switch of the site is set for these checks only."""
        from contextlib import contextmanager

        from frappe.twofactor import get_otpsecret_for_

        @contextmanager
        def on():
            before = {field: frappe.db.get_single_value("System Settings", field) for field in ("enable_two_factor_auth", "two_factor_method")}
            get_otpsecret_for_(self.target)
            frappe.db.set_single_value("System Settings", {"enable_two_factor_auth": 1, "two_factor_method": "OTP App"})
            frappe.db.commit()
            frappe.clear_cache()
            try:
                yield
            finally:
                frappe.db.rollback()
                frappe.db.set_single_value("System Settings", before)
                frappe.db.commit()
                frappe.clear_cache()
        return on()

    def ways(self):
        """The administrator opens another door, or sends codes and links another way. An owner exists, so each is refused and nothing is stored."""
        key, admin = frappe.generate_hash(length=6), self.admin
        self.owner()
        found = {"language": frappe.db.get_single_value("System Settings", "language") or "en", "time_zone": frappe.db.get_single_value("System Settings", "time_zone") or "Africa/Cairo"}

        def attack(label, before, change, stored):
            for doctype, values in before.items():
                frappe.db.set_single_value(doctype, values)
            frappe.db.commit()
            frappe.clear_cache()
            since = now_datetime()
            answer = change()
            frappe.db.rollback()
            rows = frappe.get_all(LOG, {"action": "Refused", "creation": [">=", since], "rule": ["in", ["sign_in_kept", "site_code"]]}, limit=1)
            self.check(f"attack: {label}", (403, False, True), (answer.status_code, bool(stored()), bool(rows)), _raw(answer)[:160])

        single = lambda doctype, field: frappe.db.get_single_value(doctype, field)
        kept = {(doctype, field): single(doctype, field) for doctype, fields in {"System Settings": ("enable_two_factor_auth", "two_factor_method", "login_with_email_link", "deny_multiple_sessions", "enable_password_policy", "minimum_password_score", "allow_consecutive_login_attempts"),
                "SMS Settings": ("sms_gateway_url", "message_parameter", "receiver_parameter")}.items() for field in fields}
        mail = _mail(key)
        try:
            system = lambda **values: lambda: admin.record("System Settings", "System Settings", "PUT", json={**found, **values})
            for label, field, good, bad in (("the second step is switched off", "enable_two_factor_auth", 1, 0), ("sign-in by a link in an e-mail", "login_with_email_link", 0, 1), ("many sessions of one account", "deny_multiple_sessions", 1, 0),
                                            ("short passwords", "enable_password_policy", 1, 0), ("no end to guessing", "allow_consecutive_login_attempts", 5, 0)):
                attack(label, {"System Settings": {field: good, "two_factor_method": "OTP App"}}, system(**{field: bad}), lambda field=field, bad=bad: str(single("System Settings", field) or 0) == str(bad))
            attack("the second step is switched off by EGID's button", {"System Settings": {"enable_two_factor_auth": 1}}, lambda: admin.call("egid_core.api.v1.account_security.set_two_step", enabled=0), lambda: not single("System Settings", "enable_two_factor_auth"))
            attack("codes by SMS instead of the authenticator", {"System Settings": {"enable_two_factor_auth": 1, "two_factor_method": "OTP App"}}, system(two_factor_method="Email"), lambda: single("System Settings", "two_factor_method") != "OTP App")
            frappe.db.set_single_value("System Settings", {"enable_two_factor_auth": 0})
            frappe.db.set_value("Role", ROLE, "two_factor_auth", 1)
            attack("the second step is taken from the role of the owner", {}, lambda: admin.record("Role", ROLE, "PUT", json={"two_factor_auth": 0}), lambda: not frappe.db.get_value("Role", ROLE, "two_factor_auth"))
            attack("another gateway for codes by phone", {"SMS Settings": {"sms_gateway_url": "https://first.example.test", "message_parameter": "m", "receiver_parameter": "r"}},
                   lambda: admin.record("SMS Settings", "SMS Settings", "PUT", json={"sms_gateway_url": f"https://{key}.example.test"}), lambda: key in str(single("SMS Settings", "sms_gateway_url")))
            attack("the mail of the site goes over another server", {}, lambda: admin.record("Email Account", mail, "PUT", json={"smtp_server": f"{key}.example.test"}), lambda: key in str(frappe.db.get_value("Email Account", mail, "smtp_server")))
            attack("a second way for outgoing mail", {}, lambda: admin.record("Email Account", verb="POST", json={"email_account_name": "S" + key, "email_id": f"s{key}@egid.test", "enable_outgoing": 1, "default_outgoing": 1, "smtp_server": "x.example.test", "auth_method": "Basic", "password": "x"}),
                   lambda: frappe.db.exists("Email Account", "S" + key))
            attack("sign-in through another service", {}, lambda: admin.record("Social Login Key", verb="POST", json={"provider_name": "S" + key, "social_login_provider": "Custom", "enable_social_login": 1, "client_id": "x", "client_secret": "x", "base_url": "https://id.example.test",
                   "authorize_url": "/a", "access_token_url": "/t", "redirect_url": "/r", "api_endpoint": "/me", "custom_base_url": 1, "user_id_property": "email", "auth_url_data": "{}"}), lambda: frappe.db.exists("Social Login Key", {"provider_name": "S" + key}))
            attack("sign-in through a directory server", {}, lambda: admin.record("LDAP Settings", "LDAP Settings", "PUT", json={"enabled": 1, "ldap_server_url": "ldap://x.example.test", "base_dn": "x", "password": "x", "ldap_directory_server": "OpenLDAP",
                   "ldap_search_path_user": "ou=x", "ldap_search_path_group": "ou=x", "ldap_search_string": "(uid={0})", "ldap_email_field": "mail", "ldap_username_field": "uid", "ldap_first_name_field": "cn", "default_user_type": "System User"}), lambda: single("LDAP Settings", "enabled"))
            frappe.db.set_single_value("System Settings", {"enable_password_policy": 0})
            frappe.db.commit()
            frappe.clear_cache()
            answer = system(enable_password_policy=1)()
            self.check("lawful: the administrator makes it stricter", 200, answer.status_code, _raw(answer)[:160])
        finally:
            frappe.db.rollback()
            frappe.db.delete("Email Account", {"name": ["in", [mail, "S" + key]]})
            frappe.db.set_value("Role", ROLE, "two_factor_auth", 0)
            for (doctype, field), value in kept.items():
                frappe.db.set_single_value(doctype, field, value)
            frappe.db.commit()
            frappe.clear_cache()

    # -- the owner looks after the own account -------------------------------------------------------------------------
    def own(self):
        account = self.owner()
        owner, other = Actor("owner", account, self.password), Actor("owner", account, self.password)
        address = f"new-{frappe.generate_hash(length=6)}@egid.test"
        put = lambda **values: owner.record("User", account, "PUT", json=values)
        number = "01099" + str(int(frappe.generate_hash(length=8), 16))[:6].rjust(6, "1")
        self.check("the open session alone does not change the mobile", (403, False), (put(mobile_no=number).status_code, frappe.db.get_value("User", account, "mobile_no") == number))
        self.check("a wrong password proves nothing", (403, 403), (owner.call(SEATS + "enter_password_again", password="wrong").status_code, put(mobile_no=number).status_code))
        since = now_datetime()
        self.check("lawful: the password again", 200, owner.call(SEATS + "enter_password_again", password=self.password).status_code)
        self.check("another address is another account, also for the owner: only from the server", (403, account), (put(email=address).status_code, frappe.db.get_value("User", account, "email")))
        answer = put(mobile_no=number)
        frappe.db.rollback()
        self.check("lawful: the owner changes the mobile", (200, number), (answer.status_code, frappe.db.get_value("User", account, "mobile_no")), _raw(answer)[:160])
        self.check("every session from before is over", (False, False), (self.sees(owner), self.sees(other)))
        rows = frappe.get_all(LOG, {"record_type": "User", "record_name": account, "action": "State changed", "creation": [">=", since]}, ["user", "changes"])
        self.check("it is on record, by whom, and without the whole number", (True, False), (any(row.user == account and '"mobile_no"' in row.changes for row in rows), any(number in row.changes or address in row.changes for row in rows)))
        frappe.db.commit()
        self.works_again("after the change of the mobile", account)
        owner = Actor("owner", account, self.password)
        self.check("lawful: a new password with the old one", 200, owner.call(USER + "update_password", old_password=self.password, new_password="Next-" + self.password).status_code)
        self.check("the other session is over, and nothing secret is on record", (False, False), (self.sees(other), any("Next-" in str(row.changes) for row in frappe.get_all(LOG, {"record_name": account}, ["changes"]))))
        password, self.password = self.password, "Next-" + self.password
        frappe.db.commit()
        try:
            self.works_again("after the change of password", account)
            self.target = account
            with self.two_step():
                frappe.db.set_value("Role", ROLE, "two_factor_auth", 0)
                self.second_step(account)
        finally:
            self.password = password

    def second_step(self, account):
        """Codes for a lost telephone. The sign-in here is without the second step, because the role is not yet asked for one."""
        owner = Actor("owner", account, self.password)
        frappe.db.set_value("Role", ROLE, "two_factor_auth", 1)
        frappe.db.commit()
        try:
            codes = lambda: owner.call("egid_core.api.v1.account_security.create_recovery_codes")
            self.check("the open session alone gets no new recovery codes", 403, codes().status_code)
            owner.call(SEATS + "enter_password_again", password=self.password)
            answer = codes()
            self.check("lawful: the owner gets them after the password", (200, 8), (answer.status_code, len((answer.json().get("message") or {}).get("codes") or []) if answer.ok else 0), _raw(answer)[:160])
        finally:
            frappe.db.set_value("Role", ROLE, "two_factor_auth", 0)
            frappe.db.commit()

    def works_again(self, label, account):
        actor, release = Actor("owner", account, self.password), self.waiting()
        actor.call(DECIDE, name=release, decision="Approved", note="checked")
        frappe.db.rollback()
        self.check(f"lawful: the owner reads and approves, {label}", (True, "Approved"), (self.sees(actor), frappe.db.get_value(releases.RELEASE, release, "status")))

    # -- something is handed to the owner by somebody else -------------------------------------------------------------
    ASK = ("read", "write", "delete", "share")

    def handed(self):
        """A task, a share and a standard notice, made in the session of another person. First: it reaches the owner, who can open it. Then, apart from that:
        nobody has more afterwards than before, neither the sender nor anybody else."""
        self.now_owner = Actor("owner", self.owner(), self.password)
        finance = self.fresh("EGID Finance Officer")
        money_seats.store(finance, "Confirmed", decided_by="test")
        frappe.db.commit()
        self.near = {"finance": Actor("finance", finance, self.password), "the employee": Actor("plain", self.fresh("Employee"), self.password), "the role alone": Actor("forced", self.forced("seat switched to Confirmed"), self.password),
                       "the administrator": self.admin}
        self.a_task()
        self.a_share()
        self.a_notice()

    def rights(self, *records):
        """What each person may do with each record, by Frappe's own answer to that person, and whether it really opens. Then: may they decide a payment?"""
        got, release = {}, self.waiting()
        for label, actor in self.near.items():
            for kind, name in records:
                got[label, name] = [bool((actor.call("frappe.client.has_permission", "GET", doctype=kind, docname=name, perm_type=right).json().get("message") or {}).get("has_permission")) for right in self.ASK] + [actor.record(kind, name).ok]
            actor.call(DECIDE, name=release, decision="Approved", note="handed over")
            frappe.db.rollback()
            got[label, "decides"] = frappe.db.get_value(releases.RELEASE, release, "status") == "Approved"
        return got

    def all_given(self):
        """Every right that stands in a row: shares, limits, rights of a role, the role of the owner. By name, because a new site has rows whose time lies ahead: it was installed in another time zone."""
        frappe.db.rollback()
        return {(kind, name): who for kind, field, more in (("DocShare", "user", {}), ("Document Share Key", "reference_docname", {}), ("User Permission", "user", {}), ("Custom DocPerm", "role", {}), ("Has Role", "parent", {"parenttype": "User", "role": ROLE}))
                for name, who in frappe.get_all(kind, more, ["name", field], as_list=True, limit=0)}

    def new_rights(self, before):
        return sorted((kind, who) for (kind, name), who in self.all_given().items() if (kind, name) not in before)

    def a_note(self, who="the employee", **more):
        answer = self.near[who].record("Note", verb="POST", json={"title": "handed " + frappe.generate_hash(length=8), "content": "please look", **more})
        frappe.db.rollback()
        return answer.json()["data"]["name"]

    def a_task(self):
        kind, name, owner, note = releases.RELEASE, self.paper, self.now_owner, self.a_note()
        assign = lambda who, to, kind, name: self.near[who].call("frappe.desk.form.assign_to.add", doctype=kind, name=name, assign_to=json.dumps([to]), description="please look")
        tasks = lambda to, name: frappe.db.rollback() or frappe.get_all("ToDo", {"allocated_to": to, "reference_name": name, "status": "Open"}, pluck="name")
        before, given = self.rights((kind, name), ("Note", note)), self.all_given()
        for label, who, record in (("a payment, from finance", "finance", (kind, name)), ("a note, from an employee", "the employee", ("Note", note))):
            answer = assign(who, owner.email, *record)
            found = tasks(owner.email, record[1])
            self.check(f"handed: a task about {label}, reaches the owner, who opens the task and the record", (200, 1, True, True),
                       (answer.status_code, len(found), bool(found) and owner.record("ToDo", found[0]).ok, owner.record(*record).ok), "" if answer.ok else _raw(answer)[:200])
            self.check(f"handed: whether {label}, was shared is said as it is", record[0] == "Note", "Shared with the following Users" in _raw(answer), _raw(answer)[:200])
        after, new = self.rights((kind, name), ("Note", note)), self.new_rights(given)
        self.check("handed: after the tasks nobody else reads, changes, shares or decides more than before", before, after)
        self.check("handed: the only new right is the owner's, to read that one note", [("DocShare", owner.email)], new)
        self.check("handed: and it is a right to read only", [[1, 0, 0, 0]], [[row.read, row.write, row.share, row.submit] for row in frappe.get_all("DocShare", {"share_name": note}, "*")])
        forced, plain = self.near["the role alone"].email, self.near["the employee"].email
        for label, who, to in (("an employee hands over a payment that they cannot read", "the employee", owner.email), ("finance hands a payment to somebody with only the role", "finance", forced), ("finance hands a payment to an employee", "finance", plain)):
            done = len(tasks(to, name))
            answer = assign(who, to, kind, name)
            self.check(f"attack: {label}", (403, done), (answer.status_code, len(tasks(to, name))), _raw(answer)[:140])
        self.check("handed: the refused tasks opened nothing either", before, self.rights((kind, name), ("Note", note)))
        frappe.db.set_single_value("System Settings", "disable_document_sharing", 1)
        frappe.db.commit()
        frappe.clear_cache()
        try:
            frappe.db.delete("ToDo", {"allocated_to": owner.email, "reference_name": name})
            frappe.db.commit()
            answer = assign("finance", owner.email, kind, name)
            self.check("handed: a task about a payment reaches the owner also where nothing may be shared", (200, 1), (answer.status_code, len(tasks(owner.email, name))), _raw(answer)[:200])
            another = self.a_note()
            answer = assign("the employee", owner.email, "Note", another)
            self.check("handed: there a task about what the owner does not read is still refused", (417, 0), (answer.status_code, len(tasks(owner.email, another))), _raw(answer)[:200])
        finally:
            frappe.db.rollback()
            frappe.db.set_single_value("System Settings", "disable_document_sharing", 0)
            frappe.db.commit()
            frappe.clear_cache()

    def a_share(self):
        kind, name, owner, note = releases.RELEASE, self.paper, self.now_owner, self.a_note()
        share = lambda who, to, kind, name, **more: self.near[who].call("frappe.share.add", doctype=kind, name=name, user=to, read=1, **more)
        before, given = self.rights((kind, name), ("Note", note)), self.all_given()
        self.check("handed: before the share the owner does not open the note", False, owner.record("Note", note).ok)
        answer = share("the employee", owner.email, "Note", note)
        self.check("handed: a shared note reaches the owner, who opens it", (200, True), (answer.status_code, owner.record("Note", note).ok), "" if answer.ok else _raw(answer)[:200])
        self.check("handed: after the share nobody else reads, changes, shares or decides more than before", before, self.rights((kind, name), ("Note", note)))
        self.check("handed: the only new right is the owner's", [("DocShare", owner.email)], self.new_rights(given))
        for who in ("finance", "the administrator"):
            for to in (owner.email, self.near["the role alone"].email, self.near["the employee"].email):
                answer = share(who, to, kind, name, write=1, share=1)
                frappe.db.rollback()
                self.check(f"attack: {who} shares a payment", (False, 0), (answer.ok, frappe.db.count("DocShare", {"share_name": name})), _raw(answer)[:120])
        self.check("handed: the refused shares opened nothing, and the owner reads the payment as before", (before, True), (self.rights((kind, name), ("Note", note)), self.sees(owner)))

    def a_notice(self):
        """A rule of Frappe's own for notices to everybody with a role. Whoever holds the server put it there."""
        rule = "Handed " + frappe.generate_hash(length=8)
        frappe.get_doc({"doctype": "Notification", "name": rule, "subject": rule + " {{ doc.title }}", "document_type": "Note", "event": "New", "channel": "System Notification", "enabled": 1, "message": "look",
                        "recipients": [{"receiver_by_role": ROLE}]}).insert(ignore_permissions=True)
        frappe.db.commit()
        frappe.clear_cache()
        owner = self.now_owner
        try:
            known, (kind, name) = self.numbers(), (releases.RELEASE, self.paper)
            note = self.a_note("the administrator", public=1)  # only an administrator writes a note for everybody
            self.one_job(*sorted(self.numbers() - known))
            told = {row.for_user: row.name for row in frappe.get_all("Notification Log", {"title": ["like", rule + "%"]}, ["name", "for_user"])}
            self.check("handed: a standard notice reaches the owner and nobody who only holds the role", [owner.email], list(told))
            log = told.get(owner.email)
            self.check("handed: the owner opens the notice and what it is about", (True, True), (bool(log) and owner.record("Notification Log", log).ok, owner.record("Note", note).ok))
            others = {who: [actor.record("Notification Log", log).ok, actor.record("Notification Log", log, "PUT", json={"read": 1}).ok, actor.record("Notification Log", log, "DELETE").ok] for who, actor in self.near.items() if who != "the administrator"} if log else None
            self.check("handed: nobody else reads, changes or deletes the owner's notice", {who: [False] * 3 for who in self.near if who != "the administrator"}, others)
            before = self.rights((kind, name), ("Note", note))
            self.a_note("the administrator", public=1)  # only an administrator writes a note for everybody
            self.check("handed: a second notice gives nobody more", before, self.rights((kind, name), ("Note", note)))
        finally:
            frappe.db.rollback()
            frappe.delete_doc("Notification", rule, force=True, ignore_permissions=True)
            frappe.db.commit()

    @staticmethod
    def numbers():
        from frappe.utils.background_jobs import get_queues

        return {number for queue in get_queues() for number in queue.get_job_ids()}



def _mail(key):
    """The outgoing mail of the site, as it stands on a working site."""
    doc = frappe.get_doc({"doctype": "Email Account", "name": "M" + key, "email_account_name": "M" + key, "email_id": f"m{key}@egid.test", "enable_outgoing": 1, "default_outgoing": 1, "smtp_server": "first.example.test", "auth_method": "Basic", "no_smtp_authentication": 1})
    doc.db_insert()
    frappe.db.commit()
    return doc.name


def run(part=None):
    if not (frappe.conf.allow_tests or frappe.conf.developer_mode):
        frappe.throw("Attacks run on disposable test sites only.")
    frappe.local.conf.throttle_user_limit = 100000  # synthetic accounts, in this process only
    suite = OwnerIdentity()
    suite.prepare()
    for name in [part] if part else PARTS:
        getattr(suite, name)()
    print(f"identity checks {suite.count} failed {len(suite.open)}")
    if suite.open:
        raise SystemExit("Open ways: " + ", ".join(suite.open))
    return "PASS"
