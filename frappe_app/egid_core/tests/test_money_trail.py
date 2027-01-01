import json
from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_to_date, now_datetime
from werkzeug.test import EnvironBuilder
from werkzeug.wrappers import Request, Response

from egid_core import log_seal, money_trail, refusals
from egid_core.governance import LOG

EXPORT = "/api/method/frappe.desk.query_report.export_query"


class TestMoneyTrail(IntegrationTestCase):
    """What is written down when something about money leaves. The way over HTTP is in report_mail_acceptance."""

    def setUp(self):
        frappe.set_user("Administrator")
        self.kept = []
        store = patch.object(refusals, "_store", side_effect=lambda row: self.kept.append(row) or True)  # the real one has a connection of its own, which a test cannot take back
        store.start()
        self.addCleanup(store.stop)
        self.addCleanup(setattr, frappe.local, "egid_refusals", [])
        frappe.local.egid_refusals = []

    def leaves(self, path, status=200, file=True, **form):
        request = Request(EnvironBuilder(path=path).get_environ())
        response = Response("a,b", status=status, headers={"Content-Disposition": 'attachment; filename="x.csv"'} if file and status < 400 else {})
        before, frappe.local.form_dict = frappe.local.form_dict, frappe._dict(form)
        own = getattr(frappe.local, "request", None)
        frappe.local.request = request
        try:
            money_trail.after_request(response, request)
        finally:
            frappe.local.form_dict, frappe.local.request = before, own
        return response

    def said(self):
        rows, self.kept[:] = [(row["action"], row["record_type"], row["record_name"], row["recipient"]) for row in self.kept], []
        frappe.local.egid_refusals = []
        return rows

    def test_each_way_out_leaves_one_line(self):
        me = "Administrator"
        for path, form, kind, name in (
            (EXPORT, {"report_name": "General Ledger"}, "Report", "General Ledger"),
            ("/", {"cmd": "frappe.desk.query_report.export_query", "report_name": "General Ledger"}, "Report", "General Ledger"),
            ("/api/v2/method/frappe.desk.reportview.export_query", {"doctype": "GL Entry"}, "GL Entry", "(list)"),
            ("/api/method/frappe.utils.print_format.download_pdf", {"doctype": "Payment Entry", "name": "P-1"}, "Payment Entry", "P-1"),
            ("/api/method/frappe.utils.print_format.download_multi_pdf", {"doctype": '{"Sales Invoice": ["A", "B"]}', "name": "x"}, "Sales Invoice", "A, B"),
            ("/api/method/frappe.core.doctype.data_export.exporter.export_data", {"doctype": "Bank Account"}, "Bank Account", "(list)"),
            ("/api/method/erpnext.accounts.doctype.process_statement_of_accounts.process_statement_of_accounts.download_statements", {"document_name": "S"}, "Process Statement Of Accounts", "S"),
            ("/api/method/some.function.that.nobody.knows", {}, "Site", "(knows)"),
        ):
            with self.subTest(path=path):
                self.leaves(path, **form)
                self.assertEqual(self.said(), [("Exported", kind, name, me)])
                self.leaves(path, status=403, **form)
                self.assertEqual([row[:3] for row in self.said()], [("Refused", kind, name)] if kind != "Site" else [])

    def test_what_is_not_about_money_and_what_is_only_read_leaves_none(self):
        self.leaves("/api/method/frappe.desk.reportview.export_query", doctype="ToDo")
        self.leaves("/api/method/frappe.desk.query_report.run", file=False, report_name="General Ledger")
        self.leaves("/api/resource/Payment Entry", file=False)
        self.leaves("/assets/x.svg")
        self.assertEqual(self.said(), [])

    def test_a_refusal_that_a_guard_recorded_is_not_written_twice(self):
        frappe.local.egid_refusals = [("Report", "General Ledger")]
        self.leaves(EXPORT, status=403, report_name="General Ledger")
        self.assertEqual(self.said(), [])

    def test_a_private_file_goes_by_the_record_it_belongs_to(self):
        for kind, lines in (("Payment Entry", 1), ("ToDo", 0)):
            file = frappe.get_doc({"doctype": "File", "file_name": f"t{frappe.generate_hash(length=6)}.txt", "content": "Synthetic " + frappe.generate_hash(), "is_private": 1}).insert(ignore_permissions=True)
            frappe.db.set_value("File", file.name, {"attached_to_doctype": kind, "attached_to_name": "x"})
            for path, form in ((file.file_url, {}), ("/api/method/frappe.core.doctype.file.file.download_file", {"file_url": file.file_url})):
                with self.subTest(kind=kind, path=path):
                    self.leaves(path, **form)
                    self.assertEqual(len(self.said()), lines)

    def test_nothing_leaves_that_cannot_be_written_down(self):
        with patch.object(refusals, "_store", return_value=False), patch.object(refusals, "_wait", return_value=False):
            answer = self.leaves(EXPORT, report_name="General Ledger")
        self.assertEqual((answer.status_code, "Content-Disposition" in answer.headers, b"a,b" in answer.get_data()), (503, False, False))
        with patch.object(money_trail, "asked", side_effect=RuntimeError):
            self.assertEqual(self.leaves(EXPORT, report_name="General Ledger").status_code, 503)
        with patch.object(refusals, "_store", return_value=False), patch.object(refusals, "_wait", return_value=True):
            self.assertEqual(self.leaves(EXPORT, report_name="General Ledger").status_code, 200)  # it waits in the file, and the next hour stores it

    def test_an_export_that_goes_on_as_a_job(self):
        self.leaves(EXPORT, file=False, report_name="General Ledger", export_in_background="1")
        self.assertEqual(self.said()[0][:3], ("Exported", "Report", "General Ledger"))
        values = {"user_email": "a@egid.test", "form_params": {"report_name": "General Ledger"}}
        money_trail.after_job("frappe.desk.query_report.run_export_query_job", values)
        self.assertEqual(self.said(), [("Emailed", "Report", "General Ledger", "a@egid.test")])
        try:
            raise frappe.PermissionError
        except frappe.PermissionError:
            money_trail.after_job("frappe.desk.query_report.run_export_query_job", values)
        self.assertEqual(self.said(), [("Refused", "Report", "General Ledger", "a@egid.test")])
        money_trail.after_job("some.other.job", values)
        self.assertEqual(self.said(), [])

    def test_a_letter_about_a_payment_names_who_got_it(self):
        since = frappe.db.count(LOG, {"action": "Emailed"})
        for kind, lines in (("Payment Entry", 2), ("ToDo", 0)):
            money_trail.letter_queued(frappe._dict(reference_doctype=kind, reference_name="x", recipients=[frappe._dict(recipient=name + "@egid.test") for name in "ab"]))
            self.assertEqual(frappe.db.count(LOG, {"action": "Emailed"}) - since, lines)
            since = frappe.db.count(LOG, {"action": "Emailed"})
        rows = frappe.get_all(LOG, {"action": "Emailed", "record_type": "Payment Entry", "record_name": "x"}, ["recipient", "user"])
        self.assertEqual({row.recipient for row in rows}, {"a@egid.test", "b@egid.test"})

    def test_a_changed_or_missing_line_breaks_the_seal(self):
        money_trail._line("Report", "General Ledger", "Emailed", "a@egid.test", "owner@egid.test")
        row = frappe.get_all(LOG, {"action": "Emailed", "recipient": "a@egid.test"}, pluck="name", limit=1)[0]
        until = now_datetime()
        digest = lambda: log_seal._digest(add_to_date(until, minutes=-5), until, None)
        whole = digest()
        for field, value in (("recipient", "b@egid.test"), ("recipient", None), ("approved_by", None), ("record_name", "x"), ("user", "x"), ("action", "Exported"), ("operation", "x"), ("logged_at", add_to_date(until, days=-1))):
            with self.subTest(field=field, value=value):
                before = frappe.db.get_value(LOG, row, field)
                frappe.db.set_value(LOG, row, field, value, update_modified=False)
                self.assertNotEqual(digest(), whole)
                frappe.db.set_value(LOG, row, field, before, update_modified=False)
                self.assertEqual(digest(), whole)
        with self.assertRaises(frappe.PermissionError):
            frappe.get_doc(LOG, row).save(ignore_permissions=True)
        with self.assertRaises(frappe.PermissionError):
            frappe.get_doc(LOG, row).delete(ignore_permissions=True)
        frappe.db.delete(LOG, {"name": row})
        self.assertNotEqual(digest(), whole)

    def test_a_line_from_before_keeps_its_seal(self):
        """Older lines have neither a recipient nor an approver, and older seals were made without them."""
        entry = frappe._dict(dict.fromkeys((*log_seal.FIELDS, *log_seal.REFUSED, *log_seal.TO)), name="n", action="Refused", user="u")
        import hashlib
        import hmac

        from frappe.utils.password import get_encryption_key

        old = hmac.new(get_encryption_key().encode(), b"", hashlib.sha256)
        old.update(json.dumps([str(entry[field] or "") for field in (*log_seal.FIELDS, *log_seal.REFUSED)], ensure_ascii=False).encode())
        with patch("frappe.get_all", return_value=[entry]):
            self.assertEqual(log_seal._digest(None, None, None)[0], old.hexdigest())
