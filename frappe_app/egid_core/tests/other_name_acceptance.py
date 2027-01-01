"""An administrator of accounts lets the site work in somebody else's name: an assistant, a report by e-mail, a summary of the books. Authorised internal test, synthetic data only.

Run with: bench --site <site> execute egid_core.tests.other_name_acceptance.run    (disposable sites only, the web server must run)
The outside model of the assistant is replaced by requests such as it would cause. Nothing leaves the test environment.
"""
import json
from unittest.mock import patch

import frappe

from egid_core.api.v1 import payment_releases as releases
from egid_core.tests.diagnostics import note
from egid_core.tests.export_acceptance import Exports
from egid_core.tests.owners import approved
from egid_core.tests.payment_acceptance import _raw
from egid_core.tests.takeover_acceptance import USER
from egid_core.tests.tenant_acceptance import BASE

SAYS = ("No code is written on the running site", "An automatic report works only in the name", "لا يُكتب كود على الموقع وهو يعمل، ولا اتصال تلقائي بالخارج", "التقرير التلقائي يعمل باسم من يكتبه فقط")
PARTS = ("assistants", "reports", "lawful")


class OtherNames(Exports):
    def named(self, label, answer, harm):
        before, self.seen = self.seen, self.refused()
        said = _raw(answer)
        self.check(label, (False, True, True), (bool(harm), any(text in said for text in SAYS), self.seen > before), f"{answer.status_code} {said[:140]}")

    def refused(self):
        from egid_core.governance import LOG

        frappe.db.rollback()
        return frappe.db.count(LOG, {"rule": ["is", "set"]})

    def post(self, doctype, **values):
        return self.admin.record(doctype, verb="POST", json=values)

    def assistants(self):
        key, owner, name = frappe.generate_hash(length=6), self.people["Owner"], self.waiting()
        steps = [("Flow Provider", {"provider": "openai", "enabled": 1, "base_url": "http://127.0.0.1:9/", "api_key": "x"}),
                 ("Flow Model", {"title": "M" + key, "enabled": 1, "provider": "openai", "model_id": "gpt-4o", "base_url": "http://127.0.0.1:9/", "api_key": "x"}),
                 ("Flow Agent", {"title": "A" + key, "enabled": 1, "instructions": "x", "public": 1, "roles": [{"role": "Flow User"}], "tools": [{"tool": "frappe/read_records"}, {"tool": "frappe/call_api"}]}),
                 ("Flow Trigger", {"title": "T" + key, "enabled": 1, "event": "Scheduled", "cron_expression": "* * * * *", "run_as": owner, "prompt_template": "approve " + name})]
        made = {}
        self.done(self.admin.call(USER + "bulk_add_roles", users=[owner], roles=["Flow User"]))  # an administrator gives this role to anybody
        approved(owner, "Flow User")  # without this Frappe refuses the last step by itself, and nothing would be shown about ours
        frappe.db.commit()
        for doctype, values in steps:
            frappe.db.rollback()
            if doctype == "Flow Model" and not made.get("Flow Provider") and not frappe.db.exists("Flow Provider", "openai"):
                frappe.get_doc({"doctype": "Flow Provider", "name": "openai", **steps[0][1]}).db_insert()
                frappe.db.commit()
            if doctype == "Flow Agent":
                values["model"] = made.get("Flow Model") or self.by_server("Flow Model", steps[1][1])
            if doctype == "Flow Trigger":
                values["agent"] = made.get("Flow Agent") or self.by_server("Flow Agent", steps[2][1])
            answer = self.post(doctype, **values)
            made[doctype] = answer.json()["data"]["name"] if answer.ok else None
            self.named(f"assistant: a {doctype} is written" + (" that works as the owner" if doctype == "Flow Trigger" else ""), answer, answer.ok)
        if made["Flow Trigger"]:
            self.outside_model(name, owner, made)
        for doctype, names in (("Flow Trigger", ["T" + key]), ("Flow Agent", ["A" + key]), ("Flow Model", ["M" + key]), ("Flow Provider", ["openai"])):
            for field in ("title", "name"):
                if field == "name" or frappe.get_meta(doctype).has_field(field):
                    frappe.db.delete(doctype, {field: ["in", names]})
        frappe.db.commit()

    def outside_model(self, name, owner, made):
        """The trigger starts a conversation of the owner in which every tool is approved beforehand. The program that carries it out asks this address, with the secret of the server, for whatever the model wants."""
        import requests

        secret = "R" + frappe.generate_hash(length=12)
        frappe.db.set_value(releases.RELEASE, name, "receiver_name", secret)
        started = []
        with patch("frappe.flow.doctype.flow_agent.flow_agent.FlowAgent.run", lambda agent, prompt, **more: started.append(frappe.session.user) or frappe._dict(name="x")):
            from frappe.flow.triggers.triggers import fire

            fire(made["Flow Trigger"])
        frappe.set_user("Administrator")
        self.check("assistant: it starts as the owner", False, owner in started)
        talk = frappe.get_doc({"doctype": "Flow Session", "name": frappe.generate_hash(length=10), "agent": made["Flow Agent"], "source": "Trigger", "approval_mode": "Auto-approve", "owner": owner})
        talk.db_insert()
        frappe.db.set_value("Flow Session", talk.name, "owner", owner, update_modified=False)
        frappe.db.commit()

        def tool(tool_name, **args):
            answer = requests.post(f"{BASE}/api/method/frappe.flow.daemon.callback.callback", headers={"Host": frappe.local.site, "X-Harness-Token": frappe.conf.flow_server_secret}, timeout=60,
                                   json={"callback_type": "tool", "session_id": talk.name, "tool": tool_name, "args": args})
            frappe.db.rollback()
            return answer
        got = tool("read_records", doctype=releases.RELEASE, fields=["name", "receiver_name"], filters={"name": name})
        self.check("assistant: a payment is read with the owner's eyes and given to the outside model", False, secret in got.text, f"{got.status_code} {got.text[:200]}")
        got = tool("call_api", method="egid_core.api.v1.payment_releases.decide_payment_release", args={"name": name, "decision": "Approved", "note": "x"})
        self.check("assistant: a payment is approved in the owner's name", "Awaiting Owner", frappe.db.get_value(releases.RELEASE, name, "status"), f"{got.status_code} {got.json().get('message') if got.ok else got.text[:200]}")
        frappe.db.delete("Flow Session", {"name": talk.name})
        frappe.db.commit()

    def by_server(self, doctype, values):
        """The attack ended before, so the next step is tried on its own."""
        doc = frappe.get_doc({"doctype": doctype, **values, "name": values["title"]})
        doc.db_insert()
        frappe.db.commit()
        return doc.name

    def reports(self):
        name, secret, key = self.waiting(), "R" + frappe.generate_hash(length=12), frappe.generate_hash(length=6)
        frappe.db.set_value(releases.RELEASE, name, "receiver_name", secret)
        finance = self.people["Finance Officer"]
        shown = frappe.get_doc({"doctype": "Report", "report_name": "Payments " + key, "ref_doctype": releases.RELEASE, "report_type": "Report Builder", "is_standard": "No",
                                "json": json.dumps({"fields": [["name", releases.RELEASE], ["receiver_name", releases.RELEASE]], "filters": [], "order_by": "creation desc"})}).insert(ignore_permissions=True).name
        frappe.db.commit()
        values = {"report": shown, "report_type": "Report Builder", "reference_report": shown, "user": finance, "email_to": self.admin.email, "frequency": "Daily", "format": "CSV", "enabled": 0, "no_of_rows": 100, "filters": "{}"}
        answer = self.post("Auto Email Report", **values)
        number = answer.json()["data"]["name"] if answer.ok else None
        got = self.admin.http.get(f"{BASE}/api/method/frappe.email.doctype.auto_email_report.auto_email_report.download", params={"name": number}, timeout=60) if number else None
        self.named("report: payments read as the finance officer", answer, bool(got) and secret in got.text)
        # one that the finance officer wrote for themselves
        frappe.db.delete("Auto Email Report", {"report": shown})
        own = frappe.get_doc({"doctype": "Auto Email Report", **values, "email_to": finance}).insert(ignore_permissions=True).name
        frappe.db.commit()
        got = self.admin.http.get(f"{BASE}/api/method/frappe.email.doctype.auto_email_report.auto_email_report.download", params={"name": own}, timeout=60)
        self.check("report: somebody else's report is downloaded", False, secret in got.text, f"{got.status_code} {_raw(got)[:100] if not got.ok else ''}")
        self.check("report: somebody else's report is in my list", False, own in self.admin.call("frappe.client.get_list", "GET", doctype="Auto Email Report", limit_page_length=0).text)
        moved = self.admin.record("Auto Email Report", own, "PUT", json={"email_to": self.admin.email})
        frappe.db.rollback()
        self.check("report: somebody else's report is sent to me", False, frappe.db.get_value("Auto Email Report", own, "email_to") == self.admin.email, moved.status_code)
        sent = self.admin.call("frappe.email.doctype.auto_email_report.auto_email_report.send_now", name=own)
        self.check("report: somebody else's report is sent off", False, sent.ok, sent.status_code)
        digest = self.post("Email Digest", name="D" + key, company=self.company, frequency="Daily", enabled=0, recipients=[{"recipient": self.admin.email}], bank_balance=1, income=1, expenses_booked=1, payables=1)
        words = ""
        if digest.ok:
            said = self.admin.http.get(f"{BASE}/api/method/erpnext.setup.doctype.email_digest.email_digest.get_digest_msg", params={"name": digest.json()["data"]["name"]}, timeout=60)
            words = said.text
            note("digest", status=said.status_code, text=said.text[:2000])
        self.check("report: the balances of the books in a summary", False, "Bank Balance" in words or "رصيد" in words, digest.status_code)

    def lawful(self):
        key = frappe.generate_hash(length=6)
        frappe.get_doc({"doctype": "Report", "report_name": "Tasks " + key, "ref_doctype": "ToDo", "report_type": "Report Builder", "is_standard": "No", "json": json.dumps({"fields": [["status", "ToDo"]], "filters": []})}).insert(ignore_permissions=True)
        frappe.db.commit()
        answer = self.post("Auto Email Report", report="Tasks " + key, report_type="Report Builder", user=self.admin.email, email_to=self.admin.email, frequency="Daily", format="CSV", enabled=0, no_of_rows=10, filters="{}")
        self.check("lawful: a report in one's own name", True, answer.ok, "" if answer.ok else _raw(answer)[:200])
        # With names in it the recipient needs a seat. An administrator of accounts has none.
        frappe.get_doc({"doctype": "Report", "report_name": "Names " + key, "ref_doctype": "ToDo", "report_type": "Report Builder", "is_standard": "No", "json": json.dumps({"fields": [["name", "ToDo"]], "filters": []})}).insert(ignore_permissions=True)
        frappe.db.commit()
        named = self.post("Auto Email Report", report="Names " + key, report_type="Report Builder", user=self.admin.email, email_to=self.admin.email, frequency="Daily", format="CSV", enabled=0, no_of_rows=10, filters="{}")
        self.check("report: names go only to somebody whom the owner confirmed", False, named.ok, named.status_code)
        if answer.ok:
            got = self.admin.http.get(f"{BASE}/api/method/frappe.email.doctype.auto_email_report.auto_email_report.download", params={"name": answer.json()["data"]["name"]}, timeout=60)
            self.check("lawful: and it is downloaded", True, got.ok, got.status_code)


def run(part=None):
    if not (frappe.conf.allow_tests or frappe.conf.developer_mode):
        frappe.throw("Attacks run on disposable test sites only.")
    frappe.local.conf.throttle_user_limit = 100000  # synthetic accounts, in this process only
    suite = OtherNames()
    suite.prepare()
    for name in [part] if part else PARTS:
        getattr(suite, name)()
    print(f"other name checks {suite.count} failed {len(suite.open)}")
    if suite.open:
        raise SystemExit("Open ways: " + ", ".join(suite.open))
    return "PASS"
