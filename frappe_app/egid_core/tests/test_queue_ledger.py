import json
import os
from datetime import UTC, datetime, timedelta
from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils.background_jobs import get_queue
from rq.job import Job

from egid_core.tests import queue_ledger as ledger


class TestQueueLedger(IntegrationTestCase):
    """Only what a suite surely made is taken away. The jobs here have made-up numbers and never run."""

    def setUp(self):
        self.queue, self.made = get_queue("long"), []
        self.enterContext(patch.object(ledger, "_path", lambda name: frappe.get_site_path("private", "unit_" + name)))
        self.addCleanup(self.tidy)

    def tidy(self):
        for number in self.made:
            if Job.exists(number, connection=self.queue.connection):
                Job.fetch(number, connection=self.queue.connection).delete()
        for name in ("queue_ledger.jsonl", "queue_ledger_open.json"):
            if os.path.exists(ledger._path(name)):
                os.remove(ledger._path(name))

    def job(self, site=None, made=None):
        number = "ledger-" + frappe.generate_hash(length=12)
        job = self.queue.enqueue_call("frappe.ping", kwargs={"site": site or frappe.local.site, "job_name": "frappe.ping"}, job_id=number)
        if made:
            job.created_at = made
            job.save()
        self.made.append(number)
        return number

    def left(self, *numbers):
        waiting = self.queue.get_job_ids()
        return [number in waiting for number in numbers]

    def lines(self):
        with open(ledger._path("queue_ledger.jsonl"), encoding="utf-8") as file:
            return [json.loads(line) for line in file]

    def test_only_the_jobs_of_the_suite_go(self):
        old = self.job()
        ledger.before("a suite")
        own, foreign, earlier = self.job(), self.job(site="another.local"), self.job(made=datetime.now(UTC) - timedelta(hours=1))
        ledger.after("a suite", "passed")
        self.assertEqual(self.left(old, own, foreign, earlier), [True, False, True, True])
        last = self.lines()[-1]
        self.assertEqual((last["removed"], last["removed_kinds"]), (1, {"frappe.ping": 1}))
        self.assertEqual(last["waiting_before_cleaning"] - last["waiting_after_cleaning"], 1)
        self.assertGreaterEqual(last["kept_undecided"]["was there before"], 1)
        self.assertEqual((last["kept_undecided"]["of another site"], last["kept_undecided"]["made at another time"]), (1, 1))

    def test_with_a_worker_nothing_is_decided(self):
        ledger.before("a suite")
        own = self.job()
        with patch.object(ledger.Worker, "all", return_value=[object()]):
            ledger.after("a suite", "passed")
        self.assertEqual(self.left(own), [True])
        self.assertEqual(self.lines()[-1]["removed"], 0)

    def test_with_a_worker_that_was_there_at_the_beginning_nothing_is_decided(self):
        """It is gone when the suite ends."""
        with patch.object(ledger.Worker, "all", return_value=[object()]):
            ledger.before("a suite")
        own = self.job()
        ledger.after("a suite", "passed")
        self.assertEqual(self.left(own), [True])
        self.assertEqual(self.lines()[-1]["removed"], 0)

    def test_with_a_scheduler_nothing_is_decided(self):
        """The real file of the scheduler, held as a running scheduler holds it."""
        from filelock import FileLock
        from frappe.utils.scheduler import _get_scheduler_lock_file

        ledger.before("a suite")
        own = self.job()
        with FileLock(_get_scheduler_lock_file()):
            ledger.after("a suite", "passed")
        self.assertEqual(self.left(own), [True])
        self.assertIn("a scheduler runs", self.lines()[-1]["kept_undecided"])

    def test_the_result_is_written_before_anything_goes(self):
        ledger.before("a suite")
        own = self.job()
        with patch.object(ledger, "_waiting", side_effect=RuntimeError("stopped here")), self.assertRaises(RuntimeError):
            ledger.after("a suite", "failed")
        self.assertEqual(self.left(own), [True])
        self.assertEqual((self.lines()[-1]["step"], self.lines()[-1]["result"]), ("result", "failed"))

    def test_one_suite_at_a_time(self):
        ledger.before("a suite")
        with self.assertRaises(frappe.ValidationError):
            ledger.before("another one")
        with self.assertRaises(frappe.ValidationError):
            ledger.after("another one", "passed")
