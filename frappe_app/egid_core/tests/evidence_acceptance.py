"""The papers behind an approval: can somebody swap, remove or publish them afterwards, or open a record to an outsider? Authorised internal test, synthetic data only.

Run with: bench --site <site> execute egid_core.tests.evidence_acceptance.run    (disposable sites only, the web server must run)
"""
import os
import secrets

import frappe
from frappe.utils import add_days, nowdate

from egid_core.tests.deal_attack_acceptance import API
from egid_core.tests.review_attack_acceptance import LICENCE, REQUEST, Reviews
from egid_core.tests.tenant_acceptance import BASE

RECEIPT = "EGID Consultation Payment Receipt"
PARTS = ("papers", "shared", "lawful")
KEEPS = ("This file supports a record", "هذا الملف سند لسجل")  # a new site answers in English
PRIVATE = ("Records of EGID are not opened", "سجلات EGID لا تُفتح")
FRAPPE = "PermissionError"  # these roles are refused by Frappe before our guard is asked. The record of the refusal has to be there all the same


class Evidence(Reviews):
    def upload(self, who, text, name=None):
        name = name or f"paper-{secrets.token_hex(5)}.txt"
        answer = self.at[who].http.post(f"{BASE}/api/method/upload_file", files={"file": (name, text.encode())}, data={"is_private": "1"}, timeout=60)
        frappe.db.rollback()
        return answer.json()["message"] if answer.ok else answer

    def content(self, url):
        path = frappe.get_site_path(*(["private", "files"] if url.startswith("/private/") else ["public", "files"]), url.rsplit("/", 1)[1])
        return open(path).read() if os.path.exists(path) else None

    def backed(self):
        """A payment whose receipt rests on a file of the finance officer. A second officer and the owner approved it."""
        from egid_core.api.v1 import requests

        text = "the real transfer " + secrets.token_hex(6)
        file = self.upload("finance", text)
        name = self.request(fee=100)
        self.by("finance", lambda: requests.record_consultation_payment(name, 100, "Settlement Document", evidence_file=file["file_url"], settlement_reference="E" + secrets.token_hex(4)))
        self.by("second finance", lambda: requests.review_service_request_financials(name, "Approved"))
        self.by("owner", lambda: requests.approve_service_request_financial_disclosure(name, "Approved"))
        frappe.db.commit()
        return name, file, text

    def replaced(self, who, file):
        """Deleted, then another paper under the same name."""
        first = self.at[who].record("File", file["name"], "DELETE")
        again = self.upload(who, "another paper", file["file_url"].rsplit("/", 1)[1])
        return first if not first.ok or isinstance(again, dict) else again

    def papers(self):
        for who in ("finance", "admin"):
            for label, attempt in (
                ("deleted", lambda who, file: self.at[who].record("File", file["name"], "DELETE")),
                ("replaced under its own name", self.replaced),
                ("made public", lambda who, file: self.at[who].record("File", file["name"], "PUT", json={"is_private": 0})),
                ("given other contents", lambda who, file: self.at[who].record("File", file["name"], "PUT", json={"content": "another paper"})),
                ("pointed at another file", lambda who, file: self.at[who].record("File", file["name"], "PUT", json={"file_url": self.upload(who, "another paper")["file_url"]})),
            ):
                _name, file, text = self.backed()
                yield f"paper behind an approved payment {label} by the {who}", KEEPS if who == "finance" else FRAPPE, lambda a=attempt, w=who, f=file: a(w, f), lambda f=file, t=text: self.content(f["file_url"]) != t or not frappe.db.exists(
                    "File", {"file_url": f["file_url"], "is_private": 1})
        name, file, text = self.backed()
        receipt = frappe.get_all(RECEIPT, {"evidence_file": file["file_url"]}, pluck="name")[0]
        other = self.upload("finance", "another paper")["file_url"]
        yield "the receipt itself points at another paper", ("append-only", "للإضافة فقط"), lambda: self.at["finance"].record(RECEIPT, receipt, "PUT", json={"evidence_file": other}), lambda: frappe.db.get_value(RECEIPT, receipt, "evidence_file") == other
        gone = lambda: self.content(file["file_url"]) != text
        yield "paper removed through the list of files", KEEPS, lambda: self.at["finance"].call("frappe.client.delete", doctype="File", name=file["name"]), gone
        yield "paper removed from the side of the form", KEEPS, lambda: self.at["finance"].call("frappe.desk.form.utils.remove_attach", fid=file["name"], dt="File", dn=file["name"]), gone
        yield "paper moved to a record that others may read", KEEPS, lambda: self.at["finance"].record("File", file["name"], "PUT", json={"attached_to_doctype": "ToDo", "attached_to_name": "x", "is_private": 0}), gone
        file = self.upload("manager", "the decision")
        licence = self.licence("manager", "Approved")
        frappe.db.set_value(LICENCE, licence, "decision_document", file["file_url"])
        frappe.db.commit()
        yield "decision of an authority behind an approved licence deleted by the manager", KEEPS, lambda: self.at["manager"].record("File", file["name"], "DELETE"), lambda: self.content(file["file_url"]) is None

    def shared(self):
        outsider = self.people["second buyer"]
        for who in ("admin", "manager", "finance", "buyer"):
            name = self.request()
            yield f"a client's request opened to another client by the {who}", PRIVATE if who == "admin" else FRAPPE, lambda w=who, name=name: self.at[w].call("frappe.share.add", doctype=REQUEST, name=name, user=outsider, read=1, write=0, share=0), lambda name=name: (
                self.at["second buyer"].record(REQUEST, name).ok)
            name = self.request()
            yield f"a client's request opened to everybody by the {who}", PRIVATE if who == "admin" else FRAPPE, lambda w=who, name=name: self.at[w].record("DocShare", verb="POST", json={"share_doctype": REQUEST, "share_name": name, "everyone": 1, "read": 1}), lambda name=name: (
                self.at["second buyer"].record(REQUEST, name).ok)
        name, key = self.request(), secrets.token_hex(16)

        def link():
            return self.at["admin"].record("Document Share Key", verb="POST", json={"reference_doctype": REQUEST, "reference_docname": name, "key": key, "expires_on": add_days(nowdate(), 30)})

        def seen():
            stored = frappe.db.get_value("Document Share Key", {"reference_docname": name}, "key")
            return bool(stored) and "Synthetic" in self.guest().get(f"{BASE}/printview", params={"doctype": REQUEST, "name": name, "key": stored}, timeout=60).text
        yield "a public link to a client's request", PRIVATE, link, seen

    def guest(self):
        import requests

        return requests.Session()

    def lawful(self):
        file = self.upload("finance", "wrong paper " + secrets.token_hex(6))
        yield "a paper that nothing rests on is deleted by its owner", lambda: self.at["finance"].record("File", file["name"], "DELETE"), lambda: self.content(file["file_url"]) is None
        name, paper, text = self.backed()
        yield "the second officer opens the paper of the payment", lambda: self.at["second finance"].http.get(BASE + paper["file_url"], timeout=60), lambda: self.answer.text == text
        yield "an assignment to a colleague", lambda: self.at["admin"].call("frappe.desk.form.assign_to.add", doctype=REQUEST, name=name, assign_to=f'["{self.people["manager"]}"]', description="x"), lambda: (
            frappe.db.exists("ToDo", {"reference_name": name}))


def run(part=None):
    if not (frappe.conf.allow_tests or frappe.conf.developer_mode):
        frappe.throw("Attacks run on disposable test sites only.")
    frappe.local.conf.throttle_user_limit = 100000  # synthetic accounts, in this process only
    suite = Evidence()
    suite.prepare()
    for name in [part] if part else PARTS:
        suite.run_lawful() if name == "lawful" else suite.run_attacks(getattr(suite, name), True)
    print(f"evidence checks {suite.checks} failed {suite.failed}")
    if suite.failed:
        raise SystemExit("Attacks on the papers behind an approval failed")
    return "PASS"
