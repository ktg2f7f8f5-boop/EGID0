from unittest.mock import patch

import frappe
import MySQLdb
from frappe.tests import IntegrationTestCase
from frappe.utils import background_jobs

from egid_core import conflicts, database_setting, refusals
from egid_core.governance import LOG

MONEY = "EGID Finance Policy"  # a kind that counts as money. Nothing is written into it that stays
seen = []


def loses(first, other, swallow=False):
    """The work of a job: it writes one record, and loses on the other one."""
    seen.append(frappe.db.get_value("Note", other, "title"))
    change(first, "half")
    behind(other, f"taken {len(seen)}")
    try:
        change(other, "mine")
    except frappe.QueryDeadlockError:
        if not swallow:
            raise
    change(first, "whole")


def change(name, title):
    frappe.db.sql("update tabNote set title = %s where name = %s", (title, name))


def behind(name, title):
    """Somebody else, on a connection of their own, stores first."""
    db = refusals._connect()
    db.sql("update tabNote set title = %s where name = %s", (title, name))
    db.commit()
    db.close()


class TestConflicts(IntegrationTestCase):
    """What a lost conflict leaves behind, with the real database and the real error 1020. Two people over HTTP and in two processes: the acceptance suites of deals and payments."""

    def setUp(self):
        frappe.set_user("Administrator")
        self.first, self.other = (frappe.get_doc({"doctype": "Note", "title": f"{word} {frappe.generate_hash(length=8)}"}).insert().name for word in ("first", "other"))
        self.addCleanup(self.away)
        frappe.db.commit()
        database_setting.require_safe_database()  # as each step of money does
        frappe.db.sql("set session innodb_snapshot_isolation = ON")  # our own connections have OFF
        self.addCleanup(frappe.db.sql, "set session innodb_snapshot_isolation = OFF")
        frappe.db.rollback()
        frappe.local.egid_refusals = []
        self.enterContext(patch.object(refusals, "request_id", return_value="test-" + frappe.generate_hash(length=12)))
        seen.clear()

    def away(self):
        frappe.db.rollback()
        frappe.db.delete("Note", {"name": ["in", [self.first, self.other]]})
        frappe.db.commit()

    def titles(self):
        """As everybody else sees them."""
        db = refusals._connect()
        try:
            return tuple(db.sql("select title from tabNote where name = %s", name)[0][0] for name in (self.first, self.other))
        finally:
            db.close()

    def lose(self, money=False):
        frappe.db.get_value("Note", self.other, "title")
        change(self.first, "half")
        if money:
            frappe.db.sql(f"update `tab{MONEY}` set modified = modified where name = 'nobody'")
        self.taken = f"taken {frappe.generate_hash(length=6)}"  # always another one: writing the same value again is no change, and no conflict
        behind(self.other, self.taken)
        with self.assertRaises(conflicts.SameMoment) as lost:
            change(self.other, "mine")
        self.assertIn("1020", str(lost.exception.__cause__))
        return lost.exception

    def records(self):
        db = refusals._connect()
        try:
            return db.sql(f"select rule, record_type, reason, user from `tab{LOG}` where action = 'Refused' and request_id = %s", refusals.request_id())
        finally:
            db.close()

    def test_a_process_of_the_console_has_it_from_its_first_step_of_money(self):
        import subprocess
        import sys

        code = "import sys, frappe\nfrappe.init(sys.argv[1], sites_path='.')\nfrappe.connect()\nfrom frappe.database.database import Database as D\nfrom egid_core.database_setting import require_safe_database\nrequire_safe_database()\nprint([bool(getattr(getattr(D, n), 'egid', None)) for n in ('connect', 'sql', 'commit', 'rollback', 'run_after_transaction_callbacks')])"
        done = subprocess.run([sys.executable, "-c", code, frappe.local.site], cwd=frappe.utils.get_bench_path() + "/sites", capture_output=True, text=True, timeout=60)
        self.assertEqual(done.stdout.strip(), "[True, True, True, True, True]", done.stderr[-300:])

    def test_everything_of_the_step_is_undone(self):
        before = self.titles()
        self.lose()
        self.assertEqual(frappe.db.sql("select @@in_transaction")[0][0], 0)
        self.assertEqual(frappe.db.get_value("Note", self.first, "title", cache=False), before[0])
        frappe.db.rollback()
        self.assertEqual(self.titles(), (before[0], self.taken))

    def test_a_step_about_money_does_not_go_on_after_a_lock_that_was_never_let_go(self):
        """The database undoes one statement only. The step stops for good, also when its code swallows the error. A step about something else goes on as before."""
        frappe.db.sql("set session innodb_snapshot_isolation = OFF")
        frappe.db.sql("set session innodb_lock_wait_timeout = 1")
        self.addCleanup(frappe.db.sql, "set session innodb_lock_wait_timeout = default")
        held = refusals._connect()
        self.addCleanup(held.close)
        for money, title in ((True, None), (False, "half")):
            with self.subTest(money=money), patch.object(refusals, "same_moment") as recorded:
                frappe.db.rollback()
                before = self.titles()
                held.sql("update tabNote set title = 'held' where name = %s", self.other)
                if money:
                    frappe.db.sql(f"update `tab{MONEY}` set modified = modified where name = 'nobody'")
                change(self.first, "half")
                with self.assertRaises(frappe.QueryTimeoutError):
                    change(self.other, "mine")  # and the code around it goes on
                if money:
                    self.assertRaises(conflicts.SameMoment, change, self.first, "whole")
                    self.assertRaises(conflicts.SameMoment, frappe.db.commit)
                else:
                    frappe.db.commit()
                held.rollback()
                self.assertEqual(self.titles(), (title or before[0], before[1]))
                self.assertEqual(recorded.call_count, int(money))

    def test_money_is_not_written_after_a_lock_that_was_never_let_go(self):
        """The step only read until then, and its first statement about money comes after the error that it swallowed. After a whole rollback the next step writes."""
        frappe.db.sql("set session innodb_snapshot_isolation = OFF")
        frappe.db.sql("set session innodb_lock_wait_timeout = 1")
        self.addCleanup(frappe.db.sql, "set session innodb_lock_wait_timeout = default")
        held = refusals._connect()
        self.addCleanup(held.close)
        money = lambda: frappe.db.sql(f"update `tab{MONEY}` set modified = modified where name = 'nobody'")
        before = self.titles()
        held.sql("update tabNote set title = 'held' where name = %s", self.other)
        change(self.first, "half")
        with self.assertRaises(frappe.QueryTimeoutError):
            change(self.other, "mine")  # and the code around it goes on
        change(self.first, "still nothing about money")
        with patch.object(refusals, "same_moment") as recorded:
            self.assertRaises(conflicts.SameMoment, money)
            self.assertRaises(conflicts.SameMoment, frappe.db.commit)
        self.assertEqual(recorded.call_args.args[1], MONEY)
        held.rollback()
        self.assertEqual(self.titles(), before)
        money()
        change(self.first, "next")
        frappe.db.commit()
        self.assertEqual(self.titles(), ("next", before[1]))

    def test_a_piece_behind_a_stored_step_of_money_is_no_undone_step(self):
        """The step about money is stored. What loses behind it is about something else, and no record says that the step was undone."""
        def loses_here():
            frappe.db.get_value("Note", self.other, "title", cache=False)
            behind(self.other, "taken")
            change(self.other, "mine")

        def money():
            frappe.db.sql(f"update `tab{MONEY}` set modified = modified where name = 'nobody'")

        for label, first in (("the step", money), ("another piece that stores by itself", lambda: frappe.db.after_commit.add(lambda: money() or frappe.db.commit()))):
            with self.subTest(label), patch.object(frappe, "log_error"):
                change(self.other, "before")
                frappe.db.commit()
                first()
                change(self.first, "stored " + label)
                frappe.db.after_commit.add(loses_here)
                frappe.db.commit()
                self.assertEqual((self.titles(), self.records()), (("stored " + label, "taken"), ()))

    def test_whoever_swallows_it_still_stores_nothing(self):
        before = self.titles()
        self.lose()
        ways = {"a write": lambda: change(self.first, "second half"), "a new record": lambda: frappe.get_doc({"doctype": "Note", "title": "second half"}).insert(),
                "a savepoint": lambda: frappe.db.savepoint("again"), "back to a savepoint": lambda: frappe.db.rollback(save_point="again"), "a lock": lambda: frappe.db.sql("lock tables tabNote write")}
        for label, way in ways.items():
            with self.subTest(label):
                self.assertRaises(conflicts.SameMoment, way)
        self.assertRaises(conflicts.SameMoment, frappe.db.commit)
        self.assertEqual(self.titles(), (before[0], self.taken))

    def test_after_a_whole_rollback_the_next_step_works(self):
        self.lose()
        frappe.db.rollback()
        change(self.first, "next")
        frappe.db.commit()
        self.assertEqual(self.titles(), ("next", self.taken))

    def test_a_deadlock_ends_the_same_way_under_any_setting(self):
        """Here the database did not even undo it. The commit does."""
        frappe.db.sql("set session innodb_snapshot_isolation = OFF")
        before = self.titles()
        change(self.first, "half")
        with patch.object(frappe.db, "execute_query", side_effect=MySQLdb.OperationalError(1213, "Deadlock found")):
            self.assertRaises(conflicts.SameMoment, change, self.other, "mine")
        self.assertRaises(conflicts.SameMoment, frappe.db.commit)
        self.assertEqual(self.titles(), before)

    def test_the_refusal_is_on_record_once_and_only_after_the_rollback(self):
        self.lose(money=True)
        self.assertEqual(len(self.records()), 0)
        frappe.db.rollback()
        frappe.db.rollback()
        ((rule, kind, reason, user),) = self.records()
        self.assertEqual((rule, kind, user), ("same_moment", MONEY, "Administrator"))
        self.assertIn("changed since last read", reason)

    def test_work_that_is_not_about_money_leaves_no_record_there(self):
        self.lose()
        frappe.db.rollback()
        self.assertEqual(self.records(), ())

    def test_a_record_that_cannot_be_written_changes_nothing(self):
        """Neither half a step nor a success, whichever part of the recording fails."""
        broken = {"the database takes no record": ("_store", {"return_value": False}), "the record itself fails": ("same_moment", {"side_effect": RuntimeError("broken")}), "the roles cannot be read": ("record", {"side_effect": RuntimeError("broken")})}
        for label, (name, how) in broken.items():
            before = self.titles()
            with self.subTest(label), patch.object(refusals, name, **how), patch.object(refusals, "_wait") as waits, patch.object(refusals, "_shout") as shouts:
                self.lose(money=True)
                self.assertRaises(conflicts.SameMoment, frappe.db.commit)
                self.assertEqual(self.titles(), (before[0], self.taken))
                self.assertEqual(waits.call_count + shouts.call_count, 1)

    def test_what_runs_after_the_commit_does_not_stop_what_waits_behind_it(self):
        """The step is stored. One piece behind it loses, another one gives up its own work, and the last one still runs."""
        after, ran = frappe.db.after_commit, []

        def loses_here():
            frappe.db.get_value("Note", self.other, "title", cache=False)
            behind(self.other, "taken")
            change(self.other, "mine")

        def gives_up():
            after.add(lambda: ran.append("of the work that was given up"))
            change(self.other, "given up")
            frappe.db.rollback()

        change(self.first, "stored")
        for work in (loses_here, gives_up, lambda: ran.append("last"), lambda: change(self.other, "last") or frappe.db.commit()):
            after.add(work)
        with patch.object(frappe, "log_error") as logged:
            frappe.db.commit()
        self.assertEqual((ran, logged.call_count, self.titles()), (["last"], 1, ("stored", "last")))
        self.assertIsNone(getattr(frappe.db, "egid_lost", None))
        self.assertIsNone(getattr(frappe.db, "egid_waiting", None))

    def test_sessions_end_although_their_piece_lost_twice(self):
        """The account is stopped and that is stored. The piece behind the commit then really loses against somebody else, two times."""
        from frappe.sessions import hash_sid

        from egid_core import account_sessions, session_permits

        user = frappe.get_doc({"doctype": "User", "email": f"lost-{frappe.generate_hash(length=8)}@example.test", "first_name": "Lost", "send_welcome_email": 0}).insert(ignore_permissions=True)
        sid = hash_sid(frappe.generate_hash(length=40))
        frappe.db.sql("insert into tabSessions (sid, user, sessiondata, lastupdate, status) values (%s, %s, '{}', %s, 'Active')", (sid, user.name, frappe.utils.now()))
        session_permits.grant(sid, {user.name})
        frappe.db.commit()
        self.addCleanup(lambda: frappe.delete_doc("User", user.name, force=True, ignore_permissions=True) or frappe.db.commit())
        lost, forget = [], session_permits.forget

        def loses_first(hashes):
            if len(lost) < 2:
                lost.append(1)
                frappe.db.get_value("Note", self.other, "title", cache=False)
                behind(self.other, f"taken {len(lost)}")
                change(self.other, "mine")
            forget(hashes)

        user.reload()
        user.enabled = 0
        user.flags.ignore_permissions = True
        user.save()
        change(self.first, "stored")
        with patch.object(session_permits, "forget", loses_first):
            frappe.db.commit()
        self.assertEqual((len(lost), self.titles()), (2, ("stored", "taken 2")))
        self.assertEqual(frappe.db.sql("select count(*) from tabSessions where sid = %s", sid)[0][0], 0)

    def test_a_notice_that_lost_is_written_at_the_next_try(self):
        from egid_core import notices

        tries = []

        def delivers(*_told):
            tries.append(1)
            change(self.first, "told")
            if len(tries) == 1:
                frappe.db.get_value("Note", self.other, "title", cache=False)
                behind(self.other, "taken")
                change(self.other, "mine")

        with patch.object(notices, "_deliver", delivers):
            notices._deliver_and_store()
        self.assertEqual((len(tries), self.titles()), (2, ("told", "taken")))

    def job(self, **more):
        with patch("frappe.utils.background_jobs.time.sleep"):
            return background_jobs.execute_job(frappe.local.site, loses, None, "loses", {"first": self.first, "other": self.other, **more}, is_async=False, retry=0)

    def test_a_job_about_money_is_not_run_again_by_itself(self):
        self.addCleanup(setattr, frappe.local, "job", None)
        before = self.titles()
        with patch.object(conflicts, "_money", return_value=MONEY):
            self.assertRaises(conflicts.SameMoment, self.job)
        self.assertEqual((len(seen), self.titles()), (1, (before[0], "taken 1")))
        self.assertEqual([row[0] for row in self.records()], ["same_moment"])

    def test_another_job_is_tried_again_as_frappe_does(self):
        self.addCleanup(setattr, frappe.local, "job", None)
        self.assertRaises(conflicts.SameMoment, self.job)
        self.assertEqual(len(seen), 6)
        self.assertIsNone(getattr(conflicts.stopped, "job", None))

    def test_a_job_that_swallows_it_fails_and_stores_nothing(self):
        self.addCleanup(setattr, frappe.local, "job", None)
        before = self.titles()
        with patch.object(conflicts, "_money", return_value=MONEY):
            self.assertRaises(conflicts.SameMoment, self.job, swallow=True)
        self.assertEqual(self.titles(), (before[0], "taken 1"))

    def test_the_answer_of_a_request(self):
        """Also when the function that was asked swallowed it and answered that all went well."""
        def swallows():
            frappe.response["message"] = "done"
            self.lose()
            return "done"

        for label, work in (("raised", lambda: self.lose() and change(self.first, "on")), ("swallowed", swallows)):
            with self.subTest(label), self.assertRaises(frappe.QueryDeadlockError) as lost:
                conflicts.answer(work)()
            self.assertEqual(lost.exception.http_status_code, 409)
            self.assertNotIn("message", frappe.local.response)
            self.assertEqual(len(frappe.local.message_log), 1)
            frappe.db.rollback()
            frappe.clear_messages()

    def test_a_lock_that_was_never_let_go_gets_the_same_answer(self):
        def waits():
            raise frappe.QueryTimeoutError("Lock wait timeout exceeded")

        with self.assertRaises(frappe.QueryTimeoutError) as lost:
            conflicts.answer(waits)()
        self.assertEqual(lost.exception.http_status_code, 409)
        frappe.clear_messages()
