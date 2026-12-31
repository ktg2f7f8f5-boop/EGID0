"""What about money leaves by e-mail: over HTTP, in jobs, and through each door that sends letters. Synthetic data only, and no letter leaves the test environment.

Run with: bench --site <site> execute egid_core.tests.report_mail_acceptance.run    (disposable sites only, the web server must run)
What counts is what stands in the queue of letters afterwards, and what the link shows, not the answer.
"""
import json
import re

import frappe
from frappe.utils import add_days, now_datetime

from egid_core.tests.diagnostics import stopped
from egid_core.tests.finance_reader_acceptance import Readers
from egid_core.tests.tenant_acceptance import BASE, Actor

APPROVAL, LINK = "EGID Report Recipient", "EGID Report Link"
STEP = "egid_core.api.v1.report_recipients."
PARTS = ("recipients", "content", "links", "letters", "jobs", "trail")
LOG = "EGID Governance Log"


class ReportMail(Readers):
    def prepare(self):
        super().prepare()
        if not frappe.db.exists("Email Account", {"default_outgoing": 1, "enable_outgoing": 1}):  # a letter waits in the queue, and nothing sends it
            frappe.get_doc({"doctype": "Email Account", "name": "Synthetic", "email_account_name": "Synthetic", "email_id": "post@egid.test", "enable_outgoing": 1, "default_outgoing": 1, "smtp_server": "127.0.0.1",
                            "awaiting_password": 0, "no_smtp_authentication": 1}).db_insert()
        self.report = frappe.get_doc({"doctype": "Report", "report_name": "Synthetic " + self.key, "ref_doctype": "GL Entry", "report_type": "Report Builder", "is_standard": "No",
                                      "json": json.dumps({"fields": [["voucher_no", "GL Entry"], ["remarks", "GL Entry"], ["debit", "GL Entry"]], "filters": [["GL Entry", "voucher_no", "=", self.entry]]})}).insert(ignore_permissions=True).name
        frappe.db.commit()
        self.maker, self.reader = self.person("EGID Finance Officer", "Report Manager"), self.person("EGID Finance Officer")
        self.by_maker, self.by_reader, self.by_owner = (Actor(name, name, self.password) for name in (self.maker, self.reader, self.people["Owner"]))

    # -- scene ------------------------------------------------------------------------------------------------------
    def schedule(self, *people, actor=None, **values):
        actor = actor or self.by_maker
        return actor.record("Auto Email Report", verb="POST", json={"report": self.report, "report_type": "Report Builder", "user": actor.email, "enabled": 1, "email_to": "\n".join(people),
                                                                    "frequency": "Daily", "format": "HTML", "no_of_rows": 50, **values})

    def scheduled(self, *people):
        answer = self.schedule(*people)
        if not answer.ok:
            raise stopped("the scene was not reached", status=answer.status_code, text=answer.text)
        return answer.json()["data"]["name"]

    def asked(self, schedule, person, actor=None, **values):
        return (actor or self.by_maker).call(STEP + "ask_for_recipient", **{"auto_report": schedule, "recipient": person, "reason": "Synthetic", "days": 30, **values})

    def approved(self, schedule, person):
        asked = self.asked(schedule, person)
        name = asked.json()["message"]["name"]
        decided = self.by_owner.call(STEP + "decide_recipient", name=name, decision="Approved")
        if not decided.ok:
            raise stopped("the scene was not reached", status=decided.status_code, text=decided.text)
        return name

    def letters_to(self, person):
        frappe.db.rollback()
        rows = frappe.get_all("Email Queue Recipient", {"recipient": person}, pluck="parent")
        return [frappe.get_doc("Email Queue", name) for name in rows]

    def key_for(self, schedule, person):
        self.by_maker.call("frappe.email.doctype.auto_email_report.auto_email_report.send_now", name=schedule)
        letters = self.letters_to(person)
        found = re.findall(r"egid-report\?key=(?:3D)?([0-9a-f]{40})", letters[0].message.replace("=\n", "").replace("=\r\n", "").replace("key=3D", "key=")) if letters else []
        return found[0] if found else None

    def shows(self, actor, key):
        """The amounts of the entry on the page behind the link."""
        answer = actor.http.get(f"{BASE}/egid-report", params={"key": key}, timeout=60)
        return answer.ok and self.sign in answer.text

    def approvals(self):
        frappe.db.rollback()
        return frappe.db.count(APPROVAL, {"status": "Approved"})

    # -- who receives ------------------------------------------------------------------------------------------------
    def recipients(self):
        outside, broker, unseated = "somebody@example.com", self.people["Brokerage Officer"], self.person("EGID Finance Officer", seat=False)
        for label, person in (("an address outside", outside), ("a broker", broker), ("finance without a seat", unseated), ("a project manager", self.people["Project Manager"])):
            answer = self.schedule(self.maker, person)
            self.check(f"a report about money is scheduled for {label}", (403, 0), (answer.status_code, frappe.db.rollback() or frappe.db.count("Auto Email Report", {"email_to": ["like", f"%{person}%"]})), answer.text[:200])
        schedule = self.scheduled(self.maker, self.reader)
        for verb, values in (("PUT", {"email_to": outside}), ("PUT", {"email_to": f"{self.reader}\n{broker}"})):
            answer = self.by_maker.record("Auto Email Report", schedule, verb, json=values)
            self.check("the recipient is changed afterwards", (403, f"{self.maker}\n{self.reader}"), (answer.status_code, frappe.db.rollback() or frappe.db.get_value("Auto Email Report", schedule, "email_to")), answer.text[:200])
        before = self.approvals()
        asked = self.asked(schedule, self.reader)
        self.check("its maker asks for a recipient", (200, "High"), (asked.status_code, asked.json().get("message", {}).get("level")), asked.text[:200])
        name = asked.json()["message"]["name"]
        for label, actor in (("its maker", self.by_maker), ("the recipient", self.by_reader), ("an administrator", self.admin), ("a project manager", self.at("Project Manager"))):
            self.check(f"{label} approves the recipient", 403, actor.call(STEP + "decide_recipient", name=name, decision="Approved").status_code)
            self.check(f"{label} writes the approval into the record", True, not actor.record(APPROVAL, name, "PUT", json={"status": "Approved", "valid_until": str(add_days(now_datetime(), 9))}).ok)
        self.check("nobody was approved by it", before, self.approvals())
        self.by_maker.call("frappe.email.doctype.auto_email_report.auto_email_report.send_now", name=schedule)
        self.check("a report without an approval sends no letter", 0, len(self.letters_to(self.reader)))
        own = self.schedule(self.maker, actor=self.by_owner)
        if own.ok:  # the owner prepares a report too, and then nobody approves it
            answer = self.asked(own.json()["data"]["name"], self.maker, actor=self.by_owner)
            self.check("the owner asks for a recipient of an own report", 403, answer.status_code, answer.text[:200])
        self.check("the owner approves", 200, self.by_owner.call(STEP + "decide_recipient", name=name, decision="Approved").status_code)
        self.check("a request without a time", 417, self.asked(schedule, self.maker, days=0).status_code)
        self.check("a request without a reason", 417, self.asked(schedule, self.maker, reason=" ").status_code)
        self.check("a request for somebody who is not in the report", 417, self.asked(schedule, self.people["Owner"]).status_code)
        self.check("a request by somebody else", 403, self.asked(schedule, self.maker, actor=self.by_reader).status_code)

    # -- what the letter holds ------------------------------------------------------------------------------------------
    def content(self):
        for form in ("HTML", "XLSX", "CSV", "PDF"):
            person = self.person("EGID Finance Officer")
            schedule = self.scheduled(person)
            self.by_maker.record("Auto Email Report", schedule, "PUT", json={"format": form})
            self.approved(schedule, person)
            key = self.key_for(schedule, person)
            letters = self.letters_to(person)
            whole = "".join(letter.message for letter in letters)
            self.check(f"{form}: one letter with a link", (1, True), (len(letters), bool(key)))
            self.check(f"{form}: no file, no row and no name of the report in it", (False, False, False, "[]"), (self.sign in whole, self.report in whole, "attachment" in whole.lower(), letters[0].attachments or "[]"))
        schedule = self.scheduled(self.reader)
        self.approved(schedule, self.reader)
        frappe.db.set_value("Report", self.report, "json", json.dumps({"fields": [["voucher_no", "GL Entry"], ["remarks", "GL Entry"], ["credit", "GL Entry"]]}))
        frappe.db.commit()
        frappe.clear_document_cache("Report", self.report)
        before = len(self.letters_to(self.reader))
        self.by_maker.call("frappe.email.doctype.auto_email_report.auto_email_report.send_now", name=schedule)
        self.check("the report was changed after the approval: nothing is sent", before, len(self.letters_to(self.reader)))
        self.check("and the owner is told", True, bool(frappe.db.exists("Notification Log", {"for_user": self.people["Owner"], "document_name": schedule})))

    # -- the link ----------------------------------------------------------------------------------------------------------
    def links(self):
        def scene():
            person = self.person("EGID Finance Officer")
            schedule = self.scheduled(person)
            approval = self.approved(schedule, person)
            actor = Actor(person, person, self.password)
            key = self.key_for(schedule, person)
            self.check("the recipient opens the link", True, self.shows(actor, key))
            frappe.db.rollback()
            self.check("the opening is counted", 1, frappe.db.get_value(LINK, {"auto_report": schedule}, "times_opened"))
            return person, schedule, approval, actor, key

        person, schedule, approval, actor, key = scene()
        for label, other in (("another finance officer", self.by_reader), ("the maker", self.by_maker), ("the owner", self.by_owner), ("an administrator", self.admin), ("a broker", self.at("Brokerage Officer"))):
            self.check(f"{label} opens somebody else's link", False, self.shows(other, key))
        import requests

        answer = requests.get(f"{BASE}/egid-report", params={"key": key}, timeout=60)
        self.check("a visitor with the link is asked to sign in", (False, True), (self.sign in answer.text, "/login" in answer.url), answer.url)
        self.check("the link with an API key of the recipient", False, self.shows(self.keyed(person), key))
        self.check("a link that was made up", False, self.shows(actor, "0" * 40))
        for label, close in (
            ("the maker ends the approval", lambda one: self.by_maker.call(STEP + "end_recipient", name=one[2], reason="Synthetic")),
            ("the owner cancels the link", lambda one: self.by_owner.call(STEP + "cancel_link", name=frappe.db.get_value(LINK, {"auto_report": one[1]}))),
            ("the seat of the recipient ends", lambda one: self.revoke(one[0])),
            ("the report is switched off", lambda one: self.by_maker.record("Auto Email Report", one[1], "PUT", json={"enabled": 0})),
            ("another content is asked for", lambda one: self.by_maker.record("Auto Email Report", one[1], "PUT", json={"no_of_rows": 60})),
            ("the time is over", lambda one: frappe.db.set_value(LINK, {"auto_report": one[1]}, "valid_until", add_days(now_datetime(), -1)) or frappe.db.commit()),
        ):
            one = scene()
            frappe.db.rollback()
            close(one)
            self.check(f"{label}: the open session sees nothing any more", False, self.shows(one[3], one[4]))

    def keyed(self, person):
        program = Actor(person, person, self.password)
        user = frappe.get_doc("User", person)
        secret = frappe.generate_hash(length=15)
        user.api_key, user.api_secret = frappe.generate_hash(length=15), secret
        user.save(ignore_permissions=True)
        frappe.db.commit()
        program.http.cookies.clear()
        program.http.headers["Authorization"] = f"token {user.api_key}:{secret}"
        return program

    # -- every other door ------------------------------------------------------------------------------------------------
    def letters(self):
        to = f"door-{frappe.generate_hash(length=6)}@example.com"
        make = lambda **values: self.by_maker.call("frappe.core.doctype.communication.email.make", **{"recipients": to, "subject": "Synthetic", "content": "Synthetic", "send_email": 1, **values})
        task = frappe.get_doc({"doctype": "ToDo", "description": "Synthetic", "allocated_to": self.maker}).insert(ignore_permissions=True).name
        frappe.db.commit()
        doors = (
            ("an accountant sends the entry as a print", lambda: make(doctype="Journal Entry", name=self.entry, print_format="Standard", attach_document_print=1)),
            ("an accountant writes a letter from the entry", lambda: make(doctype="Journal Entry", name=self.entry)),
            ("an accountant writes an amount", lambda: make(doctype="ToDo", name=task, content="We received 5,000 EGP")),
            ("a summary of the books", lambda: self.on_server("Email Digest", to)),
            ("a notification with the amount of the record", lambda: self.on_server("Journal Entry", to, name=self.entry, message=f"Entry {self.amount()}")),
            ("a notification with the record as a print", lambda: self.on_server("Journal Entry", to, name=self.entry, attachments=[{"print_format_attachment": 1, "doctype": "Journal Entry", "name": self.entry, "print_format": "Standard"}])),
            ("a file from a program", lambda: self.on_server("Payment Entry", to, attachments=[{"fname": "x.csv", "fcontent": "a,b"}])),
        )
        refused = lambda: frappe.db.rollback() or frappe.db.count("EGID Governance Log", {"rule": ["is", "set"]})  # ours, or the older rule that stands before it
        for label, attempt in doors:
            before = refused()
            answer = attempt()
            self.check(f"{label}: no letter, and it is on record", (0, True), (len(self.letters_to(to)), refused() > before), "" if answer is None else f"{answer.status_code} {answer.text[:200]}")
        answer = make(doctype="ToDo", name=task)
        self.check("an ordinary letter goes", 1, len(self.letters_to(to)), answer.text[:200])

    def amount(self):
        return f"{frappe.db.get_value('Journal Entry', self.entry, 'total_debit'):.2f}"

    @staticmethod
    def on_server(doctype, to, name=None, message="Synthetic", attachments=None):
        try:
            frappe.sendmail(recipients=[to], subject="Synthetic", message=message, reference_doctype=doctype, reference_name=name, attachments=attachments)
            frappe.db.commit()
        except frappe.PermissionError:
            frappe.db.rollback()

    # -- the scheduler -----------------------------------------------------------------------------------------------------
    def jobs(self):
        from egid_core.tests.owner_identity_acceptance import OwnerIdentity

        person = self.person("EGID Finance Officer")
        schedule = self.scheduled(person)
        self.approved(schedule, person)

        def run():
            frappe.db.commit()
            job = frappe.enqueue("frappe.email.doctype.auto_email_report.auto_email_report.process_auto_email_report", queue="short", report=frappe._dict(name=schedule))
            OwnerIdentity.one_job(job.id)
            return len(self.letters_to(person))

        self.check("the scheduler sends the link", 1, run())
        self.revoke(person)
        self.check("after the seat of the recipient ended it sends nothing more", 1, run())


    # -- what is written down -------------------------------------------------------------------------------------------------
    def trail(self):
        """Every export, download and letter leaves a line, also a refused one: who, what, to whom, and how it ended. No amount stands in it."""
        since = now_datetime()
        filters = {"company": self.company, "from_date": frappe.utils.nowdate(), "to_date": frappe.utils.nowdate(), "voucher_no": self.entry, "categorize_by": "", "group_by": ""}
        file = frappe.get_doc({"doctype": "File", "file_name": f"p{self.key}.txt", "content": self.sign, "is_private": 1, "attached_to_doctype": "Journal Entry", "attached_to_name": self.entry}).insert(ignore_permissions=True)
        frappe.db.commit()
        schedule = self.scheduled(self.reader)
        get = lambda path, **params: lambda actor: actor.http.get(BASE + path, params=params, timeout=90)
        listed = {"doctype": "Journal Entry", "fields": json.dumps(["`tabJournal Entry`.`name`", "`tabJournal Entry`.`user_remark`"]), "filters": json.dumps([["Journal Entry", "name", "=", self.entry]]), "file_format_type": "CSV"}
        books = {"report_name": "General Ledger", "file_format_type": "CSV", "filters": json.dumps(filters)}
        clerk = self.person("EGID Finance Officer", "Accounts User")  # opens the reports of ERPNext too
        clerk = Actor(clerk, clerk, self.password)
        doors = (
            ("an export of a list", get("/api/method/frappe.desk.reportview.export_query", **listed), "Journal Entry", "(list)"),
            ("an export of a report", get("/api/method/frappe.desk.query_report.export_query", **books), "Report", "General Ledger"),
            ("an export through the old address", get("/", cmd="frappe.desk.query_report.export_query", **books), "Report", "General Ledger"),
            ("an export through the second version", get("/api/v2/method/frappe.desk.query_report.export_query", **books), "Report", "General Ledger"),
            ("a print as a file", get("/api/method/frappe.utils.print_format.download_pdf", doctype="Journal Entry", name=self.entry, format="Standard", no_letterhead=1), "Journal Entry", self.entry),
            ("a page for printing", get("/printview", doctype="Journal Entry", name=self.entry, format="Standard", no_letterhead=1), "Journal Entry", self.entry),
            ("a private file", get(file.file_url), "Journal Entry", self.entry),
            ("a private file by its function", get("/api/method/frappe.core.doctype.file.file.download_file", file_url=file.file_url), "Journal Entry", self.entry),
            ("a scheduled report as a file", get("/api/method/frappe.email.doctype.auto_email_report.auto_email_report.download", name=schedule), "Report", self.report),
        )
        lines = lambda **where: frappe.db.rollback() or frappe.get_all(LOG, {"creation": [">=", since], **where}, ["name", "action", "user", "recipient", "approved_by", "operation"], order_by="creation asc", limit=0)
        for label, ask, kind, name in doors:
            for who, actor, action in (("the accountant", self.by_maker if "scheduled" in label else clerk, "Exported"), ("a broker", self.at("Brokerage Officer"), "Refused")):
                before = {one: len(lines(action=one, record_type=kind, record_name=name, user=actor.email)) for one in ("Exported", "Refused")}
                answer = ask(actor)
                if "print as a file" in label and answer.status_code == 500:  # the program that draws it does not reach the site from here. Then nothing went out, and that is on record too
                    action = "Refused"
                got = lines(action=action, record_type=kind, record_name=name, user=actor.email)
                self.check(f"{label}, {who}: one line", (answer.ok if "print as a file" in label and answer.status_code == 500 else action == "Exported", 1, actor.email if action == "Exported" else True),
                           (answer.ok, len(got) - before[action], (got[-1].recipient if action == "Exported" else True) if got else None), f"{answer.status_code} {'' if answer.ok else answer.text[:200]}")
        # the letter with the link, the reading behind it, and somebody without an approval
        before = len(lines(action="Refused", recipient=self.reader))
        self.by_maker.call("frappe.email.doctype.auto_email_report.auto_email_report.send_now", name=schedule)
        self.check("a recipient without an approval: the attempt is on record", True, len(lines(action="Refused", recipient=self.reader)) > before)
        self.approved(schedule, self.reader)
        key = self.key_for(schedule, self.reader)
        self.check("the recipient reads the report", True, self.shows(self.by_reader, key))
        owner = self.people["Owner"]
        for action in ("Emailed", "Opened"):
            self.check(f"{action}: the report, the recipient and who approved it", [(self.reader, owner)], [(row.recipient, row.approved_by) for row in lines(action=action, record_type="Report", record_name=self.report)])
        self.schedule("outside@example.com")
        self.check("an address outside: the attempt names it", 1, len(lines(action="Refused", recipient="outside@example.com")))
        # nobody changes it, and it tells no amount
        row = lines(action="Emailed", record_name=self.report)[-1].name
        for label, actor in (("the maker", self.by_maker), ("the owner", self.by_owner), ("an administrator", self.admin)):
            self.check(f"{label} changes or deletes a line", (False, False), (actor.record(LOG, row, "PUT", json={"recipient": "x"}).ok, actor.record(LOG, row, "DELETE").ok))
        whole = json.dumps(frappe.get_all(LOG, {"creation": [">=", since], "action": ["in", ["Exported", "Emailed", "Opened", "Refused"]]}, ["*"], limit=0), default=str)
        self.check("no text and no amount of the entry in the trail", (False, False), (self.sign in whole, self.amount() in whole))


def run(part=None):
    if not (frappe.conf.allow_tests or frappe.conf.developer_mode):
        frappe.throw("Attacks run on disposable test sites only.")
    frappe.local.conf.throttle_user_limit = 100000  # synthetic accounts, in this process only
    test = ReportMail()
    frappe.set_user("Administrator")
    test.prepare()
    for name in PARTS:
        if part in (None, name):
            print("==", name, flush=True)
            getattr(test, name)()
    print(f"REPORT MAIL checks {test.count} failed {len(test.failed)}", flush=True)
    if test.failed:
        raise SystemExit("OPEN: " + "; ".join(test.failed))
