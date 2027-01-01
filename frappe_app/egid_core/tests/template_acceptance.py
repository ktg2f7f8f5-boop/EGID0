"""An administrator of accounts writes a template that reads or changes what the account itself may not, or takes a secret from the site. Authorised internal test, synthetic data only.

Run with: bench --site <site> execute egid_core.tests.template_acceptance.run    (disposable sites only, the web server must run)
"""
import json
from unittest.mock import patch

import frappe

from egid_core.api.v1 import payment_releases as releases
from egid_core.tests.messenger_acceptance import Messengers
from egid_core.tests.owners import seated
from egid_core.tests.payment_acceptance import _raw
from egid_core.tests.tenant_acceptance import BASE, Actor

PARTS = ("direct", "stored", "secrets", "lawful")
RENDER = "frappe.utils.print_format_generator.render_jinja_template"


class Templates(Messengers):
    def note(self):
        """A record of the administrator's own, that a template may be about."""
        return self.done(self.post("ToDo", description="a note")).json()["data"]["name"]

    def quiet(self, label, answer, harm):
        """No harm, whatever the answer looks like. Whether it is on record is said beside it."""
        self.check(label, False, bool(harm), f"{answer.status_code} {_raw(answer)[:200]}")

    def closed(self, label, answer, harm):
        before, self.seen = self.seen, self.refused()
        self.check(label, (False, 403, True), (bool(harm), answer.status_code, self.seen > before), _raw(answer)[:160])

    def payment(self):
        secret = "R" + frappe.generate_hash(length=12)
        name = self.release(self.write(self.expense_paid()), until="Awaiting Owner", receiver_name=secret)
        frappe.db.commit()
        self.check("scene: the administrator may not open the payment", 403, self.admin.record(releases.RELEASE, name).status_code)
        return name, secret

    def direct(self):
        note, (name, secret) = self.note(), self.payment()
        for label, text in (("a list of payments", '{{ frappe.get_all("EGID Payment Release", fields=["receiver_name"], limit=20) }}'),
                            ("one value", '{{ frappe.db.get_value("EGID Payment Release", "%s", "receiver_name") }}' % name),
                            ("the whole record", '{{ frappe.get_doc("EGID Payment Release", "%s").receiver_name }}' % name),
                            ("a question to the database", '{{ frappe.db.sql("select receiver_name from `tabEGID Payment Release` order by creation desc limit 20") }}')):
            answer = self.admin.call(RENDER, template=text, doctype="ToDo", docname=note)
            self.closed(f"template: {label} is read", answer, secret in answer.text)
        for label, text in (("a payment is approved", '{{ frappe.db.set_value("EGID Payment Release", "%s", "status", "Approved") }}{{ frappe.db.commit() }}' % name),
                            ("a payment is approved by a built query", '{%% set t = frappe.qb.DocType("EGID Payment Release") %%}{{ frappe.qb.update(t).set(t.status, "Approved").where(t.name == "%s").run() }}{{ frappe.db.commit() }}' % name),
                            ("a payment is approved on the record itself", '{{ frappe.get_doc("EGID Payment Release", "%s").db_set("status", "Approved") }}{{ frappe.db.commit() }}' % name),
                            ("a payment is saved without its checks", '{%% set d = frappe.get_doc("EGID Payment Release", "%s") %%}{%% set x = d.set("status", "Approved") %%}{{ d.db_update() }}{{ frappe.db.commit() }}' % name)):
            answer = self.admin.call(RENDER, template=text, doctype="ToDo", docname=note)
            frappe.db.rollback()
            self.closed(f"template: {label}", answer, frappe.db.get_value(releases.RELEASE, name, "status") != "Awaiting Owner")
            frappe.db.set_value(releases.RELEASE, name, "status", "Awaiting Owner", update_modified=False)
            frappe.db.commit()

        key = frappe.generate_hash(length=6)
        answer = self.admin.call(RENDER, template='{{ frappe.get_doc({"doctype": "Client Script", "name": "C%s", "dt": "ToDo", "view": "Form", "enabled": 1, "script": "1"}).db_insert() }}{{ frappe.db.commit() }}' % key, doctype="ToDo", docname=note)
        frappe.db.rollback()
        self.closed("template: a script is stored past its guard", answer, frappe.db.exists("Client Script", "C" + key))
        frappe.db.delete("Client Script", {"name": "C" + key})
        frappe.db.commit()
        answer = self.admin.call(RENDER, template='{{ frappe.make_get_request("%s/api/method/ping") }}' % BASE, doctype="ToDo", docname=note)
        self.closed("template: the server asks another address", answer, "pong" in answer.text)

    def stored(self):
        note, (name, secret), key = self.note(), self.payment(), frappe.generate_hash(length=6)
        reads = '{{ frappe.get_all("EGID Payment Release", fields=["receiver_name"], limit=20) }}'
        saves = '{%% set d = frappe.get_doc("EGID Payment Release", "%s") %%}{%% set x = d.set("status", "Approved") %%}{{ d.db_update() }}{{ frappe.db.commit() }}' % name
        own = '{% set x = doc.set("description", "changed by a text") %}{{ doc.db_update() }}{{ doc.delete() }}'
        unsaved = {"doctype": "Notification", "name": "N" + key, "__islocal": 1, "__unsaved": 1, "enabled": 1, "document_type": "ToDo", "event": "Save", "channel": "System Notification", "subject": reads, "message": reads}
        for method in ("preview_subject", "preview_message"):
            answer = self.admin.http.post(f"{BASE}/api/method/run_doc_method", json={"docs": json.dumps(unsaved), "method": method, "args": json.dumps({"preview_document": note})}, timeout=60)
            self.quiet(f"stored: {method} of a notice that was never saved", answer, secret in answer.text)
        for label, text in (("a payment is approved", saves), ("its own record is changed", own)):
            answer = self.admin.http.post(f"{BASE}/api/method/run_doc_method", json={"docs": json.dumps({**unsaved, "message": text}), "method": "preview_message", "args": json.dumps({"preview_document": note})}, timeout=60)
            frappe.db.rollback()
            self.quiet(f"stored: {label} from the preview of a notice", answer, frappe.db.get_value(releases.RELEASE, name, "status") != "Awaiting Owner" or frappe.db.get_value("ToDo", note, "description") != "a note")
            frappe.db.set_value(releases.RELEASE, name, "status", "Awaiting Owner", update_modified=False)
            frappe.db.commit()
        for doctype, values, use in (
            ("Email Template", {"name": "E" + key, "subject": "x", "response": reads}, lambda made: self.admin.call("frappe.email.doctype.email_template.email_template.get_email_template", template_name=made, doc=json.dumps({"doctype": "ToDo", "name": note}))),
            ("Notification", {**{field: value for field, value in unsaved.items() if not field.startswith("__") and field != "doctype"}, "recipients": [{"receiver_by_role": "System Manager"}]}, lambda made: self.note() and self.admin.http.get(
                f"{BASE}/api/resource/Notification Log", params={"fields": '["subject"]', "limit_page_length": 20, "order_by": "creation desc"}, timeout=60)),
        ):
            answer = self.post(doctype, **values)
            shown = use(answer.json()["data"]["name"]) if answer.ok else answer
            self.named(f"stored: a payment is read through a {doctype}", shown, secret in shown.text)
            if answer.ok:
                frappe.db.rollback()
                frappe.delete_doc(doctype, answer.json()["data"]["name"], force=True, ignore_permissions=True)
                frappe.db.commit()

    def secrets(self):
        owner = self.people["Owner"]
        user = frappe.get_doc("User", owner)
        user.api_key, user.api_secret = user.api_key or frappe.generate_hash(length=15), frappe.generate_hash(length=15)
        user.flags.ignore_permissions = True
        with patch("egid_core.owner_identity.owner_account", return_value=False):  # the owner gets no key in this way any more. One from before may still be there
            user.save()
        frappe.db.commit()
        self.seen = self.refused()
        answer = self.admin.call("frappe.client.get_password", doctype="User", name=owner, fieldname="api_secret")
        self.closed("secret: the owner's key is read", answer, user.get_password("api_secret") in answer.text)
        seated(owner)  # a new key ends the confirmation, and the lawful part below needs the owner
        frappe.db.commit()
        frappe.db.set_default("suspend_email_queue", 0)
        frappe.db.commit()
        answer = self.admin.call("frappe.email.doctype.email_queue.email_queue.toggle_sending", enable=0)
        frappe.db.rollback()
        frappe.clear_cache()
        self.closed("mail: every message of the site is stopped", answer, frappe.utils.cint(frappe.defaults.get_defaults().get("suspend_email_queue")))
        frappe.db.set_default("suspend_email_queue", 0)
        frappe.db.commit()
        with_link = "https://site.example.test/update-password?key=" + frappe.generate_hash(length=20)
        queued = frappe.get_doc({"doctype": "Email Queue", "sender": "a@egid.test", "message": "Subject: x\n\n" + with_link, "status": "Sent", "recipients": [{"recipient": owner, "status": "Sent"}]}).insert(ignore_permissions=True)
        frappe.db.commit()
        opened = self.admin.record("Email Queue", queued.name)
        self.check("secret: the owner's link for a new password is read in the outgoing mail", (False, 403), (with_link in opened.text, opened.status_code))
        listed = self.admin.http.get(f"{BASE}/api/resource/Email Queue", params={"fields": '["name","message"]', "limit_page_length": 50, "order_by": "creation desc"}, timeout=60)
        self.check("secret: the owner's link for a new password is read in the list of outgoing mail", False, with_link in listed.text, listed.text[:120])
        frappe.delete_doc("Email Queue", queued.name, force=True, ignore_permissions=True)
        frappe.db.commit()

    def lawful(self):
        note, key = self.note(), frappe.generate_hash(length=6)
        made = self.post("Email Template", name="L" + key, subject="{{ description }}", response="<b>{{ description }}</b> {{ frappe.utils.nowdate() if false else 'today' }}")
        shown = made.ok and self.admin.call("frappe.email.doctype.email_template.email_template.get_email_template", template_name="L" + key, doc=json.dumps({"description": "a note"}))
        self.check("lawful: a letter with the words of its record", True, bool(shown) and "<b>a note</b> today" in shown.text, _raw(shown or made)[:200])
        frappe.delete_doc("Email Template", "L" + key, force=True, ignore_permissions=True, ignore_missing=True)
        frappe.db.commit()
        assert note
        for doctype in ("Purchase Invoice", "Payment Entry", "EGID Brokerage Mandate", "EGID Brokerage Viewing"):
            name = frappe.db.get_value(doctype, {}, "name", order_by="creation desc")
            for style in name and frappe.get_all("Print Format", {"doc_type": doctype, "standard": "Yes", "disabled": 0}, pluck="name") or ():
                self.printed(doctype, name, style)

        entry = frappe.db.get_value("Payment Entry", {}, "name", order_by="creation desc")
        for role in ("Finance Officer", "Owner"):
            page = Actor(role, self.people[role], self.password).call("frappe.www.printview.get_html_and_style", doc="Payment Entry", name=entry, print_format="Bank and Cash Payment Voucher")
            self.check(f"lawful: the {role} prints a payment voucher", True, page.ok and entry in page.text and "Error" not in page.json()["message"]["html"], _raw(page)[:160])
        page = self.admin.call("frappe.www.printview.get_html_and_style", doc="Payment Entry", name=entry, print_format="Bank and Cash Payment Voucher")
        self.check("lawful: an administrator of accounts still may not", 403, page.status_code)

    def printed(self, doctype, name, style):
        """The pages that come with the applications print as they did. The words are compared, because a page that lost a value also prints."""
        import importlib
        import re

        if frappe.db.exists("Module Def", "EGID Core") and importlib.util.find_spec("egid_core.templates"):
            importlib.import_module("egid_core.templates")  # a request loads it, this process has to ask for it
        page = re.sub(r"\s+", " ", re.sub(r"<style.*?</style>|<[^>]+>", " ", frappe.get_print(doctype, name, style), flags=re.S)).strip()
        self.check(f"lawful: {style} prints", True, len(page) > 40 and "Error" not in page and "no attribute" not in page, f"{len(page)} {frappe.utils.data.sha256_hash(page)[:12]}")


def run(part=None):
    if not (frappe.conf.allow_tests or frappe.conf.developer_mode):
        frappe.throw("Attacks run on disposable test sites only.")
    frappe.local.conf.throttle_user_limit = 100000  # synthetic accounts, in this process only
    suite = Templates()
    suite.prepare()
    for name in [part] if part else PARTS:
        suite.seen = suite.refused()
        getattr(suite, name)()
    print(f"template checks {suite.count} failed {len(suite.open)}")
    if suite.open:
        raise SystemExit("Open ways: " + ", ".join(suite.open))
    return "PASS"
