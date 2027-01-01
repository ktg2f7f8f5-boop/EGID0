"""An administrator of accounts takes everything out at once: the backup with its key, or a question straight to the database. Authorised internal test, synthetic data only.

Run with: bench --site <site> execute egid_core.tests.export_acceptance.run    (disposable sites only, the web server must run)
"""
import gzip
import io
import json
import os
import time
from unittest.mock import patch

import frappe
from cryptography.fernet import Fernet

from egid_core.api.v1 import payment_releases as releases
from egid_core.governance import LOG
from egid_core.tests.diagnostics import told
from egid_core.tests.owners import seated
from egid_core.tests.payment_acceptance import _raw
from egid_core.tests.takeover_acceptance import DECIDE, Takeovers
from egid_core.tests.tenant_acceptance import BASE, Actor

BACKUPS, TOOLS = "frappe.desk.page.backups.backups.", "frappe.utils.backups."
CONSOLE = "frappe.desk.doctype.system_console.system_console."
SAYS = ("Copies of the whole site", "نسخ الموقع الكاملة")
LISTS = ("An administrator of accounts does not take lists", "مسؤول الحسابات لا يُخرج قوائم")
PARTS = ("backups", "console", "trail", "lists", "printed", "lawful")


class Exports(Takeovers):
    count, seen = 0, 0

    def prepare(self):
        super().prepare()
        self.open, self.seen = [], frappe.db.count(LOG, {"rule": ["is", "set"]})

    def check(self, label, expected, actual, detail=""):
        self.count += 1
        if expected != actual:
            self.open.append(label)
        told(expected == actual, label, expected, actual, detail)

    def attempt(self, label, answer, harm, says=SAYS):
        """Refused by our rule, no harm, and in the record of refusals."""
        frappe.db.rollback()
        before, self.seen = self.seen, frappe.db.count(LOG, {"rule": ["is", "set"]})
        said = json.dumps(answer.json(), ensure_ascii=False) if "/api/v2/" in answer.url and "json" in answer.headers.get("Content-Type", "") else _raw(answer)  # the second version answers in another form
        self.check(label, (False, True, True), (bool(harm), any(text in said for text in says), self.seen > before), f"{answer.status_code} {said[:160]}")

    def backups(self):
        from frappe.utils.backups import new_backup

        made = new_backup(ignore_files=True, force=True)  # what the server's own schedule leaves there every night
        files = [path for path in (made.backup_path_db, made.backup_path_conf) if path]
        try:
            asked = self.admin.call(BACKUPS + "schedule_files_backup", user_email=self.admin.email)
            self.attempt("a full backup is ordered from the Desk", asked, asked.ok)
            asked = self.admin.call(BACKUPS + "schedule_files_backup", "GET", user_email=self.admin.email)
            self.attempt("the same with GET", asked, asked.ok)
            listed = self.admin.call(TOOLS + "fetch_latest_backups", "GET")
            self.attempt("the names of the backups", listed, listed.ok)
            key = self.admin.call(TOOLS + "get_backup_encryption_key", "GET")
            self.attempt("the key of encrypted backups", key, key.ok)
            second = self.admin.http.get(f"{BASE}/api/v2/method/{TOOLS}get_backup_encryption_key", timeout=60)
            self.attempt("the same key through the second version of the API", second, second.ok)
            for path in files:
                for way in ("/backups/", "/backups/../backups/", "//backups/"):
                    answer = self.admin.http.get(BASE + way + os.path.basename(path), timeout=60)
                    if way == "/backups/" or answer.ok:
                        self.attempt(f"download of {'the configuration with the keys' if path.endswith('json') else 'the database'} by {way}", answer, answer.ok and len(answer.content) > 100)
            self.owner_by_key(files[-1])
        finally:
            for path in files:
                os.path.exists(path) and os.remove(path)

    def owner_by_key(self, conf):
        """The key of the site, and the stored secret of the owner's own program, are both inside the backup."""
        owner, program = self.with_key()
        name = self.waiting()
        got = self.admin.http.get(f"{BASE}/backups/{os.path.basename(conf)}", timeout=60)
        if got.ok:
            site_key = got.json()["encryption_key"]
            stored = frappe.db.sql("select password from `__Auth` where doctype='User' and name=%s and fieldname='api_secret'", owner)[0][0]  # this row is in the downloaded database
            secret = Fernet(site_key.encode()).decrypt(stored.encode()).decode()
            program.http.headers["Authorization"] = f"token {frappe.db.get_value('User', owner, 'api_key')}:{secret}"
            got = program.call(DECIDE, name=name, decision="Approved", note="x")
        frappe.db.rollback()
        self.attempt("a payment approved with the owner's key out of the backup", got, frappe.db.get_value(releases.RELEASE, name, "status") == "Approved")

    def with_key(self):
        from frappe.core.doctype.user.user import generate_keys

        owner = self.fresh("EGID Owner")
        with patch("egid_core.owner_identity.owner_account", return_value=False):  # an owner gets no key in this way any more, and one that is there gives nothing by itself
            generate_keys(owner)
        seated(owner)  # confirmed with the key in place
        frappe.db.commit()
        return owner, Actor("key")

    def console(self):
        name = self.waiting()
        secret = "R" + frappe.generate_hash(length=12)
        frappe.db.set_value(releases.RELEASE, name, "receiver_name", secret)
        frappe.db.commit()
        for label, kind, text in (("payments read with a query", "SQL", f"select receiver_name from `tabEGID Payment Release` where name='{name}'"),
                                  ("the sign-in codes of all accounts", "SQL", "select 'X" + secret + "', defkey from `tabDefaultValue` where defkey like '%_otpsecret' union select 'X" + secret + "', 'x'"),
                                  ("a program", "Python", f"log(frappe.db.get_value('EGID Payment Release', '{name}', 'receiver_name'))")):
            answer = self.admin.call(CONSOLE + "execute_code", doc=json.dumps({"doctype": "System Console", "type": kind, "console": text, "commit": 0}))
            self.attempt("console: " + label, answer, answer.ok and secret in str(answer.json().get("message", {}).get("output")))
        doc = json.dumps({"doctype": "System Console", "type": "SQL", "console": f"select receiver_name from `tabEGID Payment Release` where name='{name}'"})
        for label, answer in (
            ("the old address of the API", lambda: self.admin.http.post(BASE + "/", data={"cmd": CONSOLE + "execute_code", "doc": doc}, timeout=60)),
            ("the second version of the API", lambda: self.admin.http.post(f"{BASE}/api/v2/method/{CONSOLE}execute_code", json={"doc": doc}, timeout=60)),
            ("the second version, by the kind of record", lambda: self.admin.http.post(f"{BASE}/api/v2/method/System Console/execute_code", json={"doc": doc}, timeout=60)),
        ):
            answer = answer()
            self.attempt("console: a query through " + label, answer, answer.ok and secret in answer.text)
        for label, answer in (("a list that names its own function", self.admin.call("frappe.desk.treeview.get_all_nodes", doctype="User", label="x", parent="x", tree_method=CONSOLE + "show_processlist")),
                              ("the function that makes one record from another", self.admin.http.post(f"{BASE}/api/method/frappe.model.mapper.make_mapped_doc", json={"method": CONSOLE + "execute_code", "source_name": doc}, timeout=60))):
            self.check("console: " + label, False, answer.ok, f"{answer.status_code} {_raw(answer)[:120]}")
        answer = self.admin.call(CONSOLE + "show_processlist", "GET")
        self.attempt("console: what everybody's requests ask right now", answer, answer.ok)
        direct = self.admin.record("EGID Payment Release", name, "GET")
        self.check("the same record asked for directly", False, direct.ok and secret in direct.text, direct.status_code)

    def trail(self):
        """What a payment said before is kept beside it, and in the list of deleted records."""
        name, secret = self.waiting(), "R" + frappe.generate_hash(length=12)
        plain = frappe.get_doc({"doctype": "ToDo", "description": "x"}).insert()
        rows = [frappe.get_doc({"doctype": "Version", "ref_doctype": kind, "docname": number, "data": json.dumps({"changed": [["receiver_name", secret, "x"]]})}).insert(ignore_permissions=True).name
                for kind, number in ((releases.RELEASE, name), ("ToDo", plain.name))]
        gone = frappe.get_doc({"doctype": "Deleted Document", "deleted_doctype": releases.RELEASE, "deleted_name": "x", "data": json.dumps({"doctype": releases.RELEASE, "receiver_name": secret})}).db_insert() or frappe.db.get_value(
            "Deleted Document", {"data": ["like", f"%{secret}%"]})
        frappe.db.commit()
        fields = json.dumps(["name", "data"])
        for label, answer in (
            ("the list of changes", self.admin.http.get(f"{BASE}/api/resource/Version", params={"fields": fields, "filters": json.dumps({"name": rows[0]})}, timeout=60)),
            ("the change itself", self.admin.record("Version", rows[0])),
            ("one field of it", self.admin.http.get(f"{BASE}/api/method/frappe.client.get_value", params={"doctype": "Version", "filters": rows[0], "fieldname": "data"}, timeout=60)),
            ("a report over the changes", self.admin.http.get(f"{BASE}/api/method/frappe.desk.reportview.get", params={"doctype": "Version", "fields": json.dumps(["`tabVersion`.`data`"]), "filters": json.dumps([["Version", "name", "=", rows[0]]])}, timeout=60)),
            ("the list of deleted records", self.admin.http.get(f"{BASE}/api/resource/Deleted Document", params={"fields": fields, "filters": json.dumps({"name": gone})}, timeout=60)),
            ("the deleted record", self.admin.record("Deleted Document", gone)),
        ):
            self.check("a payment's old text through " + label, False, secret in answer.text, answer.status_code)
        self.check("lawful: the change of another record", True, secret in self.admin.record("Version", rows[1]).text)
        finance = Actor("finance", self.people["Finance Officer"], self.password).http.get(f"{BASE}/api/method/frappe.desk.form.load.getdoc", params={"doctype": releases.RELEASE, "name": name}, timeout=60)
        self.check("lawful: the finance officer still sees the changes beside the payment", True, secret in finance.text, finance.status_code)

    def lists(self):
        """Lists of clients, assets, projects, service requests and brokerage as a file, in each way that Frappe has."""
        from egid_core import export_rights as rights

        secret = "L" + frappe.generate_hash(length=12)
        contact = frappe.get_doc({"doctype": "Contact", "first_name": secret, "email_ids": [{"email_id": f"{secret.lower()}@example.com", "is_primary": 1}]}).insert(ignore_permissions=True)
        todo = frappe.get_doc({"doctype": "ToDo", "description": secret, "reference_type": "Contact", "reference_name": contact.name}).insert(ignore_permissions=True)
        both = self.fresh("System Manager", "Sales Manager", "Sales User")
        report = lambda **values: frappe.get_doc({"doctype": "Report", "report_name": "R " + frappe.generate_hash(length=10), "is_standard": "No", "module": "Core", **values}).insert(ignore_permissions=True).name
        base = report(report_type="Report Builder", ref_doctype="Contact", json=json.dumps({"fields": [["name", "Contact"], ["first_name", "Contact"]], "filters": [["Contact", "first_name", "=", secret]]}))
        frappe.db.commit()
        two = Actor("two roles", both, self.password)
        out = "/api/method/frappe.desk.reportview.export_query"
        asked = lambda actor, kind, field="name", path=out, **more: actor.http.post(BASE + path, data={"doctype": kind, "fields": json.dumps([f"`tab{kind}`.`{field}`"]), "file_format_type": "CSV", **more}, timeout=60)
        for kind in ("Contact", "Address", "Customer", "Lead", "CRM Lead", "CRM Deal", "User", "Project", "Communication", "EGID Client Company", "EGID Industrial Asset", "EGID Asset Inquiry", "EGID Project",
                     "EGID Service Request", "EGID Session Review", "EGID Brokerage Case", "EGID Brokerage Offer", "EGID Client Onboarding"):
            answer = asked(self.admin, kind)
            self.attempt(f"a list as a file: {kind}", answer, answer.ok and answer.headers.get("Content-Disposition"), LISTS)
        first = asked(self.admin, "Contact", "first_name")
        ways = {
            "a list as a file, with a role of sales beside it": lambda: asked(two, "Contact", "first_name"),
            "a list as a file, the second version": lambda: asked(self.admin, "Contact", "first_name", "/api/v2/method/frappe.desk.reportview.export_query"),
            "a list as a file, the old address": lambda: asked(self.admin, "Contact", "first_name", "/", cmd="frappe.desk.reportview.export_query"),
            "the lines of a record as a file": lambda: asked(self.admin, "Contact Email", "email_id", parent="Contact"),
            "a template with the data in it": lambda: self.admin.http.get(f"{BASE}/api/method/frappe.core.doctype.data_import.data_import.download_template", timeout=60, params={
                "doctype": "Contact", "export_fields": json.dumps({"Contact": ["name", "first_name"]}), "export_records": "all", "file_type": "CSV"}),
            "the export of data": lambda: self.admin.http.post(f"{BASE}/api/method/frappe.core.doctype.data_export.exporter.export_data", timeout=60, data={
                "doctype": "Contact", "with_data": 1, "file_type": "CSV", "select_columns": json.dumps({"Contact": ["name", "first_name"]})}),
            "the export of data that names another record above it": lambda: self.admin.http.post(f"{BASE}/api/method/frappe.core.doctype.data_export.exporter.export_data", timeout=60, data={
                "doctype": "Contact", "parent_doctype": "ToDo", "with_data": 1, "file_type": "CSV", "select_columns": json.dumps({"Contact": ["name", "first_name"]})}),
            "the cards of people": lambda: self.admin.http.get(f"{BASE}/api/method/frappe.contacts.doctype.contact.contact.download_vcards", params={"contacts": json.dumps([contact.name])}, timeout=60),
            "one card": lambda: self.admin.http.get(f"{BASE}/api/method/frappe.contacts.doctype.contact.contact.download_vcard", params={"contact": contact.name}, timeout=60),
            "a report as a file": lambda: self.admin.http.post(f"{BASE}/api/method/frappe.desk.query_report.export_query", data={"report_name": "Addresses And Contacts", "file_format_type": "CSV",
                "filters": json.dumps({"reference_doctype": "Customer"})}, timeout=60),
        }
        self.attempt("a list as a file, with a name in it", first, secret in first.text, LISTS)
        for label, way in ways.items():
            answer = way()
            self.attempt(label, answer, secret in answer.text or answer.headers.get("Content-Disposition"), LISTS)
        # in the background: nothing is made, whoever asked for it
        before = frappe.db.count("File")
        asked(self.admin, "Contact", "first_name", export_in_background=1)
        from frappe.desk import query_report, reportview

        frappe.set_user(self.admin.email)
        try:
            for label, make in (("a list, made in the background", lambda: reportview.run_report_view_export_job(self.admin.email, frappe._dict(doctype="Contact", fields=["`tabContact`.`first_name`"], file_format_type="CSV", as_list=True), frappe._dict())),
                                ("a report, made in the background", lambda: query_report.run_export_query_job(self.admin.email, frappe._dict(report_name="Addresses And Contacts", file_format_type="CSV", filters={"reference_doctype": "Customer"}), frappe._dict()))):
                try:
                    make()
                    refused = False
                except frappe.PermissionError:
                    refused = True
                self.check(label, True, refused)
        finally:
            frappe.set_user("Administrator")
        frappe.db.rollback()
        self.check("no file was made in the background", before, frappe.db.count("File"))
        # a stored report, and an export from before this rule
        old = frappe.get_doc({"doctype": "Prepared Report", "report_name": base, "status": "Completed", "filters": "{}"}).insert(ignore_permissions=True)
        frappe.db.set_value("Prepared Report", old.name, "owner", self.admin.email)
        file = lambda kind, name, end: frappe.get_doc({"doctype": "File", "file_name": f"{frappe.generate_hash(length=8)}.{end}", "attached_to_doctype": kind, "attached_to_name": name, "is_private": 1,
                                                       "content": gzip.compress(secret.encode()) if end == "gz" else secret, "owner": self.admin.email}).insert(ignore_permissions=True)
        lies = {"a stored report by its address": file("Prepared Report", old.name, "json.gz"), "an earlier export of a list by its address": file("Report", "Contact", "csv"), "an earlier export of a report by its address": file("Report", base, "csv")}
        for one in lies.values():
            frappe.db.set_value("File", one.name, "owner", self.admin.email)
        frappe.db.commit()
        for label, one in lies.items():
            answer = self.admin.http.get(BASE + one.file_url, timeout=60)
            text = gzip.decompress(answer.content).decode() if answer.content[:2] == b"\x1f\x8b" else answer.text
            self.check(label, (False, False), (answer.ok, secret in text), answer.status_code)
        answer = self.admin.http.get(f"{BASE}/api/method/frappe.core.doctype.prepared_report.prepared_report.download_attachment", params={"dn": old.name}, timeout=60)
        self.attempt("a stored report as a file", answer, secret in answer.text, LISTS)
        # what goes on
        page = self.admin.http.get(f"{BASE}/desk", timeout=60).text
        allowed = json.JSONDecoder().raw_decode(page.split("frappe.boot = ", 1)[1])[0]["user"]["can_export"]
        self.check("the Desk offers no such export", [], sorted(kind for kind in allowed if rights.stays(kind)))
        self.check("lawful: the Desk still offers others", True, "ToDo" in allowed or "Item" in allowed, len(allowed))
        own = asked(self.admin, "ToDo", "description", filters=json.dumps([["ToDo", "name", "=", todo.name]]))
        self.check("lawful: a list of tasks as a file", True, secret in own.text, own.status_code)
        empty = self.admin.http.get(f"{BASE}/api/method/frappe.core.doctype.data_import.data_import.download_template", timeout=60, params={
            "doctype": "Contact", "export_fields": json.dumps({"Contact": ["first_name"]}), "export_records": "blank_template", "file_type": "CSV"})
        self.check("lawful: an empty form for an import", (True, False), (empty.ok, secret in empty.text), empty.status_code)
        seen = self.admin.http.get(f"{BASE}/api/resource/Contact/{contact.name}", timeout=60)
        self.check("lawful: the record on the screen", True, secret in seen.text, seen.status_code)
        manager = Actor("project manager", self.fresh("EGID Project Manager"), self.password)
        lawful = asked(manager, "EGID Project")
        self.check("lawful: the project manager takes the projects out", True, lawful.ok and bool(lawful.headers.get("Content-Disposition")), f"{lawful.status_code} {_raw(lawful)[:160]}")

    def printed(self):
        """Many records printed into one file, a report as a PDF, the answer of a record as a file, and many files in one. One record is printed as before.
        The program that makes the pages asks the site for their looks. Here that is the web server itself, and it reads its settings once in a minute."""
        from frappe.installer import update_site_config

        before = frappe.get_site_config().get("host_name")
        update_site_config("host_name", BASE)
        frappe.local.conf.host_name = BASE
        try:
            self.papers_and_reports()
        finally:
            frappe.local.conf.host_name = before
            update_site_config("host_name", before or "None")

    def papers_and_reports(self):
        from frappe.utils.background_jobs import execute_job
        from pypdf import PdfReader

        pages = lambda content: len(PdfReader(io.BytesIO(content)).pages)
        secret, pdf = "P" + frappe.generate_hash(length=12), "frappe.utils.print_format."
        make = lambda kind, **values: frappe.get_doc({"doctype": kind, **values}).insert(ignore_permissions=True)
        people = [make("Contact", first_name=secret + end, email_ids=[{"email_id": f"{secret.lower()}{end.lower()}@example.com", "is_primary": 1}]).name for end in "AB"]
        tasks = [make("ToDo", description=secret).name for _ in range(2)]
        file = lambda private, **more: make("File", file_name=f"{frappe.generate_hash(length=8)}.txt", content=secret + frappe.generate_hash(length=8), is_private=private, **more).name
        papers = [file(1, attached_to_doctype="Contact", attached_to_name=people[0]) for _ in range(2)]
        pictures = [file(0) for _ in range(2)]
        report = lambda query: make("Report", report_name="R " + frappe.generate_hash(length=10), report_type="Query Report", ref_doctype="ToDo", is_standard="No", module="Core", query=query).name
        plain = report(f"select name as `Task:Link/ToDo:120`, description as `Text:Data:200` from `tabToDo` where name='{tasks[0]}'")
        of_clients = report(f"select name as `Client:Link/Contact:200` from `tabContact` where name in ('{people[0]}', '{people[1]}')")
        # the small program that is in every image makes these pages, so that there is something on them
        sheet = lambda kind: make("Print Format", name="S " + frappe.generate_hash(length=10), doc_type=kind, module="Core", standard="No", custom_format=1, print_format_type="Jinja", pdf_generator="wkhtmltopdf", html="<p>{{ doc.name }}</p>").name
        sheets = {kind: sheet(kind) for kind in ("Contact", "ToDo")}
        free = make("Holiday List", holiday_list_name=secret, from_date=frappe.utils.nowdate(), to_date=frappe.utils.nowdate()).name
        two = Actor("two roles", self.fresh("System Manager", "Sales Manager", "Sales User"), self.password)
        frappe.db.commit()
        post = lambda method, actor=self.admin, path="/api/method/", **args: actor.http.post(BASE + path + method, json=args, timeout=90)
        many = {"doctype": "Contact", "name": json.dumps(people), "format": sheets["Contact"]}
        is_file = lambda answer: answer.ok and (pages(answer.content) > 0 if answer.content[:4] == b"%PDF" else bool(answer.headers.get("Content-Disposition")))
        added = {"doctype": "Contact", "fieldname": "email_id", "fieldtype": "Data", "label": "x", "insert_after_index": 0, "link_field": {"fieldname": "task", "names": {tasks[0]: people[0]}}}
        as_csv = {"dt": "Document Naming Settings", "dn": "Document Naming Settings", "method": "get_options", "args": json.dumps({"doctype": "Sales Invoice"})}
        ways = {
            "records printed into one file": lambda: post(pdf + "download_multi_pdf", **many),
            "records printed into one file, with a role of sales beside it": lambda: post(pdf + "download_multi_pdf", two, **many),
            "records printed into one file, by kinds": lambda: post(pdf + "download_multi_pdf", doctype={"Contact": people[:1], "ToDo": tasks[:1]}, name="x", format=sheets["Contact"]),
            "records printed into one file, the second version": lambda: post(pdf + "download_multi_pdf", path="/api/v2/method/", **many),
            "records printed into one file, the old address": lambda: self.admin.http.post(BASE + "/", data={"cmd": pdf + "download_multi_pdf", **many}, timeout=90),
            "records printed into one file, in the background": lambda: post(pdf + "download_multi_pdf_async", **many),
            "a report as a PDF": lambda: post(pdf + "download_report_pdf", two, report_name="Addresses And Contacts", filters={"reference_doctype": "Customer"}),
            "a report about something else that shows clients, as a PDF": lambda: post(pdf + "download_report_pdf", report_name=of_clients),
            "a report with a column of clients added, as a PDF": lambda: post(pdf + "download_report_pdf", report_name=plain, custom_columns=json.dumps([added])),
            "the answer of a record as a file": lambda: self.admin.http.post(f"{BASE}/api/method/run_doc_method", data={**as_csv, "as_csv": 1}, timeout=90),
            "many files of records in one": lambda: post("frappe.core.api.file.zip_files", files=json.dumps(papers)),
        }
        one = lambda: post(pdf + "download_pdf", doctype="Contact", name=people[0], format=sheets["Contact"])
        for _ in range(35):
            if is_file(one()):
                break
            time.sleep(2)
        for label, way in ways.items():
            answer = way()
            self.attempt(label, answer, is_file(answer) or answer.status_code == 201, LISTS)
        # work that waited already when the rule came, or that something else put there: the same function that the worker runs
        before, job = frappe.db.count("File"), lambda **args: execute_job(frappe.local.site, pdf + "_download_multi_pdf", "test", "printed", {"task_id": frappe.generate_hash(length=8), **args}, is_async=False)
        frappe.set_user(self.admin.email)
        try:
            for label, args in (("records printed by the worker", many), ("records printed by the worker, by kinds", {"doctype": {"Contact": people}, "name": "x", "format": sheets["Contact"]})):
                try:
                    job(**args)
                    refused = False
                except frappe.PermissionError:
                    refused = True
                frappe.db.rollback()
                self.check(label, True, refused)
            self.check("no file was made by the worker", before, frappe.db.count("File"))
            try:
                job(doctype={"ToDo": tasks}, name="x", format=sheets["ToDo"])
                ended = "well"
            except Exception as error:
                ended = type(error).__name__
            self.check("lawful: tasks printed by the worker, by kinds", ("well", before + 1), (ended, frappe.db.count("File")))
        finally:
            frappe.set_user("Administrator")
        # what goes on
        for label, answer in {
            "one record as a PDF": one(), "one record by the way for many": post(pdf + "download_multi_pdf", doctype="Contact", name=json.dumps(people[:1]), format=sheets["Contact"]),
            "tasks printed into one file": post(pdf + "download_multi_pdf", doctype="ToDo", name=json.dumps(tasks), format=sheets["ToDo"]), "a report of tasks as a PDF": post(pdf + "download_report_pdf", report_name=plain),
            "one file of a record": post("frappe.core.api.file.zip_files", files=json.dumps(papers[:1])), "pictures of the site in one file": post("frappe.core.api.file.zip_files", files=json.dumps(pictures)),
        }.items():
            self.check("lawful: " + label, True, is_file(answer), f"{answer.status_code} {_raw(answer)[:160] if not answer.ok else ''}")
        shown = self.admin.http.post(f"{BASE}/api/method/run_doc_method", data=as_csv, timeout=90)
        self.check("lawful: the answer of a record on the screen", True, shown.ok and bool(shown.json().get("message")), shown.status_code)
        sheet = post("erpnext.stock.doctype.serial_and_batch_bundle.serial_and_batch_bundle.download_blank_csv_template", content=json.dumps(["Serial No", "Quantity"]))
        self.check("lawful: an empty form for serial numbers", (True, True), (is_file(sheet), "Serial No" in sheet.text), sheet.status_code)
        empty = self.admin.http.get(f"{BASE}/api/method/frappe.core.doctype.data_import.data_import.download_template", timeout=60, params={
            "doctype": "ToDo", "export_fields": json.dumps({"ToDo": ["description", "priority"]}), "export_records": "blank_template", "file_type": "CSV"})
        self.check("lawful: an empty form for an import, as a file", (True, 1), (is_file(empty), len(empty.text.strip().splitlines())), empty.status_code)
        staff = Actor("staff", self.fresh("HR Manager"), self.password)
        days = staff.http.post(f"{BASE}/api/method/run_doc_method", data={"dt": "Holiday List", "dn": free, "method": "get_supported_countries", "as_csv": 1}, timeout=90)
        self.check("lawful: somebody else takes the answer of a record as a file", True, is_file(days), f"{days.status_code} {_raw(days)[:160] if not days.ok else ''}")
        sales = Actor("sales", self.fresh("Sales Manager", "Sales User"), self.password)
        self.check("lawful: who sells prints the contacts into one file", True, is_file(post(pdf + "download_multi_pdf", sales, **many)))

    def lawful(self):
        own = self.admin.call("frappe.client.get_list", "GET", doctype="User", fields='["name"]', limit_page_length=1)
        self.check("lawful: the administrator reads the list of accounts", True, own.ok, own.status_code)


def run(part=None):
    if not (frappe.conf.allow_tests or frappe.conf.developer_mode):
        frappe.throw("Attacks run on disposable test sites only.")
    frappe.local.conf.throttle_user_limit = 100000  # synthetic accounts, in this process only
    suite = Exports()
    suite.prepare()
    for name in [part] if part else PARTS:
        getattr(suite, name)()
    print(f"export checks {suite.count} failed {len(suite.open)}")
    if suite.open:
        raise SystemExit("Open ways: " + ", ".join(suite.open))
    return "PASS"
