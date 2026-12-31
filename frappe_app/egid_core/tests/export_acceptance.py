"""An administrator of accounts takes everything out at once: the backup with its key, or a question straight to the database. Authorised internal test, synthetic data only.

Run with: bench --site <site> execute egid_core.tests.export_acceptance.run    (disposable sites only, the web server must run)
"""
import json
import os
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
PARTS = ("backups", "console", "trail", "lawful")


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

    def attempt(self, label, answer, harm):
        """Refused by our rule, no harm, and in the record of refusals."""
        frappe.db.rollback()
        before, self.seen = self.seen, frappe.db.count(LOG, {"rule": ["is", "set"]})
        said = json.dumps(answer.json(), ensure_ascii=False) if "/api/v2/" in answer.url else _raw(answer)  # the second version answers in another form
        self.check(label, (False, True, True), (bool(harm), any(text in said for text in SAYS), self.seen > before), f"{answer.status_code} {said[:160]}")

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
