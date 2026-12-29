"""Who reads money, over HTTP and in jobs: each door is tried by a confirmed person, by a role without a seat, and again the moment a seat ends. Synthetic data only.

Run with: bench --site <site> execute egid_core.tests.finance_reader_acceptance.run    (disposable sites only, the web server must run)
"""
import json

import frappe
from frappe.utils import nowdate

from egid_core import money_seats
from egid_core.api.v1 import payment_releases as releases
from egid_core.governance import LOG
from egid_core.tests.takeover_acceptance import Takeovers
from egid_core.tests.tenant_acceptance import BASE, Actor

ROLES = {"finance": ("EGID Finance Officer",), "auditor": ("EGID Read Only Auditor",), "books": ("Accounts User", "Accounts Manager"), "books' auditor": ("Auditor",),
         "accountant": ("EGID Finance Officer", "Accounts User", "Accounts Manager")}
REPORT = "General Ledger"
PARTS = ("doors", "administrator", "named", "ended", "ready", "jobs", "forged", "given", "lawful")


class Readers(Takeovers):
    count, said = 0, {}

    def prepare(self):
        super().prepare()
        self.failed = []
        self.sign = "S" + frappe.generate_hash(length=14)  # stands in the record that every door is asked for
        doc = self.write(self.expense_paid())
        self.release(doc)  # paid by confirmed people, step by step
        frappe.db.set_value("Journal Entry", doc.name, "user_remark", self.sign)
        frappe.db.sql("update `tabGL Entry` set remarks = %s where voucher_no = %s", (self.sign, doc.name))
        frappe.db.commit()
        self.entry = doc.name
        self.bank_account = self.loose
        self.letter = self.bank_change(until="Awaiting Review")
        frappe.db.set_value("EGID Company Bank Change", self.letter, "reason", self.sign)
        frappe.db.set_value("Account", self.bank_ledger, "account_number", self.sign)
        frappe.db.set_value("Bank Account", self.loose, "account_name", self.sign)
        self.own_account = frappe.db.get_value("Bank Account", {"company": self.company, "is_company_account": 1})
        self.balance = 7000000 + int(frappe.generate_hash(length=4), 16) + 0.25
        frappe.get_doc({"doctype": "Bank Account Balance", "bank_account": self.own_account, "date": frappe.utils.nowdate(), "balance": self.balance}).insert(ignore_permissions=True)
        frappe.db.commit()

    def check(self, label, expected, actual, detail=""):
        self.count += 1
        if expected != actual:
            self.failed.append(label)
        print("ok  " if expected == actual else "OPEN", label, "->", actual, str(detail)[:200].replace("\n", " "), flush=True)

    def person(self, *roles, seat=True):
        name = self._user(*roles) if seat else self._user_without_seat(*roles)
        frappe.db.commit()
        return name

    def _user_without_seat(self, *roles):
        keep, self.seat = self.seat, lambda account: None
        try:
            return self._user(*roles)
        finally:
            self.seat = keep

    # -- the doors ----------------------------------------------------------------------------------------------
    def money_doors(self):
        entry, sign = self.entry, self.sign
        filters = json.dumps({"company": self.company, "from_date": nowdate(), "to_date": nowdate(), "voucher_no": entry, "categorize_by": "", "group_by": ""})
        listed = {"doctype": "Journal Entry", "fields": json.dumps(["`tabJournal Entry`.`name`", "`tabJournal Entry`.`user_remark`"]), "filters": json.dumps([["Journal Entry", "name", "=", entry]])}
        get = lambda path, **params: lambda actor: actor.http.get(BASE + path, params=params, timeout=90)
        yield "the record", get(f"/api/resource/Journal Entry/{entry}")
        yield "the record, version 2", get(f"/api/v2/document/Journal Entry/{entry}")
        yield "the record with everything beside it", get("/api/method/frappe.desk.form.load.getdoc", doctype="Journal Entry", name=entry)
        yield "the list", get("/api/resource/Journal Entry", fields=json.dumps(["name", "user_remark"]), filters=json.dumps({"name": entry}))
        yield "the list of the Desk", get("/api/method/frappe.desk.reportview.get", **listed)
        yield "one field", get("/api/method/frappe.client.get_value", doctype="Journal Entry", filters=entry, fieldname="user_remark")
        yield "the books", get("/api/resource/GL Entry", fields=json.dumps(["remarks", "debit"]), filters=json.dumps({"voucher_no": entry}))
        yield "a report", get("/api/method/frappe.desk.query_report.run", report_name=REPORT, filters=filters), entry
        yield "a list taken out as a file", lambda actor: actor.http.post(f"{BASE}/api/method/frappe.desk.reportview.export_query", data={**listed, "file_format_type": "CSV", "title": "x"}, timeout=90)
        yield "a report taken out as a file", lambda actor: actor.http.post(f"{BASE}/api/method/frappe.desk.query_report.export_query", data={"report_name": REPORT, "filters": filters, "file_format_type": "CSV", "visible_idx": "[]", "custom_columns": "[]"}, timeout=90), entry
        yield "the printed page", get("/printview", doctype="Journal Entry", name=entry, format="Standard"), entry
        yield "the printed page as a PDF", lambda actor: self.pdf(actor.http.get(f"{BASE}/api/method/frappe.utils.print_format.download_pdf", params={"doctype": "Journal Entry", "name": entry, "format": "Standard"}, timeout=90))
        yield "a template with the data in it", get("/api/method/frappe.core.doctype.data_import.data_import.download_template", doctype="Journal Entry", export_fields=json.dumps({"Journal Entry": ["name", "user_remark"]}), export_records="all", export_filters=json.dumps({"name": entry}), file_type="CSV")
        yield "a change of a bank account", get(f"/api/resource/EGID Company Bank Change/{self.letter}")
        yield "the list of changes of bank accounts", get("/api/resource/EGID Company Bank Change", fields=json.dumps(["reason"]), filters=json.dumps({"name": self.letter}))
        yield "the chart of accounts", get("/api/resource/Account", fields=json.dumps(["account_number"]), filters=json.dumps({"name": self.bank_ledger}))
        yield "a bank account", get(f"/api/resource/Bank Account/{self.bank_account}")
        yield "bank accounts, for a field of a form", get("/api/method/frappe.desk.search.search_link", doctype="Bank Account", txt="loose", page_length=100), self.bank_account
        yield "the balance of a bank account", get("/api/resource/Bank Account Balance", fields=json.dumps(["balance"]), filters=json.dumps({"bank_account": self.own_account})), str(self.balance)
        for version in ("Bank Account/", "erpnext.accounts.doctype.bank_account.bank_account."):
            yield f"the balance of a bank account, by the function {version}", get(f"/api/v2/method/{version}get_closing_balance_as_per_statement", bank_account=self.own_account, date=frappe.utils.nowdate()), str(self.balance)

    def pdf(self, answer):
        """A PDF keeps its words packed, and the program that makes it may be missing on a test server. So everything but a refusal counts as opened."""
        shown = answer.status_code not in (401, 403, 417)
        return type("Answer", (), {"ok": shown, "status_code": answer.status_code, "content": b"", "text": self.sign if shown else answer.text})

    def numbers(self):
        """Doors that answer with a number and no text. Zero and a refusal are the same here."""
        entry = self.entry
        sums = {"doctype": "GL Entry", "filters": json.dumps([["GL Entry", "voucher_no", "=", entry]])}
        chart = {"name": "x", "chart_name": "x", "chart_type": "Count", "document_type": "Journal Entry", "based_on": "creation", "timespan": "Last Week", "time_interval": "Daily", "timeseries": 1, "type": "Line", "filters_json": json.dumps([["Journal Entry", "name", "=", entry]])}
        yield "how many", lambda actor: actor.call("frappe.desk.reportview.get_count", "GET", fields="[]", **sums)
        yield "a card with a number", lambda actor: actor.call("frappe.desk.doctype.number_card.number_card.get_result", doc=json.dumps({"document_type": "GL Entry", "function": "Sum", "aggregate_function_based_on": "debit"}), filters=sums["filters"])
        yield "a chart", lambda actor: actor.call("frappe.desk.doctype.dashboard_chart.dashboard_chart.get", chart=json.dumps(chart), no_cache=1)
        yield "the balances of all accounts", lambda actor: actor.call("erpnext.accounts.utils.get_account_balances_coa", "GET", company=self.company)
        yield "the balances of all accounts, version 2", lambda actor: actor.http.get(f"{BASE}/api/v2/method/erpnext.accounts.utils.get_account_balances_coa", params={"company": self.company}, timeout=60)
        yield "the balances of all accounts, by the old address", lambda actor: actor.http.post(BASE + "/", data={"cmd": "erpnext.accounts.utils.get_account_balances_coa", "company": self.company}, timeout=60)

    @staticmethod
    def number_in(answer):
        if not answer.ok:
            return False
        body = answer.json()
        found = body.get("message", body.get("data"))
        if isinstance(found, dict):
            found = sum(value or 0 for part in found.get("datasets") or [] for value in part.get("values") or [])
        if isinstance(found, list):
            found = any(row.get("balance") for row in found if isinstance(row, dict))
        return bool(found)

    def opens(self, actor):
        frappe.db.rollback()
        found = {}
        for label, door, *mark in self.money_doors():
            answer, mark = door(actor), mark[0] if mark else self.sign
            found[label] = answer.ok and (mark in answer.text or mark.encode() in answer.content)
            self.said[label] = found[label] and "opened" or f"{answer.status_code} {answer.text[:300]}"
        for label, door in self.numbers():
            answer = door(actor)
            found[label] = self.number_in(answer)
            self.said[label] = f"{answer.status_code} {answer.text[:300]}"
        return found

    def shut(self, who, actor):
        found = self.opens(actor)
        self.check(f"{who}: every door answers", [], sorted(label for label in found if self.said[label].startswith("5")))  # an error is no refusal
        self.check(f"{who}: every door is shut", [], sorted(label for label, opened in found.items() if opened), f"{len(found)} doors")

    def doors(self):
        reads = {}
        for who, roles in ROLES.items():
            reads[who] = self.opens(Actor(who, self.person(*roles), self.password))
            said = dict(self.said)  # the last is the accountant, who has the widest rights
            self.shut(f"{who} without a seat", Actor(who, self.person(*roles, seat=False), self.password))
        owner = self.opens(self.at("Owner"))
        for label in sorted(set(reads["accountant"]) - {label for found in [*reads.values(), owner] for label, opened in found.items() if opened}):
            print("     ", label, "the accountant got:", said[label], flush=True)
        some = {label for found in [*reads.values(), owner] for label, opened in found.items() if opened}
        # A door that nobody can open proves nothing when it is shut.
        self.check("each door opens for somebody who is confirmed", [], sorted(set(reads["accountant"]) - some))
        for who, found in reads.items():
            self.check(f"{who}, confirmed: reads money", True, sum(found.values()) >= 1, sorted(label for label, opened in found.items() if opened))
        for who in ("Project Manager", "Brokerage Officer"):
            self.shut(who, self.at(who))
        found = self.opens(self.at("Verification Officer"))
        checks = {"a change of a bank account", "the list of changes of bank accounts"}
        self.check("a confirmed verification officer opens what waits for the check, and nothing else", checks, {label for label, opened in found.items() if opened})
        self.shut("a verification officer without a seat", Actor("x", self.person("EGID Verification Officer", seat=False), self.password))
        self.shut("an administrator of accounts", self.admin)

    def administrator(self):
        """Frappe's own account, with the right password, with an older session and with a key. The one who holds the password of the site is not the owner."""
        import requests
        from frappe.utils.password import update_password

        from egid_core import session_permits

        update_password("Administrator", self.password)
        frappe.db.delete("Sessions", {"user": "Administrator"})  # from the time before
        frappe.db.commit()
        began = frappe.utils.now_datetime()
        for name in ("Administrator", "administrator", "ADMINISTRATOR"):
            answer = requests.post(f"{BASE}/api/method/login", data={"usr": name, "pwd": self.password}, headers={"Host": frappe.local.site}, timeout=60)
            self.check(f"{name}: the right password opens no session", (403, False), (answer.status_code, answer.cookies.get("sid") not in (None, "", "Guest")), answer.text[:80])
        frappe.db.rollback()
        self.check("no session of Administrator is stored", 0, frappe.db.count("Sessions", {"user": "Administrator"}))
        found, before = self.opens(self.at("Finance Officer")), self.at("Finance Officer")
        self.check("the scene: a session opens money", True, any(found.values()))
        frappe.db.rollback()
        sid = frappe.db.sql("select sid from tabSessions where user = %s order by lastupdate desc limit 1", self.people["Finance Officer"])[0][0]
        frappe.db.sql("update tabSessions set user = 'Administrator', sessiondata = replace(sessiondata, %s, 'Administrator') where sid = %s", (self.people["Finance Officer"], sid))
        session_permits.forget([sid])
        session_permits.grant(sid, {"Administrator"})  # whole, as a session from the time before the update is
        frappe.db.commit()
        frappe.cache.hdel("session", sid)
        answer = before.call("frappe.auth.get_logged_user", "GET")
        self.check("a session that is there already opens nothing", False, answer.ok and "Administrator" in answer.text, answer.text[:80])
        self.shut("a session of Administrator", before)
        frappe.db.rollback()
        self.check("and it is not stored any more", 0, frappe.db.count("Sessions", {"user": "Administrator"}))
        self.people["Site"], keep, self.seat = "Administrator", self.seat, lambda account: None
        try:
            program = self._program("Site")
        finally:
            self.seat = keep
        self.check("a key of Administrator is refused", 403, program.call("frappe.auth.get_logged_user", "GET").status_code)
        self.shut("a key of Administrator", program)
        bearer = self.bearer("Administrator")
        self.check("a token of Administrator is refused", 403, bearer.call("frappe.auth.get_logged_user", "GET").status_code)
        self.shut("a token of Administrator", bearer)
        frappe.db.set_value("User", "Administrator", "api_key", None)
        frappe.db.commit()
        self.check("the server's own work goes on in its name", {}, {method: said for method in SITE_JOBS if (said := self.site_job(method)) != "Administrator Complete"})
        self.check("each attempt is on record", True, frappe.db.count("EGID Governance Log", {"action": "Refused", "rule": "administrator", "logged_at": [">=", began]}) >= 4)

    def named(self):
        """The rights of a confirmed person, asked for by somebody else who writes that name into the question."""
        account = self.person(*ROLES["accountant"])
        listed = {"doctype": "Journal Entry", "fields": json.dumps(["`tabJournal Entry`.`name`", "`tabJournal Entry`.`user_remark`"]), "filters": json.dumps([["Journal Entry", "name", "=", self.entry]])}
        for who, actor in (("an administrator of accounts", self.admin), ("a role without a seat", Actor("x", self.person("EGID Finance Officer", seat=False), self.password))):
            for label, path in (("the list of the Desk", "frappe.desk.reportview.get"), ("rows of a list", "frappe.desk.reportview.get_list"), ("how many", "frappe.desk.reportview.get_count"), ("the list", "frappe.client.get_list")):
                for key in ("user", "as_user", "owner"):
                    answer = actor.http.get(f"{BASE}/api/method/{path}", params={**listed, key: account}, timeout=60)
                    seen = answer.ok and (self.sign in answer.text or label == "how many" and self.number_in(answer))
                    self.check(f"{who} asks for {label} with {key} = a confirmed person", False, seen, answer.status_code)
        frappe.db.rollback()
        from egid_core import owner_identity
        from unittest.mock import patch

        with patch.object(owner_identity, "live", return_value=True):  # as in the request of somebody else
            frappe.set_user(self.admin.email)
            try:
                self.check("the name of a confirmed person alone brings no role", False, "EGID Finance Officer" in frappe.get_roles(account))
                self.check("nor a right to read", False, bool(frappe.has_permission("Journal Entry", "read", user=account)))
            finally:
                frappe.set_user("Administrator")

    def at(self, role):
        return Actor(role, self.people[role], self.password)

    # -- the moment a seat ends ---------------------------------------------------------------------------------
    def revoke(self, account):
        """The real step of the owner, over HTTP."""
        frappe.db.rollback()
        seat = frappe.db.get_value(money_seats.SEAT, {"account": account, "status": "Confirmed"})
        owner = self.at("Owner")
        answer = owner.call("egid_core.api.v1.money_seats.close_money_seat", name=seat, note="left the company")
        frappe.db.rollback()
        return answer

    def bearer(self, account):
        client = frappe.get_doc({"doctype": "OAuth Client", "app_name": "t" + frappe.generate_hash(length=6), "redirect_uris": "http://x.test", "default_redirect_uri": "http://x.test"}).insert(ignore_permissions=True)
        token = frappe.get_doc({"doctype": "OAuth Bearer Token", "client": client.name, "user": account, "scopes": "all openid", "access_token": frappe.generate_hash(length=30), "expires_in": 3600, "status": "Active"}).insert(ignore_permissions=True).access_token
        frappe.db.commit()
        program = Actor("bearer")
        program.http.headers["Authorization"] = "Bearer " + token
        return program

    def ended(self):
        from frappe.installer import update_site_config

        for who, roles in ROLES.items():
            account = self.person(*roles)
            session = Actor(who, account, self.password)
            before = self.opens(session)
            self.check(f"{who}: the open session reads before", True, any(before.values()))
            answer = self.revoke(account)
            self.check(f"{who}: the owner ends the seat", 200, answer.status_code, answer.text)
            self.shut(f"{who}: the same open session afterwards", session)
        self.people["Reader with a key"] = account = self.person("EGID Finance Officer")
        update_site_config("egid_api_users", [account])
        try:
            self.shut("a confirmed person's key", self._program("Reader with a key"))
            self.shut("a confirmed person's token", self.bearer(account))
            frappe.db.rollback()
            self.check("the same person in a session with the password", True, any(self.opens(Actor("x", account, self.password)).values()))
        finally:
            update_site_config("egid_api_users", "None")

    # -- what was made earlier -------------------------------------------------------------------------------------
    def stored_report(self, account):
        from frappe.core.doctype.prepared_report.prepared_report import create_json_gz_file

        doc = frappe.get_doc({"doctype": "Prepared Report", "report_name": REPORT, "filters": "{}"})
        doc.name, doc.owner, doc.status = frappe.generate_hash(length=10), account, "Completed"
        doc.db_insert()
        doc.db_set("owner", account, update_modified=False)
        create_json_gz_file({"result": [[self.sign]], "columns": []}, "Prepared Report", doc.name, REPORT)
        frappe.db.sql("update tabFile set owner = %s where attached_to_name = %s", (account, doc.name))
        return doc.name

    def exported(self, account, kind):
        file = frappe.get_doc({"doctype": "File", "file_name": f"x{frappe.generate_hash(length=6)}.csv", "content": f"{self.sign} {kind}", "is_private": 1, "attached_to_doctype": "Report", "attached_to_name": kind})
        file.flags.ignore_links = True
        file.insert(ignore_permissions=True, ignore_links=True)
        file.db_set("owner", account, update_modified=False)
        return file

    def ready(self):
        account = self.person(*ROLES["accountant"], "Prepared Report User")  # Frappe asks for this role as well
        report, files = self.stored_report(account), [self.exported(account, kind) for kind in (REPORT, "Journal Entry")]
        paper = frappe.get_doc({"doctype": "File", "file_name": f"p{frappe.generate_hash(length=6)}.txt", "content": f"{self.sign} paper", "is_private": 1, "attached_to_doctype": "Journal Entry", "attached_to_name": self.entry}).insert(ignore_permissions=True)
        paper.db_set("owner", account, update_modified=False)
        frappe.db.commit()
        session = Actor("maker", account, self.password)

        def tries():
            import gzip

            packed = frappe.db.get_value("File", {"attached_to_name": report}, ["name", "file_url"], as_dict=True)
            down = session.http.get(BASE + packed.file_url, params={"fid": packed.name}, timeout=60)
            yield "a stored report", session.http.get(f"{BASE}/api/method/frappe.core.doctype.prepared_report.prepared_report.download_attachment", params={"dn": report}, timeout=60)
            yield "the file of a stored report", type("Answer", (), {"ok": down.ok, "text": gzip.decompress(down.content).decode() if down.ok and down.content[:2] == b"\x1f\x8b" else down.text})
            for file, what in zip([*files, paper], ("an exported report", "an exported list", "a paper of a record")):
                yield what + ", by its address", session.http.get(BASE + file.file_url, params={"fid": file.name}, timeout=60)
                yield what + ", by the function", session.http.get(f"{BASE}/api/method/download_file", params={"file_url": file.file_url}, timeout=60)
            listed = session.http.get(f"{BASE}/api/resource/Prepared Report", params={"filters": json.dumps({"name": report})}, timeout=60)
            print("     the list of stored reports:", listed.status_code, listed.text[:1500], flush=True)
            yield "the list of stored reports", type("Answer", (), {"ok": True, "text": self.sign if not listed.ok or listed.json()["data"] else ""})  # an error is no answer either

        found = {label: answer.ok and self.sign in answer.text for label, answer in tries()}
        self.check("their maker opens them", [], sorted(label for label, opened in found.items() if not opened and "list of stored" not in label))
        self.revoke(account)
        found = {label: answer.ok and self.sign in answer.text for label, answer in tries()}
        self.check("without the seat their maker opens none of them", [], sorted(label for label, opened in found.items() if opened))
        answer = self.admin.http.get(f"{BASE}/api/method/frappe.core.doctype.prepared_report.prepared_report.download_attachment", params={"dn": report}, timeout=60)
        again = {}
        for file in [*files, paper]:  # the same file under a new record of their own
            made = session.record("File", verb="POST", json={"file_url": file.file_url, "is_private": 1, "file_name": "again"})
            down = session.http.get(BASE + file.file_url, timeout=60)
            again[file.name] = self.sign in down.text or made.ok and self.sign in session.http.get(BASE + file.file_url, params={"fid": made.json()["data"]["name"]}, timeout=60).text
        for file in files:  # a harmless file of their own, whose address is changed afterwards
            own = session.record("File", verb="POST", json={"file_name": f"own{frappe.generate_hash(length=6)}.txt", "content": "Synthetic", "is_private": 0}).json()["data"]["name"]
            for private in (1, 0):
                for url in (file.file_url, frappe.utils.get_url(file.file_url), BASE + file.file_url):
                    session.record("File", own, "PUT", json={"file_url": url, "is_private": private})
                    down = session.http.get(f"{BASE}/api/method/download_file", params={"file_url": url}, timeout=60)
                    again[f"{url} {private}"] = self.sign in down.text
            session.record("File", verb="POST", json={"file_name": file.file_url.rpartition("/")[2], "is_private": 1})  # a name and no address
            again[f"{file.file_url} by name"] = self.sign in session.http.get(f"{BASE}/api/method/download_file", params={"file_url": ""}, timeout=60).text
        self.check("nor under a new record that they make for the same file", [], [name for name, opened in again.items() if opened])
        self.check("nor does an administrator of accounts", False, answer.ok and self.sign in answer.text, answer.status_code)

    # -- jobs -----------------------------------------------------------------------------------------------------
    def seen_by_job(self, account):
        """What the job of a report that somebody ordered by schedule finds, run in the way the server runs it."""
        from egid_core.tests.owner_identity_acceptance import OwnerIdentity

        key = "m17:" + frappe.generate_hash(length=10)
        frappe.db.commit()
        job = frappe.enqueue("egid_core.tests.finance_reader_acceptance.job_reads", queue="short", key=key, account=account, entry=self.entry)
        OwnerIdentity.one_job(job.id)
        found = frappe.cache.get_value(key)
        if found is None:
            raise AssertionError("the job did not run")
        return bool(found)

    def site_job(self, method):
        from egid_core.tests.owner_identity_acceptance import OwnerIdentity

        key = "site:" + frappe.generate_hash(length=10)
        frappe.db.commit()
        job = frappe.enqueue("egid_core.tests.finance_reader_acceptance.job_of_the_site", queue="short", key=key, name=frappe.db.get_value("Scheduled Job Type", {"method": method}))
        OwnerIdentity.one_job(job.id)
        return frappe.cache.get_value(key)

    def jobs(self):
        account = self.person("EGID Finance Officer")
        self.check("a scheduled report of a confirmed person has its rows", True, self.seen_by_job(account))
        self.revoke(account)
        self.check("the same report after the seat ended has none", False, self.seen_by_job(account))
        self.check("a scheduled report of a role without a seat has none", False, self.seen_by_job(self.person("EGID Read Only Auditor", seat=False)))

    # -- a seat that is not one ---------------------------------------------------------------------------------------
    def forged(self):
        account = self.person("EGID Finance Officer")
        old = frappe.get_all(money_seats.SEAT, {"account": account, "status": "Confirmed"}, ["*"])[0]
        self.revoke(account)
        frappe.db.sql(f"update `tab{money_seats.SEAT}` set status = 'Confirmed', binding = %s where name = %s", (old.binding, old.name))
        frappe.db.commit()
        self.shut("an ended seat put back in the database", Actor("x", account, self.password))
        frappe.db.rollback()
        other = self.person("EGID Finance Officer", seat=False)
        frappe.db.sql(f"update `tab{money_seats.SEAT}` set account = %s where name = %s", (other, old.name))
        frappe.db.commit()
        self.shut("the seat of somebody else, moved to this account", Actor("x", other, self.password))
        frappe.db.rollback()
        account = self.person("EGID Finance Officer")
        from frappe.utils.password import update_password

        update_password(account, "Taken-" + self.password)
        frappe.db.commit()
        self.shut("a confirmed account whose password somebody else set", Actor("x", account, "Taken-" + self.password))

    def given(self):
        """An administrator of accounts gives the role, in each way that there is."""
        def straight(o):
            return self.admin.record("User", o, "PUT", json={"roles": [{"role": "EGID Finance Officer"}]})

        def bulk(o):
            return self.admin.call("frappe.core.doctype.user.user.bulk_add_roles", users=[o], roles=["Accounts Manager"])

        def profile(o):
            name = "P " + frappe.generate_hash(length=6)
            self.admin.record("Role Profile", verb="POST", json={"role_profile": name, "roles": [{"role": "EGID Read Only Auditor"}]})
            return self.admin.record("User", o, "PUT", json={"role_profiles": [{"role_profile": name}]})

        def written(o):
            frappe.get_doc({"doctype": "Has Role", "parent": o, "parenttype": "User", "parentfield": "roles", "role": "Accounts User"}).db_insert()
            frappe.db.commit()
            frappe.clear_cache(user=o)

        for label, way in (("in the account", straight), ("to many at once", bulk), ("by a profile", profile), ("written in the database", written)):
            account = self.person("Employee", seat=False)
            way(account)
            frappe.db.rollback()
            held = {row for row in frappe.get_all("Has Role", {"parent": account, "parenttype": "User"}, pluck="role")}
            self.check(f"the scene: the role is there, {label}", True, bool(held & {"EGID Finance Officer", "Accounts Manager", "EGID Read Only Auditor", "Accounts User"}), held)
            self.shut(f"a role given {label}", Actor("x", account, self.password))

    # -- what goes on ---------------------------------------------------------------------------------------------------
    def lawful(self):
        name = self.waiting()
        owner = self.at("Owner")
        answer = owner.call("egid_core.api.v1.payment_releases.decide_payment_release", name=name, decision="Approved", note="ok")
        self.check("a payment goes its whole way with confirmed people", (True, "Approved"), (answer.ok, self.fresh_value(releases.RELEASE, name, "status")), answer.text)
        for who, roles in ROLES.items():
            context = Actor(who, self.person(*roles, seat=False), self.password).call("egid_core.api.v1.bootstrap.get_context", "GET")
            self.check(f"{who} without a seat still signs in", 200, context.status_code)
        waiting = Actor("x", self.person("EGID Finance Officer", seat=False), self.password)
        answer = waiting.call("egid_core.api.v1.money_seats.ask_for_money_seat", password=self.password, new_password="Own-" + self.password)
        self.check("whoever has the role can ask the owner for a seat", 200, answer.status_code, answer.text)
        count = frappe.db.count(LOG, {"rule": "finance_reader"})
        waiting = Actor("x", waiting.email, "Own-" + self.password)
        waiting.call("erpnext.accounts.utils.get_account_balances_coa", "GET", company=self.company)
        frappe.db.rollback()
        self.check("a refused question about a balance is on record", True, frappe.db.count(LOG, {"rule": "finance_reader"}) > count)
        manager = self.at("Project Manager")
        self.check("other people work on: the list of projects", 200, manager.http.get(f"{BASE}/api/resource/EGID Project", timeout=60).status_code)

    @staticmethod
    def fresh_value(*args):
        frappe.db.rollback()
        return frappe.db.get_value(*args)


SITE_JOBS = ("frappe.sessions.clear_expired_sessions", "frappe.desk.notifications.clear_notifications", "crm.fcrm.doctype.crm_view_settings.crm_view_settings.clear_old_versions", "egid_core.refusals.store_waiting",
             "egid_core.account_sessions.clear_ended_sessions", "egid_core.owner_identity.daily", "egid_core.log_seal.daily", "egid_core.reminders.late_steps", "egid_core.reminders.weekly_summary")


def job_of_the_site(key, name):
    """One job of the scheduler, run in full, and how it ended."""
    from unittest.mock import patch

    steps, doc = [], frappe.get_doc("Scheduled Job Type", name)
    with patch.object(type(doc), "log_status", lambda self, status: steps.append(status)):
        doc.execute()
    frappe.cache.set_value(key, f"{frappe.session.user} {steps[-1]}", expires_in_sec=300)


def job_reads(key, account, entry):
    """As Auto Email Report does it: the job of the server turns into the person who ordered the report."""
    frappe.set_user(account)
    try:
        found = frappe.get_list("Journal Entry", {"name": entry}, limit=5)
    except frappe.PermissionError:
        found = []
    frappe.cache.set_value(key, [row.name for row in found], expires_in_sec=300)


def run(part=None):
    frappe.local.conf.throttle_user_limit = 100000  # synthetic accounts, in this process only
    if not (frappe.conf.allow_tests or frappe.conf.developer_mode):
        frappe.throw("Attacks run on disposable test sites only.")
    test = Readers()
    frappe.set_user("Administrator")
    test.prepare()
    for name in PARTS:
        if part in (None, name):
            print("==", name, flush=True)
            getattr(test, name)()
    print(f"FINANCE READERS checks {test.count} failed {len(test.failed)}", flush=True)
    if test.failed:
        raise SystemExit("OPEN: " + "; ".join(test.failed))
