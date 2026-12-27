"""Isolation acceptance T01-T15 and T15-06 over real HTTP sessions, on a disposable site only.

Run with: bench --site <site> execute egid_core.tests.tenant_acceptance.run
Each case signs in as real accounts, and compares the database before and after every refused write.
"""
import json
import os
import secrets

import frappe
import requests

BASE = os.environ.get("EGID_ACCEPTANCE_URL", "http://127.0.0.1:8000")
SECRET = "SYNTHETIC-PRIVATE-B"
ACTORS = {
    "org_a": ("EGID Client", "Website User"), "org_b": ("EGID Client", "Website User"),
    "finance": ("EGID Finance Officer", "System User"), "owner": ("EGID Owner", "System User"),
    "expert": ("EGID Expert", "System User"), "verifier": ("EGID Verification Officer", "System User"),
    "manager": ("EGID Project Manager", "System User"), "company": ("EGID Company", "Website User"),
}
OUTSIDERS = ("org_a", "company", "guest")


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
        self.results.setdefault(self.case, []).append({"check": label, "passed": bool(passed), "detail": str(detail)[:160]})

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


def run():
    if not (frappe.conf.allow_tests or frappe.conf.developer_mode):
        frappe.throw("Tenant acceptance creates synthetic accounts and runs on disposable test sites only.")
    suite = Acceptance()
    suite.prepare()
    for number in range(1, 17):
        suite.case = f"T{number:02d}" if number < 16 else "T15-06"
        getattr(suite, suite.case.lower().replace("-", "_"))()
    summary = {case: {"checks": len(rows), "failed": [row for row in rows if not row["passed"]]} for case, rows in suite.results.items()}
    print(json.dumps(summary, indent=1))
    failed = [case for case, row in summary.items() if row["failed"]]
    if failed:
        raise SystemExit("Tenant acceptance failed: " + ", ".join(failed))
    return "PASS"
