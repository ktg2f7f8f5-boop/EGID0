import json
from email.header import Header
from email.mime.application import MIMEApplication
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, now_datetime
from unittest.mock import patch

from egid_core import owner_identity, report_mail
from egid_core.api.v1 import report_recipients as steps
from egid_core.report_mail import APPROVAL, LINK
from egid_core.tests.owners import approved, one_owner, seated

FINANCE, PROJECTS, BROKER, VERIFIER = "EGID Finance Officer", "EGID Project Manager", "EGID Brokerage Officer", "EGID Verification Officer"


def column(fieldtype, label="Name", options=None, fieldname="x"):
    return frappe._dict(fieldtype=fieldtype, label=label, options=options, fieldname=fieldname)


class TestReportMail(IntegrationTestCase):
    """What a report tells, who may receive it, and what no letter carries. The way over HTTP is in report_mail_acceptance."""

    def setUp(self):
        frappe.set_user("Administrator")
        self.addCleanup(frappe.set_user, "Administrator")
        allowed = patch.dict(frappe.local.conf, throttle_user_limit=100000)  # more people than Frappe lets one make in an hour
        allowed.start()
        self.addCleanup(allowed.stop)
        self.owner = self._user("EGID Owner")
        one_owner(self, self.owner)

    def _user(self, role, seat=False):
        name = frappe.get_doc({"doctype": "User", "email": f"mail-{frappe.generate_hash(length=8)}@egid.test", "first_name": "Demo", "send_welcome_email": 0, "language": "en", "roles": [{"role": role}]}).insert(ignore_permissions=True).name
        approved(name)
        if seat:
            seated(name)
        return name

    def report(self, doctype, fields, **values):
        name = "Synthetic " + frappe.generate_hash(length=8)
        return frappe.get_doc({"doctype": "Report", "report_name": name, "ref_doctype": doctype, "report_type": "Report Builder", "is_standard": "No", "json": json.dumps({"fields": [[field, doctype] for field in fields]}), **values}).insert(ignore_permissions=True)

    def schedule(self, report, maker, *people):
        """It is sent although nothing stands in it: a new site has no tasks, and then Frappe sends nothing and the test would show nothing."""
        frappe.set_user(maker)
        try:
            return frappe.get_doc({"doctype": "Auto Email Report", "report": report.name, "report_type": report.report_type, "user": maker, "enabled": 1, "email_to": "\n".join(people), "frequency": "Daily", "format": "HTML", "no_of_rows": 5,
                                   "send_if_data": 0}).insert(ignore_permissions=True)
        finally:
            frappe.set_user("Administrator")

    def as_owner(self, method, *values, **named):
        frappe.set_user(self.owner)
        try:
            return method(*values, **named)
        finally:
            frappe.set_user("Administrator")

    def asked(self, schedule, person, days=30):
        frappe.set_user(schedule.user)
        try:
            return steps.ask_for_recipient(schedule.name, person, "Synthetic", days)["name"]
        finally:
            frappe.set_user("Administrator")

    def approved(self, schedule, person, days=30):
        name = self.asked(schedule, person, days)
        self.as_owner(steps.decide_recipient, name, "Approved")
        return name

    # -- how much it tells ---------------------------------------------------------------------------------------
    def test_the_level_comes_from_the_content(self):
        for expected, columns, rows, about in (
            ("Ordinary", [column("Select", "Status"), column("Int", "Count")], [{"x": 3}], "EGID Service Request"),
            ("Medium", [column("Data")], [{"x": "Demo"}], "EGID Service Request"),
            ("Medium", [column("Currency", "Price")], [{"x": 5}], "EGID Brokerage Deal"),
            ("High", [column("Currency", "Price")], [{"x": 5}], "ToDo"),
            ("High", [column("Int", "Total Amount")], [{"x": 5}], "ToDo"),
            ("High", [column("Data", "إجمالي المدفوع")], [{"x": 5}], "ToDo"),
            ("High", [column("Data", "Remark")], [{"x": "5,000 EGP received"}], "ToDo"),
            ("High", [column("Data", "Remark")], [["<b>EG380019000500000000263180002</b>"]], "ToDo"),
            ("High", [column("Int", "Count")], [{"x": 3}], "GL Entry"),
            ("High", [column("Link", "Row", "Bank Account")], [], "ToDo"),
            ("High", [column("Int", "Count")], [{"x": 3}], "EGID Brokerage Commission"),
            ("High", [column("Currency", "Commission Value", fieldname="commission_value")], [{"x": 5}], "EGID Brokerage Mandate"),
            ("High", [column("Currency", "Fee", fieldname="consultation_amount_paid")], [{"x": 5}], "EGID Service Request"),
            ("High", [column("Data", "Remark")], [{"x": "EG380019000500000000263180002"}], "Supplier"),
            ("High", [column("Data", "Sum of Annual Revenue")], [{"x": "5"}], "Lead"),
            ("High", [column("Data", "Remark")], [{"x": "5,000&nbsp;EGP"}], "ToDo"),
        ):
            with self.subTest(expected=expected, about=about, column=columns[-1].label):
                self.assertEqual(report_mail.level_of(columns, rows, about), expected)

    def test_the_owner_measures_the_report_as_its_maker_does(self):
        """The rows are read in the name of the maker, also when the owner decides."""
        seen = []
        with patch.object(report_mail, "_data", side_effect=lambda *_args: seen.append(getattr(frappe.local, "egid_task", None)) or ([column("Select")], [])):
            self.assertEqual(report_mail.measured(frappe._dict(report=self.report("ToDo", ["status"]).name, user=self.owner)), "Ordinary")
        self.assertEqual(seen, [True])
        self.assertFalse(getattr(frappe.local, "egid_task", None))

    def test_the_page_shows_no_more_than_the_schedule_asks_for(self):
        person = self._user(PROJECTS)
        schedule = self.schedule(self.report("ToDo", ["name", "status"]), "Administrator", self.owner)
        old, new = (frappe.get_doc({"doctype": "ToDo", "description": "Synthetic", "allocated_to": person}).insert(ignore_permissions=True).name for _each in range(2))
        frappe.db.set_value("ToDo", old, "modified", add_days(now_datetime(), -9), update_modified=False)
        schedule.no_of_rows, schedule.data_modified_till = 100000, 24
        shown = {row.get("name") for row in report_mail._data(schedule, "Administrator")[1]}
        self.assertEqual((old in shown, new in shown), (False, True))

    def test_what_is_empty_or_switched_off_is_not_sent(self):
        schedule = self.schedule(self.report("ToDo", ["status"]), "Administrator", self.owner)
        self.approved(schedule, self.owner)
        schedule.send_if_data = 1
        with patch("frappe.sendmail") as sent:
            with patch.object(report_mail, "_data", return_value=([column("Select")], [])):
                self.assertEqual(schedule.send()["sent"], 0)
            sent.assert_not_called()
            schedule.enabled = 0
            with self.assertRaises(frappe.ValidationError):
                schedule.send()
            sent.assert_not_called()

    def test_a_report_that_does_not_run_counts_as_high(self):
        schedule = frappe._dict(report=self.report("ToDo", ["name"]).name, user="Administrator")
        with patch.object(report_mail, "_data", side_effect=RuntimeError):
            self.assertEqual(report_mail.measured(schedule), "High")

    def test_a_harmless_name_does_not_help(self):
        report = self.report("GL Entry", ["name", "debit"], report_name="Weekly number of visitors " + frappe.generate_hash(length=6))
        with self.assertRaises(frappe.PermissionError):
            self.schedule(report, "Administrator", self._user(PROJECTS))

    # -- who receives ----------------------------------------------------------------------------------------------
    def test_who_may_receive_what(self):
        finance, unseated, broker, new_broker = self._user(FINANCE, True), self._user(FINANCE), self._user(BROKER, True), self._user(BROKER)
        books, deals, tasks = self.report("GL Entry", ["name"]).name, self.report("EGID Brokerage Deal", ["name"]).name, self.report("ToDo", ["status"]).name
        for person, level, report, may in ((self.owner, "High", books, True), (finance, "High", books, True), (unseated, "High", books, False), (broker, "High", books, False), (broker, "High", deals, False),
                                           (broker, "Medium", deals, True), (new_broker, "Medium", deals, False), (finance, "Medium", deals, False), (new_broker, "Ordinary", tasks, True), ("Administrator", "Ordinary", tasks, False)):
            with self.subTest(person=person, level=level):
                self.assertIs(bool(report_mail.may_receive(person, level, report)), may)
        frappe.db.set_value("User", finance, "enabled", 0)
        self.assertFalse(report_mail.may_receive(finance, "High", books))

    def test_no_address_outside_and_no_strange_account(self):
        report, client = self.report("ToDo", ["status"]), self._user("EGID Client")
        frappe.db.set_value("User", client, "user_type", "Website User")
        for address in ("somebody@example.com", client, "Administrator@example.com"):
            with self.subTest(address=address), self.assertRaises(frappe.PermissionError):
                self.schedule(report, "Administrator", address)

    def test_only_staff_of_the_site_are_inside(self):
        """An open account is not enough. Somebody from outside can have one."""
        staff, expert, nobody = self._user(PROJECTS), self._user("EGID Expert"), self._user("Employee")
        for person in (expert, nobody):
            frappe.db.set_value("User", person, "user_type", "System User")
        self.assertEqual([report_mail.account_of(person) for person in (staff, expert, nobody, "somebody@example.com")], [staff, None, None, None])
        both = frappe.get_doc("User", self._user("EGID Client"))  # works here and is a client too: not somebody of the staff
        both.append("roles", {"role": PROJECTS})
        both.flags.ignore_validate = True
        both.save(ignore_permissions=True)
        self.assertLessEqual({"EGID Client", PROJECTS}, set(owner_identity.stored_roles(both.name)), "the scene")
        frappe.db.set_value("User", both.name, "user_type", "System User")
        self.assertIsNone(report_mail.account_of(both.name))

    def test_an_address_outside_gets_nothing_whatever_is_approved(self):
        """Somebody wrote it past the form. Nothing is sent there, and the attempt is on record."""
        schedule = self.schedule(self.report("ToDo", ["status"]), "Administrator", self.owner)
        frappe.db.set_value("Auto Email Report", schedule.name, "email_to", "somebody@example.com")
        schedule.reload()
        with patch("frappe.sendmail") as sent:
            self.assertEqual(schedule.send()["sent"], 0)
        sent.assert_not_called()
        with self.assertRaises(frappe.ValidationError):
            self.asked(schedule, "somebody@example.com")

    def test_nobody_approves_an_own_report(self):
        """Neither the owner who prepared it, nor somebody who becomes the owner later."""
        report = self.report("ToDo", ["status"])
        own = self.schedule(report, self.owner, self.owner)
        with self.assertRaises(frappe.PermissionError):
            self.asked(own, self.owner)
        maker = self._user(PROJECTS)
        schedule = self.schedule(report, maker, maker)
        with self.assertRaises(frappe.PermissionError):  # and nobody asks in somebody else's name
            self.as_owner(steps.ask_for_recipient, schedule.name, maker, "Synthetic", 5)
        name = self.asked(schedule, maker)
        for doctype, record, field in ((APPROVAL, name, "requested_by"), ("Auto Email Report", schedule.name, "user"), ("Auto Email Report", schedule.name, "owner")):
            with self.subTest(field=field):
                before = frappe.db.get_value(doctype, record, field)
                frappe.db.set_value(doctype, record, field, self.owner)
                with self.assertRaises(frappe.PermissionError):
                    self.as_owner(steps.decide_recipient, name, "Approved")
                frappe.db.set_value(doctype, record, field, before)
        self.as_owner(steps.decide_recipient, name, "Approved")
        self.assertTrue(report_mail.approval(schedule, maker))

    def test_another_address_of_the_recipient_is_another_approval(self):
        person = self._user(PROJECTS)
        schedule = self.schedule(self.report("ToDo", ["status"]), "Administrator", person)
        self.approved(schedule, person)
        self.assertTrue(report_mail.approval(schedule, person))
        frappe.db.set_value("User", person, "email", "elsewhere@example.com")
        self.assertIsNone(report_mail.approval(schedule, person))

    def test_an_approval_counts_for_one_person_one_content_and_a_time(self):
        report, person = self.report("ToDo", ["status"]), self._user(PROJECTS)
        schedule = self.schedule(report, "Administrator", person)
        name = self.approved(schedule, person)
        self.assertEqual(report_mail.approval(schedule, person).name, name)
        self.assertIsNone(report_mail.approval(schedule, self.owner))
        for change, back in ((dict(no_of_rows=50), dict(no_of_rows=5)), (dict(filters='{"status": "Open"}'), dict(filters=schedule.filters)), (dict(user=self.owner), dict(user=schedule.user))):
            with self.subTest(change=change):
                schedule.update(change)
                self.assertIsNone(report_mail.approval(schedule, person))
                schedule.update(back)
                self.assertTrue(report_mail.approval(schedule, person))
        self.assertIsNone(report_mail.approval(schedule, person, "High"))  # it tells more now than what was approved
        frappe.db.set_value("Report", report.name, "json", json.dumps({"fields": [["description", "ToDo"]]}))
        frappe.clear_document_cache("Report", report.name)
        self.assertIsNone(report_mail.approval(schedule, person))
        frappe.db.set_value("Report", report.name, "json", report.json)
        frappe.clear_document_cache("Report", report.name)
        self.assertTrue(report_mail.approval(schedule, person))
        frappe.db.set_value(APPROVAL, name, "valid_until", add_days(now_datetime(), -1))
        self.assertIsNone(report_mail.approval(schedule, person))

    def test_a_report_that_changed_after_the_request_is_not_approved(self):
        """The owner decides about what was asked for, and not about what the report became."""
        report, person = self.report("ToDo", ["status"]), self._user(PROJECTS)
        schedule = self.schedule(report, "Administrator", person)
        name = self.asked(schedule, person)
        frappe.db.set_value("Auto Email Report", schedule.name, "no_of_rows", 50)
        with self.assertRaises(frappe.ValidationError):
            self.as_owner(steps.decide_recipient, name, "Approved")
        frappe.db.set_value("Auto Email Report", schedule.name, "no_of_rows", 5)
        frappe.db.set_value("Report", report.name, "json", json.dumps({"fields": [["description", "ToDo"]]}))
        frappe.clear_document_cache("Report", report.name)
        with self.assertRaises(frappe.ValidationError):
            self.as_owner(steps.decide_recipient, name, "Approved")
        self.assertEqual(frappe.db.get_value(APPROVAL, name, "status"), "Awaiting Owner")
        frappe.db.set_value("Report", report.name, "json", report.json)
        frappe.clear_document_cache("Report", report.name)
        self.as_owner(steps.decide_recipient, name, "Approved")
        self.assertTrue(report_mail.approval(schedule, person))

    def test_only_the_owner_approves_and_an_approval_does_not_change(self):
        person = self._user(PROJECTS)
        schedule = self.schedule(self.report("ToDo", ["status"]), person, person)
        frappe.set_user(person)
        name = steps.ask_for_recipient(schedule.name, person, "Synthetic", 5)["name"]
        with self.assertRaises(frappe.PermissionError):
            steps.decide_recipient(name, "Approved")
        with self.assertRaises(frappe.ValidationError):
            steps.ask_for_recipient(schedule.name, person, "Synthetic", 5)  # one waits already
        frappe.set_user("Administrator")
        for work in (lambda doc: doc.save(ignore_permissions=True), lambda doc: doc.delete(ignore_permissions=True)):
            with self.assertRaises(frappe.PermissionError):
                work(frappe.get_doc(APPROVAL, name))
        doc = frappe.get_doc(APPROVAL, name)
        doc.recipient = self.owner
        frappe.flags.egid_report_mail_action = True
        try:
            with self.assertRaises(frappe.PermissionError):
                doc.save(ignore_permissions=True)
        finally:
            frappe.flags.pop("egid_report_mail_action")

    def test_only_approved_people_get_a_link_and_nothing_else(self):
        one, two = self._user(PROJECTS), self._user(PROJECTS)
        schedule = self.schedule(self.report("ToDo", ["status"]), "Administrator", one, two)
        self.approved(schedule, one)
        with patch("frappe.sendmail") as sent:
            answer = schedule.send()
        self.assertEqual((answer["sent"], answer["left_out"]), (1, [two]))
        sent.assert_called_once()
        letter = sent.call_args.kwargs
        self.assertEqual(letter["recipients"], [one])
        self.assertNotIn("attachments", letter)
        self.assertNotIn(schedule.report, letter["message"] + letter["subject"])
        row = frappe.get_last_doc(LINK)
        self.assertEqual(row.recipient, one)
        self.assertNotIn(row.key_digest, letter["message"])  # what is stored does not open the page
        self.assertTrue(frappe.db.exists("Notification Log", {"for_user": self.owner, "document_type": "Auto Email Report", "document_name": schedule.name}))

    def test_the_link_opens_for_the_recipient_only_and_closes_with_the_approval(self):
        person, other = self._user(PROJECTS), self._user(PROJECTS)
        schedule = self.schedule(self.report("ToDo", ["status"]), "Administrator", person)
        name = self.approved(schedule, person)
        with patch("frappe.sendmail") as sent:
            schedule.send()
        key = sent.call_args.kwargs["message"].split("key=")[1].split('"')[0]
        link = frappe.get_last_doc(LINK).name

        def opens(who, password=True, key=key):
            frappe.set_user(who)
            try:
                with patch.object(owner_identity, "by_password", return_value=password):
                    return bool(report_mail.opened(key))
            except frappe.PermissionError:
                return False
            finally:
                frappe.set_user("Administrator")

        self.assertTrue(opens(person))
        self.assertEqual([opens(other), opens("Guest"), opens(self.owner), opens("Administrator"), opens(person, password=False), opens(person, key="x"), opens(person, key=None)], [False] * 7)
        for doctype, record, field, bad in ((LINK, link, "cancelled_on", now_datetime()), (LINK, link, "valid_until", add_days(now_datetime(), -1)), (APPROVAL, name, "status", "Ended"), (APPROVAL, name, "digest", "x"),
                                            ("Auto Email Report", schedule.name, "enabled", 0), ("User", person, "enabled", 0)):
            with self.subTest(field=field, doctype=doctype):
                good = frappe.db.get_value(doctype, record, field)
                frappe.db.set_value(doctype, record, field, bad)
                frappe.clear_document_cache(doctype, record)
                self.assertFalse(opens(person))
                frappe.db.set_value(doctype, record, field, good)
                frappe.clear_document_cache(doctype, record)
                self.assertTrue(opens(person))

    def test_the_link_of_one_approved_person_is_closed_to_another(self):
        """Both may read this very report. Each of them has a link of their own."""
        one, two = self._user(PROJECTS), self._user(PROJECTS)
        schedule = self.schedule(self.report("ToDo", ["status"]), "Administrator", one, two)
        keys = {}
        for person in (one, two):
            self.approved(schedule, person)
        with patch("frappe.sendmail") as sent:
            schedule.send()
        for call in sent.call_args_list:
            keys[call.kwargs["recipients"][0]] = call.kwargs["message"].split("key=")[1].split('"')[0]
        self.assertEqual(set(keys), {one, two})
        for person, other in ((one, two), (two, one)):
            frappe.set_user(person)
            try:
                with patch.object(owner_identity, "by_password", return_value=True):
                    self.assertTrue(report_mail.opened(keys[person]))
                    with self.assertRaises(frappe.PermissionError):
                        report_mail.opened(keys[other])
            finally:
                frappe.set_user("Administrator")

    # -- every other letter ----------------------------------------------------------------------------------------
    def letter(self, text, kind=None, name=None, attachments=(), files=(), to="somebody@example.com", subject="Synthetic"):
        mail = MIMEMultipart()
        mail["Subject"] = Header(subject, "utf-8")
        mail.attach(MIMEText(text, "html", "utf-8"))
        for title in files:
            part = MIMEApplication(b"x")
            part.add_header("Content-Disposition", "attachment", filename=title)
            mail.attach(part)
        return report_mail.why_not(frappe._dict(message=mail.as_string(), reference_doctype=kind, reference_name=name, attachments=json.dumps(list(attachments)), recipients=[frappe._dict(recipient=to)]))

    def test_no_letter_carries_an_amount_or_a_paper_about_money(self):
        for text in ("We received 5,000 EGP", "المبلغ ٥٠٠٠ جنيه", "Total: $ 12.50", "تم سداد 1500 ج.م", "EG380019000500000000263180002", "5000 egp", "1.5 million EGP", "QAR 5000", "5,000 L.E.", "5,000&nbsp;EGP", "Balance 1,234,567", "Account number: 1000 2345 678",
                     "رصيد الحساب 1,234,567", "٥ مليون جنيه",
                     "TRY 5000", "5000 TRY", "5000 try", "try 5000", "TRY 3 times", "5000 try 3 times", "Try 3 times, then pay 5000 EGP", "إجمالي 25000", "إجمالي المبلغ 25000", "Total 25000", "Total price 25000 m2", "Total 25,000 million",
                     "Total area 25000 m2 for 900000", "Total area 25000 m2 at 50", "Total area 25000 m2, 90 per meter", "Total area 25000 m2 = 5000 EGP", "إجمالي المساحة 25000 متر بسعر 900", "إجمالي المساحة 25000 متر والمبلغ 900000",
                     "Total area 25000 m2 and total 90000", "Total cost of the area 25000 m2", "إجمالي سعر المساحة 25000 متر", "المساحة الإجمالية 25000 متر بسعر 900", "المساحة الإجمالية 25000 متر، المبلغ 01000000001 جنيه", "إجمالي المساحة 25000 متر، المطلوب 1000000001", "إجمالي المساحة 25000 متر، التواصل 01000000001، 900000",
                     "Total built-up area 25000 m2, 4000", "Total built-up area 25000", "Total area 25000 m2, 01000000001 EGP", "Total area 25000 m2, 010000000019", "القيمة الإجمالية 25000 متر"):
            with self.subTest(text=text):
                self.assertTrue(self.letter(text))
        self.assertTrue(self.letter("Hello", subject="دفعة 5,000 جنيه"))
        self.assertTrue(self.letter("Attached", "Sales Invoice", files=["invoice.pdf"]))
        self.assertTrue(self.letter("Attached", attachments=[{"print_format_attachment": 1, "doctype": "Sales Invoice", "name": "x"}]))
        self.assertTrue(self.letter("Summary", "Email Digest"))
        self.assertTrue(self.letter("Please look", "Payment Entry"), "to somebody outside")
        with patch.object(report_mail, "_amounts_of", return_value={"1234567", "1,234,567"}):
            self.assertTrue(self.letter("The price 1,234,567.", "EGID Brokerage Deal", "D"))
            self.assertIsNone(self.letter("Deal 88 is ready", "EGID Brokerage Deal", "D"))

    def filed(self, kind, name, **values):
        file = frappe.get_doc({"doctype": "File", "file_name": f"m{frappe.generate_hash(length=6)}.txt", "content": "Synthetic " + frappe.generate_hash(), "is_private": 1, **values}).insert(ignore_permissions=True).name
        frappe.db.set_value("File", file, {"attached_to_doctype": kind, "attached_to_name": name})
        return file

    def test_a_file_keeps_its_origin_in_a_letter_about_something_else(self):
        for kind in ("Sales Invoice", "Sales Order", "Report", "Prepared Report", "Bank Statement Import"):
            first = self.filed(kind, "x")
            copy = self.filed("Communication", "c", content=None, file_url=frappe.db.get_value("File", first, "file_url"))
            with self.subTest(kind=kind):
                self.assertTrue(self.letter("Attached", "ToDo", "x", attachments=[{"fid": first}]))
                self.assertTrue(self.letter("Attached", "ToDo", "x", attachments=[{"fid": copy}]))

    def test_a_file_that_a_program_made_does_not_go(self):
        """Nothing says what is in it: a statement for a customer, a report as a table."""
        for kind in (None, "ToDo", "Process Statement Of Accounts"):
            with self.subTest(kind=kind):
                self.assertTrue(self.letter("Attached", kind, "x", files=["statement.pdf"]))
        self.assertTrue(self.letter("Attached", "ToDo", "x", attachments=[{"fid": "no such file"}]))

    def test_a_message_inside_the_site_stays_when_its_letter_does_not_go(self):
        person = self._user(PROJECTS)
        with patch("frappe.email.doctype.email_account.email_account.EmailAccount.find_outgoing", return_value=True), \
                patch("frappe.desk.doctype.notification_log.notification_log.is_email_notifications_enabled_for_type", return_value=True), \
                patch("frappe.desk.doctype.notification_log.notification_log.send_notification_email", side_effect=lambda doc: report_mail.guard_mail(frappe._dict(message="Subject: x\n\n5000 EGP", recipients=[]))) as tried:
            name = frappe.get_doc({"doctype": "Notification Log", "for_user": person, "type": "Mention", "subject": "5,000 EGP", "document_type": "ToDo", "document_name": "x"}).insert(ignore_permissions=True).name
        tried.assert_called_once()
        self.assertTrue(frappe.db.exists("Notification Log", name))

    def test_ordinary_letters_still_go(self):
        for text in ("Your code is 123456", "Meeting on 2026-12-28 at 10:30", "رقم الطلب EGID-SRQ-00012", "Call 01000000001", "إجمالي المساحة 25000 متر", "إجمالي المساحة: ٢٥٬٠٠٠ متر مربع", "Total area 25000 m2", "Total land area: 25,000 m²", "Plot 12: total area 25000 m2, meeting on 2026-12-28 at 10:30",
                     "إجمالي المساحة 25000 متر، التواصل 01000000001", "إجمالي المساحة 25000 متر، التواصل ٠١٠٠٠٠٠٠٠٠١", "المساحة الإجمالية 25000 متر", "Total built-up area 25000 m2", "Total area 25000 m2, call +201000000001", "Please try 3 times", "Try 2 other browsers", '<a href="https://egid.test/update-password?key=Ab12">Reset</a><style>p{margin:12.50px}</style>'):
            with self.subTest(text=text):
                self.assertIsNone(self.letter(text))
        brochure = self.filed("Lead", "L")
        for kind in (None, "ToDo", "Lead", "Project", "Employee"):
            self.assertIsNone(self.letter("Hello", kind, "x", attachments=[{"fid": brochure}]), kind)
        finance = self._user(FINANCE, True)
        self.assertIsNone(self.letter("Please look at the payment", "Payment Entry", to=finance))

    def test_the_guard_stands_before_the_queue(self):
        """Whatever way a letter is made, it becomes a row of the queue."""
        doc = frappe.new_doc("Email Queue")
        doc.update({"message": "Subject: x\n\n5000 EGP", "sender": "a@egid.test"})
        doc.append("recipients", {"recipient": "somebody@example.com"})
        with self.assertRaises(frappe.PermissionError):
            doc.insert(ignore_permissions=True)
