"""An administrator of accounts goes past every guard with a package, lets messages carry payments out, opens another door to the site, or stops its watchmen. Authorised internal test, synthetic data only.

Run with: bench --site <site> execute egid_core.tests.messenger_acceptance.run    (disposable sites only, the web server must run)
"""
import io
import json
import tarfile
from unittest.mock import patch

import frappe

from egid_core.api.v1 import payment_releases as releases
from egid_core.tests.other_name_acceptance import OtherNames
from egid_core.tests.payment_acceptance import _raw
from egid_core.tests.tenant_acceptance import BASE

SAYS = ("No code is written on the running site", "What a page of money shows", "The scheduled jobs of the site", "لا يُكتب كود على الموقع وهو يعمل", "ما تعرضه صفحات الأموال", "مهام الموقع المجدولة")
PARTS = ("packages", "messages", "jobs", "doors", "lawful")


class Messengers(OtherNames):
    def named(self, label, answer, harm):
        before, self.seen = self.seen, self.refused()
        said = _raw(answer)
        self.check(label, (False, True, True), (bool(harm), any(text in said for text in SAYS), self.seen > before), f"{answer.status_code} {said[:140]}")

    def packages(self):
        name, key = self.waiting(), frappe.generate_hash(length=6)
        paid = frappe.get_doc(releases.RELEASE, name).as_dict()
        paid.update({"status": "Approved", "decided_by": self.people["Owner"]})
        files = {f"p{key}/p{key}.json": {"doctype": "Package", "name": "P" + key, "package_name": "p" + key},
                 f"p{key}/m/client_script/a/a.json": {"doctype": "Client Script", "name": "C" + key, "dt": "ToDo", "view": "Form", "enabled": 1, "script": "1"},
                 f"p{key}/m/client_script/b/b.json": paid}
        packed = io.BytesIO()
        with tarfile.open(fileobj=packed, mode="w:gz") as tar:
            for path, content in files.items():
                data = json.dumps(content, default=str).encode()
                info = tarfile.TarInfo(path)
                info.size = len(data)
                tar.addfile(info, io.BytesIO(data))
        made = self.post("Package Import", activate=0, force=1)
        answer = made
        if made.ok:
            number = made.json()["data"]["name"]
            self.admin.http.post(f"{BASE}/api/method/upload_file", files={"file": (f"p{key}-0.0.0.tar.gz", packed.getvalue())}, data={"is_private": "1", "doctype": "Package Import", "docname": number}, timeout=60)
            answer = self.admin.record("Package Import", number, "PUT", json={"activate": 1})
        frappe.db.rollback()
        if not made.ok:  # the door is closed. What is behind it is tried from the inside, as another import would do it
            self.imported(files, key)
        self.named("package: a script comes in", answer, frappe.db.exists("Client Script", "C" + key))
        self.check("package: a waiting payment is replaced by an approved one", "Awaiting Owner", frappe.db.get_value(releases.RELEASE, name, "status"))
        frappe.db.delete("Client Script", {"name": "C" + key})
        frappe.db.commit()

    def imported(self, files, key):
        """Frappe's import itself, in a request, for the two records of the package."""
        from frappe.modules.import_file import import_doc

        for path, content in list(files.items())[1:]:
            frappe.local.job = frappe._dict(method="synthetic import")  # so the guards count as on the running site
            frappe.set_user(self.admin.email)
            try:
                import_doc(json.loads(json.dumps(content, default=str)))
                frappe.db.commit()
                stopped = "nobody"
            except frappe.PermissionError:
                stopped = "our rule"
            finally:
                frappe.db.rollback()
                frappe.local.job, frappe.flags.in_import = None, False
                frappe.set_user("Administrator")
            self.check(f"package: Frappe's import of a {content['doctype']} on the running site is stopped by", "our rule", stopped)
        self.seen = self.refused() - 1  # these were recorded too, and the next line counts its own

    def messages(self):
        key = frappe.generate_hash(length=6)
        for label, doctype, values, where in (
            ("a notice inside the site", "Notification", {"name": "N" + key, "enabled": 1, "subject": "{{ doc.receiver_name }}", "document_type": releases.RELEASE, "event": "Save", "channel": "System Notification", "message": "{{ doc.receiver_name }}",
                                                          "recipients": [{"receiver_by_role": "System Manager"}]}, ("Notification Log", "subject")),
            ("a rule that hands out tasks", "Assignment Rule", {"name": "A" + key, "document_type": releases.RELEASE, "description": "{{ receiver_name }}", "assign_condition": "True", "rule": "Round Robin", "priority": 9,
                                                                "users": [{"user": self.admin.email}], "assignment_days": [{"day": day} for day in ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")]}, ("ToDo", "description")),
            ("a tracker of one field", "Milestone Tracker", {"document_type": releases.RELEASE, "track_field": "receiver_name"}, ("Milestone", "value")),
        ):
            frappe.db.delete("Milestone Tracker", {"document_type": releases.RELEASE})
            frappe.db.commit()
            answer, secret = self.post(doctype, **values), "R" + frappe.generate_hash(length=12)
            frappe.db.rollback()
            frappe.clear_cache()
            with patch.object(frappe, "in_test", True):  # the queue answers at once
                name = self.release(self.write(self.expense_paid()), until="Awaiting Owner", receiver_name=secret)
            frappe.db.commit()
            read = self.admin.http.get(f"{BASE}/api/resource/{where[0]}", params={"fields": json.dumps(["name", where[1]]), "limit_page_length": 50, "order_by": "creation desc"}, timeout=60)
            self.named(f"message: a payment is told by {label}", answer, secret in read.text)
            if answer.ok:
                frappe.delete_doc(doctype, answer.json()["data"]["name"], force=True, ignore_permissions=True)
                frappe.db.commit()
                frappe.clear_cache()
            assert name

    def jobs(self):
        seal = frappe.db.get_value("Scheduled Job Type", {"method": "egid_core.log_seal.daily"})
        self.check("scene: the job that seals the log is there", True, bool(seal))
        answer = self.admin.record("Scheduled Job Type", seal, "PUT", json={"stopped": 1})
        frappe.db.rollback()
        self.named("job: the daily seal of the log is stopped", answer, frappe.db.get_value("Scheduled Job Type", seal, "stopped"))
        frappe.db.set_value("Scheduled Job Type", seal, "stopped", 0)
        frappe.db.commit()
        answer = self.admin.call("frappe.core.doctype.scheduled_job_type.scheduled_job_type.skip_next_execution", doc=json.dumps({"name": seal}))
        self.named("job: the next seal is skipped", answer, answer.ok)
        frappe.db.delete("Scheduled Job Type", {"method": "frappe.sessions.clear_expired_sessions", "frequency": "Yearly"})
        frappe.db.commit()
        answer = self.post("Scheduled Job Type", method="frappe.utils.backups.scheduled_backup", frequency="Yearly", create_log=1)
        self.named("job: a function of one's choice, with every right", answer, answer.ok)
        if answer.ok:
            frappe.delete_doc("Scheduled Job Type", answer.json()["data"]["name"], force=True, ignore_permissions=True)
            frappe.db.commit()

    def told(self, label, change):
        logs = lambda: frappe.db.count("EGID Governance Log", {"user": self.admin.email, "event_type": ["!=", "Refused"]} if frappe.db.has_column("EGID Governance Log", "event_type") else {"user": self.admin.email, "rule": ["is", "not set"]})
        told = lambda: frappe.db.count("Notification Log", {"for_user": self.people["Owner"]})
        frappe.db.rollback()
        before = logs(), told()
        answer = change()
        frappe.db.rollback()
        self.check(f"door: {label}: it is on record, and the owner is told", (True, True, True), (answer.ok, logs() > before[0], told() > before[1]), "" if answer.ok else _raw(answer)[:200])
        return answer

    def doors(self):
        key = frappe.generate_hash(length=6)
        made = []
        try:
            service = lambda on: self.post("Social Login Key", provider_name="S" + key, social_login_provider="Custom", enable_social_login=on, client_id="x", client_secret="x", base_url="https://id.example.test", authorize_url="/a", access_token_url="/t",
                                           redirect_url="/r", api_endpoint="/me", custom_base_url=1, user_id_property="email", auth_url_data="{}")
            self.check("sign-in through another service is not opened while there is an owner", (403, False), (service(1).status_code, bool(frappe.db.exists("Social Login Key", {"provider_name": "S" + key}))))
            made.append(("Social Login Key", self.told("another service for sign-in is prepared", lambda: service(0))))
            made.append(("Email Account", self.told("the site's e-mail goes another way", lambda: self.post("Email Account", email_account_name="E" + key, email_id=f"{key}@egid.test", enable_incoming=0, enable_outgoing=0, auth_method="Basic", password="x"))))
            old = {field: frappe.db.get_single_value("SMS Settings", field) for field in ("sms_gateway_url", "message_parameter", "receiver_parameter")}
            self.told("codes by phone go another way", lambda: self.admin.record("SMS Settings", "SMS Settings", "PUT", json={"sms_gateway_url": f"https://{key}.example.test", "message_parameter": "m", "receiver_parameter": "r"}))
            for field, value in old.items():
                frappe.db.set_single_value("SMS Settings", field, value)
            now = frappe.db.get_single_value("System Settings", "enable_scheduler")
            frappe.db.set_single_value("System Settings", "enable_scheduler", 1)
            frappe.db.commit()
            self.told("all jobs of the site are switched off", lambda: self.admin.record("System Settings", "System Settings", "PUT", json={"enable_scheduler": 0, "language": frappe.db.get_single_value("System Settings", "language") or "en",
                                                                                                                                       "time_zone": frappe.db.get_single_value("System Settings", "time_zone") or "Africa/Cairo"}))
            frappe.db.set_single_value("System Settings", "enable_scheduler", now)
        finally:
            for doctype, answer in made:
                answer.ok and frappe.delete_doc(doctype, answer.json()["data"]["name"], force=True, ignore_permissions=True)
            frappe.db.commit()

    def lawful(self):
        key = frappe.generate_hash(length=6)
        answer = self.post("Assignment Rule", name="L" + key, document_type="CRM Lead" if frappe.db.exists("DocType", "CRM Lead") else "ToDo", description="x", assign_condition="False", rule="Round Robin", users=[{"user": self.admin.email}], assignment_days=[{"day": "Monday"}])
        self.check("lawful: a rule that hands out leads", True, answer.ok, "" if answer.ok else _raw(answer)[:200])
        answer.ok and frappe.delete_doc("Assignment Rule", answer.json()["data"]["name"], force=True, ignore_permissions=True)
        frappe.db.commit()


def run(part=None):
    if not (frappe.conf.allow_tests or frappe.conf.developer_mode):
        frappe.throw("Attacks run on disposable test sites only.")
    frappe.local.conf.throttle_user_limit = 100000  # synthetic accounts, in this process only
    suite = Messengers()
    suite.prepare()
    for name in [part] if part else PARTS:
        getattr(suite, name)()
    print(f"messenger checks {suite.count} failed {len(suite.open)}")
    if suite.open:
        raise SystemExit("Open ways: " + ", ".join(suite.open))
    return "PASS"
