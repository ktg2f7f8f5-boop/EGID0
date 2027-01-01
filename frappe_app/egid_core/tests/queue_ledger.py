"""Which waiting jobs a test suite left behind, and only those are taken away again.

A disposable test site has no worker, so the jobs of all suites would wait together until Frappe refuses new ones. Between two suites, after the result of the
first one is written down, the jobs that it made are removed. The number of jobs that Frappe allows stays as it is, and no worker is added.

A job belongs to a suite when all of this is so. Its kind or its name proves nothing:
  - its number was in none of the lists of the queue when the suite began, and it is there now;
  - it was made for this site, between the beginning and the end of the suite;
  - it still waits. A job that runs, failed or is planned for later is not touched;
  - no worker is alive and no scheduler runs in this bench, neither at the beginning nor at the end, and no other suite was open.
What cannot be shown from inside: that no worker or scheduler came and went in between, and that nobody else used the web server of the test site in that time. Whoever runs the suites sees to that.
Every other job stays and is counted as undecided.

Used by suite.sh: bench --site <site> execute egid_core.tests.queue_ledger.before --kwargs '{"suite": "<name>"}'    (disposable sites only)
"""
import json
import os
from collections import Counter
from datetime import UTC, datetime

import frappe
from frappe.utils.background_jobs import get_queues, get_redis_conn
from frappe.utils.scheduler import is_schduler_process_running
from rq import Worker
from rq.job import Job


def _only_on_a_test_site():
    if not frappe.conf.allow_tests:
        frappe.throw("This runs on disposable test sites only.")


def _path(name):
    return frappe.get_site_path("private", name)


def _numbers():
    """Every job that Redis knows for the queues of this bench, whatever its state."""
    known = set()
    for queue in get_queues():
        known.update(queue.get_job_ids())
        for registry in (queue.started_job_registry, queue.deferred_job_registry, queue.scheduled_job_registry, queue.failed_job_registry, queue.finished_job_registry):
            known.update(registry.get_job_ids(cleanup=False))
    return known


def _waiting():
    """Queue and job, for what waits."""
    connection = get_redis_conn()
    return [(queue, job) for queue in get_queues() for job in Job.fetch_many(queue.get_job_ids(), connection=connection) if job]


def _kind(job):
    return str((job.kwargs or {}).get("job_name") or (job.kwargs or {}).get("method") or job.func_name).split(" at 0x")[0]


def _undecided(job, known, began, ended):
    """Why this job is not shown to be the suite's own. None: it is."""
    made = job.created_at if job.created_at.tzinfo else job.created_at.replace(tzinfo=UTC)
    if job.id in known:
        return "was there before"
    if (job.kwargs or {}).get("site") != frappe.local.site:
        return "of another site"
    if not began <= made <= ended:
        return "made at another time"
    if str(job.get_status(refresh=False).value) != "queued":
        return "does not wait"
    return None


def _write(line):
    with open(_path("queue_ledger.jsonl"), "a", encoding="utf-8") as file:
        file.write(json.dumps(line, sort_keys=True) + "\n")
        file.flush()
        os.fsync(file.fileno())
    print("queue ledger: " + json.dumps(line, sort_keys=True))


def _alive():
    return "a worker is alive" if Worker.all(connection=get_redis_conn()) else "a scheduler runs" if is_schduler_process_running() else None


def before(suite):
    _only_on_a_test_site()
    if os.path.exists(_path("queue_ledger_open.json")):
        frappe.throw("Another suite is still open on this site. One at a time.")
    numbers = _numbers()
    with open(_path("queue_ledger_open.json"), "w", encoding="utf-8") as file:
        json.dump({"suite": suite, "began": datetime.now(UTC).isoformat(), "known": sorted(numbers), "alive": _alive()}, file)
    _write({"step": "before", "suite": suite, "at": datetime.now(UTC).isoformat(), "waiting": len(_waiting()), "known": len(numbers)})


def after(suite, result):
    """First the result is written down, then the queue is looked at."""
    _only_on_a_test_site()
    with open(_path("queue_ledger_open.json"), encoding="utf-8") as file:
        opened = json.load(file)
    if opened["suite"] != suite:
        frappe.throw(f"The open suite is {opened['suite']}, and not {suite}.")
    ended = datetime.now(UTC)
    _write({"step": "result", "suite": suite, "at": ended.isoformat(), "result": result})
    known, began = set(opened["known"]), datetime.fromisoformat(opened["began"])
    waiting = _waiting()
    alive = opened.get("alive") or _alive()
    own, kept = [], Counter()
    for queue, job in waiting:
        why = alive or _undecided(job, known, began, ended)
        if why:
            kept[why] += 1
        else:
            own.append((queue, job))
    kinds = Counter(_kind(job) for _, job in own)
    for _, job in own:
        job.delete()
    _write({"step": "after", "suite": suite, "at": datetime.now(UTC).isoformat(), "waiting_before_cleaning": len(waiting), "removed": len(own), "removed_kinds": dict(kinds),
            "kept_undecided": dict(kept), "waiting_after_cleaning": len(_waiting())})
    os.remove(_path("queue_ledger_open.json"))
