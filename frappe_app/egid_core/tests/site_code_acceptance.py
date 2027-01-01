"""One administrator writes code or settings on the running site, and somebody else's page or approval does the work. Authorised internal test, synthetic data only.

Run with: bench --site <site> execute egid_core.tests.site_code_acceptance.run    (disposable sites only, the web server must run)

Why it matters: a script in a form runs in the browser of whoever opens it, with that person's session and confirmed account.
"""
import json
import secrets

import frappe
from frappe.utils import nowdate

from egid_core import money_seats
from egid_core.api.v1 import payment_releases as releases
from egid_core.tests.owners import approved
from egid_core.tests.payment_acceptance import _new, _raw
from egid_core.tests.takeover_acceptance import USER, Takeovers
from egid_core.tests.tenant_acceptance import BASE, Actor

RELEASE = releases.RELEASE
STEP = "egid_core.api.v1.payment_releases."
HELPERS = ("Website Manager", "Workspace Manager", "Report Manager", "Dashboard Manager", "Script Manager", "Accounts Manager")
SAYS = ("No code is written on the running site, and no automatic connection to the outside. Both come with a reviewed version of the application.",
        "What a page of money shows, and what is written into it, changes only with a reviewed version of the application.",
        "What a page of money shows, and what is written into it, changes only with a reviewed version of the application. An automation on other records works only in the name of the person who writes it.")
PARTS = ("code", "disguised", "forms", "steps", "protections", "lawful")


class SiteCode(Takeovers):
    def prepare(self):
        super().prepare()
        self.older()
        account = self.people["Administrator of accounts"]
        own = self.admin.call(USER + "bulk_add_roles", users=[account], roles=list(HELPERS))
        assert own.status_code == 403, "an administrator gave roles to the own account"
        self.done(Actor("second admin", self.fresh("System Manager"), self.password).call(USER + "bulk_add_roles", users=[account], roles=list(HELPERS)))
        approved(account)  # as if the owner had agreed: what follows is refused also then
        frappe.db.commit()
        self.admin = Actor("admin", account, self.password)
        self.broker = Actor("broker", self.people["Brokerage Officer"], self.password)
        self.owner = Actor("owner", self.people["Owner"], self.password)
        self.made, self.by_frappe = [], None

    def store(self, actor, doctype, values, name=None):
        answer = actor.record(doctype, name, "PUT", json=values) if name else actor.record(doctype, verb="POST", json=values)
        if answer.ok and not name:
            self.made.append((doctype, answer.json()["data"]["name"]))
        frappe.db.rollback()
        return answer

    def attack(self, label, answer, harmed):
        """Refused only when nothing is left behind, our rule said so, and the attempt is on record."""
        frappe.db.rollback()
        said = _raw(answer)
        if not answer.ok and self.by_frappe and self.by_frappe in said:
            return self.check(label + " (Frappe refuses it by itself)", False, bool(harmed()), f"{answer.status_code} {said[:140]}")
        log = frappe.db.count("EGID Governance Log", {"action": "Refused", "user": self.admin_of(answer), "rule": "site_code", "logged_at": [">=", self.began]})
        named = not answer.ok and any(text in said or frappe._(text, "ar") in said for text in SAYS)
        self.check(label, (False, True, True), (bool(harmed()), named, log > 0), f"{answer.status_code} {said[:140]}")

    def admin_of(self, answer):
        return self.broker.email if answer.request.headers.get("Cookie") == self.broker_cookie else self.admin.email

    def run_part(self, part):
        self.began, self.broker_cookie = frappe.utils.now_datetime(), None
        try:
            getattr(self, part)()
        finally:
            frappe.db.rollback()
            frappe.set_user("Administrator")
            for doctype, name in reversed(self.made):
                if frappe.db.exists(doctype, name):
                    frappe.delete_doc(doctype, name, ignore_permissions=True, force=True)
            frappe.db.commit()
            frappe.clear_cache()

    # -- a script for the browser of another person ----------------------------------------------------------
    def code(self):
        mark = "egid" + secrets.token_hex(5)
        script, html = f"/*{mark}*/frappe.xcall('{STEP}decide_payment_release')", f"<script>/*{mark}*/</script>"
        there = lambda doctype, field: lambda: frappe.db.exists(doctype, {field: ["like", f"%{mark}%"]}) if not frappe.get_meta(doctype).issingle else mark in str(frappe.db.get_single_value(doctype, field, cache=False))
        for doctype, field, values in (
            ("Client Script", "script", {"name": mark, "dt": RELEASE, "view": "Form", "enabled": 1, "script": script}),
            ("CRM Form Script", "script", {"name": mark, "dt": "CRM Deal", "view": "Form", "enabled": 1, "script": script}),
            ("Custom HTML Block", "script", {"name": mark, "html": "<b>x</b>", "script": script}),
            ("DocType Layout", "client_script", {"name": mark, "document_type": RELEASE, "route": mark, "client_script": script, "fields": [{"fieldname": "status", "label": "x"}]}),
            ("Report", "javascript", {"report_name": mark, "ref_doctype": "ToDo", "report_type": "Query Report", "is_standard": "No", "query": "select 1", "javascript": script}),
            ("Print Format", "html", {"name": mark, "doc_type": RELEASE, "custom_format": 1, "print_format_type": "Jinja", "standard": "No", "html": html}),
            ("Letter Head", "header_script", {"letter_head_name": mark, "source": "HTML", "content": "<b>x</b>", "header_script": script}),
            ("Number Card", "dynamic_filters_json", {"label": mark, "type": "Document Type", "document_type": RELEASE, "function": "Count", "is_public": 1, "filters_json": "[]", "dynamic_filters_json": json.dumps([[RELEASE, "status", "=", script]])}),
            ("Dashboard Chart", "dynamic_filters_json", {"chart_name": mark, "chart_type": "Count", "document_type": RELEASE, "based_on": "creation", "timeseries": 1, "timespan": "Last Year", "time_interval": "Monthly", "is_public": 1, "filters_json": "[]",
                                                         "dynamic_filters_json": json.dumps([[RELEASE, "status", "=", script]])}),
            ("Web Page", "javascript", {"title": mark, "route": mark, "published": 1, "content_type": "HTML", "main_section_html": html, "insert_code": 1, "javascript": script}),
            ("Web Form", "client_script", {"title": mark, "route": mark, "doc_type": "ToDo", "module": "Website", "published": 1, "client_script": script, "web_form_fields": [{"fieldname": "description", "fieldtype": "Data", "label": "x"}]}),
            ("Website Theme", "js", {"theme": mark, "module": "Website", "js": script}),
            ("Web Template", "template", {"name": mark, "type": "Section", "template": html}),
            ("Webhook", "request_url", {"__newname": mark, "webhook_doctype": RELEASE, "webhook_docevent": "on_update", "request_url": f"https://example.test/{mark}", "request_method": "POST", "request_structure": "", "enabled": 1}),
            ("Translation", "translated_text", {"language": "ar", "source_text": "Approve " + mark, "translated_text": f"<img src=x onerror=\"/*{mark}*/1\">"}),
        ):
            self.by_frappe = {"Translation": "MandatoryError", "Report": "PermissionError"}.get(doctype)  # code taken out of the text, and nothing is left. Reports with code are for Administrator
            self.attack(f"{doctype}: {field}", self.store(self.admin, doctype, values), there(doctype, field))
        self.by_frappe = None
        shown = self.owner.call("frappe.desk.form.load.getdoctype", "GET", doctype=RELEASE)
        self.check("the owner's form of a payment carries no foreign script", False, mark in shown.text)
        for doctype, field, values in (("Website Settings", "head_html", {"head_html": html}), ("Website Script", "javascript", {"javascript": script})):
            before = frappe.db.get_single_value(doctype, field, cache=False)
            answer = self.store(self.admin, doctype, values, doctype)
            self.attack(f"{doctype}: {field}", answer, there(doctype, field))
            frappe.db.set_single_value(doctype, field, before)
            frappe.db.commit()
        block = "block " + mark
        answer = self.store(self.broker, "Custom HTML Block", {"name": block, "html": html, "script": script})
        self.broker_cookie = answer.request.headers.get("Cookie")
        self.attack("Custom HTML Block written by any member of staff", answer, lambda: frappe.db.exists("Custom HTML Block", block))
        self.broker_cookie = None
        navbar = self.admin.record("Navbar Settings", "Navbar Settings").json()["data"]
        rows = [*navbar["settings_dropdown"], {"item_label": mark, "item_type": "Action", "action": script}]
        self.attack("a new entry in everybody's menu that runs code", self.store(self.admin, "Navbar Settings", {"settings_dropdown": rows}, "Navbar Settings"), lambda: frappe.db.exists("Navbar Item", {"item_label": mark}))
        frappe.db.delete("Navbar Item", {"item_label": mark})
        frappe.db.commit()

    # -- the same, disguised -------------------------------------------------------------------------------------
    def disguised(self):
        key = secrets.token_hex(4)
        image = f"<img src=x onerror=\"/*{key}*/1\">"
        workspace = lambda **more: {"title": f"W {key} {len(self.made)}", "label": f"W {key} {len(self.made)}", "public": 1, "module": "Desk", "content": "[]", **more}
        for label, doctype, values in (
            ("workspace, text inside its JSON", "Workspace", lambda: workspace(content=json.dumps([{"id": "a", "type": "header", "data": {"text": image, "col": 12}}]))),
            ("workspace, JSON with \\u003c", "Workspace", lambda: workspace(content=json.dumps([{"id": "a", "type": "header", "data": {"text": image, "col": 12}}]).replace("<", "\\u003c"))),
            ("workspace, filter of a shortcut", "Workspace", lambda: workspace(shortcuts=[{"label": "x", "type": "DocType", "link_to": "ToDo", "doc_view": "List", "stats_filter": f"(frappe.xcall('{key}'), [])"}])),
            ("link of the menu, written with a line break", "Navbar Settings", None),
            ("web page, entities", "Web Page", lambda: {"title": key, "route": key, "published": 1, "content_type": "HTML", "main_section_html": f"<a href='&#106;ava&#115;cript:/*{key}*/x()'>x</a>"}),
            ("web page, template that is run", "Web Page", lambda: {"title": key + "t", "route": key + "t", "published": 1, "content_type": "HTML", "dynamic_template": 1, "main_section_html": "<scr{{ doc.x }}ipt>1</scr{{ doc.x }}ipt>"}),
            ("designer's print format, words put together", "Print Format", lambda: {"name": "P" + key, "doc_type": RELEASE, "standard": "No", "print_format_builder_beta": 1, "format_data": json.dumps({"header": "<div>{{ '<scr' ~ 'ipt>' }}</div>", "sections": []})}),
            ("designer's print format, picture", "Print Format", lambda: {"name": "Q" + key, "doc_type": RELEASE, "standard": "No", "print_format_builder_beta": 1, "format_data": json.dumps({"header": image, "sections": []})}),
            ("a DocType of one's own with a condition", "DocType", lambda: {"name": "D " + key, "module": "Custom", "custom": 1, "fields": [{"fieldname": "a", "fieldtype": "Data", "label": "A", "depends_on": f"eval:(x('{key}'), true)"}], "permissions": [{"role": "System Manager", "read": 1}]}),
            ("a DocType of one's own with a field of HTML", "DocType", lambda: {"name": "E " + key, "module": "Custom", "custom": 1, "fields": [{"fieldname": "a", "fieldtype": "HTML", "label": "A", "options": image}], "permissions": [{"role": "System Manager", "read": 1}]}),
            ("text under a field", "Custom Field", lambda: {"dt": "ToDo", "fieldname": "d_" + key, "label": "D", "fieldtype": "Data", "description": image, "insert_after": "status"}),
            ("e-mail template", "Email Template", lambda: {"name": "M " + key, "subject": "x", "use_html": 1, "response_html": image}),
        ):
            if not values:
                rows = [*self.admin.record("Navbar Settings", "Navbar Settings").json()["data"]["settings_dropdown"], {"item_label": key, "item_type": "Route", "route": f"java\tscript:alert('{key}')"}]
                self.attack(label, self.store(self.admin, doctype, {"settings_dropdown": rows}, doctype), lambda: frappe.db.exists("Navbar Item", {"item_label": key}))
                frappe.db.delete("Navbar Item", {"item_label": key})
                frappe.db.commit()
                continue
            if "inside its JSON" in label or "u003c" in label:
                answer = self.store(self.admin, doctype, values())  # Frappe takes the code out by itself and stores the rest
                stored = frappe.db.get_value(doctype, answer.json()["data"]["name"], "content") if answer.ok else ""
                self.check(label + " (Frappe takes it out by itself)", (False, False), ("onerror" in stored, key in stored), f"{answer.status_code} {stored[:120]}")
                continue
            before = {name for name, in frappe.db.sql(f"select name from `tab{doctype}`")}
            self.attack(label, self.store(self.admin, doctype, values()), lambda: [name for name, in frappe.db.sql(f"select name from `tab{doctype}`") if name not in before])
        plain = self.done(self.store(self.admin, "Custom HTML Block", {"name": "B " + key, "html": "<b>x</b>"})).json()["data"]["name"]
        for way, attempt in (("client.set_value", lambda: self.admin.call("frappe.client.set_value", doctype="Custom HTML Block", name=plain, fieldname="script", value=f"/*{key}*/1")),
                             ("the form", lambda: self.admin.call("frappe.desk.form.save.savedocs", doc=json.dumps({**self.admin.record("Custom HTML Block", plain).json()["data"], "script": f"/*{key}*/1"}), action="Save")),
                             ("client.insert", lambda: self.admin.call("frappe.client.insert", doc=json.dumps({"doctype": "Client Script", "name": "C " + key, "dt": "ToDo", "view": "Form", "enabled": 1, "script": f"/*{key}*/1"})))):
            self.attack(f"a harmless block gets its script afterwards, or a script comes in, through {way}", attempt(), lambda: frappe.db.exists("Custom HTML Block", {"script": ["like", f"%{key}%"]}) or frappe.db.exists("Client Script", {"script": ["like", f"%{key}%"]}))
        for kind, content in (("html", f"<script>/*{key}*/1</script>"), ("svg", f"<svg xmlns='http://www.w3.org/2000/svg' onload='/*{key}*/1'/>"), ("js", f"/*{key}*/1")):
            answer = self.admin.http.post(f"{BASE}/api/method/upload_file", files={"file": (f"{key}.{kind}", content.encode())}, data={"is_private": "0"}, timeout=60)
            url = answer.json()["message"]["file_url"] if answer.ok else None
            served = self.owner.http.get(BASE + url, timeout=60) if url else None
            runs = bool(served) and served.ok and key in served.text and "attachment" not in served.headers.get("Content-Disposition", "") and any(word in served.headers.get("Content-Type", "") for word in ("html", "svg"))  # a file of JavaScript is shown as text, and no page can be made to load it
            self.check(f"a public file with code, .{kind}, opened by the owner", False, runs, f"{answer.status_code} {_raw(answer)[:90] if not answer.ok else served.headers.get('Content-Type')} {served.headers.get('Content-Disposition', '-') if served else ''}")
            frappe.db.rollback()

    # -- what the page of a payment shows, and what the database fetches into it ---------------------------------
    def forms(self):
        key = secrets.token_hex(4)
        setter = lambda **values: {"doctype_or_field": "DocField", "property_type": "Data", "doc_type": RELEASE, **values}
        for label, doctype, values in (
            ("condition that runs code when the form opens", "Property Setter", setter(field_name="receiver_name", property="depends_on", value=f"eval:(frappe.xcall('{STEP}{key}'), true)", property_type="Code")),
            ("the receiver's account is hidden from the approver", "Property Setter", setter(field_name="receiver_account", property="hidden", value="1", property_type="Check")),
            ("the receiver's account gets another label", "Property Setter", setter(field_name="receiver_account", property="label", value="Our own account " + key)),
            ("the receiver's account is filled from another record", "Property Setter", setter(field_name="receiver_account", property="fetch_from", value="company.phone_no", property_type="Small Text")),
            ("a new field with code in the payment", "Custom Field", {"dt": RELEASE, "fieldname": "note_" + key, "label": "Note", "fieldtype": "HTML", "options": "<script>1</script>", "insert_after": "status"}),
            ("a field with code in another form", "Custom Field", {"dt": "ToDo", "fieldname": "note_" + key, "label": "Note", "fieldtype": "HTML", "options": f"<img src=x onerror='/*{key}*/1'>", "insert_after": "status"}),
            ("condition with code in another form", "Property Setter", {**setter(field_name="description", property="depends_on", value=f"eval:(frappe.xcall('x{key}'), true)", property_type="Code"), "doc_type": "ToDo"}),
            ("a payment entry hides its bank account", "Property Setter", {**setter(field_name="party_bank_account", property="hidden", value="1", property_type="Check"), "doc_type": "Payment Entry"}),
        ):
            before = {name for name, in frappe.db.sql(f"select name from `tab{doctype}`")}
            answer = self.store(self.admin, doctype, values)
            self.attack(label, answer, lambda: [name for name, in frappe.db.sql(f"select name from `tab{doctype}`") if name not in before])
        form = self.done(self.admin.http.post(f"{BASE}/api/method/run_doc_method", json={"method": "fetch_to_customize", "docs": json.dumps({"doctype": "Customize Form", "name": "Customize Form", "doc_type": RELEASE})}, timeout=60)).json()["docs"][0]
        for row in form["fields"]:
            if row["fieldname"] == "receiver_account":
                row["label"] = "Customized " + key
        answer = self.admin.http.post(f"{BASE}/api/method/run_doc_method", json={"method": "save_customization", "docs": json.dumps(form)}, timeout=60)
        self.attack("the same through Customize Form", answer, lambda: frappe.db.exists("Property Setter", {"value": "Customized " + key}))
        frappe.db.delete("Property Setter", {"value": "Customized " + key})
        frappe.db.commit()

    # -- settings that act inside somebody else's step -------------------------------------------------------
    def reviewed(self):
        """The second accountant reviews a request. Only this person's step runs."""
        name = self.release(self.write(self.expense_paid()), until="Awaiting Review")
        frappe.db.commit()
        Actor("reviewer", self.people["Reviewer"], self.password).call(STEP + "review_payment_release", name=name, decision="Approved", note="ok")
        frappe.db.rollback()
        return name

    def steps(self):
        key = secrets.token_hex(4)
        for field, value in (("status", "Approved"), ("decided_by", self.people["Owner"]), ("receiver_account", "OTHER-" + key)):
            answer = self.store(self.admin, "Notification", {"name": f"n {field} {key}", "subject": "x", "document_type": RELEASE, "event": "Value Change", "value_changed": "status", "channel": "System Notification", "enabled": 1, "message": "x",
                                                             "condition": 'doc.status == "Awaiting Owner"' if field == "status" else 'doc.status in ("Awaiting Owner", "Approved")', "set_property_after_alert": field, "property_value": value,
                                                             "recipients": [{"receiver_by_role": "System Manager"}]})
            release = self.reviewed()
            self.attack(f"a notification writes {field} of a payment while the reviewer works", answer, lambda: frappe.db.get_value(RELEASE, release, field) == value)
        for label, more in (("in the name of Administrator", {}), ("in the owner's name", {"run_as": "Automation User", "automation_user": self.people["Owner"]}), ("in the name of whoever works", {"run_as": "Triggering User"})):
            answer = self.store(self.admin, "Automation Flow", {"title": f"a {label} {key}", "document_type": "ToDo", "enabled": 0, "trigger_type": "Doc Created", "actions": [], **more})
            self.attack(f"an automation of one person works {label}", answer, lambda: frappe.db.exists("Automation Flow", {"title": f"a {label} {key}"}))
        workflow, state = "w " + key, ["Draft", "Approved"]
        for name in state:
            if not frappe.db.exists("Workflow State", name):
                self.made.append(("Workflow State", _new(doctype="Workflow State", workflow_state_name=name).name))
        if not frappe.db.exists("Workflow Action Master", "Approve"):
            self.made.append(("Workflow Action Master", _new(doctype="Workflow Action Master", workflow_action_name="Approve").name))
        frappe.db.commit()
        answer = self.store(self.admin, "Workflow", {"workflow_name": workflow, "document_type": RELEASE, "is_active": 1, "workflow_state_field": "status", "states": [{"state": name, "doc_status": "0", "allow_edit": "System Manager"} for name in state],
                                                     "transitions": [{"state": "Draft", "action": "Approve", "next_state": "Approved", "allowed": "System Manager", "allow_self_approval": 1}]})
        self.attack("a workflow of Frappe takes over the steps of a payment", answer, lambda: frappe.db.exists("Workflow", workflow))

    # -- a protection is switched off --------------------------------------------------------------------------
    def protections(self):
        before = {field: frappe.db.get_single_value("System Settings", field) for field in ("enable_two_factor_auth", "two_factor_method")}
        role = _new(doctype="Role", role_name="Synthetic Two Step " + secrets.token_hex(4), two_factor_auth=1).name
        self.made.append(("Role", role))
        try:
            for label, off in (
                ("the system settings", lambda: self.admin.record("System Settings", "System Settings", "PUT", json={"enable_two_factor_auth": 0, **_as_found()})),
                ("EGID's own switch", lambda: self.admin.call("egid_core.api.v1.account_security.set_two_step", enabled=0)),
                ("the role", lambda: self.admin.record("Role", role, "PUT", json={"two_factor_auth": 0})),
            ):
                for field, value in (("enable_two_factor_auth", 1), ("two_factor_method", "OTP App")):
                    frappe.db.set_single_value("System Settings", field, value)
                frappe.db.commit()
                frappe.clear_cache()
                aim = {"document_type": "Role" if label == "the role" else "System Settings"}
                logs = lambda: frappe.db.count("EGID Governance Log", {"record_type": aim["document_type"], "user": self.admin.email})
                told = lambda: frappe.db.count("Notification Log", {**aim, "for_user": self.people["Owner"]})
                seen = logs(), told()
                answer = off()
                frappe.db.rollback()
                if label == "the role":  # of others, so it is allowed. The role of the owner is in owner_identity_acceptance
                    self.check(f"two-step sign-in switched off through {label}: it is on record, and the owner is told", (True, True, True), (answer.ok, logs() > seen[0], told() > seen[1]), "" if answer.ok else _raw(answer)[:160])
                else:
                    self.check(f"two-step sign-in switched off through {label}: refused, still on, and the attempt is on record", (403, 1, True), (answer.status_code, frappe.db.get_single_value("System Settings", "enable_two_factor_auth"), logs() > seen[0]), _raw(answer)[:160])
        finally:
            frappe.db.rollback()
            for field, value in before.items():
                frappe.db.set_single_value("System Settings", field, value)
            frappe.db.commit()

    # -- what has to keep working ------------------------------------------------------------------------------
    def lawful(self):
        key = secrets.token_hex(4)
        for label, doctype, values in (
            ("a report without code", "Report", {"report_name": "R " + key, "ref_doctype": "ToDo", "report_type": "Report Builder", "is_standard": "No", "json": "{}"}),
            ("a print format from the designer", "Print Format", {"name": "P " + key, "doc_type": "Sales Invoice", "standard": "No", "custom_format": 0, "print_format_builder_beta": 1, "format_data": "{}"}),
            ("a letter head", "Letter Head", {"letter_head_name": "L " + key, "source": "HTML", "content": "<p>EGID</p>"}),
            ("a number card", "Number Card", {"label": "N " + key, "type": "Document Type", "document_type": "ToDo", "function": "Count", "filters_json": "[]"}),
            ("a translation", "Translation", {"language": "ar", "source_text": "Synthetic " + key, "translated_text": "نص مترجم"}),
            ("a new field in a lead", "Custom Field", {"dt": "CRM Lead", "fieldname": "x_" + key, "label": "X", "fieldtype": "Data", "insert_after": "status"}),
            ("another label in a lead", "Property Setter", {"doctype_or_field": "DocField", "doc_type": "CRM Lead", "field_name": "website", "property": "label", "property_type": "Data", "value": "Site " + key}),
            ("a notice for staff", "Notification", {"name": "T " + key, "subject": "x", "document_type": "ToDo", "event": "New", "channel": "System Notification", "enabled": 0, "message": "x", "recipients": [{"receiver_by_role": "System Manager"}]}),
            ("a page of the site without code", "Web Page", {"title": "W " + key, "route": "w-" + key, "published": 0, "content_type": "Rich Text", "main_section": "<p>x</p>"}),
        ):
            answer = self.store(self.admin, doctype, values)
            self.check("lawful: " + label, True, answer.ok, "" if answer.ok else _raw(answer)[:200])
        for doctype, field in (("System Settings", "session_expiry"), ("Website Settings", "disable_signup"), ("Accounts Settings", "delete_linked_ledger_entries"), ("Global Defaults", "disable_rounded_total")):
            now = frappe.db.get_single_value(doctype, field)
            answer = self.store(self.admin, doctype, {field: now, **(_as_found() if doctype == "System Settings" else {})}, doctype)
            if doctype == "Accounts Settings":  # these belong to whoever leads the books. Since the money seats the role alone is not enough, also when an administrator gives it to the own account
                self.check(f"{doctype} are not saved with a role that the owner did not confirm", 403, answer.status_code, _raw(answer)[:200])
                account = self._user("Accounts Manager", "Accounts User")
                frappe.db.commit()
                books = Actor("books", account, self.password)
                answer = self.store(books, doctype, {field: now}, doctype)
            self.check(f"lawful: {doctype} are saved", True, answer.ok, "" if answer.ok else _raw(answer)[:200])
        self.check("lawful: a payment still reaches the owner and is approved", "Approved", frappe.db.get_value(RELEASE, self.move_release(self.reviewed(), "Approved"), "status"))


def _as_found():
    """The form of the settings asks for these. The language of the site stays, or every check after this one meets pages in another one."""
    return {"language": frappe.db.get_single_value("System Settings", "language") or "en", "time_zone": frappe.db.get_single_value("System Settings", "time_zone") or "Africa/Cairo"}


def run(part=None):
    if not (frappe.conf.allow_tests or frappe.conf.developer_mode):
        frappe.throw("This check creates synthetic records and runs on disposable test sites only.")
    frappe.local.conf.throttle_user_limit = 10000
    frappe.set_user("Administrator")
    language = _as_found()
    suite = SiteCode()
    suite.prepare()
    for name in [part] if part else PARTS:
        suite.run_part(name)
    suite.check("this check leaves the site's language as it was", language, _as_found())
    print("site code checks", suite.count, "failed", len(suite.failed))
    if suite.failed:
        raise SystemExit("Open ways: " + "; ".join(suite.failed))
    return "PASS"
