"""Queued and repeated work with real workers: a stopped account, a crash after the effect, a second delivery, and two runs at once.

Run with: bench --site <site> execute egid_core.tests.queue_acceptance.run    (disposable sites only, no other worker may run)
"""
import os
import shutil
import signal
import subprocess
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import frappe
from frappe.utils import add_days, nowdate
from frappe.utils.background_jobs import get_queue, get_redis_conn
from rq import Worker

from egid_core.tests.diagnostics import told

SELF = "egid_core.tests.queue_acceptance."
SEND = "egid_core.api.v1.account_security.send_phone_code"


# -- work for the workers ----------------------------------------------------------------------
def note(text, wait=0):
    _only_on_a_test_site()
    time.sleep(wait)
    frappe.get_doc({"doctype": "Note", "title": frappe.generate_hash(length=12), "content": text}).insert(ignore_permissions=True)


def go_on_as_administrator(text, to):
    """What a person's work does when it switches to Administrator and queues more work."""
    _only_on_a_test_site()
    frappe.set_user("Administrator")
    frappe.enqueue(SELF + "note", queue=to, text=text)


def remind(die=None):
    from egid_core.reminders import licence_expiry

    _only_on_a_test_site()
    licence_expiry()
    if die == "after it is stored":
        frappe.db.commit()
    if die:
        os.kill(os.getpid(), signal.SIGKILL)


def _only_on_a_test_site():
    if not (frappe.conf.allow_tests or frappe.conf.developer_mode):
        frappe.throw("This work runs on disposable test sites only.")


# -- helpers -----------------------------------------------------------------------------------
class Gateway(BaseHTTPRequestHandler):
    """Stands for the message company. It counts what arrives, and can kill the worker right after."""

    arrived, kill = [], None

    def do_GET(self):
        self.rfile.read(int(self.headers.get("Content-Length") or 0))
        Gateway.arrived.append(time.time())
        if Gateway.kill:
            worker, Gateway.kill = Gateway.kill, None
            os.kill(_children(worker.pid)[-1], signal.SIGKILL)
            return
        self.send_response(200)
        self.end_headers()

    do_POST = do_GET

    def log_message(self, *args):
        pass


def _children(parent):
    found = []
    for name in filter(str.isdigit, os.listdir("/proc")):
        try:
            with open(f"/proc/{name}/stat") as file:
                if int(file.read().rsplit(")", 1)[1].split()[1]) == parent:
                    found += [int(name), *_children(int(name))]
        except OSError:
            continue
    return found


class Queues:
    def __init__(self):
        self.failed, self.count, self.key, self.workers, self.before = [], 0, frappe.generate_hash(length=6), [], {}

    def check(self, label, wanted, got):
        self.count += 1
        if wanted != got:
            self.failed.append(label)
        told(wanted == got, label, wanted, got)

    def worker(self, queue="short"):
        worker = subprocess.Popen([shutil.which("bench"), "worker", "--queue", queue, "--quiet"], cwd=frappe.utils.get_bench_path(),
                                  stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
        self.workers.append(worker)
        return worker

    def stop(self):
        """Stops only the workers that this check started."""
        for worker in self.workers:
            if worker.poll() is None:
                os.killpg(worker.pid, signal.SIGTERM)
                try:
                    worker.wait(8)
                except subprocess.TimeoutExpired:
                    os.killpg(worker.pid, signal.SIGKILL)
        self.workers = []

    def put_back(self):
        """The site keeps its own message settings. With ours left there, the sign-in page would offer recovery by a phone company that does not exist."""
        frappe.db.rollback()
        for field, value in self.before.items():
            frappe.db.set_single_value("SMS Settings", field, value)
        frappe.db.commit()

    def person(self, role):
        name = f"queue-{frappe.generate_hash(length=8)}@egid.test"
        frappe.get_doc({"doctype": "User", "email": name, "first_name": "Queue", "send_welcome_email": 0, "roles": [{"role": role}],
                        "user_type": "Website User" if role == "EGID Client" else "System User",
                        "mobile_no": f"010{time.time_ns() // 1000 % 10**8:08d}"}).insert(ignore_permissions=True)
        frappe.db.commit()
        return name

    def put(self, method, user="Guest", **values):
        frappe.set_user(user)
        try:
            return frappe.enqueue(method, queue="short", **values)
        finally:
            frappe.set_user("Administrator")

    def done(self, job):
        end = time.time() + 30
        while time.time() < end:
            state = str(getattr(job.get_status(refresh=True), "value", ""))
            if state in ("finished", "failed"):
                return state
            time.sleep(0.2)
        return state

    def stored(self, doctype, **filters):
        frappe.db.rollback()
        return frappe.db.count(doctype, filters)

    # -- cases -----------------------------------------------------------------------------------
    def messages(self):
        """The effect lies outside the database, so nothing can take it back. It must happen once for each request."""
        gateway = ThreadingHTTPServer(("127.0.0.1", 0), Gateway)
        threading.Thread(target=gateway.serve_forever, daemon=True).start()
        settings = frappe.get_doc("SMS Settings")
        self.before = {field: settings.get(field) for field in ("sms_gateway_url", "message_parameter", "receiver_parameter")}
        settings.update({"sms_gateway_url": f"http://127.0.0.1:{gateway.server_port}", "message_parameter": "text", "receiver_parameter": "to"})
        settings.save()
        phone = frappe.db.get_value("User", self.person("EGID Client"), "mobile_no")
        Gateway.kill = self.worker()
        job = self.put(SEND, phone=phone, ticket=frappe.generate_hash())
        self.check("message: the worker is killed after it left, before success was noted", ("failed", 1), (self.done(job), len(Gateway.arrived)))
        job.requeue()
        self.done(job)
        self.check("message: the same job, put back by hand, sends nothing more", 1, len(Gateway.arrived))
        self.stop()
        Gateway.arrived.clear()
        ticket = frappe.generate_hash()
        jobs = [self.put(SEND, phone=phone, ticket=ticket) for _ in range(2)]
        for _ in range(2):
            self.worker()
        ended = [self.done(job) for job in jobs]
        self.check("message: the same work delivered to two workers at once is sent once", (["finished"] * 2, 1), (ended, len(Gateway.arrived)))
        self.done(self.put(SEND, phone=phone, ticket=frappe.generate_hash()))
        self.check("message: a new request sends its own", 2, len(Gateway.arrived))
        self.stop()

    def accounts(self):
        def in_application(value):
            doc = frappe.get_doc("User", person)
            doc.enabled = value
            doc.save(ignore_permissions=True)
            frappe.db.commit()

        def in_database(value):
            frappe.db.sql("update `tabUser` set enabled = %s where name = %s", (value, person))
            frappe.db.commit()

        from egid_core import session_permits

        person = self.person("EGID Project Manager")
        for where, switch in (("in the application", in_application), ("in the database", in_database)):
            for label, values in (("stopped", (0,)), ("stopped and opened again", (0, 1))):
                text = f"{self.key} {where} {label}"
                job = self.put(SELF + "note", person, text=text)
                for value in values:
                    switch(value)
                self.worker()
                self.check(f"account: {label} {where} before its job starts", ("failed", 0), (self.done(job), self.stored("Note", content=text)))
                self.stop()
                switch(1)
                session_permits.renew_account_permit(person)  # what signing in does
                frappe.db.commit()
        self.worker()
        text = self.key + " later"
        self.check("account: work queued after the person signed in again runs", ("finished", 1), (self.done(self.put(SELF + "note", person, text=text)), self.stored("Note", content=text)))
        text = self.key + " running"
        job = self.put(SELF + "note", person, text=text, wait=4)
        time.sleep(2)
        in_application(0)
        in_application(1)
        self.check("account: stopped and opened again while its job runs", ("failed", 0), (self.done(job), self.stored("Note", content=text)))
        self.stop()

    def original_person(self):
        """The job runs as Administrator. The person who asked for it is still the one who is checked."""
        later = get_queue("long")
        for stopped in (False, True):
            person, text = self.person("EGID Project Manager"), f"{self.key} administrator {stopped}"
            already = set(later.job_ids)
            self.worker()
            self.done(self.put(SELF + "go_on_as_administrator", person, text=text, to="long"))
            job = later.fetch_job(next(iter(set(later.job_ids) - already)))
            self.check("original person: the second job runs as Administrator and names the person", ("Administrator", person), (job.kwargs["user"], job.meta.get("egid_origin")))
            if stopped:
                frappe.db.set_value("User", person, "enabled", 0)
                frappe.db.commit()
            self.worker("long")
            self.check(f"original person: {'stopped, so it does not run' if stopped else 'open, so it runs'}",
                       ("failed", 0) if stopped else ("finished", 1), (self.done(job), self.stored("Note", content=text)))
            self.stop()

    def reminders(self):
        from egid_core import log_seal, reminders
        from egid_core.tests.payment_acceptance import _processes

        person = self.person("EGID Project Manager")
        licence = frappe.new_doc("EGID License Compliance Record")
        licence.update({"name": f"LIC-{self.key}", "status": "Approved", "expiry_date": add_days(nowdate(), 20), "responsible_user": person})
        licence.db_insert()
        frappe.db.commit()
        told = lambda: self.stored("Notification Log", document_name=licence.name, for_user=person)
        self.worker()
        for die, wanted in (("before it is stored", 0), ("after it is stored", 1), (None, 1)):
            self.done(self.put(SELF + "remind", "Administrator", die=die))
            self.check(f"reminder: {'killed ' + die if die else 'run again'}", wanted, told())
        self.stop()
        most, ends = 0, []

        def twice(work):
            def once(_note):
                work()
                time.sleep(0.2)  # both have read before either stores
            return _processes(once, once)[0]

        for _round in range(5):
            frappe.db.delete("Notification Log", {"document_name": licence.name})
            frappe.db.commit()
            ends += twice(reminders.licence_expiry)
            most = max(most, told())
        self.check("reminder: two runs at the same moment, five times, most for one person", (1, {"accepted"}), (most, set(ends)))
        most, ends = 0, []
        for _round in range(4):
            frappe.db.delete("EGID Log Seal")
            frappe.db.commit()
            ends += twice(log_seal.seal_log)
            seals = frappe.get_all("EGID Log Seal", fields=["sealed_from", "sealed_until"], order_by="sealed_until asc")
            most = max(most, sum(first.sealed_until > second.sealed_from for first, second in zip(seals, seals[1:])))  # the second may seal the seconds after the first
            print(f"     round {_round + 1}: {[(str(seal.sealed_from), str(seal.sealed_until)) for seal in seals]}")
        self.check("log seal: two runs at the same moment, seals over the same hours", (0, {"accepted"}, []), (most, set(ends), log_seal.verify_log()["broken"]))
        self.check("log seal: the log matches its seal", [], log_seal.verify_log()["broken"])


def _clear_own_queue():
    """Earlier checks leave jobs that no worker ran. They go only when nobody else can be using this Redis: no worker, and no job of another site."""
    workers = Worker.all(connection=get_redis_conn())
    if workers:
        raise SystemExit(f"Queue acceptance needs a queue of its own: {len(workers)} worker(s) are running here.")
    jobs = [(queue, job) for queue in map(get_queue, ("short", "default", "long")) for job in queue.jobs]
    others = {job.kwargs.get("site") for _queue, job in jobs} - {frappe.local.site}
    if others:
        raise SystemExit(f"Queue acceptance needs a queue of its own: jobs of {len(others)} other site(s) wait here. Nothing was removed.")
    left = {}
    for queue, job in jobs:
        label = f"{queue.name.split(':')[-1]} {job.kwargs.get('method')}"
        left[label] = left.get(label, 0) + 1
        job.delete()
    print("left by earlier checks on this site, now removed:", left or "nothing")


def run():
    _only_on_a_test_site()
    frappe.local.conf.throttle_user_limit = 10000
    frappe.set_user("Administrator")
    _clear_own_queue()
    suite = Queues()
    try:
        for part in (suite.messages, suite.accounts, suite.original_person, suite.reminders):
            part()
    finally:
        suite.stop()
        suite.put_back()
    print("queue checks", suite.count, "failed", len(suite.failed))
    if suite.failed:
        raise SystemExit("Queue acceptance failed: " + "; ".join(suite.failed))
    return "PASS"
