from contextlib import nullcontext
from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils.password import update_password
from frappe.utils.synchronization import filelock

from egid_core import owner_identity, owner_recovery
from egid_core.tests.owners import approved, keep_file

WHY = "There is no other person in the company yet"


class TestOwnerRecovery(IntegrationTestCase):
    """Who may sign, and when that is asked. The command itself, in a process of its own, is in owner_role_acceptance."""

    def setUp(self):
        frappe.set_user("Administrator")
        keep_file(self)
        self.addCleanup(frappe.set_user, "Administrator")
        self.password = "Rec-" + frappe.generate_hash(length=12)
        self.operator, self.person = self._user("System Manager"), self._user("Employee")
        self.really_commit = frappe.db.commit
        # The step is broken off by a refusal, and what the test made stays until its end.
        for thing, name, value in ((frappe.db, "commit", None), (frappe.db, "rollback", None), (owner_recovery, "checked_backup", {"file": "none"}), (owner_recovery, "_worth_confirming", None)):
            change = patch.object(thing, name, return_value=value)
            setattr(self, name.strip("_"), change.start())
            self.addCleanup(change.stop)
        change = patch("egid_core.refusals.record")
        self.on_record = change.start()
        self.addCleanup(change.stop)

    def _user(self, role):
        name = frappe.get_doc({"doctype": "User", "email": f"rec-{frappe.generate_hash(length=8)}@egid.test", "first_name": "Demo", "send_welcome_email": 0, "roles": [{"role": role}]}).insert(ignore_permissions=True).name
        update_password(name, self.password)
        approved(name)
        return name

    def _tidy(self):
        self.commit.side_effect = None
        for kind, field in (("Has Role", "parent"), ("EGID Role Grant", "account"), ("User", "name")):
            frappe.db.delete(kind, {field: ["in", [self.operator, self.person]]})
        frappe.db.sql("delete from `__Auth` where name in (%s, %s)", (self.operator, self.person))
        self.really_commit()

    def refused(self, why, action="confirm", signers=(), **more):
        """`signers`: who could sign, each time it is asked."""
        with patch.object(owner_recovery, "_who_could_sign", side_effect=list(signers)) if signers is not None else nullcontext():
            words = {"alone": WHY, "seat": "any" if action == "confirm" else None, **more}
            with self.assertRaises(owner_recovery.Refused) as said:
                owner_recovery.recover(action, self.person, self.operator, words.pop("operator_password", self.password), "The owner is locked out, called back", **words)
        self.assertIn(why, str(said.exception))
        self.assertEqual((self.on_record.call_args.args[0], self.on_record.call_args.args[1]), ("owner_recovery", str(said.exception)))

    def test_one_person_alone_confirms_nobody_while_somebody_else_could_sign(self):
        self.refused("One of them has to", signers=[["another@egid.test"]])
        self.checked_backup.assert_not_called()

    def test_who_could_sign_is_counted_again_when_the_backup_is_done(self):
        self.refused("One of them has to", signers=[[], ["another@egid.test"]])
        self.checked_backup.assert_called_once()

    def test_one_person_alone_does_not_go_on_without_a_backup(self):
        self.refused("one person alone does not go on without a backup", action="restore", signers=[[]], without_backup="The disk is full and nobody can mend it")

    def test_one_person_alone_says_why_and_never_revokes(self):
        self.refused("the reason for that is needed", action="restore", signers=[[]], alone="busy")
        with patch.object(owner_identity, "owner", return_value=self.person):
            self.refused("a second person has to sign", action="revoke", signers=[[]])

    def test_an_operator_who_was_stopped_during_the_backup_changes_nothing(self):
        self.checked_backup.side_effect = lambda: frappe.db.set_value("User", self.operator, "enabled", 0) or {}
        self.refused("the operator may not sign any more", action="restore", signers=[[], []])

    def test_a_second_person_who_was_stopped_during_the_backup_changes_nothing(self):
        other = self._user("System Manager")
        self.refused("the second person may not sign any more", action="restore", signers=[[other], []], second=other, second_password=self.password, alone=None)

    def test_nothing_is_decided_while_another_recovery_runs(self):
        with filelock("egid_owner_recovery", timeout=2):
            self.refused("another recovery is running", operator_password="wrong")

    def test_who_could_sign_stays_as_it_is_until_the_step_is_stored(self):
        """A second connection wants to stop an administrator in the meantime. It has to wait."""
        other = self._elsewhere()
        other.sql("set session innodb_lock_wait_timeout = 1")
        stop = "update tabUser set enabled = enabled where name = 'Administrator'"
        role = "update `tabHas Role` set role = role where parenttype = 'User' and role = 'System Manager'"
        owner_recovery._who_could_sign(self.person, self.operator, held=True)
        for change in (stop, role):
            with self.assertRaises(Exception) as said:
                other.sql(change)
            self.assertIn("1205", str(said.exception))
            other.sql("rollback")

    def _elsewhere(self):
        from frappe.database import get_db

        other = get_db(socket=frappe.conf.db_socket, host=frappe.conf.db_host, port=frappe.conf.db_port, user=frappe.conf.db_user or frappe.conf.db_name, password=frappe.conf.db_password, cur_db_name=frappe.conf.db_name)
        self.addCleanup(other.close)
        return other

    def test_a_change_that_was_on_its_way_is_seen_when_it_is_stored(self):
        """Another connection has stopped the operator and has not stored it yet. The recovery waits for it, and then counts what is true, and not what it read before."""
        import threading

        self.commit.side_effect = lambda **words: self.really_commit(**words)  # Frappe names one when it ends a session
        self.addCleanup(self._tidy)
        self.really_commit()
        other = self._elsewhere()

        def looks_early():
            frappe.db.get_value("User", self.operator, "enabled")  # as Frappe does when its cache is empty
            other.sql("update tabUser set enabled = 0 where name = %s", self.operator)
            threading.Timer(1.5, other._conn.commit).start()  # the bare connection, because the other thread knows no site

        with patch.object(owner_identity, "mended", side_effect=looks_early):
            self.refused("the operator may not sign any more", action="restore", signers=None)

    def test_a_deadlock_or_a_lock_is_a_refusal_on_record(self):
        for error in (frappe.QueryDeadlockError("1213"), frappe.QueryTimeoutError("1205"), OSError(5, "Input/output error")):
            with self.subTest(str(error)), patch.object(owner_identity, "mended", side_effect=error):
                self.refused("it stopped before its end (" + type(error).__name__, action="restore", signers=[[]])

    def test_the_owner_is_told_that_it_was_one_person_and_among_how_many(self):
        with patch("egid_core.notices._send") as send:
            owner_recovery._tell([self.person], "restore", 3)
        doc, people, text, *values = send.call_args.args
        self.assertEqual((doc.name, self.person in people, "One person alone" in text, values), (self.person, True, True, ["restore", 3]))
