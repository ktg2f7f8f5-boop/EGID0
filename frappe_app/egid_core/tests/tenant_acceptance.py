"""Isolation T01-T15 and T15-06, ended sessions, API keys and the request limit S01-S13, client role V01, two companies C01, sign-in L01 and a whole sale D01, over real HTTP sessions, on a disposable site only.

Run with: bench --site <site> execute egid_core.tests.tenant_acceptance.run
Each case signs in as real accounts, and compares the database before and after every refused write.
"""
import base64
import json
import os
import secrets
import threading
import time

import frappe
import requests
from frappe.realtime import get_socketio_secret
from frappe.utils import cint

from egid_core import owner_identity
from egid_core.bot_shield import REQUESTS_PER_MINUTE
from egid_core.install import EGID_ROLES
from egid_core.tests.diagnostics import note
from egid_core.tests.owners import approved, seated

BASE = os.environ.get("EGID_ACCEPTANCE_URL", "http://127.0.0.1:8000")
SECRET = "SYNTHETIC-PRIVATE-B"
ACTORS = {
    "org_a": ("EGID Client", "Website User"), "org_b": ("EGID Client", "Website User"),
    "finance": ("EGID Finance Officer", "System User"), "owner": ("EGID Owner", "System User"),
    "expert": ("EGID Expert", "System User"), "verifier": ("EGID Verification Officer", "System User"),
    "manager": ("EGID Project Manager", "System User"), "company": ("EGID Company", "Website User"),
}
OUTSIDERS = ("org_a", "company", "guest")
# Portal accounts; every other role signs in to the desk.
PORTAL_ROLES = ("EGID Client", "EGID Company")


class Actor:
    def __init__(self, name, email=None, password=None):
        self.name, self.email = name, email
        self.http = requests.Session()
        self.http.trust_env = False
        self.http.headers.update({"Host": frappe.local.site, "Accept": "application/json"})
        if email:
            answer = self.http.post(f"{BASE}/api/method/login", data={"usr": email, "pwd": password}, timeout=30)
            assert answer.status_code == 200, f"{name} could not sign in: {answer.status_code}"
            token = self.call("egid_core.api.v1.bootstrap.get_context", verb="GET").json()["message"]["csrf_token"]
            self.http.headers["X-Frappe-CSRF-Token"] = token or ""

    def call(self, method, verb="POST", **args):
        payload = {"params": args} if verb == "GET" else {"json": args}
        return self.http.request(verb, f"{BASE}/api/method/{method}", timeout=60, **payload)

    def record(self, doctype, name="", verb="GET", **options):
        return self.http.request(verb, f"{BASE}/api/resource/{doctype}/{name}".rstrip("/"), timeout=60, **options)


class Acceptance:
    def __init__(self):
        self.results, self.case = {}, None

    def check(self, label, passed, detail=""):
        self.results.setdefault(self.case, []).append({"check": label, "passed": bool(passed)})
        if not passed:
            note(label, case=self.case, detail=str(detail))

    def s13(self):
        """Too many requests is a refusal of its own. It says 429 and when to come back, and it never stands in for the refusal of a key."""
        def wrong():
            program = Actor("wrong key")
            program.http.headers["Authorization"] = "token " + ":".join(secrets.token_hex(8) for _part in range(2))
            return program.call("frappe.auth.get_logged_user", "GET")

        limit = max((cint(frappe.conf.get("egid_requests_per_minute")) or REQUESTS_PER_MINUTE) // 2, 1)
        first = wrong()
        self.check("below the limit a wrong key is refused for what it is", first.status_code == 401 and "Retry-After" not in first.headers, first.status_code)
        visitor, answers = Actor("visitor"), []
        while len(answers) <= limit and 429 not in answers:
            last = visitor.http.get(BASE + "/api/method/ping", timeout=60)
            answers.append(last.status_code)
        self.check("a visitor is served up to the limit and then gets 429", answers[-1] == 429 and set(answers[:-1]) == {200} and len(answers) == limit, (len(answers), limit, answers[-1]))
        self.check("the answer says how many seconds to wait", 1 <= int(last.headers.get("Retry-After") or 0) <= 60, last.headers.get("Retry-After"))
        self.check("above the limit a wrong key gets 429, which proves nothing about the key", wrong().status_code == 429)
        self.works("a signed-in person at the same address goes on", self.actors["org_a"])
        self.fresh_minute()
        self.check("in a fresh minute the same refusal is 401 again", wrong().status_code == 401)

    @staticmethod
    def fresh_minute():
        """All cases come from one address, and a refused key counts as a visitor. A quick machine passes the shield's limit for visitors, which has its own test."""
        frappe.cache.delete_keys("egid:shield:ip:")

    # -- synthetic records ------------------------------------------------------------------
    def prepare(self):
        from frappe.utils.password import update_password

        from egid_core.api.v1 import requests as service_requests

        tag, password = frappe.generate_hash(length=8), secrets.token_hex(24)
        self.users = {}
        for key, (role, user_type) in ACTORS.items():
            email = f"tenant-{key.replace('_', '-')}-{tag}@example.test"
            frappe.get_doc({"doctype": "User", "email": email, "first_name": f"Synthetic {key}", "user_type": user_type,
                            "send_welcome_email": 0, "roles": [{"role": role}]}).insert(ignore_permissions=True)
            update_password(email, password)
            self.seat(email)
            self.users[key] = email
        self.requests = {}
        for key in ("org_a", "org_b"):
            frappe.set_user(self.users[key])
            self.requests[key] = service_requests.create_service_request(
                request_type="Service Request", subject=f"Synthetic {key} {tag}", contact_name=f"Synthetic {key}",
                contact_email=self.users[key], preferred_channel="Email", company_name=f"Synthetic company {key} {tag}",
                contact_data_consent=1)["name"]
        frappe.set_user("Administrator")

        def add(doctype, **values):
            doc = frappe.get_doc({"doctype": doctype, "name": f"T-{frappe.generate_hash(length=12)}", **values})
            doc.db_insert()
            return doctype, doc.name

        b, expert, finance = self.users["org_b"], self.users["expert"], self.users["finance"]
        request = self.requests["org_b"]
        self.project = add("EGID Project", project_title="Synthetic B", client_user=b, project_status="Active")
        asset = add("EGID Industrial Asset", asset_title="Synthetic", asset_type="Factory", verification_status="Draft",
                    publication_status="Unpublished")
        self.inquiry = add("EGID Asset Inquiry", subject="Synthetic B", asset=asset[1], contact_name="B",
                           contact_phone="01000000002", contact_data_consent=1, status="New", requested_by=b)
        frappe.db.set_value(*self.inquiry, "owner", b)  # a real inquiry is owned by the client who sent it
        self.licence = add("EGID License Compliance Record", license_subject="Synthetic B", authority="Synthetic",
                           status="Identified", responsibility="EGID", requirement_status="Required", service_request=request)
        self.session = add("EGID Expert Session", service_request=request, client_user=b, expert_user=expert,
                           session_type="Consultation", session_status="Requested")
        self.availability = add("EGID Expert Availability", expert_user=expert, weekday="Monday",
                                start_time="09:00:00", end_time="10:00:00")
        self.commission = add("EGID Brokerage Commission", commission_reference=f"T-{tag}", currency="EGP", status="Pending")
        self.receipt = add("EGID Brokerage Payment Receipt", receipt_reference=f"T-{tag}", commission=self.commission[1],
                           amount=1, currency="EGP", confirmation_type="Settlement Document", recorded_by=finance,
                           reconciliation_status="Pending Reconciliation", owner_approval_status="Pending Owner Approval",
                           received_on=frappe.utils.now())
        self.consultation = add("EGID Consultation Payment Receipt", receipt_reference=f"C-{tag}", service_request=request,
                                amount=1, currency="EGP", recorded_by=finance)
        self.invoice = add("Sales Invoice", customer_name="Synthetic", docstatus=0)
        self.ledger = add("GL Entry", remarks="Synthetic", docstatus=1)
        self.request = ("EGID Service Request", request)
        self.notes = [
            add("Comment", comment_type="Comment", reference_doctype=doctype, reference_name=name, content=SECRET,
                comment_email=finance)
            for doctype, name in (self.request, self.inquiry)
        ]
        private = frappe.get_doc({"doctype": "File", "file_name": f"tenant-b-{tag}.txt", "is_private": 1,
                                  "content": f"{SECRET} {tag}", "attached_to_doctype": self.request[0],
                                  "attached_to_name": request}).insert()
        self.file, self.file_url = ("File", private.name), private.file_url
        frappe.db.commit()
        self.actors = {key: Actor(key, email, password) for key, email in self.users.items()}
        self.actors["guest"] = Actor("guest")

    # -- shared checks ----------------------------------------------------------------------
    @staticmethod
    def snapshot(*records):
        frappe.db.rollback()
        return json.dumps([frappe.db.get_value(doctype, name, "*", as_dict=True) for doctype, name in records], default=str)

    def refused(self, label, answer):
        self.check(f"{label} is refused", answer.status_code in (401, 403, 404, 417), answer.status_code)

    def refused_unchanged(self, label, attempt, *records):
        before = self.snapshot(*records)
        self.refused(label, attempt())
        self.check(f"{label} changed nothing", self.snapshot(*records) == before)

    def hidden(self, who, record):
        """No list, direct read, or generic read method may reveal the record."""
        doctype, name = record
        actor = self.actors[who]
        routes = {
            "direct read": actor.record(doctype, name),
            "client.get": actor.call("frappe.client.get", "GET", doctype=doctype, name=name),
            "client.get_value": actor.call("frappe.client.get_value", "GET", doctype=doctype, fieldname="name",
                                           filters=json.dumps({"name": name})),
            "list": actor.record(doctype, params={"limit_page_length": 0}),
            "desk list": actor.call("frappe.desk.reportview.get", doctype=doctype, fields=json.dumps(["name"]),
                                    filters=json.dumps([[doctype, "name", "=", name]])),
        }
        for route, answer in routes.items():
            revealed = answer.status_code == 200 and name in answer.text
            self.check(f"{who} cannot see {doctype} by {route}", not revealed and answer.status_code < 500, answer.status_code)

    def visible(self, who, record):
        answer = self.actors[who].record(*record)
        self.check(f"{who} can read {record[0]}", answer.status_code == 200, answer.status_code)

    # -- cases ------------------------------------------------------------------------------
    def t01(self):
        for who in OUTSIDERS:
            self.hidden(who, self.project)
            answer = self.actors[who].call("egid_core.api.v1.projects.get_my_egid_portal_overview", "GET")
            self.check(f"{who} portal does not show it", self.project[1] not in answer.text, answer.status_code)
        own = self.actors["org_b"].call("egid_core.api.v1.projects.get_my_egid_portal_overview", "GET")
        self.check("org_b portal shows it", self.project[1] in own.text, own.status_code)

    def t02(self):
        for who in OUTSIDERS + ("expert",):
            self.hidden(who, self.request)
        self.visible("org_b", self.request)

    def t03(self):
        for who in OUTSIDERS:
            self.hidden(who, self.inquiry)
        self.visible("org_b", self.inquiry)

    def t04(self):
        for who in OUTSIDERS + ("org_b",):
            self.hidden(who, self.licence)
        self.visible("verifier", self.licence)

    def t05(self):
        for who in OUTSIDERS + ("finance",):
            self.hidden(who, self.session)
        for who in OUTSIDERS + ("org_b", "finance"):
            self.hidden(who, self.availability)
        self.visible("expert", self.session)

    def t06(self):
        for who in OUTSIDERS + ("org_b", "expert"):
            for record in (self.invoice, self.ledger):
                self.hidden(who, record)
        self.visible("finance", self.invoice)

    def t07(self):
        for who in OUTSIDERS + ("org_b", "expert"):
            for report in ("General Ledger", "Accounts Receivable"):
                self.refused(f"{who} running {report}", self.actors[who].call(
                    "frappe.desk.query_report.run", "GET", report_name=report, filters="{}"))
                self.hidden(who, ("Report", report))

    def t08(self):
        for who in OUTSIDERS + ("org_b", "expert"):
            self.hidden(who, self.commission)
        for who in ("finance", "owner"):
            self.visible(who, self.commission)

    def t09(self):
        for who in OUTSIDERS + ("org_b", "expert"):
            for record in (self.receipt, self.consultation):
                self.hidden(who, record)
        for who in ("finance", "owner"):
            self.visible(who, self.receipt)

    def t10(self):
        for who in OUTSIDERS + ("org_b", "expert"):
            for note in self.notes:
                self.hidden(who, note)
            for doctype, name in (self.request, self.inquiry):
                answer = self.actors[who].call("frappe.desk.form.load.getdoc", "GET", doctype=doctype, name=name)
                self.check(f"{who} sees no internal note on {doctype}", SECRET not in answer.text, answer.status_code)

    def t11(self):
        for who in OUTSIDERS:
            actor = self.actors[who]
            for record in (self.project, self.request, self.inquiry, self.licence, self.session, self.availability):
                doctype, name = record
                field = frappe.get_meta(doctype).fields[0].fieldname
                for label, attempt in {
                    "update": lambda: actor.record(doctype, name, "PUT", json={"owner": "x", field: "changed"}),
                    "delete": lambda: actor.record(doctype, name, "DELETE"),
                    "set_value": lambda: actor.call("frappe.client.set_value", doctype=doctype, name=name,
                                                    fieldname="_user_tags", value="changed"),
                }.items():
                    self.refused_unchanged(f"{who} {label} on {doctype}", attempt, record)

    def _approvals(self, who):
        actor = self.actors[who]
        api = "egid_core.api.v1."
        for label, record, method, args in (
            ("disclosure approval", self.request, "requests.approve_service_request_financial_disclosure",
             {"name": self.request[1], "decision": "Approved"}),
            ("consultation approval", self.request, "finance_approvals.owner_approve_consultation_payment",
             {"service_request": self.request[1], "decision": "Approved"}),
            ("receipt approval", self.receipt, "brokerage.review_commission_receipt_owner_approval",
             {"name": self.receipt[1], "decision": "Approved"}),
        ):
            self.refused_unchanged(f"{who} {label}", lambda: actor.call(api + method, **args), record)

    def t12(self):
        for who in ("finance", "org_a", "org_b", "expert", "guest"):
            self._approvals(who)

    def t13(self):
        self._approvals("owner")

    def t14(self):
        actor, api, own = self.actors["org_a"], "egid_core.api.v1.requests.", ("EGID Service Request", self.requests["org_a"])
        filters = {"requested_by": self.users["org_a"]}
        before = frappe.db.count(own[0], filters)
        form = {"request_type": "Service Request", "subject": "No consent", "contact_name": "A",
                "contact_email": self.users["org_a"], "preferred_channel": "Email"}
        for consent in (None, 0, "false", ""):
            args = form if consent is None else {**form, "contact_data_consent": consent}
            self.refused(f"request with consent {consent!r}", actor.call(api + "create_service_request", **args))
        self.refused("direct record creation", actor.record(own[0], verb="POST", json={**form, "contact_data_consent": 1}))
        frappe.db.rollback()
        self.check("no request was stored", frappe.db.count(own[0], filters) == before)
        for field, value in (("consultation_payment_status", "Approved"), ("finance_review_status", "Approved"),
                             ("owner_approval_status", "Approved"), ("consultation_appointment_status", "Confirmed"),
                             ("status", "Completed"), ("contact_data_consent", 0)):
            self.refused_unchanged(f"client setting {field}", lambda: actor.record(*own, "PUT", json={field: value}), own)
        for method, args in (
            ("record_consultation_payment", {"amount": 1, "confirmation_type": "Settlement Document"}),
            ("review_consultation_payment", {"approved": 1}), ("confirm_consultation_appointment", {}),
            ("review_service_request_financials", {"decision": "Approved"}), ("transition_service_request", {"status": "Completed"}),
        ):
            self.refused_unchanged(f"client calling {method}", lambda: actor.call(api + method, name=own[1], **args), own)

    def t15(self):
        for who in OUTSIDERS + ("expert",):
            actor = self.actors[who]
            self.hidden(who, self.file)
            for route, answer in {
                "address": actor.http.get(BASE + self.file_url, timeout=30),
                "download": actor.call("frappe.handler.download_file", "GET", file_url=self.file_url),
                "file id": actor.http.get(BASE + self.file_url, params={"fid": self.file[1]}, timeout=30),
            }.items():
                self.check(f"{who} gets no content by {route}", SECRET not in answer.text and answer.status_code != 200, answer.status_code)
        own = self.actors["org_b"].http.get(BASE + self.file_url, timeout=30)
        self.check("org_b opens its own file", SECRET in own.text, own.status_code)

    def t15_06(self):
        own = self.requests["org_a"]
        for who in OUTSIDERS:
            actor = self.actors[who]
            before, stored = self.snapshot(self.file, self.request), frappe.db.count("File")
            for label, target in (("B's request", self.request[1]), ("own request", own)):
                self.refused(f"{who} upload onto {label}", actor.http.post(
                    f"{BASE}/api/method/upload_file", files={"file": ("x.txt", b"synthetic")}, timeout=30,
                    data={"doctype": self.request[0], "docname": target, "is_private": 1}))
                self.refused(f"{who} linking B's file to {label}", actor.record("File", verb="POST", json={
                    "file_url": self.file_url, "is_private": 1, "attached_to_doctype": self.request[0], "attached_to_name": target}))
                self.refused(f"{who} linking B's file by address to {label}", actor.http.post(
                    f"{BASE}/api/method/upload_file", timeout=30,
                    data={"file_url": self.file_url, "doctype": self.request[0], "docname": target, "is_private": 1}))
            self.refused(f"{who} moving B's file", actor.record(*self.file, "PUT", json={"attached_to_name": own}))
            self.refused(f"{who} publishing B's file", actor.record(*self.file, "PUT", json={"is_private": 0}))
            for field in ("external_agreement_file", "cost_confirmation_file"):
                self.refused(f"{who} referencing B's file in {field}",
                             actor.record(self.request[0], own, "PUT", json={field: self.file_url}))
            self.check(f"{who} changed no file or request", self.snapshot(self.file, self.request) == before)
            self.check(f"{who} stored no file", frappe.db.count("File") == stored)

    # -- ended sessions: every account here is new and synthetic ------------------------------
    def account(self, role):
        from frappe.utils.password import update_password

        email, password = f"session-{frappe.generate_hash(length=10)}@example.test", secrets.token_hex(24)
        kind = "Website User" if not role or role in PORTAL_ROLES else "System User"
        frappe.get_doc({"doctype": "User", "email": email, "first_name": "Synthetic session", "user_type": kind,
                        "send_welcome_email": 0, "roles": [{"role": role}] if role else []}).insert(ignore_permissions=True)
        update_password(email, password)
        self.seat(email)
        frappe.db.commit()
        return email, password

    @staticmethod
    def seat(email):
        """As the owner confirmed the account. How that happens, and what happens without it, is tested in takeover_acceptance."""
        seated(email)

    def set_enabled(self, email, value):
        """The way an administrator does it: over HTTP, from the account record."""
        answer = self.admin.record("User", email, "PUT", json={"enabled": value})
        self.check(f"administrator sets enabled={value}", answer.status_code == 200, answer.status_code)

    def works(self, label, actor):
        answer = actor.call("frappe.auth.get_logged_user", "GET")
        self.check(label, answer.status_code == 200 and actor.email in answer.text, answer.status_code)

    def copy(self, actor):
        """The same stolen cookie and token in another program. A refusal clears the cookie, so each try needs its own copy."""
        other = Actor(actor.name)
        other.email = actor.email
        other.http.headers.update(actor.http.headers)
        other.http.cookies.update(actor.sid)
        return other

    def sign_in(self, role, email, password):
        actor = Actor(role, email, password)
        actor.sid = {"sid": actor.http.cookies.get("sid")}
        return actor

    def live_account(self, actor):
        answer = self.copy(actor).http.get(f"{BASE}/api/method/frappe.realtime.get_user_info", timeout=30,
                                           headers={"X-Frappe-Socket-Secret": get_socketio_secret()})
        return answer.status_code, (answer.json().get("message") or {}).get("user") if answer.status_code == 200 else None

    def ended(self, label, actor):
        """No server route may serve the old session: reads, writes, the generic API, private files, and the desk page."""
        routes = {
            "who am I": lambda a: a.call("frappe.auth.get_logged_user", "GET"),
            "portal data": lambda a: a.call("egid_core.api.v1.projects.get_my_egid_portal_overview", "GET"),
            "record list": lambda a: a.record("EGID Service Request"),
            "API v2 list": lambda a: a.http.get(f"{BASE}/api/v2/document/EGID Service Request", timeout=30),
            "write": lambda a: a.call("frappe.client.set_value", doctype="User", name=a.email, fieldname="bio", value="old session"),
            "private file": lambda a: a.http.get(BASE + self.file_url, timeout=30),
        }
        # These calls all come from one address, and the refused ones count as a visitor. Start its minute again.
        frappe.cache.delete_keys("egid:shield:")
        for route, attempt in routes.items():
            answer = attempt(self.copy(actor))
            self.check(f"{label}: {route} is refused", answer.status_code in (401, 403), answer.status_code)
        # The live-updates server asks this open route who the cookie belongs to. It must hear "a visitor".
        status, known = self.live_account(actor)
        self.check(f"{label}: live updates see no account", status == 401 or known == "Guest", status)
        page = self.copy(actor).http.get(f"{BASE}/app", timeout=30)
        self.check(f"{label}: the desk page does not know the account", actor.email not in page.text, page.status_code)
        frappe.db.rollback()
        self.check(f"{label}: nothing was written", frappe.db.get_value("User", actor.email, "bio") != "old session")

    def stored_sessions(self, email):
        frappe.db.rollback()
        table = frappe.qb.DocType("Sessions")
        return len(frappe.qb.from_(table).select(table.sid).where(table.user == email).run())

    def s01(self):
        """Disabling ends every session at once, for each role, and enabling again brings none back."""
        self.admin = self.sign_in("System Manager", *self.account("System Manager"))
        self.bystander = self.sign_in("EGID Client", *self.account("EGID Client"))
        for role in (*EGID_ROLES, "System Manager"):
            email, password = self.account(role)
            old = [self.sign_in(role, email, password) for _ in range(2)]
            for number, actor in enumerate(old, 1):
                self.works(f"{role} session {number} works before", actor)
            if role == "EGID Owner":  # the owner who stands is not stopped from here. Afterwards this account holds the role and is the owner no more
                answer = self.admin.record("User", email, "PUT", json={"enabled": 0})
                self.check("the administrator stops the owner: refused", answer.status_code == 403, answer.status_code)
                owner_identity.set_owner(None)
            self.set_enabled(email, 0)
            self.check(f"{role}: no session is stored", self.stored_sessions(email) == 0)
            for number, actor in enumerate(old, 1):
                self.ended(f"{role} disabled, session {number}", actor)
            answer = requests.post(f"{BASE}/api/method/login", data={"usr": email, "pwd": password}, timeout=30,
                                   headers={"Host": frappe.local.site})
            self.check(f"{role}: a new sign-in is refused", answer.status_code == 401, answer.status_code)
            self.set_enabled(email, 1)
            for number, actor in enumerate(old, 1):
                self.ended(f"{role} enabled again, session {number}", actor)
            self.works(f"{role} signs in again after enabling", self.sign_in(role, email, password))
            self.works(f"another account is not affected by {role}", self.bystander)
        seated(self.users["owner"])
        frappe.db.commit()

    def s02(self):
        """Requests keep arriving on four connections while the account is disabled and then enabled again."""
        for role in ("EGID Client", "EGID Company", "EGID Project Manager"):
            email, password = self.account(role)
            actor = self.sign_in(role, email, password)
            answers, stop = [], threading.Event()
            frappe.cache.delete_keys("egid:shield:")

            def hammer(program):
                while not stop.is_set():
                    program.http.cookies.update(actor.sid)
                    started = time.monotonic()
                    status = program.http.get(f"{BASE}/api/method/frappe.auth.get_logged_user", timeout=60)
                    time.sleep(0.05)  # stay under the limit of requests in a minute, which would refuse for another reason
                    answers.append((started, status.status_code == 200 and email in status.text, status.status_code))

            workers = [threading.Thread(target=hammer, args=(self.copy(actor),)) for _ in range(4)]
            for worker in workers:
                worker.start()
            time.sleep(0.7)
            self.set_enabled(email, 0)
            disabled = time.monotonic()
            time.sleep(0.7)
            self.set_enabled(email, 1)
            enabled = time.monotonic()
            time.sleep(0.7)
            stop.set()
            for worker in workers:
                worker.join()
            before = [ok for at, ok, _code in answers if at < disabled]
            while_disabled = [ok for at, ok, _code in answers if disabled <= at < enabled]
            after = [ok for at, ok, _code in answers if at >= enabled]
            codes = {code for at, _ok, code in answers if at >= disabled}
            self.check(f"{role}: each refusal is a refusal of the session", codes <= {401, 403}, codes)
            self.check(f"{role}: the session served requests before", any(before), len(before))
            self.check(f"{role}: none served while disabled", while_disabled and not any(while_disabled), len(while_disabled))
            self.check(f"{role}: none served after enabling again", after and not any(after), len(after))

    def s03(self):
        """The race itself: a late request puts the ended session back in the cache."""
        from frappe.sessions import hash_sid

        email, password = self.account("EGID Client")
        actor = self.sign_in("EGID Client", email, password)
        key = hash_sid(actor.sid["sid"])
        frappe.local.cache.clear()
        cached = frappe.cache.hget("session", key)
        self.check("the session is cached", bool(cached))
        self.set_enabled(email, 0)
        for state in ("disabled", "enabled again"):
            if state == "enabled again":
                self.set_enabled(email, 1)
            frappe.cache.hset("session", key, cached)
            answer = self.copy(actor).call("frappe.auth.get_logged_user", "GET")
            self.check(f"a session back in the cache is refused while {state}", answer.status_code == 401, answer.status_code)
            frappe.local.cache.clear()
            self.check(f"and leaves the cache while {state}", not frappe.cache.hget("session", key))

    def s04(self):
        """Suspending a client removes the role and ends the sessions. The account itself stays enabled, as before."""
        email, password = self.account("EGID Client")
        application = frappe.get_doc({"doctype": "EGID Client Onboarding", "name": f"T-{frappe.generate_hash(length=12)}",
                                      "applicant_name": "Synthetic", "email": email, "privacy_consent": 1, "consent_text": "Synthetic",
                                      "consent_timestamp": frappe.utils.now(), "policy_version": "Synthetic",
                                      "status_token_hash": secrets.token_hex(32), "target_user": email, "status": "Approved"})
        application.db_insert()
        frappe.db.commit()
        self.suspended(email, password, "EGID Client", lambda: self.admin.call(
            "egid_core.api.v1.onboarding.suspend_egid_client", target_user=email, reason="Synthetic suspension"))

    def s05(self):
        """Suspending a company does the same."""
        email, password = self.account("EGID Company")
        company = frappe.get_doc({"doctype": "EGID Partner Company", "name": f"T-{frappe.generate_hash(length=12)}",
                                  "company_name": f"Synthetic {email}", "status": "Active", "account_user": email, "services": "Synthetic",
                                  "representative_name": "Synthetic", "representative_email": email})
        company.db_insert()
        frappe.db.commit()
        self.suspended(email, password, "EGID Company", lambda: self.actors["manager"].call(
            "egid_core.api.v1.partners.suspend_company", name=company.name, note="Synthetic suspension"))

    def suspended(self, email, password, role, suspend):
        old = self.sign_in(role, email, password)
        self.works(f"{role} works before", old)
        answer = suspend()
        self.check(f"{role} is suspended", answer.status_code == 200, answer.text)
        self.check(f"{role}: no session is stored", self.stored_sessions(email) == 0)
        self.ended(f"{role} suspended", old)
        self.check(f"{role}: the account stays enabled", frappe.db.get_value("User", email, "enabled") == 1)
        new = self.sign_in(role, email, password)
        self.works(f"{role}: a new sign-in still works", new)
        frappe.clear_cache(user=email)
        self.check(f"{role}: the new session has no EGID role", role not in frappe.get_roles(email))
        self.hidden_from(new, self.request)

    def hidden_from(self, actor, record):
        self.actors["suspended"] = actor
        self.hidden("suspended", record)

    def s06(self):
        """Deleting an account ends its sessions, and a new account with the same address does not revive them."""
        email, password = self.account("EGID Client")
        old = self.sign_in("EGID Client", email, password)
        self.works("the account works before", old)
        frappe.delete_doc("User", email, ignore_permissions=True, force=True)
        frappe.db.commit()
        self.ended("deleted", old)
        frappe.get_doc({"doctype": "User", "email": email, "first_name": "Synthetic session", "user_type": "Website User",
                        "send_welcome_email": 0, "roles": [{"role": "EGID Client"}]}).insert(ignore_permissions=True)
        frappe.db.commit()
        self.ended("created again", old)

    def s07(self):
        """Ways to stop an account without the account form: a server command and a direct database write."""
        for way in ("server command", "direct write"):
            email, password = self.account("EGID Project Manager")
            old = self.sign_in("EGID Project Manager", email, password)
            self.works(f"{way}: works before", old)
            for value in (0, 1):
                if way == "server command":  # the same steps as "bench disable-user"
                    doc = frappe.get_doc("User", email)
                    doc.enabled = value
                    doc.save(ignore_permissions=True)
                else:
                    frappe.db.set_value("User", email, "enabled", value)
                frappe.db.commit()
                self.ended(f"{way}, enabled={value}", old)
            self.check(f"{way}: no session is stored", self.stored_sessions(email) == 0)

    # -- a write that is already running, and the database as the only witness --------------
    @staticmethod
    def another_connection():
        from frappe.database import get_db

        conf = frappe.conf
        other = get_db(socket=conf.db_socket, host=conf.db_host, port=conf.db_port, user=conf.db_user or conf.db_name,
                       password=conf.db_password, cur_db_name=conf.db_name)
        other.connect()
        return other

    @staticmethod
    def in_database(email, *values):
        for value in values:
            frappe.db.set_value("User", email, "enabled", value)
            frappe.db.commit()

    @staticmethod
    def drop_role(email):
        frappe.db.delete("Has Role", {"parent": email, "role": "System Manager"})
        frappe.db.commit()
        frappe.clear_cache(user=email)

    def while_running(self, actor, change):
        """The request passes every check and then waits for a record that another transaction holds. Meanwhile the account changes."""
        record = ("ToDo", frappe.get_doc({"doctype": "ToDo", "description": "before", "allocated_to": actor.email}).insert(ignore_permissions=True).name)
        frappe.db.commit()
        holder, answers = self.another_connection(), []
        holder.sql("begin")
        holder.sql("select name from `tabToDo` where name = %s for update", record[1])
        program = self.copy(actor)
        request = threading.Thread(target=lambda: answers.append(program.record(*record, "PUT", json={"description": "written late"})))
        request.start()
        time.sleep(1)
        waited = request.is_alive()
        change()
        holder.sql("rollback")
        holder.close()
        request.join()
        frappe.db.rollback()
        return waited, answers[0], frappe.db.get_value(*record, "description") == "written late"

    def act_as(self, actor, email):
        """Frappe lets only Administrator do this. The synthetic account gets the right for this one target."""
        frappe.get_doc({"doctype": "DocShare", "user": actor.email, "share_doctype": "User", "share_name": email, "read": 1,
                        "impersonate": 1}).insert(ignore_permissions=True)
        frappe.db.commit()
        inside = self.copy(actor)
        answer = inside.call("frappe.core.doctype.user.user.impersonate", user=email, reason="Synthetic")
        self.check("the session opens as another user", answer.status_code == 200, answer.text)
        inside.email, inside.sid = email, {"sid": inside.http.cookies.get("sid", domain=answer.cookies.list_domains()[0])}
        fresh = self.copy(inside)
        fresh.sid = inside.sid
        fresh.http.headers["X-Frappe-CSRF-Token"] = fresh.call("egid_core.api.v1.bootstrap.get_context", "GET").json()["message"]["csrf_token"] or ""
        return fresh

    def s09(self):
        """Nothing is stored for a person who lost access while the request was running."""
        from egid_core.account_sessions import end_sessions

        ways = {"stopped by an administrator": (lambda email: self.set_enabled(email, 0), 401),
                "stopped in the database": (lambda email: self.in_database(email, 0), 401),
                "stopped and opened again in the database": (lambda email: self.in_database(email, 0, 1), 401),
                "signed out everywhere": (lambda email: end_sessions(email), 401),
                "a role was taken": (self.drop_role, 403)}
        for label, (change, code) in ways.items():
            email, password = self.account("System Manager")
            waited, answer, stored = self.while_running(self.sign_in("System Manager", email, password), lambda: change(email))
            self.check(f"{label}: the request was running", waited)
            self.check(f"{label}: it is refused", answer.status_code == code, answer.status_code)
            self.check(f"{label}: nothing is stored", not stored)
        waited, answer, stored = self.while_running(self.sign_in("System Manager", *self.account("System Manager")), lambda: None)
        self.check("nothing changed: the same request is stored", waited and stored and answer.status_code == 200, answer.status_code)

    def s10(self):
        """Stopped and opened again in the database, with no request in between: the database alone already refuses the session."""
        from frappe.sessions import hash_sid

        from egid_core import session_permits as permits

        email, password = self.account("EGID Project Manager")
        old = [self.sign_in("EGID Project Manager", email, password) for _ in range(3)]
        hashes = {hash_sid(actor.sid["sid"]) for actor in old}
        self.check("all three sessions are usable", not permits.ended(hashes))
        self.in_database(email, 0, 1)
        self.check("all three have ended before any request", permits.ended(hashes) == hashes)
        for number, actor in enumerate(old, 1):
            self.ended(f"session {number}", actor)
        self.works("the person signs in again", self.sign_in("EGID Project Manager", email, password))

    def s11(self):
        """A opened B, and B opened C. Whoever of them is stopped, however briefly, C ends. What B and C opened themselves stays."""
        for label, position, values in (("the first is stopped", 0, (0,)), ("the first is stopped and opened again", 0, (0, 1)),
                                        ("the second is stopped and opened again", 1, (0, 1))):
            people = [self.account("System Manager") for _ in range(3)]
            first = self.sign_in("System Manager", *people[0])
            second = self.act_as(first, people[1][0])
            third = self.act_as(second, people[2][0])
            own = self.sign_in("System Manager", *people[2])
            self.works(f"{label}: works before", third)
            self.in_database(people[position][0], *values)
            self.ended(f"{label}: the session as the third", third)
            self.ended(f"{label}: the session as the second", second)
            self.works(f"{label}: the third person's own session stays", own)

    def with_key(self, email, scheme="token", cookies=None):
        """A program with an API key of this account, and with the session cookie of a person if one is given."""
        from frappe.utils.password import set_encrypted_password

        if email not in self.keys:
            key, secret = frappe.generate_hash(length=15), frappe.generate_hash(length=15)
            frappe.db.commit()  # this program looks again: a sign-in before this wrote on the same account
            frappe.db.set_value("User", email, "api_key", key)
            set_encrypted_password("User", email, secret, "api_secret")
            approved(email)  # as its owner saw it, with this key
            frappe.db.commit()
            self.keys[email] = f"{key}:{secret}"
        pair, program = self.keys[email], Actor("program")
        program.email = email
        program.http.headers["Authorization"] = "token " + pair if scheme == "token" else "Basic " + base64.b64encode(pair.encode()).decode()
        program.sid = cookies or {}
        program.http.cookies.update(program.sid)
        return program

    def refused_key(self, label, program):
        for method, path in (("GET", "/api/method/frappe.auth.get_logged_user"), ("GET", "/api/resource/ToDo"), ("POST", "/api/resource/ToDo"), ("GET", "/api/v2/document/ToDo")):
            answer = program.http.request(method, BASE + path, json={"description": "written with a stopped key"} if method == "POST" else None, timeout=60)
            self.check(f"{label}: {method} {path}", answer.status_code in (401, 403), answer.status_code)

    def s12(self):
        """An API key ends with its account: at the next request, with a filled cache, beside an open session, and in the middle of a request."""
        from frappe.installer import update_site_config

        since = frappe.utils.add_to_date(None, minutes=-1, as_datetime=True)
        people = {name: self.account("System Manager") for name in ("app", "database", "again", "busy", "busy again", "many", "not named", "revoked", "roles", "roles busy",
                                                                 "key replaced", "key removed", "key many", "bearer")}
        email, password = ({name: pair[part] for name, pair in people.items()} for part in (0, 1))
        before = frappe.conf.get("egid_api_users")
        self.keys = {}
        update_site_config("egid_api_users", [address for name, address in email.items() if name != "not named"])
        try:
            end = time.time() + 75  # the web server reads its settings again within a minute
            while self.with_key(email["app"]).call("frappe.auth.get_logged_user", "GET").status_code != 200 and time.time() < end:
                time.sleep(3)
            self.key_cases(email, password)
        finally:
            update_site_config("egid_api_users", "None" if before is None else before)
        self.log_cases(email, since)

    def log_cases(self, email, since):
        """An empty log proves nothing: a known, harmless event has to arrive in the right file, readable for the server's account only, and without secrets."""
        from frappe.utils.password import get_decrypted_password

        event = "synthetic-" + frappe.generate_hash(length=10)
        guest = Actor("guest")
        self.check("log: an AI program is refused", guest.http.get(BASE + "/api/method/ping", headers={"User-Agent": "GPTBot " + event}, timeout=30).status_code == 403)
        self.refused("log: a client decides a finance request", self.actors["org_a"].call("egid_core.api.v1.master_data.decide_customer", name=event, decision="Approved", note="synthetic"))
        text, folder = {}, frappe.get_site_path("logs")
        for name in ("egid_shield", "egid_security"):
            path = os.path.join(folder, name + ".log")
            with open(path, encoding="utf-8") as file:
                text[name] = file.read()
            self.check(f"log: {name} is closed to other accounts of the server", os.stat(path).st_mode & 0o007 == 0, oct(os.stat(path).st_mode & 0o777))
        self.check("log: the known event is in egid_shield", event in text["egid_shield"] and "ai_agent_refused" in text["egid_shield"])
        self.check("log: the known refusal is in egid_security", any(self.users["org_a"] in line and "customer_request_decision" in line for line in text["egid_security"].splitlines()))
        lines = [line for line in text["egid_shield"].splitlines() if email["app"] in line]
        for result in ("api_key_accepted", "api_key_refused"):
            self.check(f"the log names the account: {result}", any(result in line for line in lines), len(lines))
        # No key, in whole or in part, in any log file of the server or any log table of the site.
        secrets_ = {part for pair in self.keys.values() for part in pair.split(":")}
        secrets_ |= {get_decrypted_password("User", address, "api_secret", raise_exception=False) for address in email.values()} | set(frappe.get_all("OAuth Bearer Token", {"user": email["bearer"]}, pluck="name"))
        secrets_ -= {None}
        found, files = set(), 0
        for place in (folder, os.path.join(frappe.utils.get_bench_path(), "logs")):
            for name in os.listdir(place):
                with open(os.path.join(place, name), encoding="utf-8", errors="replace") as file:
                    body, files = file.read(), files + 1
                found |= {f"file {name}" for secret in secrets_ if secret in body}
        frappe.db.rollback()
        for table in ("Error Log", "Activity Log", "Access Log", "Version", "Comment", "EGID Governance Log", "Deleted Document"):
            # the keys were made in this run, so a row that holds one was written since then
            body = "\n".join(str(row) for row in frappe.db.sql(f"select * from `tab{table}` where creation >= %s", since))
            found |= {f"table {table}" for secret in secrets_ if secret in body}
        self.check(f"log: none of {len(secrets_)} keys is in {files} log files or 7 log tables", len(secrets_) > 12 and files > 3 and not found, sorted(found))

    def key_cases(self, email, password):
        from frappe.utils.password import set_encrypted_password

        for scheme in ("token", "basic"):
            self.works(f"a key of an open account works ({scheme})", self.with_key(email["app"], scheme))
        self.refused_key("a key of an account that the server does not name", self.with_key(email["not named"]))
        wrong = self.with_key(email["app"])
        wrong.http.headers["Authorization"] += "x"
        self.refused_key("a wrong secret", wrong)
        for name, stop in (("app", lambda: self.set_enabled(email["app"], 0)), ("database", lambda: self.in_database(email["database"], 0))):
            person = self.sign_in("System Manager", email[name], password[name])
            both = self.with_key(email[name], cookies=dict(person.http.cookies))
            for _again in range(3):  # fills every cache of the account
                self.works(f"{name}: key and session work together", both)
            stop()
            for scheme in ("token", "basic"):
                self.refused_key(f"{name}: the same key after the stop ({scheme})", self.with_key(email[name], scheme))
            self.refused_key(f"{name}: the same key beside the old session", both)
            self.check(f"{name}: nothing was written", not frappe.db.exists("ToDo", {"owner": email[name]}))
        self.in_database(email["again"], 0, 1)
        self.works("opened again: its key works", self.with_key(email["again"]))
        for name, values in (("busy", (0,)), ("busy again", (0, 1))):
            self.works(f"{name}: its key works", self.with_key(email[name]))
            waited, answer, stored = self.while_running(self.with_key(email[name]), lambda values=values, name=name: self.in_database(email[name], *values))
            self.check(f"{name}: the request was running", waited)
            self.check(f"{name}: it is refused and nothing is stored", answer.status_code == 401 and not stored, answer.status_code)
        # The key itself is taken back, while its account stays open.
        old = self.with_key(email["revoked"])
        self.works("revoked: the key works before", old)
        del self.keys[email["revoked"]]
        new = self.with_key(email["revoked"])
        self.refused_key("revoked: the old key after a new one was made", old)
        self.works("revoked: the new key works", new)
        frappe.db.set_value("User", email["revoked"], "api_key", None)
        frappe.db.commit()
        self.refused_key("revoked: the key was removed", new)
        self.check("revoked: nothing was written", not frappe.db.exists("ToDo", {"owner": email["revoked"]}))
        # The account loses its role.
        program = self.with_key(email["roles"])
        self.check("roles: the key changes the record before", program.record("User", email["again"], "PUT", json={"last_name": "allowed"}).status_code == 200)
        self.drop_role(email["roles"])
        answer = program.record("User", email["again"], "PUT", json={"last_name": "refused"})
        frappe.db.rollback()
        self.check("roles: the same key without the role is refused", answer.status_code == 403, answer.status_code)
        self.check("roles: nothing was written", frappe.db.get_value("User", email["again"], "last_name") == "allowed")
        waited, answer, stored = self.while_running(self.with_key(email["roles busy"]), lambda: self.drop_role(email["roles busy"]))
        self.check("roles: taken while the request runs", waited and answer.status_code == 403 and not stored, answer.status_code)
        # The key is taken back in the middle of a request that it has already opened.
        replace = lambda name: (set_encrypted_password("User", email[name], frappe.generate_hash(length=15), "api_secret"), frappe.db.commit())
        remove = lambda name: (frappe.db.set_value("User", email[name], "api_key", None), frappe.db.commit())
        for name, take in (("key replaced", replace), ("key removed", remove)):
            waited, answer, stored = self.while_running(self.with_key(email[name]), lambda take=take, name=name: take(name))
            self.check(f"{name} while the request runs", waited and answer.status_code == 401 and not stored, (waited, answer.status_code, stored))
        program, token = Actor("bearer"), self.bearer(email["bearer"])
        program.email, program.sid = email["bearer"], {}
        program.http.headers["Authorization"] = "Bearer " + token
        self.works("bearer: the token works before", program)
        waited, answer, stored = self.while_running(program, lambda: (frappe.db.set_value("OAuth Bearer Token", token, "status", "Revoked"), frappe.db.commit()))
        self.check("bearer: revoked while the request runs", waited and answer.status_code == 401 and not stored, (waited, answer.status_code, stored))
        self.refused_key("bearer: the revoked token", program)
        self.many_at_once("key many", email["key many"], lambda: replace("key many"))
        self.many_at_once("many", email["many"], lambda: self.in_database(email["many"], 0))

    @staticmethod
    def bearer(email):
        client = frappe.get_doc({"doctype": "OAuth Client", "app_name": "Synthetic", "default_redirect_uri": "https://example.test", "redirect_uris": "https://example.test",
                                 "scopes": "all openid"}).insert(ignore_permissions=True)
        token = frappe.get_doc({"doctype": "OAuth Bearer Token", "client": client.name, "user": email, "scopes": "all openid", "access_token": frappe.generate_hash(length=30),
                                "refresh_token": frappe.generate_hash(length=30), "expires_in": 3600, "status": "Active"}).insert(ignore_permissions=True)
        frappe.db.commit()
        return token.name

    def many_at_once(self, label, email, take):
        """Many writes with one key while it loses its right: each stored one was answered with success, and nothing is stored afterwards."""
        answers, stopped = [], threading.Event()
        programs = [self.with_key(email) for _ in range(6)]

        def write(program):
            while not stopped.is_set():
                answers.append(program.record("ToDo", verb="POST", json={"description": "many"}).status_code)
                time.sleep(0.05)
            answers.append(("after", program.record("ToDo", verb="POST", json={"description": "many"}).status_code))

        threads = [threading.Thread(target=write, args=(program,)) for program in programs]
        for one in threads:
            one.start()
        time.sleep(2)
        take()
        frozen = frappe.db.count("ToDo", {"owner": email})
        time.sleep(1)
        self.fresh_minute()  # "too many requests" would hide the answer that matters
        stopped.set()
        for one in threads:
            one.join()
        frappe.db.rollback()
        stored = frappe.db.count("ToDo", {"owner": email})
        self.check(f"{label} at once: some were stored before", frozen > 0, frozen)
        self.check(f"{label} at once: not one was stored afterwards", stored == frozen == answers.count(200), (stored, frozen, answers.count(200)))
        self.check(f"{label} at once: every later request is refused", all(row[1] == 401 for row in answers if isinstance(row, tuple)), answers[-6:])

    def v01(self):
        """A verification officer approves, suspends and returns a client, and gets no other hold on accounts."""
        api, officer = "egid_core.api.v1.onboarding.", self.actors["verifier"]
        email, password = self.account(None)
        name = f"T-{frappe.generate_hash(length=12)}"
        frappe.get_doc({"doctype": "EGID Client Onboarding", "name": name, "applicant_name": "Synthetic", "email": email,
                        "privacy_consent": 1, "consent_text": "Synthetic", "consent_timestamp": frappe.utils.now(),
                        "policy_version": "Synthetic", "status_token_hash": secrets.token_hex(32), "status": "Pending Review"}).db_insert()
        frappe.db.commit()
        steps = (
            ("starts", "review_client_onboarding", {"application_id": name, "decision": "Under Verification"}, False),
            ("approves", "review_client_onboarding", {
                "application_id": name, "decision": "Approve", "identity_verified": 1, "target_user": email,
                "verification_method": "Official company email", "verification_reference": "Synthetic"}, True),
            ("suspends", "suspend_egid_client", {"target_user": email, "reason": "Synthetic"}, False),
            ("returns", "reinstate_egid_client", {"target_user": email, "reason": "Synthetic"}, True),
        )
        account, application = ("User", email), ("EGID Client Onboarding", name)
        for step, method, args, holds in steps:
            for who in ("org_a", "company", "guest", "finance", "owner", "expert", "manager"):
                before = self.roles_of(email)
                self.refused_unchanged(f"{who} {step}", lambda: self.actors[who].call(api + method, **args), application)
                self.check(f"{who} {step}: the roles are the same", self.roles_of(email) == before)
            answer = officer.call(api + method, **args)
            self.check(f"the officer {step}", answer.status_code == 200, answer.text)
            self.check(f"after the officer {step}: only the client role changed", self.roles_of(email) == ({"EGID Client"} if holds else set()))
        self.refused_unchanged("the officer writing an account", lambda: officer.record(*account, "PUT", json={"first_name": "x"}), account)
        self.refused_unchanged("the officer giving a role", lambda: officer.record(
            *account, "PUT", json={"roles": [{"role": "EGID Finance Officer"}]}), account)
        self.check("the officer gave no role", self.roles_of(email) == {"EGID Client"})
        staff, _password = self.account("EGID Finance Officer")
        self.refused("the officer suspending staff", officer.call(api + "suspend_egid_client", target_user=staff, reason="Synthetic"))
        self.check("the staff role stays", self.roles_of(staff) == {"EGID Finance Officer"})

    @staticmethod
    def roles_of(email):
        frappe.db.rollback()
        return set(frappe.get_all("Has Role", {"parenttype": "User", "parent": email}, pluck="role"))

    def c01(self):
        """Two companies: neither reads the company, the assignments, the messages or the private files of the other."""
        kept = {}
        for key in ("one", "two"):
            email, password = self.account("EGID Company")

            def add(doctype, **values):
                doc = frappe.get_doc({"doctype": doctype, "name": f"T-{frappe.generate_hash(length=12)}", **values})
                doc.db_insert()
                return doctype, doc.name

            company = add("EGID Partner Company", company_name=f"Synthetic {email}", status="Active", account_user=email,
                          services="Synthetic", representative_name="Synthetic", representative_email=email)
            work = add("EGID Company Assignment", assignment_title=f"{SECRET} {key}", status="Open", partner_company=company[1],
                       service_request=self.requests["org_b"], brief=f"{SECRET} {key}")
            message = add("EGID Company Message", assignment=work[1], kind="To Company", status="Sent", body=f"{SECRET} {key}")
            files = [frappe.get_doc({"doctype": "File", "file_name": f"company-{key}-{frappe.generate_hash(length=8)}.txt", "is_private": 1,
                                     "content": f"{SECRET} {key} {email}", "attached_to_doctype": doctype, "attached_to_name": name}).insert()
                     for doctype, name in (company, work, message)]
            frappe.db.commit()
            kept[key] = {"actor": self.sign_in("EGID Company", email, password), "records": (company, work, message), "files": files}
        for file in kept["one"]["files"] + kept["two"]["files"]:
            answer = self.admin.http.get(BASE + file.file_url, timeout=30)
            self.check("staff open the same file", answer.status_code == 200 and SECRET in answer.text, answer.status_code)
        for mine, other in (("one", "two"), ("two", "one")):
            who = f"company_{mine}"
            actor = self.actors[who] = kept[mine]["actor"]
            for record in kept[other]["records"]:
                self.hidden(who, record)
                self.refused_unchanged(f"{who} writing {record[0]}", lambda: actor.record(*record, "PUT", json={"status": "Closed"}), record)
            for file in kept[other]["files"]:
                self.hidden(who, ("File", file.name))
                for route, answer in {
                    "address": actor.http.get(BASE + file.file_url, timeout=30),
                    "file id": actor.http.get(BASE + file.file_url, params={"fid": file.name}, timeout=30),
                    "download": actor.call("frappe.handler.download_file", "GET", file_url=file.file_url),
                }.items():
                    self.check(f"{who} gets no file by {route}", SECRET not in answer.text and answer.status_code != 200, answer.status_code)
            portal = actor.call("egid_core.api.v1.partners.get_my_assignments", "GET")
            self.check(f"{who} portal shows its own work", kept[mine]["records"][1][1] in portal.text, portal.status_code)
            self.check(f"{who} portal hides the other", f"{SECRET} {other}" not in portal.text, portal.status_code)

    def h01(self):
        """What every answer carries, and whose requests are counted together."""
        import hashlib

        answer = requests.get(BASE + "/login", timeout=30)
        for name, value in (("X-Content-Type-Options", "nosniff"), ("X-Frame-Options", "SAMEORIGIN"), ("Referrer-Policy", "strict-origin-when-cross-origin"),
                            ("Content-Security-Policy", "frame-ancestors 'self'"), ("Permissions-Policy", "camera=()")):
            self.check(f"an answer carries {name}", value in answer.headers.get(name, ""), answer.headers.get(name))
        last = "203.0.113." + str(secrets.randbelow(200) + 20)
        counted = lambda address: cint(frappe.cache.eval("return redis.call('GET', KEYS[1])", 1, frappe.cache.make_key("egid:shield:ip:" + hashlib.sha256(address.encode()).hexdigest())))
        before, written = counted(last), [f"198.51.100.{number}" for number in range(1, 5)]
        for address in written:
            requests.get(BASE + "/api/method/ping", timeout=30, headers={"X-Forwarded-For": f"{address}, {last}"})
        self.check("four requests of one visitor who writes four addresses count as four of one", counted(last) - before == 4 and not any(map(counted, written)), counted(last) - before)

    def l01(self):
        """A two-step code signs in once, and an address that the visitor writes is not believed."""
        import pyotp

        from frappe.twofactor import get_otpsecret_for_, set_default

        role = frappe.get_doc({"doctype": "Role", "role_name": f"Synthetic Two Step {frappe.generate_hash(length=6)}", "two_factor_auth": 1}).insert()
        email, password = self.account("EGID Project Manager")
        frappe.get_doc({"doctype": "Has Role", "parent": email, "parenttype": "User", "parentfield": "roles", "role": role.name}).db_insert()
        set_default(email + "_otplogin", 1)
        totp = pyotp.TOTP(get_otpsecret_for_(email))
        fields = ("enable_two_factor_auth", "two_factor_method")
        before = {field: frappe.db.get_single_value("System Settings", field) for field in fields}

        def settings(values):
            for field, value in values.items():
                frappe.db.set_single_value("System Settings", field, value)
            frappe.db.commit()
            frappe.clear_cache()

        def post(**data):
            return requests.post(f"{BASE}/api/method/login", data=data, timeout=30, headers={
                "Host": frappe.local.site, "X-Forwarded-For": "1.1.1.1, 203.0.113.7"})

        settings({"enable_two_factor_auth": 1, "two_factor_method": "OTP App"})
        try:
            first, second = (post(usr=email, pwd=password).json().get("tmp_id") for _ in range(2))
            self.check("the password alone asks for the code", first and second and not self.stored_sessions(email))
            if time.time() % 30 > 20:  # both tries must fall in the life of one code
                time.sleep(31 - time.time() % 30)
            code = totp.now()
            answer = post(tmp_id=first, otp=code)
            self.check("the code signs in", answer.status_code == 200 and self.stored_sessions(email) == 1, answer.status_code)
            for label, tmp_id in (("another sign-in", second), ("the same sign-in", first)):
                answer = post(tmp_id=tmp_id, otp=code)
                self.check(f"the used code is refused for {label}", answer.status_code == 401 and self.stored_sessions(email) == 1, answer.status_code)
            self.check("the test ran inside the life of one code", totp.verify(code))
            address = frappe.db.get_value("User", email, "last_ip")
            self.check("the address is the one that the proxy saw", address == "203.0.113.7", address)
        finally:
            settings(before)

    def s08(self):
        """Staff who may sign in only from some addresses keep live updates: the live server asks from its own address."""
        email, password = self.account("EGID Project Manager")
        actor = self.sign_in("EGID Project Manager", email, password)
        account = frappe.get_doc("User", email)
        account.restrict_ip = "203.0.113.7"
        account.save(ignore_permissions=True)
        frappe.db.commit()
        refused = self.copy(actor).call("frappe.auth.get_logged_user", "GET").status_code
        self.check("a request from another address is refused", refused in (401, 403), refused)
        status, known = self.live_account(actor)
        self.check("live updates still know the account", status == 200 and known == email, status)


    def d01(self):
        """One synthetic sale from the owner's asset to the project: each step by its own role, over HTTP, and refused to the others."""
        from egid_core.tests.asset_approval import approve

        tag, today = frappe.generate_hash(length=6), frappe.utils.nowdate()
        assets, brokerage = "egid_core.api.v1.assets.", "egid_core.api.v1.brokerage."
        self.actors["broker"] = self.sign_in("EGID Brokerage Officer", *self.account("EGID Brokerage Officer"))
        self.actors["system"] = self.sign_in("System Manager", *self.account("System Manager"))
        everyone = ("org_a", "org_b", "company", "guest", "finance", "owner", "expert", "verifier", "manager", "broker", "system")

        def state(record, field="status"):
            frappe.db.rollback()
            return frappe.db.get_value(*record, field)

        def sale():
            frappe.db.rollback()
            return [frappe.db.count(kind) for kind in (
                "EGID Industrial Asset", "EGID Asset Inquiry", "EGID Brokerage Case", "EGID Brokerage Mandate", "EGID Brokerage Offer",
                "EGID Brokerage Deal", "EGID Brokerage Commission", "EGID Project")]

        def step(label, who, attempt, others, record=None, expected=None, field="status"):
            """`others` try first and must change nothing. Then the right role does it once."""
            for other in others:
                if record:
                    self.refused_unchanged(f"{label} by {other}", lambda: attempt(self.actors[other]), record)
                else:
                    before = sale()
                    self.refused(f"{label} by {other}", attempt(self.actors[other]))
                    self.check(f"{label} by {other} left no record", sale() == before)
            answer = attempt(self.actors[who])
            self.check(f"{label} by {who}", answer.status_code == 200, f"{answer.status_code} {answer.text}")
            if expected:
                self.check(f"{label}: the record is {expected}", state(record, field) == expected, state(record, field))
            return answer.json().get("data") or answer.json().get("message") or {}

        def new(doctype, **values):
            return lambda actor: actor.record(doctype, verb="POST", json=values)

        def act(method, **values):
            return lambda actor: actor.call(method, **values)

        asset = ("EGID Industrial Asset", step("the asset is sent", "org_b", act(
            assets + "submit_asset", asset_title=f"Synthetic factory {tag}", asset_type="Factory", city="Synthetic", governorate="Synthetic",
            industrial_zone="Synthetic", area_sqm=1000, land_area_sqm=1000, transaction_type="Sale", asking_price=5000000, currency="EGP"),
            ("guest", "company", "finance"))["name"])
        step("the asset is verified", "verifier", act(assets + "review_asset", asset=asset[1], decision="Verified", notes="Synthetic"),
             ("org_b", "broker", "finance", "manager"), asset, "Verified", "verification_status")
        self.refused_unchanged("publishing before the review steps", lambda: self.actors["verifier"].call(
            assets + "publish_asset", asset=asset[1]), asset)
        approve(asset[1])  # the review steps have their own tests; here they are filled in directly
        frappe.db.commit()
        step("the asset is published", "verifier", act(assets + "publish_asset", asset=asset[1]),
             ("org_a", "org_b", "company", "guest", "finance", "owner", "expert", "manager", "broker"), asset, "Published", "publication_status")
        buyer = self.users["org_a"]
        inquiry = step("the buyer asks", "org_a", act(
            assets + "submit_inquiry", asset=asset[1], subject=f"Synthetic {tag}", contact_name="Synthetic", contact_phone="01000000001",
            contact_email=buyer, message="Synthetic", contact_data_consent=1), ("guest", "finance"))["name"]
        self.hidden("org_b", ("EGID Asset Inquiry", inquiry))
        outside = tuple(who for who in everyone if who != "broker")
        case = ("EGID Brokerage Case", step("the case opens", "broker", new(
            "EGID Brokerage Case", subject=f"Synthetic {tag}", source_inquiry=inquiry, industrial_asset=asset[1], client=buyer,
            request_type="Purchase", status="New"), outside)["name"])
        step("the case is qualified", "broker", act(brokerage + "qualify_brokerage_case", name=case[1], qualification_notes="Synthetic"),
             outside, case, "Qualified")
        mandate = ("EGID Brokerage Mandate", step("the mandate is written", "broker", new(
            "EGID Brokerage Mandate", mandate_reference=f"SYN-M-{tag}", brokerage_case=case[1], industrial_asset=asset[1], client=buyer,
            mandate_type="Purchase", exclusivity="Non-exclusive", commission_basis="Percentage", commission_payer="Owner or Lessor",
            disposal_right_checked=1, disposal_right_note="Synthetic", commission_value=2, currency="EGP", start_date=today,
            end_date=frappe.utils.add_days(today, 90), status="Draft"), outside)["name"])
        step("the mandate is sent for approval", "broker", act(brokerage + "submit_mandate", name=mandate[1]), outside, mandate, "Pending Approval")
        step("the mandate is approved", "system", act(brokerage + "approve_mandate", name=mandate[1]),
             tuple(who for who in everyone if who != "system"), mandate, "Active")
        offer = ("EGID Brokerage Offer", step("the offer is written", "broker", new(
            "EGID Brokerage Offer", offer_reference=f"SYN-O-{tag}", brokerage_case=case[1], mandate=mandate[1], industrial_asset=asset[1],
            submitted_by=buyer, amount=5000000, currency="EGP", status="Submitted"), outside)["name"])
        step("the offer is accepted", "broker", act(brokerage + "transition_offer", name=offer[1], status="Accepted"), outside, offer, "Accepted")
        deal = ("EGID Brokerage Deal", step("the deal is written", "broker", new(
            "EGID Brokerage Deal", deal_reference=f"SYN-D-{tag}", brokerage_case=case[1], mandate=mandate[1], accepted_offer=offer[1],
            industrial_asset=asset[1], client=buyer, agreed_amount=5000000, currency="EGP", status="Pending"), outside)["name"])
        commission = new("EGID Brokerage Commission", commission_reference=f"SYN-C-{tag}", deal=deal[1], currency="EGP", status="Pending")
        self.refused("a commission before the deal is complete", commission(self.actors["finance"]))
        from egid_core.tests.deals import paper, read_from_contract
        contract_file = paper(deal[1])
        frappe.db.commit()
        step("the deal is sent with its contract", "broker", act(brokerage + "complete_deal", name=deal[1], agreement_reference=f"SYN-A-{tag}", contract_file=contract_file),
             outside, deal, "Awaiting Contract Check")
        self.refused("a commission before somebody else has confirmed the deal", commission(self.actors["finance"]))
        if frappe.db.exists("EGID Deal Rule", {"kind": "Limit"}):  # an earlier suite on this site set one. This deal is then above it, and the owner confirms as without a limit
            self.check("the owner sets a small limit", self.actors["owner"].call("egid_core.api.v1.deal_rules.set_deal_limit", amount=1, currency="EGP", reason="Synthetic").ok)
        step("the deal is completed", "owner", act(brokerage + "confirm_deal", **read_from_contract(deal[1])),
             tuple(who for who in everyone if who != "owner"), deal, "Completed")
        self.check("the mandate and the case end with the deal", (state(mandate), state(case)) == ("Completed", "Won"))
        made = step("the commission is recorded", "finance", commission, tuple(who for who in everyone if who != "finance"))
        record = ("EGID Brokerage Commission", made["name"])
        self.check("the commission is 2% of the deal", (made["base_amount"], made["commission_amount"]) == (5000000, 100000), made)
        self.refused("a second commission for the deal", commission(self.actors["finance"]))
        for who in ("finance", "owner"):
            self.refused_unchanged(f"an invoice by {who} while it is not enabled", lambda: self.actors[who].call(
                brokerage + "issue_commission_invoice", name=record[1]), record)
            self.refused_unchanged(f"marking it paid by {who}", lambda: self.actors[who].record(*record, "PUT", json={"status": "Paid"}), record)
        project = step("the project starts", "manager", act(
            "egid_core.api.v1.projects.create_project_from_brokerage_deal", brokerage_deal=deal[1], project_title=f"Synthetic {tag}",
            project_type="Factory / Facility Development", project_summary="Synthetic"),
            ("org_a", "org_b", "company", "guest", "finance", "owner", "expert", "broker"))
        project = ("EGID Project", project["name"])
        self.check("the project belongs to the buyer", state(project, "client_user") == buyer)
        self.hidden("org_b", project)
        for private in (case, mandate, offer, deal, record):
            for who in ("org_a", "org_b", "company", "guest"):
                self.hidden(who, private)
        steps = frappe.get_all("EGID Governance Log", {"record_name": ["in", [case[1], mandate[1], offer[1], deal[1], record[1]]]}, "record_name", distinct=True)
        self.check("each record of the sale is in the governance log", len(steps) == 5, len(steps))


def run():
    if not (frappe.conf.allow_tests or frappe.conf.developer_mode):
        frappe.throw("Tenant acceptance creates synthetic accounts and runs on disposable test sites only.")
    frappe.local.conf.throttle_user_limit = 10000  # synthetic accounts, in this process only
    suite = Acceptance()
    suite.prepare()
    for number in range(1, 17):
        suite.case = f"T{number:02d}" if number < 16 else "T15-06"
        getattr(suite, suite.case.lower().replace("-", "_"))()
    for case in [f"S{number:02d}" for number in range(1, 14)] + ["V01", "C01", "H01", "L01", "D01"]:
        suite.case = case
        suite.fresh_minute()
        getattr(suite, suite.case.lower())()
    summary = {case: {"checks": len(rows), "failed": [row for row in rows if not row["passed"]]} for case, rows in suite.results.items()}
    print(json.dumps(summary, indent=1))
    failed = [case for case, row in summary.items() if row["failed"]]
    if failed:
        raise SystemExit("Tenant acceptance failed: " + ", ".join(failed))
    return "PASS"
