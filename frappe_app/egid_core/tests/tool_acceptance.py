"""An administrator of accounts reads or stops through the tools that do not go through a table: waiting jobs and the comparison of records. Authorised internal test, synthetic data only.

Run with: bench --site <site> execute egid_core.tests.tool_acceptance.run    (disposable sites only, the web server must run)
"""
import json

import frappe

from egid_core.tests.payment_acceptance import _raw
from egid_core.tests.template_acceptance import Templates
from egid_core.tests.tenant_acceptance import BASE

PARTS = ("jobs", "comparison", "lawful")


class Tools(Templates):
    def method(self, doc, method):
        """As the page does it: the record is loaded, changed and sent back."""
        page = self.admin.call("frappe.desk.form.load.getdoc", doctype=doc["doctype"], name=doc["name"])
        doc = {**(page.json()["docs"][0] if page.ok and page.json().get("docs") else {}), **doc}
        return self.admin.http.post(f"{BASE}/api/method/run_doc_method", json={"docs": json.dumps(doc, default=str), "method": method}, timeout=60)

    def jobs_page(self, field):
        return self.admin.call("frappe.desk.reportview.get", doctype="RQ Job", fields=json.dumps(["`tabRQ Job`.`name`", f"`tabRQ Job`.`{field}`"]), start=0, page_length=100, order_by="creation desc", view="List")

    def waiting_job(self):
        code = frappe.generate_hash(length=12)
        job = frappe.enqueue("frappe.core.doctype.sms_settings.sms_settings.send_request", queue="short", gateway_url="https://sms.example.test", params={"text": f"Your verification code is {code}"}, at_front=False)
        return job.id, code

    def jobs(self):
        name, code = self.waiting_job()
        self.check("scene: a message with a sign-in code waits", True, bool(name))
        opened = self.admin.record("RQ Job", name)
        self.check("job: the code of another person is read in a waiting job", False, code in opened.text, f"{opened.status_code} {_raw(opened)[:120]}")
        listed = self.jobs_page("arguments")
        self.check("job: the code of another person is read in the list of jobs", False, code in listed.text, f"{listed.status_code} {_raw(listed)[:120]}")
        from frappe.utils.background_jobs import get_redis_conn
        from rq.job import Job

        Job.exists(name, connection=get_redis_conn()) and Job.fetch(name, connection=get_redis_conn()).delete()

    def comparison(self):
        first, second = frappe.get_all("Payment Entry", pluck="name", limit=2, order_by="creation desc")
        secret, old = "R" + frappe.generate_hash(length=12), frappe.db.get_value("Payment Entry", first, ["amended_from", "remarks"], as_dict=True)
        frappe.db.set_value("Payment Entry", first, {"amended_from": second, "remarks": secret}, update_modified=False)
        frappe.db.commit()
        try:
            self.check("scene: the administrator may not open the payment", 403, self.admin.record("Payment Entry", first).status_code)
            answer = self.method({"doctype": "Audit Trail", "name": "Audit Trail", "doctype_name": "Payment Entry", "document": first}, "compare_document")
            self.closed("comparison: a payment is read beside its earlier version", answer, secret in answer.text)
        finally:
            frappe.db.set_value("Payment Entry", first, old, update_modified=False)
            frappe.db.commit()

    def lawful(self):
        contract = "C" + frappe.generate_hash(length=8)
        frappe.get_doc({"doctype": "Contract", "name": contract, "party_type": "Customer", "contract_terms": "x"}).db_insert()  # a kind of record with versions, and no money
        frappe.db.commit()
        self.check("scene: the administrator may open the contract", True, self.admin.record("Contract", contract).ok)
        answer = self.method({"doctype": "Audit Trail", "name": "Audit Trail", "doctype_name": "Contract", "document": contract}, "compare_document")
        self.check("lawful: a record that one may open is compared", True, answer.ok and contract in answer.text, _raw(answer)[:160])
        self.waiting_job()
        listed = self.jobs_page("job_name")
        self.check("lawful: the names and the state of the jobs are seen", True, listed.ok and "send_request" in listed.text, f"{listed.status_code} {_raw(listed)[:160]}")


def run(part=None):
    if not (frappe.conf.allow_tests or frappe.conf.developer_mode):
        frappe.throw("Attacks run on disposable test sites only.")
    frappe.local.conf.throttle_user_limit = 100000  # synthetic accounts, in this process only
    suite = Tools()
    suite.prepare()
    for name in [part] if part else PARTS:
        suite.seen = suite.refused()
        getattr(suite, name)()
    print(f"tool checks {suite.count} failed {len(suite.open)}")
    if suite.open:
        raise SystemExit("Open ways: " + ", ".join(suite.open))
    return "PASS"
