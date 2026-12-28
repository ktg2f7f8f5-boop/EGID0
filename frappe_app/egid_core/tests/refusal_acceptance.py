"""Attacks on the record of refusals: hide an attempt, change or delete its record, forge one, or make the recording fail (disposable sites only, the web server must run)."""
import hashlib
import json
import os
import signal
import sys
from unittest.mock import patch

import frappe
import requests

from egid_core import log_seal, refusals
from egid_core.api.v1 import payment_releases as releases
from egid_core.governance import LOG
from egid_core.tests.money_attack_acceptance import FIRST, Attacks
from egid_core.tests.payment_acceptance import NO, OK, _processes
from egid_core.tests.tenant_acceptance import BASE, Actor

IBAN = "EG380019000500000000263180002"


class Refusals(Attacks):
    def refused_expense(self):
        """One attempt that our guard refuses, in a process of its own. Answers with what was stored."""
        doc = self.write(self.expense_paid())
        frappe.db.commit()
        results, _order = _processes(lambda note: self.send(doc, FIRST))
        frappe.db.rollback()
        return doc, results, self.rows("and record_name = %s", doc.name)

    # -- it is there, whole, and without secrets --------------------------------------------------------------------
    def stored(self):
        doc, results, rows = self.refused_expense()
        self.check("a refusal is stored although everything else is rolled back", ([NO], 1, (0, 0)), (results, len(rows), self.booked(doc)))
        row = rows[0]
        self.check("who, with which roles", (self.people[FIRST], True), (row.user, "EGID Finance Officer" in row.roles and "Accounts Manager" in row.roles))
        self.check("which rule, which document, which accounts", ("guard_payment", "Journal Entry", doc.name, True), (row.rule, row.record_type, row.record_name, self.bank_ledger in row.target_account))
        self.check("why, when, and under which number", (True, True, True), ("EGID Payment Release" in row.reason, bool(row.logged_at), len(row.request_id) >= 8))

        def killed(note):
            try:
                self.send(doc, FIRST)
            except frappe.PermissionError:
                os.kill(os.getpid(), signal.SIGKILL)

        _processes(killed)
        self.check("the process is killed right after the refusal: it is stored all the same", 2, len(self.rows("and record_name = %s", doc.name)))

    def typed_to_break_it(self):
        """Contents that could stop the recording, or bring something into it that does not belong there."""
        odd = {"broken characters": "x\ud800\udfff\x00y", "a name that is far too long": "n" * 5000, "markup": "<script>alert(1)</script>Bold<b>x</b>", "SQL": "'); drop table x; --",
               "a format string": "%(name)s %s {0}", "nothing": "", "no text at all": {"a": [1]}}
        for label, value in odd.items():
            before = len(self.rows())
            ok = refusals.record("test", value, record_type=value, record_name=value, doc=None)
            now = self.rows()
            self.check(f"typed to stop the record: {label}", (True, 1), (ok, len(now) - before), str(now[-1].reason)[:40].encode("ascii", "replace").decode())
        refusals.record("test", f"to {IBAN} and {' '.join(IBAN)} and 1234 5678 9012", doc=frappe._dict(doctype="Bank Account", name="Demo " + IBAN, iban=IBAN, bank_account_no="100200300400"))
        text = json.dumps(self.rows()[-1], default=str)
        self.check("no full account number in the record", [], [number for number in (IBAN, " ".join(IBAN), "1234 5678 9012", "100200300400") if number in text], self.rows()[-1].target_account)

    # -- what Frappe refuses by itself, or refuses and hides -----------------------------------------------------------
    def by_frappe(self, actors):
        doc = self.write(self.expense_paid())
        frappe.db.commit()
        text = frappe.get_doc(doc.doctype, doc.name).as_json()
        reader, books, first = actors["Read Only Auditor"], actors["Books"], actors[FIRST]
        self._said("no right at all: create by the API", 403, reader.record("Journal Entry", verb="POST", json=self.expense_paid()))
        self._said("no right at all: version 2 of the API", 403, reader.http.post(f"{BASE}/api/v2/document/Journal Entry", json=self.expense_paid(), timeout=60))
        self._said("no right at all: change by the API", 403, reader.record("Journal Entry", doc.name, "PUT", json={"title": "x"}))
        self._said("no right at all: delete by the API", 403, reader.record("Journal Entry", doc.name, "DELETE"))
        self._said("no right at all: the form's own save", 403, reader.call("frappe.desk.form.save.savedocs", doc=text, action="Submit"))
        self._said("no right at all: client.submit", 403, reader.call("frappe.client.submit", doc=text))
        self._said("no right at all: a method of the document", 403, reader.http.post(f"{BASE}/api/method/run_doc_method", json={"docs": text, "method": "submit"}, timeout=60))
        self._said("no right at all: the old way with cmd", 403, reader.http.post(f"{BASE}/", data={"cmd": "frappe.client.submit", "doc": text}, timeout=60))
        self._said("a document that does not exist", 404, first.call("frappe.client.cancel", doctype="Journal Entry", name="No Such Entry"))
        self._said("a document without anything in it", 417, first.record("Journal Entry", verb="POST", json={}))
        self._said("a request that does not fit its state", 417, actors["Finance Officer"].call("egid_core.api.v1.payment_releases.pay_release", name=self._waiting()))
        nobody = requests.Session()
        nobody.trust_env = False
        nobody.headers.update({"Host": frappe.local.site, "Accept": "application/json"})
        self._said("not signed in", 403, nobody.post(f"{BASE}/api/resource/Journal Entry", json=self.expense_paid(), timeout=60))
        nobody.headers["Authorization"] = "token wrong:wrong"
        self._said("with a wrong key", 401, nobody.post(f"{BASE}/api/resource/Journal Entry", json=self.expense_paid(), timeout=60))
        stale = Actor(FIRST, self.people[FIRST], self.password)
        stale.http.headers["X-Frappe-CSRF-Token"] = "wrong"
        self._said("without the token of the form", 400, stale.record("Journal Entry", verb="POST", json=self.expense_paid()))
        flood = Actor(FIRST, self.people[FIRST], self.password)
        count = frappe.cache.make_key("egid:shield:user:" + hashlib.sha256(self.people[FIRST].encode()).hexdigest())
        frappe.cache.set(count, 100000, ex=60)  # as if this person had already sent that many in this minute
        number, answer = len(self.rows()), flood.record("Journal Entry", verb="POST", json=self.expense_paid())
        frappe.cache.delete(count)
        self.check("HTTP a flood is turned away and does not fill the log", (429, 0), (answer.status_code, len(self.rows()) - number))
        for name, actor, rules in (("somebody without the right", reader, {"bulk action"}), ("the writer", first, {"guard_payment"})):
            self.records()
            answer = actor.call("frappe.desk.doctype.bulk_update.bulk_update.submit_cancel_or_update_docs", doctype="Journal Entry", docnames=json.dumps([doc.name]), action="submit")
            rows = [row for row in self.records() if row.record_name == doc.name]
            self.check(f"HTTP bulk action by {name}: Frappe answers {answer.status_code}, and it is recorded", (rules, 1), ({row.rule for row in rows}, len(rows)))
        # Twenty at once are not done in the request but by a worker, and nobody sees its answer.
        from frappe.utils.background_jobs import execute_job

        self.records()
        frappe.set_user(reader.email)
        try:
            execute_job(frappe.local.site, "frappe.desk.doctype.bulk_update.bulk_update._bulk_action", None, "bulk", {"doctype": "Journal Entry", "docnames": [doc.name], "action": "submit", "data": None}, user=reader.email, is_async=False)
        finally:
            frappe.local.job = None  # this process is no worker any more
            frappe.set_user("Administrator")
        rows = [row for row in self.records() if row.record_name == doc.name]
        self.check("a bulk action that a worker does is recorded too", [("bulk action", reader.email)], [(row.rule, row.user) for row in rows])
        self.records()
        answer = first.call("frappe.client.bulk_update", docs=json.dumps([{"doctype": "Journal Entry", "docname": doc.name, "voucher_type": "No Such Kind"}, {"doctype": "Journal Entry", "docname": "No Such Entry"}]))
        rows = [(row.rule, row.record_name) for row in self.records()]
        self.check(f"HTTP many records in one call: Frappe answers {answer.status_code}, and each refusal is recorded", True, len(rows) == 2 and any(name == doc.name for _rule, name in rows), rows)
        frappe.db.rollback()
        self.check("HTTP nothing of all this is in the books", (0, 0), self.booked(doc))
        self._said("somebody with ERPNext's widest rights but no role for payments", 403, books.call("egid_core.api.v1.payment_releases.pay_release", name=self._waiting()))

    def _waiting(self):
        name = self.release(self.write(self.expense_paid()), until="Awaiting Review")
        frappe.db.commit()
        return name

    def imported(self):
        """A real file import by an accountant: a good row, and one that our guard refuses."""
        self.records()
        lines = ["Entry Type,Company,Posting Date,Reference Number,Reference Date,Account (Accounting Entries),Debit (Accounting Entries),Credit (Accounting Entries),Cost Center (Accounting Entries)"]
        day = frappe.utils.nowdate()
        lines += [f"Journal Entry,{self.company},{day},1,{day},{self.expense},5,0,{self.center}", f",,,,,{self.bank_ledger},0,5,{self.center}"]

        def run():
            from frappe.core.doctype.data_import.importer import Importer, ImportFile

            doc = frappe.get_doc({"doctype": "Data Import", "reference_doctype": "Journal Entry", "import_type": "Insert New Records", "submit_after_import": 1, "mute_emails": 1})
            doc.flags.ignore_mandatory = True
            doc.insert(ignore_permissions=True)
            frappe.db.commit()
            # the file itself comes from here; everything after reading it is Frappe's own import
            with patch.object(ImportFile, "read_file", return_value=("\n".join(lines) + "\n", "csv")):
                Importer("Journal Entry", data_import=doc, file_path=__file__).import_data()
            return doc.name, frappe.db.get_value("Data Import", doc.name, "status")

        name, status = self.as_person(FIRST, run)
        rows = self.records()
        self.check("file import: the row is refused, and recorded by our guard and by the import", ("Error", {"guard_payment", "file import"}), (status, {row.rule for row in rows}),
                   " | ".join(f"{row.rule}: {row.reason}"[:120] for row in rows))
        frappe.db.delete("Data Import Log", {"data_import": name})
        frappe.db.commit()
        named = [row.record_name for row in rows if row.rule == "guard_payment"]
        self.check("file import: an entry that was never stored is named so, because another one will get its number", True, bool(named) and all(name.startswith("(not stored) ") for name in named), str(named))
        self.check("file import: its own log is deleted, ours stays", len(rows), len([row for row in self.rows() if row.name in {one.name for one in rows}]))

    # -- nobody changes it ------------------------------------------------------------------------------------------------
    def changed_by_somebody(self, actors):
        doc, _results, rows = self.refused_expense()
        target, whole = rows[0], json.dumps(rows[0], default=str)
        actors = {**actors, "Administrator": None}
        ways = {
            "changed by the API": lambda a: a.record(LOG, target.name, "PUT", json={"user": "x@egid.test", "reason": "x"}),
            "deleted by the API": lambda a: a.record(LOG, target.name, "DELETE"),
            "changed by client.set_value": lambda a: a.call("frappe.client.set_value", doctype=LOG, name=target.name, fieldname="action", value="Created"),
            "deleted by client.delete": lambda a: a.call("frappe.client.delete", doctype=LOG, name=target.name),
            "changed by the form": lambda a: a.call("frappe.desk.form.save.savedocs", doc=json.dumps({**json.loads(whole), "doctype": LOG, "user": "x@egid.test"}), action="Save"),
            "deleted from the list": lambda a: a.call("frappe.desk.reportview.delete_items", items=json.dumps([target.name]), doctype=LOG),
            "changed from the list": lambda a: a.call("frappe.desk.doctype.bulk_update.bulk_update.submit_cancel_or_update_docs", doctype=LOG, docnames=json.dumps([target.name]), action="update", data=json.dumps({"user": "x"})),
            "renamed": lambda a: a.call("frappe.client.rename_doc", doctype=LOG, old_name=target.name, new_name="x"),
            "its record type deleted": lambda a: a.record("DocType", LOG, "DELETE"),
            "a false one written": lambda a: a.record(LOG, verb="POST", json={"action": "Refused", "user": "x@egid.test", "rule": "forged " + self.key, "record_type": "Journal Entry", "record_name": "forged"}),
            "right to write given to oneself, then changed": self._own_right(target),
        }
        for label, way in ways.items():
            open_for = []
            for role, actor in actors.items():
                if actor is None:
                    continue
                answer = way(actor)
                now = self.rows("and name = %s", target.name)
                if len(now) != 1 or json.dumps(now[0], default=str) != whole or self.rows("and rule = %s", "forged " + self.key):
                    open_for.append(f"{role} {answer.status_code}")
            self.check(f"record {label}, by each of {len(actors) - 1} people", [], open_for)

        def by_administrator(note):
            for way in (lambda: frappe.get_doc(LOG, target.name).update({"user": "x"}).save(ignore_permissions=True), lambda: frappe.delete_doc(LOG, target.name, force=True, ignore_permissions=True),
                        lambda: frappe.rename_doc(LOG, target.name, "x", force=True), lambda: frappe.get_doc({"doctype": LOG, "action": "Refused", "rule": "forged " + self.key, "flags": {"writer": 1}}).insert(ignore_permissions=True)):
                try:
                    way()
                    note("accepted")
                except Exception:
                    note("refused")

        _results, order = _processes(by_administrator)
        now = self.rows("and name = %s", target.name)
        self.check("changed, deleted, renamed or forged by Administrator with every check off", (["refused"] * 4, True), (order, bool(now) and json.dumps(now[0], default=str) == whole))

    def _own_right(self, target):
        def way(actor):
            actor.call("frappe.core.page.permission_manager.permission_manager.add", parent=LOG, role="System Manager", permlevel=0)
            actor.call("frappe.core.page.permission_manager.permission_manager.update", doctype=LOG, role="System Manager", permlevel=0, ptype="write", value=1)
            actor.call("frappe.core.page.permission_manager.permission_manager.update", doctype=LOG, role="System Manager", permlevel=0, ptype="delete", value=1)
            actor.record(LOG, target.name, "DELETE")
            answer = actor.record(LOG, target.name, "PUT", json={"user": "x@egid.test"})
            actor.call("frappe.core.page.permission_manager.permission_manager.reset", doctype=LOG)
            return answer
        return way

    def changed_in_the_database(self):
        """Whoever has the database password can do it. The seal shows it afterwards."""
        _doc, _results, rows = self.refused_expense()
        log_seal.seal_log(frappe.utils.now_datetime())
        frappe.db.commit()
        self.check("seal: refusals match their seal", [], log_seal.verify_log()["broken"])
        frappe.db.savepoint("before_change")
        for label, sql in (("reason changed", f"update `tab{LOG}` set reason = 'x' where name = %s"), ("user changed", f"update `tab{LOG}` set user = 'x' where name = %s"), ("deleted", f"delete from `tab{LOG}` where name = %s")):
            frappe.db.sql(sql, rows[0].name)
            self.check(f"seal: {label} in the database is found", 1, len(log_seal.verify_log()["broken"]))
            frappe.db.rollback(save_point="before_change")

    # -- the recording itself fails ---------------------------------------------------------------------------------------
    def recording_fails(self):
        waiting = refusals._file()
        lines = lambda: open(waiting, encoding="utf-8").read().splitlines() if os.path.exists(waiting) else []
        refusals.store_waiting()
        # another connection holds the table, as a long repair or an attacker would
        holder = refusals._connect()
        holder.sql(f"lock tables `tab{LOG}` write")
        try:
            doc = self.write_unlogged()
            began = frappe.utils.now_datetime()
            results = self._run_alone(doc, database=True)
            took = (frappe.utils.now_datetime() - began).total_seconds()
        finally:
            holder.sql("unlock tables")
            holder.close()
        self.check("the table is held: refused, nothing booked, the record waits in the file", ([NO], (0, 0), 1, 0), (results, self.booked(doc), len(lines()), len(self.rows("and record_name = %s", doc.name))), f"{took:.0f} s")
        self.check("the file is not for everybody", "0o640", oct(os.stat(waiting).st_mode & 0o777))
        self.check("later it is stored, once, with its own time", (1, 0, 0, 1), (refusals.store_waiting(), refusals.store_waiting(), len(lines()), len(self.rows("and record_name = %s", doc.name))))
        doc = self.write_unlogged()
        with patch("egid_core.refusals._connect", side_effect=RuntimeError("no database for the record")):
            results = self._run_alone(doc)
            first, moved, still = len(lines()), refusals.store_waiting(), len(lines())
        self.check("no connection for the record: refused, and it waits", ([NO], (0, 0), 1), (results, self.booked(doc), first))
        self.check("it stays in the file while the database does not take it", (0, 1), (moved, still))
        refusals.store_waiting()
        self.check("then it is stored", (0, 1), (len(lines()), len(self.rows("and record_name = %s", doc.name))))
        doc = self.write_unlogged()
        said = frappe.get_site_path("logs", f"said-{self.key}.txt")
        with patch("egid_core.refusals._connect", side_effect=RuntimeError("x")), patch("egid_core.refusals._file", return_value="/proc/no/such/file"):
            results = self._run_alone(doc, said=said)
        with open(said, encoding="utf-8") as file:
            text = file.read()
        os.remove(said)
        self.check("neither database nor disk: still refused, nothing booked, and the server's error output has it", ([NO], (0, 0), True), (results, self.booked(doc), doc.name in text and self.people[FIRST] in text))

    def write_unlogged(self):
        doc = self.write(self.expense_paid())
        frappe.db.commit()
        return doc

    def _run_alone(self, doc, database=False, said=None):
        def work(note):
            if said:
                sys.stderr = open(said, "w", encoding="utf-8")
            self.send(doc, FIRST)

        results, _order = _processes(work)
        frappe.db.rollback()
        return results

    def success_without_trace(self):
        """The other way round: a payment whose own record cannot be written does not happen."""
        doc = self.write(self.expense_paid())
        name = self.release(doc, until="Approved")
        frappe.db.commit()

        def work(note):
            with patch("egid_core.governance._write", side_effect=RuntimeError("the log does not take it")):
                self.as_person("Finance Officer", releases.pay_release, name)

        results, _order = _processes(work)
        frappe.db.rollback()
        self.check("a payment that cannot be recorded is not made", (False, "Approved", (0, 0)), (results == [OK], frappe.db.get_value(releases.RELEASE, name, "status"), self.booked(doc)), results)


PARTS = ("stored", "typed_to_break_it", "by_frappe", "imported", "changed_by_somebody", "changed_in_the_database", "recording_fails", "success_without_trace")


def run(only=None):
    if not (frappe.conf.allow_tests or frappe.conf.developer_mode):
        frappe.throw("This check creates synthetic records and runs on disposable test sites only.")
    frappe.local.conf.throttle_user_limit = 10000
    frappe.set_user("Administrator")
    suite = Refusals()
    suite.prepare()
    actors = {role: Actor(role, name, suite.password) for role, name in suite.people.items()}
    for part in only or PARTS:
        getattr(suite, part)(*([actors] if part in ("by_frappe", "changed_by_somebody") else []))
        frappe.db.commit()
        frappe.set_user("Administrator")
    if only:
        raise SystemExit(f"Only a part was run: {suite.count} checks, open: {suite.failed}")
    print("refusal checks", suite.count, "failed", len(suite.failed))
    if suite.failed:
        raise SystemExit("Open: " + "; ".join(suite.failed))
    return "PASS"
