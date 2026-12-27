"""Second look at the earlier stages, last one first: can something that was approved still change, or be approved by whoever prepared it? Authorised internal test, synthetic data only.

Run with: bench --site <site> execute egid_core.tests.review_attack_acceptance.run    (disposable sites only, the web server must run)

The ways came from a scan: every role tried to change every field of every kind of record in every state. As in deal_attack_acceptance, the state of the database counts, not the answer.
"""
import secrets

import frappe
from frappe.utils import add_days, now_datetime, nowdate

from egid_core.tests.deal_attack_acceptance import API, ASSET, PEOPLE, Deals, said

REQUEST, POLICY, SERVICE, STAGE, WORKFLOW, ITEM, EXPERT, PROJECT, INQUIRY = (
    "EGID Service Request", "EGID Finance Policy", "EGID Service Catalog Item", "EGID Project Stage Template", "EGID Operating Workflow Template", "EGID Site Item", "EGID Expert Profile",
    "EGID Project", "EGID Asset Inquiry")


class Reviews(Deals):
    wanted = {**PEOPLE, "second admin": "System Manager", "second buyer": "EGID Client"}

    # -- scenes -----------------------------------------------------------------------------------------------
    def request(self, kind="Consultation", fee=None, paid=None, reference=None, reviewed=False, by="finance"):
        from egid_core.api.v1 import requests

        name = self.by("buyer", lambda: requests.create_service_request(request_type=kind, subject="Synthetic", contact_name="Synthetic", contact_email=self.people["buyer"], preferred_channel="Email",
                                                                        contact_data_consent=1))["name"]
        if fee:
            self.by(by, lambda: requests.set_consultation_fee(name, fee))
        if paid:
            self.by(by, lambda: requests.record_consultation_payment(name, paid, "Manual Confirmation", confirmation_note="Synthetic", settlement_reference=reference))
        if reviewed:
            self.by("second finance", lambda: requests.review_service_request_financials(name, "Approved"))
            self.by("owner", lambda: requests.approve_service_request_financial_disclosure(name, "Approved"))
        frappe.db.commit()
        return name

    def booked(self):
        """A paid consultation with a confirmed appointment."""
        from egid_core.api.v1 import requests

        name = self.request(fee=100, paid=100, reviewed=True)
        when = add_days(now_datetime(), 400 + secrets.randbelow(9000))
        self.by("buyer", lambda: requests.request_consultation_slot(name, when))
        self.by("manager", lambda: requests.confirm_consultation_appointment(name))
        frappe.db.commit()
        return name

    def costed(self):
        """A service whose cost finance confirmed and the owner approved."""
        from egid_core.api.v1 import requests

        name, paper = self.request("Service Request"), self.paper()
        self.by("finance", lambda: requests.confirm_service_cost(name, 1000, paper))
        self.by("second finance", lambda: requests.review_service_request_financials(name, "Approved"))
        self.by("owner", lambda: requests.approve_service_request_financial_disclosure(name, "Approved"))
        frappe.db.commit()
        return name

    def paper(self):
        file = frappe.get_doc({"doctype": "File", "file_name": f"synthetic-{secrets.token_hex(4)}.txt", "content": "synthetic " + secrets.token_hex(8), "is_private": 1}).insert(ignore_permissions=True)
        frappe.db.commit()
        return file.file_url

    def policy(self, who="admin"):
        name = self.new(who, POLICY, policy_code="SYN" + secrets.token_hex(3), policy_name="Synthetic", policy_version=1, policy_basis="Percentage", policy_value=2, effective_from=nowdate(), status="Draft")
        frappe.db.commit()
        return name

    def service(self, until="Approved"):
        from egid_core.api.v1 import content

        name = self.new("manager", SERVICE, service_code="syn_" + secrets.token_hex(4), title_ar="خدمة", category_ar="فئة", description_ar="وصف", limitations_ar="حدود", availability_status="متاحة")
        self.by("manager", lambda: content.submit_service_for_review(name))
        if until in ("Approved", "Published"):
            self.by("admin", lambda: content.review_service_catalog_item(name, "Approved", "Approved"))
        if until == "Published":
            self.by("admin", lambda: content.publish_service_catalog_item(name))
        frappe.db.commit()
        return name

    def template(self, kind, published=True):
        from egid_core.api.v1 import rc7_catalog

        tag = "SYN" + secrets.token_hex(3)
        values = dict(template_code=tag, sequence=900, description_ar="وصف", mapped_lifecycle_stage="Planning") if kind == STAGE else dict(workflow_code=tag, steps_json="[]")
        name = self.new("manager", kind, title_ar="قالب", **values)
        if published:
            if kind == STAGE:
                self.by("admin", lambda: rc7_catalog.approve_rc7_stage_mapping(name, "Approved"))
            self.by("admin", lambda: (rc7_catalog.review_rc7_reference_template(kind, name, "Approved"), rc7_catalog.publish_rc7_reference_template(kind, name)))
        frappe.db.commit()
        return name

    def item(self):
        from egid_core.api.v1 import site_content

        name = self.new("manager", ITEM, kind="Service", title_ar="بند", title_en="Item", details_ar="نص", details_en="Text", points_ar="نقطة", points_en="Point")
        self.by("owner", lambda: site_content.approve_item(name))
        frappe.db.commit()
        return name

    def project(self):
        """An active project with one finished milestone."""
        name = self.new("manager", PROJECT, project_title="Synthetic", project_type="Factory / Facility Development", project_manager=self.people["manager"], client_name="Synthetic", client_user=self.people["buyer"], project_summary="Synthetic")
        row = frappe.get_doc({"doctype": "EGID Project Milestone", "parent": name, "parenttype": PROJECT, "parentfield": "milestones", "idx": 1, "milestone_title": "Synthetic", "status": "Completed",
                              "lifecycle_stage": frappe.db.get_value(PROJECT, name, "project_stage"), "completed_on": nowdate(), "completed_by": self.people["verifier"]})
        row.db_insert()
        frappe.db.set_value(PROJECT, name, "project_status", "Active")
        frappe.db.commit()
        return name

    def screen(self, doctype, name):
        """What the approver's page sends: which record it shows, and from which moment."""
        return f"{doctype}|{name}|{self.now(doctype, name, 'modified')}"

    # -- attacks: money --------------------------------------------------------------------------------------------
    def consultations(self):
        """The fee and the cost that the client sees, and the payments that count for them."""
        review, finance = API + "requests.review_service_request_financials", self.at["finance"]
        alone = self.request(fee=100, paid=100)
        yield "payment of a consultation reviewed by the officer who recorded it", "cannot also decide", lambda: finance.call(review, name=alone, decision="Approved"), lambda: self.now(REQUEST, alone, "finance_review_status") == "Approved"
        yield "the same through the older address", "cannot also decide", lambda: finance.call(API + "finance_approvals.finance_review_consultation_payment", service_request=alone, decision="Approved"), lambda: self.now(REQUEST, alone, "finance_review_status") == "Approved"
        fee = self.request(fee=100)
        yield "fee reviewed by the officer who set it", "cannot also decide", lambda: finance.call(review, name=fee, decision="Approved"), lambda: self.now(REQUEST, fee, "finance_review_status") == "Approved"
        reference = "TRF-" + secrets.token_hex(4)
        self.request(fee=100, paid=50, reference=reference)
        second = self.request(fee=100)
        pay = dict(name=second, amount=50, confirmation_type="Manual Confirmation", confirmation_note="Received", settlement_reference=reference)
        yield "one bank transfer counted for two consultations", "already recorded", lambda: finance.call(API + "requests.record_consultation_payment", **pay), lambda: self.now(REQUEST, second, "consultation_amount_paid") > 0
        sale = self.sale()
        yield "the same transfer counted for a commission as well", "already recorded", lambda: finance.call(API + "brokerage.record_commission_receipt", commission=sale.commission, amount=50, currency="EGP", confirmation_type="Manual Confirmation",
                                                                                                              confirmation_note="Received", payment_reference=reference), lambda: self.exists("EGID Brokerage Payment Receipt", commission=sale.commission)

    def policies(self):
        """A rate that the company works with."""
        admin, name, forged = self.at["admin"], self.policy(), {"status": "Approved", "approved_by": self.people["owner"], "approved_on": str(now_datetime())}
        for way, attempt in self.channels("admin", POLICY, name, **forged):
            yield f"finance policy approved by whoever wrote it, through {way}, in the owner's name", "", attempt, lambda: self.now(POLICY, name, "status") == "Approved"
            frappe.db.set_value(POLICY, name, {"status": "Draft", "approved_by": None, "approved_on": None})
            frappe.db.commit()
        yield "finance policy stored as approved from the start", "", lambda: admin.record(POLICY, verb="POST", json=dict(policy_code="SYN-NEW-" + self.password[:6], policy_name="x", policy_version=1, policy_basis="Percentage", policy_value=1,
                                                                                                                  effective_from=str(nowdate()), **forged)), lambda: self.exists(POLICY, policy_code="SYN-NEW-" + self.password[:6], status="Approved")
        used = self.policy()
        self.by("second admin", lambda: __import__("egid_core.api.v1.finance", fromlist=["x"]).approve_finance_policy(used))
        frappe.db.commit()
        yield "approved finance policy changed", "", lambda: admin.record(POLICY, used, "PUT", json={"policy_value": 9}), lambda: self.now(POLICY, used, "policy_value") == 9
        yield "approved finance policy retired by the form instead of the step", "", lambda: admin.record(POLICY, used, "PUT", json={"status": "Retired"}), lambda: self.now(POLICY, used, "status") == "Retired"

    # -- attacks: what visitors and clients see ----------------------------------------------------------------------
    def contents(self):
        """An approval belongs to the text that was read. Another text needs another approval."""
        cost = self.costed()
        paper = self.paper()
        yield "cost of a service changed after the owner approved it, and still shown as approved", "", lambda: self.at["finance"].call(API + "requests.confirm_service_cost", name=cost, service_cost=1, confirmation_file=paper), lambda: (
            self.now(REQUEST, cost, "service_cost") == 1 and self.now(REQUEST, cost, "owner_approval_status") == "Approved")
        for state in ("Approved", "Published"):
            for who in ("manager", "admin"):
                name = self.service(state)
                yield f"text of a service changed by the {who} while it is {state.lower()}", "", lambda: self.at[who].record(SERVICE, name, "PUT", json={"description_ar": "نص آخر"}), lambda: (
                    self.now(SERVICE, name, "description_ar") == "نص آخر" and self.now(SERVICE, name, "publication_status") == state)
        waiting = self.service("In Review")
        yield "service made free of the legal review while it is reviewed", "", lambda: self.at["manager"].record(SERVICE, waiting, "PUT", json={"requires_legal_review": 1}), lambda: (
            self.now(SERVICE, waiting, "requires_legal_review") == 1 and self.now(SERVICE, waiting, "publication_status") == "In Review")
        for kind in (STAGE, WORKFLOW):
            name = self.template(kind)
            yield f"text of a published {kind} changed", "", lambda: self.at["manager"].record(kind, name, "PUT", json={"title_ar": "نص آخر"}), lambda: self.now(kind, name, "title_ar") == "نص آخر" and self.now(kind, name, "publication_status") == "Published"
        own = self.new("admin", WORKFLOW, title_ar="قالب", workflow_code="SYN" + secrets.token_hex(3), steps_json="[]")
        frappe.db.commit()
        yield "template approved by whoever wrote it", "prepared this record", lambda: self.at["admin"].call(API + "rc7_catalog.review_rc7_reference_template", doctype=WORKFLOW, name=own, decision="Approved"), lambda: self.now(WORKFLOW, own, "review_status") == "Approved"
        item = self.item()
        yield "points of approved site content changed, and still shown as approved", "", lambda: self.at["manager"].record(ITEM, item, "PUT", json={"points_ar": "وعد آخر"}), lambda: (
            self.now(ITEM, item, "points_ar") == "وعد آخر" and self.now(ITEM, item, "review_status") == "Approved")

    def old_pages(self):
        """The approver has the page open while somebody changes the text."""
        text = self.text()
        seen = self.screen("EGID Document Template", text)
        yield "contract text approved from a page that shows an older text", "changed after you opened it", lambda: (self.at["manager"].record("EGID Document Template", text, "PUT", json={"body": "<p>Another text</p>"}),
            self.at["owner"].call(API + "documents.approve_template", name=text, reviewed_by_name="Synthetic", egid_seen=seen))[1], lambda: self.now("EGID Document Template", text, "status") == "Approved"
        asset = self.waiting_asset()
        before = self.screen(ASSET, asset)
        yield "asset approved by the owner from a page that shows another price", "changed after you opened it", lambda: (self.at["verifier"].record(ASSET, asset, "PUT", json={"asking_price": 1}),
            self.at["owner"].call("egid_core.asset_steps.record_step", asset=asset, step="Owner Approval", result="Passed", egid_seen=before))[1], lambda: self.now(ASSET, asset, "approval_status") == "Approved"

    def people_and_projects(self):
        """Who reviewed, what a client wrote, and which client a project belongs to."""
        expert = self.new("verifier", EXPERT, provider_name="Synthetic " + secrets.token_hex(3), provider_type=self.option(EXPERT, "provider_type"), service_category=self.option(EXPERT, "service_category"), approval_status="Approved")
        frappe.db.commit()
        yield "somebody else named as the reviewer of an expert", "", lambda: self.at["verifier"].record(EXPERT, expert, "PUT", json={"reviewed_by": self.people["owner"]}), lambda: self.now(EXPERT, expert, "reviewed_by") == self.people["owner"]
        inquiry = self.now("EGID Brokerage Case", self.sale("case").case, "source_inquiry")
        for field, value in (("message", "He does not want it any more"), ("contact_phone", "01000000009")):
            yield f"{field} of a client's inquiry rewritten by the broker", "", lambda: self.at["broker"].record(INQUIRY, inquiry, "PUT", json={field: value}), lambda: self.now(INQUIRY, inquiry, field) == value
        project = self.project()
        yield "running project handed to another client by the manager alone", "", lambda: self.at["manager"].record(PROJECT, project, "PUT", json={"client_user": self.people["second buyer"]}), lambda: self.now(PROJECT, project, "client_user") == self.people["second buyer"]
        rows = self.at["manager"].record(PROJECT, project).json()["data"]["milestones"]
        yield "finished milestone rewritten, with another person as the one who confirmed it", "", lambda: self.at["manager"].record(PROJECT, project, "PUT", json={"milestones": [{**rows[0], "completed_by": self.people["owner"], "completed_on": "2020-01-01"}]}), lambda: (
            frappe.db.get_value("EGID Project Milestone", rows[0]["name"], "completed_by") == self.people["owner"])

    def same_moment(self):
        """Many clients ask at once. Telling the staff must not cost a client the request."""
        import time
        from concurrent.futures import ThreadPoolExecutor

        clients = [self.people["buyer"], self.people["second buyer"]]
        stored = lambda: frappe.db.count(REQUEST, {"requested_by": ["in", clients]})
        ask = lambda number: self.at["buyer" if number % 2 else "second buyer"].call(API + "requests.create_service_request", request_type="Consultation", subject="Synthetic", contact_name="Synthetic", contact_email=self.people["buyer"],
                                                                                    preferred_channel="Email", contact_data_consent=1)
        with ThreadPoolExecutor(12) as pool:
            before = stored()
            answers = [answer.status_code for answer in pool.map(ask, range(24))]
            frappe.db.rollback()
            self.verdict("24 requests of two clients at the same moment", answers.count(200) == 24 == stored() - before, f"{sorted(set(answers))} stored {stored() - before}")
            # The exact meeting of two transactions: one holds the notices of the manager and then needs the next number, the other holds the number and then tells the manager.
            series = "EGID-REQ-" + nowdate()[:4] + "-"
            frappe.get_doc("Notification Settings", self.people["manager"])
            before = stored()
            frappe.db.rollback()
            frappe.db.sql("select name from `tabNotification Settings` where name = %s for update", self.people["manager"])
            frappe.db.sql("insert into `tabSeries` (name, current) values " + ", ".join(f"('SYN-{secrets.token_hex(8)}', 0)" for _row in range(500)))  # the longer one of two transactions survives
            waiting = pool.submit(ask, 1)
            time.sleep(3)
            frappe.db.sql("select current from `tabSeries` where name = %s for update", series)
            time.sleep(1)
            frappe.db.rollback()
            answer = waiting.result()
            self.verdict("a client's request meets another transaction that needs the same two rows", answer.ok and stored() == before + 1, f"{answer.status_code} {'' if answer.ok else said(answer)} stored {stored() - before}")
            told = frappe.db.count("Notification Log", {"for_user": self.people["manager"], "document_type": REQUEST})
            self.verdict("and the manager is told about every one of them", told >= 25, f"{told} notices")

    @staticmethod
    def option(doctype, field):
        kind = frappe.get_meta(doctype).get_field(field)
        return next(option for option in (kind.options or "").split("\n") if option) if kind.fieldtype == "Select" else frappe.get_all(kind.options, pluck="name", limit=1)[0] if kind.fieldtype == "Link" else "Synthetic"

    # -- the lawful way -----------------------------------------------------------------------------------------------
    def lawful(self):
        review = API + "requests.review_service_request_financials"
        name = self.request(fee=100, paid=100)
        yield "second officer reviews a paid consultation", lambda: self.at["second finance"].call(review, name=name, decision="Approved"), lambda: self.now(REQUEST, name, "finance_review_status") == "Approved"
        yield "owner approves it", lambda: self.at["owner"].call(API + "requests.approve_service_request_financial_disclosure", name=name, decision="Approved"), lambda: self.now(REQUEST, name, "owner_approval_status") == "Approved"
        cost, paper = self.costed(), self.paper()
        yield "finance corrects a cost, and it goes back to the review", lambda: self.at["finance"].call(API + "requests.confirm_service_cost", name=cost, service_cost=900, confirmation_file=paper), lambda: (
            self.now(REQUEST, cost, "service_cost") == 900 and self.now(REQUEST, cost, "finance_review_status") == "Pending Review")
        booked = self.booked()
        yield "client moves a confirmed appointment, and the manager confirms the new time", lambda: self.moved(booked), lambda: (
            self.now(REQUEST, booked, "consultation_appointment_status") == "Confirmed" and frappe.db.count("Event", {"reference_docname": booked, "status": ["!=", "Cancelled"]}) == 1)
        policy = self.policy()
        yield "another administrator approves a finance policy", lambda: self.at["second admin"].call(API + "finance.approve_finance_policy", name=policy), lambda: (self.now(POLICY, policy, "status"), self.now(POLICY, policy, "approved_by")) == ("Approved", self.people["second admin"])
        yield "and retires it", lambda: self.at["second admin"].call(API + "finance.retire_finance_policy", name=policy), lambda: self.now(POLICY, policy, "status") == "Retired"
        service = self.service("Published")
        yield "manager changes a published service, and it waits for the review again", lambda: self.at["manager"].record(SERVICE, service, "PUT", json={"description_ar": "نص آخر"}), lambda: self.now(SERVICE, service, "publication_status") == "Draft"
        still = self.service("Published")
        yield "availability changes without a new review", lambda: self.at["manager"].call(API + "content.set_service_availability", name=still, availability_status="متاحة بشروط", reason="Synthetic"), lambda: self.now(SERVICE, still, "publication_status") == "Published"
        text = self.text()
        yield "owner approves the contract text on the screen", lambda: self.at["owner"].call(API + "documents.approve_template", name=text, reviewed_by_name="Synthetic", egid_seen=self.screen("EGID Document Template", text)), lambda: (
            self.now("EGID Document Template", text, "status") == "Approved")
        project = self.project()
        yield "manager keeps working on a running project", lambda: self.at["manager"].record(PROJECT, project, "PUT", json={"project_summary": "More"}), lambda: self.now(PROJECT, project, "project_summary") == "More"
        inquiry = self.now("EGID Brokerage Case", self.sale("case").case, "source_inquiry")
        yield "broker works on an inquiry", lambda: self.at["broker"].call(API + "assets.update_inquiry", inquiry=inquiry, status="Contacted"), lambda: self.now(INQUIRY, inquiry, "status") == "Contacted"

    def moved(self, name):
        answer = self.at["buyer"].call(API + "requests.request_consultation_slot", name=name, requested_datetime=str(add_days(now_datetime(), 10000 + secrets.randbelow(9000))))
        return self.at["manager"].call(API + "requests.confirm_consultation_appointment", name=name) if answer.ok else answer


RECORDED = ("consultations", "policies")
PARTS = (*RECORDED, "contents", "old_pages", "people_and_projects", "same_moment", "lawful")


def run(part=None):
    if not (frappe.conf.allow_tests or frappe.conf.developer_mode):
        frappe.throw("Attacks run on disposable test sites only.")
    frappe.local.conf.throttle_user_limit = 100000  # synthetic accounts, in this process only
    suite = Reviews()
    suite.prepare()
    for name in [part] if part else PARTS:
        getattr(suite, {"lawful": "run_lawful"}.get(name, name))() if name in ("lawful", "same_moment") else suite.run_attacks(getattr(suite, name), name in RECORDED)
    print(f"review checks {suite.checks} failed {suite.failed}")
    if suite.failed:
        raise SystemExit("Attacks on the earlier stages failed")
    return "PASS"
