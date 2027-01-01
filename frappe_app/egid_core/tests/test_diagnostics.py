import contextlib
import io
import os
import tempfile
from unittest.mock import patch

import frappe
from frappe.tests import UnitTestCase

from egid_core.tests import diagnostics, public_log
from egid_core.tests.conflict_acceptance import Conflicts
from egid_core.tests.export_acceptance import Exports
from egid_core.tests.finance_reader_acceptance import Readers
from egid_core.tests.payment_acceptance import Payments
from egid_core.tests.queue_acceptance import Queues
from egid_core.tests.takeover_acceptance import Takeovers


class TestDiagnostics(UnitTestCase):
    """What a public log shows of a failed check, and what is kept privately."""

    SECRET = "EG380019000500000000263180002"

    def ran(self, suite, folder, **env):
        """One check that passes and one that fails, both with something in them that nobody outside should read."""
        test, shown = suite.__new__(suite), io.StringIO()
        test.count, test.open, test.failed = 0, [], []
        with patch.dict(os.environ, {diagnostics.FOLDER: folder, "GITHUB_ACTIONS": "", **env}), contextlib.redirect_stdout(shown):
            if suite is Queues:
                test.check("one", self.SECRET, self.SECRET)
                test.check("two", self.SECRET, "other " + self.SECRET)
            else:
                test.check("one", self.SECRET, self.SECRET, self.SECRET)
                test.check("two", self.SECRET, "other " + self.SECRET, "why " + self.SECRET)
        self.assertEqual((test.count, test.failed + test.open), (2, ["two"]))
        return shown.getvalue()

    def test_a_public_log_names_the_check_and_shows_no_answer(self):
        for suite in (Payments, Exports, Readers, Takeovers, Conflicts, Queues):
            with self.subTest(suite=suite.__name__), tempfile.TemporaryDirectory() as folder:
                for kept in ("", folder):
                    said = self.ran(suite, kept)
                    self.assertNotIn(self.SECRET, said)
                    self.assertIn("ok   one", said)
                    self.assertIn("OPEN two", said)
                files = os.listdir(folder)
                self.assertEqual(len(files), 1)
                path = os.path.join(folder, files[0])
                self.assertEqual(os.stat(path).st_mode & 0o777, 0o600)
                with open(path, encoding="utf-8") as file:
                    lines = file.read().splitlines()
                self.assertEqual(len(lines), 1)
                row = frappe.parse_json(lines[0])
                self.assertEqual((row["check"], row["wanted"], row["got"]), ("two", self.SECRET, "other " + self.SECRET))
                self.assertEqual("why " + self.SECRET, row["why"]) if suite is not Queues else None

    def test_the_log_of_the_web_server_is_shown_without_its_contents(self):
        log = ["Traceback (most recent call last):", '  File "/home/frappe/frappe-bench/apps/egid_core/egid_core/report_mail.py", line 12, in page', f'    frappe.throw("{self.SECRET}")', f"frappe.exceptions.PermissionError: {self.SECRET}",
               f"ValueError {self.SECRET}", f'127.0.0.1 - - [31/Dec/2026 20:32:43] "GET /egid-report?key={self.SECRET} HTTP/1.1" 500 -', f'127.0.0.1 - - [31/Dec/2026 20:32:43] "GET /api/resource/User/someone@example.com HTTP/1.1" 500 -',
               '127.0.0.1 - - [31/Dec/2026 20:32:43] "GET /api/method/ping HTTP/1.1" 200 -', self.SECRET]
        self.assertEqual(list(public_log.shown(log)), ["    egid_core/egid_core/report_mail.py:12 page", "frappe.exceptions.PermissionError", "ValueError", "500 GET /egid-report", "500 GET /api/resource/User/…"])

    def test_a_suite_that_cannot_go_on_says_only_where(self):
        with tempfile.TemporaryDirectory() as folder, patch.dict(os.environ, {diagnostics.FOLDER: folder, "GITHUB_ACTIONS": ""}):
            self.assertEqual(str(diagnostics.stopped("the scene was not reached", text=self.SECRET)), "the scene was not reached")
            with open(os.path.join(folder, os.listdir(folder)[0]), encoding="utf-8") as file:
                self.assertIn(self.SECRET, file.read())

    def test_a_place_that_is_published_is_refused(self):
        with self.assertRaises(SystemExit):
            self.ran(Payments, os.path.join(frappe.utils.get_bench_path(), "sites", "x"))
        with tempfile.TemporaryDirectory() as folder, self.assertRaises(SystemExit):
            self.ran(Payments, folder, GITHUB_ACTIONS="true")
