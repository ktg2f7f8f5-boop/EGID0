from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase

from egid_core import database_setting, master_data, money_seats, owner_recovery
from egid_core.api.v1 import money_seats as api

# Every step of money goes through one of these. Taken out of one of them, the check is missed here.
STEPS = {
    "a step of a payment, a deal or a receipt": (lambda: money_seats.require_seat("payment_release_test"), "database_setting"),
    "a confirmation is stored": (lambda: money_seats.store("nobody@egid.test", "Confirmed"), "database_setting"),
    "a confirmation is decided": (lambda: api.decide_money_seat("x", "Confirmed", "a reason"), "database_setting"),
    "a confirmation is closed": (lambda: api.close_money_seat("x", "a reason"), "database_setting"),
    "a paper of money is written or submitted": (lambda: master_data.guard_payment(frappe._dict(doctype="Payment Order", name="x", references=[], flags=frappe._dict())), "guard_payment"),
    "a paper of money is cancelled": (lambda: master_data.guard_payment_cancel(frappe._dict(doctype="Journal Entry", name="x")), "guard_payment_cancel"),
    "the owner's recovery": (lambda: owner_recovery.recover("restore", "nobody@egid.test", "Administrator", "x", "a reason that is long enough"), None),
}


class TestDatabaseSetting(IntegrationTestCase):
    """The connection of this test is really set to the other value. What a whole server does with it is in database_setting_acceptance."""

    def setUp(self):
        self.addCleanup(self.set, "OFF")
        self.enterContext(patch.object(frappe.local, "lang", "en"))
        self.set("OFF")

    def set(self, value, isolation="REPEATABLE READ"):
        frappe.db.sql(f"set session innodb_snapshot_isolation = {value}")
        frappe.db.sql(f"set session transaction isolation level {isolation}")
        frappe.db.egid_differs = None

    def refused(self, step):
        """The error of this rule, and no other one: an unknown account also ends in an error."""
        try:
            step()
        except (frappe.PermissionError, owner_recovery.Refused) as error:
            return "database server is not set up" in str(error)
        except Exception:
            return False
        return False

    def test_no_step_of_money_with_another_setting(self):
        for label, (step, _rule) in STEPS.items():
            for value, level, stopped in (("ON", "REPEATABLE READ", True), ("OFF", "READ COMMITTED", True), ("OFF", "READ UNCOMMITTED", True), ("OFF", "REPEATABLE READ", False)):
                with self.subTest(label, value=value, level=level):
                    self.set(value, level)
                    self.assertEqual(self.refused(step), stopped)

    def test_our_own_connections_are_set_whatever_the_server_starts_with(self):
        """One that is new, one that was closed and is opened again, and one that was open before our code was loaded, in the middle of its work."""
        from egid_core import conflicts, refusals

        value = lambda db: db.sql("select @@session.innodb_snapshot_isolation")[0][0]
        opened = type(refusals._connect()).get_connection

        def starts_with_on(db):
            connection = opened(db)
            connection.cursor().execute("set session innodb_snapshot_isolation = ON")
            return connection

        old = frappe.local.db
        self.addCleanup(setattr, frappe.local, "db", old)
        db = refusals._connect()
        self.addCleanup(db.close)
        db.close()
        with patch.object(type(db), "get_connection", starts_with_on):
            db.connect()
            self.assertEqual(value(db), 0)
            db.close()
            self.assertEqual(value(db), 0)
        db.sql("set session innodb_snapshot_isolation = ON")
        db.sql("select name from tabUser limit 1")
        db.egid_set = None
        frappe.local.db = db
        conflicts.install()
        self.assertEqual(value(db), 0)

    def test_a_connection_that_cannot_be_set_takes_no_step_of_money(self):
        """The server starts with ON and refuses the change. First a new connection, then one that was good, was lost, and could not be set when it came back."""
        from egid_core import conflicts, refusals

        db = refusals._connect()
        real, opened, broken = type(db).sql, type(db).get_connection, []

        def refuses(this, query, *args, **kwargs):
            if broken and "innodb_snapshot_isolation = OFF" in str(query):
                raise this.OperationalError(1227, "Access denied")
            return real(this, query, *args, **kwargs)

        def starts_with_on(this):
            connection = opened(this)
            connection.cursor().execute("set session innodb_snapshot_isolation = ON")
            return connection

        old = frappe.local.db
        self.addCleanup(db.close)
        self.addCleanup(setattr, frappe.local, "db", old)
        db.close()
        frappe.local.db = db
        with patch.object(type(db), "sql", refuses), patch.object(type(db), "get_connection", starts_with_on), patch("egid_core.refusals.record"):
            for state in ("good", "lost", "new"):
                if state == "lost":
                    broken.append(1)
                db.close()
                db.connect()
                for label, (step, _rule) in STEPS.items():
                    with self.subTest(f"{state}: {label}"):
                        self.assertEqual(self.refused(step), state != "good")
                db.rollback()

    def test_a_web_server_of_another_kind_starts_its_first_request_again(self):
        """It has asked who is there before our code was loaded. What it read then must not count for the work that follows. Where something was written already, nothing is thrown away."""
        from egid_core import conflicts

        for request, writes, again in ((True, 0, True), (True, 1, False), (None, 0, False)):
            with self.subTest(request=request, writes=writes), patch.object(frappe.local, "request", request, create=True), patch.object(frappe.db, "transaction_writes", writes), \
                    patch.object(frappe.db, "rollback") as rolled:
                frappe.db.egid_set = None
                conflicts.install()
                self.assertEqual((rolled.called, frappe.db.egid_set), (again, True))

    def test_the_setting_counts_from_the_next_question_on(self):
        """In the middle of a transaction that has read: with ON it would lose here."""
        from egid_core import conflicts, refusals

        note = frappe.get_doc({"doctype": "Note", "title": f"setting {frappe.generate_hash(length=8)}"}).insert().name
        frappe.db.commit()
        self.addCleanup(lambda: frappe.db.rollback() or frappe.db.delete("Note", {"name": note}) or frappe.db.commit())
        for own, lost in ((False, True), (True, False)):
            self.set("ON")
            frappe.db.commit()
            frappe.db.get_value("Note", note, "title", cache=False)
            if own:
                conflicts._own_setting(frappe.db)
            other = refusals._connect()
            other.sql("update tabNote set title = %s where name = %s", (f"other {own}", note))
            other.commit()
            other.close()
            try:
                frappe.db.sql("update tabNote set title = 'mine' where name = %s", note)
                self.assertFalse(lost)
            except frappe.QueryDeadlockError:
                self.assertTrue(lost)
            frappe.db.rollback()

    def test_each_program_is_set_before_it_connects(self):
        import subprocess
        import sys

        for program in ("commands", "wsgi"):  # bench, and gunicorn
            code = f"import egid_core.{program}; from frappe.database.database import Database; print(bool(getattr(Database.connect, 'egid', None)))"
            with self.subTest(program):
                self.assertEqual(subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True).stdout.strip(), "True")

    def test_a_server_without_this_setting_is_not_stopped(self):
        from egid_core import conflicts

        with patch.object(frappe.db, "sql", side_effect=frappe.db.OperationalError(1193, "Unknown system variable")):
            conflicts._own_setting(frappe.db)

    def test_a_migration_says_which_way_it_is(self):
        from egid_core import install

        for level, stops in (("REPEATABLE READ", False), ("READ COMMITTED", True)):
            with self.subTest(level=level), patch.object(install.click, "secho") as said:
                self.set("OFF", level)
                self.assertEqual(install.warn_about_database_setting(), stops)
                self.assertEqual(["will stop" in call.args[0] for call in said.call_args_list], [True] if stops else [])

    def test_each_refusal_is_on_record(self):
        for label, (step, rule) in STEPS.items():
            if rule:
                with self.subTest(label), patch("egid_core.refusals.record") as kept:
                    self.set("OFF", "READ COMMITTED")
                    self.assertTrue(self.refused(step))
                    self.assertEqual([call.args[0] for call in kept.call_args_list], [rule])

    def test_a_server_that_does_not_say_counts_as_wrong(self):
        with patch.object(frappe.db, "sql", return_value=()):
            frappe.db.egid_differs = None
            self.assertEqual(database_setting.differs(), {"transaction_isolation": "unknown"})
        with patch.object(frappe.db, "sql", return_value=(("tx_isolation", "REPEATABLE-READ"),)):  # before MariaDB 11.1, which has no snapshot isolation
            frappe.db.egid_differs = None
            self.assertEqual(database_setting.differs(), {})
        frappe.db.egid_differs = None
