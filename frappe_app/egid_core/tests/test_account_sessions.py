"""A stopped account keeps no open session. The same rules run over real HTTP sessions in tenant_acceptance.py (S01-S11)."""
import json
import time
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import frappe
from frappe.sessions import hash_sid
from frappe.tests.utils import FrappeTestCase

from egid_core import account_sessions as sessions
from egid_core import session_permits as permits
from egid_core.api.v1 import live_sessions


class TestAccountSessions(FrappeTestCase):
    def setUp(self):
        # Frappe commits when it deletes a session; nothing from these tests may stay on the site.
        for part in (patch.object(frappe.db, "commit"), patch.dict(frappe.local.conf, {"throttle_user_limit": 10000})):
            part.start()
            self.addCleanup(part.stop)
        self.addCleanup(frappe.db.after_commit.reset)
        self.addCleanup(frappe.set_user, "Administrator")
        self.addCleanup(setattr, frappe.local, "egid_access", None)
        self.addCleanup(setattr, frappe.local, "job", getattr(frappe.local, "job", None))  # else later tests run as this job
        frappe.set_user("Administrator")
        sessions.end_sessions()  # the site may still hold some that ended before
        self.user, self.other = self._user(), self._user()

    def _user(self, role="EGID Client", user_type="Website User"):
        return frappe.get_doc({
            "doctype": "User", "email": f"sessions-{frappe.generate_hash(length=10)}@example.test", "first_name": "Sessions",
            "user_type": user_type, "send_welcome_email": 0, "roles": [{"role": role}]}).insert(ignore_permissions=True).name

    def _open(self, user, *behind):
        """`behind` are the accounts it was opened from, first to last."""
        sid = frappe.generate_hash(length=40)
        data = {"user": user, **({"impersonated_by": behind[-1]} if behind else {})}
        table = frappe.qb.DocType("Sessions")
        frappe.qb.into(table).columns(table.sid, table.user, table.sessiondata, table.lastupdate, table.status).insert(
            (hash_sid(sid), user, frappe.as_json(data, indent=None), frappe.utils.now(), "Active")).run()
        permits.grant(hash_sid(sid), {user, *behind})
        return hash_sid(sid)

    def _ended(self, *hashes):
        """Asked of the database alone, with no request."""
        return permits.ended(hashes) == set(hashes)

    def _access(self, user, sid_hash, *behind):
        frappe.local.egid_access = frappe._dict(user=user, accounts={user, *behind}, sid=sid_hash, roles=sessions._roles(user), own_stop=False)
        return frappe.local.egid_access

    def _stored(self, *hashes):
        table = frappe.qb.DocType("Sessions")
        return len(frappe.qb.from_(table).select(table.sid).where(table.sid.isin(hashes)).run())

    def _enable(self, user, value):
        doc = frappe.get_doc("User", user)
        doc.enabled = value
        doc.save(ignore_permissions=True)

    def _request(self, user, sid_hash, path="/api/method/ping"):
        manager = MagicMock()
        local = {"request": SimpleNamespace(path=path, method="GET"), "session": frappe._dict(user=user, sid="x", data=frappe._dict()),
                 "session_obj": SimpleNamespace(sid_hash=sid_hash), "login_manager": manager}
        before = {key: getattr(frappe.local, key, None) for key in local}
        try:
            for key, value in local.items():
                setattr(frappe.local, key, value)
            sessions.guard_session()
            manager.keeps_alive = frappe.local.session_obj is not None
        finally:
            for key, value in before.items():
                setattr(frappe.local, key, value) if value is not None else delattr(frappe.local, key)
        return manager

    def test_disabling_ends_all_sessions_of_that_account_only(self):
        mine = [self._open(self.user) for _ in range(105)]  # Frappe's own call stops at 100
        kept = self._open(self.other)
        self._enable(self.user, 0)
        frappe.db.after_commit.run()
        self.assertEqual(self._stored(*mine), 0)
        self.assertEqual(self._stored(kept), 1)

    def test_the_live_server_does_not_keep_an_idle_session_alive(self):
        mine = self._open(self.user)
        self.assertTrue(self._request(self.user, mine).keeps_alive)
        live = self._request(self.user, mine, sessions.LIVE_ACCOUNT_PATH)
        self.assertFalse(live.keeps_alive)
        live.login_as_guest.assert_not_called()

    def test_a_change_that_rolls_back_ends_nothing(self):
        mine = self._open(self.user)
        self._enable(self.user, 0)
        self.assertEqual(self._stored(mine), 1)
        frappe.db.after_commit.reset()
        self.assertEqual(self._stored(mine), 1)

    def test_what_ends_sessions_does_so_in_its_own_step(self):
        """Not only behind the commit: whatever fails there, no session goes on. The one that takes the step finishes it."""
        mine, through, own, others = self._open(self.user), self._open(self.other, self.user), self._open(self.user), self._open(self.other)
        self._access(self.user, own)
        frappe.db.savepoint("egid_step")
        sessions.end_sessions_after_commit(self.user)
        self.assertEqual([self._ended(one) for one in (mine, through, own, others)], [True, True, False, False])
        frappe.db.rollback(save_point="egid_step")
        self.assertEqual([self._ended(one) for one in (mine, through)], [False, False])
        frappe.db.after_commit.reset()
        sessions.end_sessions_after_commit(self.user)
        frappe.db.after_commit.run()
        self.assertEqual((self._stored(mine, through, own), self._stored(others)), (0, 1))

    def test_another_change_of_the_account_keeps_its_sessions(self):
        mine = self._open(self.user)
        doc = frappe.get_doc("User", self.user)
        doc.last_name = "Changed"
        doc.save(ignore_permissions=True)
        frappe.db.after_commit.run()
        self.assertEqual(self._stored(mine), 1)

    def test_enabling_again_removes_a_session_left_from_before(self):
        self._enable(self.user, 0)
        frappe.db.after_commit.run()
        left = self._open(self.user)
        self._enable(self.user, 1)
        self.assertEqual(self._stored(left), 0)

    def test_a_session_opened_as_another_user_ends_with_its_real_owner(self):
        staff = self._user("EGID Project Manager", "System User")
        borrowed, own = self._open(self.other, staff), self._open(self.other)
        self._request(self.other, borrowed)
        frappe.db.set_value("User", staff, "enabled", 0)
        self.assertRaises(frappe.SessionExpired, self._request, self.other, borrowed)
        self.assertEqual((self._stored(borrowed), self._stored(own)), (0, 1))

    def test_a_session_opened_through_a_second_user_ends_too(self):
        staff, second = (self._user("EGID Project Manager", "System User") for _ in range(2))
        through, last = self._open(second, staff), self._open(self.other, staff, second)
        own, unrelated = self._open(second), self._open(self.other, self.user)
        self.assertEqual(sessions.end_sessions(staff), 2)
        self.assertEqual((self._stored(through, last), self._stored(own, unrelated)), (0, 2))

    def test_a_database_lock_on_one_session_does_not_keep_the_others(self):
        mine, tries = [self._open(self.user) for _ in range(3)], []

        def delete(sid_hash, **values):
            tries.append(sid_hash)
            if len(tries) == 1:
                raise frappe.QueryDeadlockError
            real(sid_hash=sid_hash, **values)

        real = sessions.delete_session
        with patch.object(sessions, "delete_session", delete), patch.object(frappe.db, "rollback") as rollback:
            with patch.object(frappe.db, "transaction_writes", 1):
                self.assertRaises(frappe.QueryDeadlockError, sessions.end_sessions, self.user)
            rollback.assert_not_called()
            tries.clear()
            with patch.object(frappe.db, "transaction_writes", 0):
                sessions.end_sessions(self.user)
        self.assertEqual((self._stored(*mine), len(tries)), (0, 4))

    def test_the_server_refuses_a_disabled_account_and_a_session_that_is_only_cached(self):
        mine = self._open(self.user)
        self._request(self.user, mine).login_as_guest.assert_not_called()
        self.assertRaises(frappe.SessionExpired, self._request, self.user, hash_sid("only cached"))
        self.assertRaises(frappe.SessionExpired, self._request, self.other, mine)
        # A write that goes around the account form still closes the door.
        frappe.db.set_value("User", self.user, "enabled", 0)
        for path in ("/api/resource/User", "/api/v2/document/User", "/private/files/x.pdf", "/backups/x"):
            self.assertRaises(frappe.SessionExpired, self._request, self.user, mine, path)
        self._request(self.user, mine, "/").login_as_guest.assert_called_once()
        # Nor does it come back when the account is opened the same way.
        self.assertEqual(self._stored(mine), 0)
        frappe.db.set_value("User", self.user, "enabled", 1)
        self.assertRaises(frappe.SessionExpired, self._request, self.user, mine)

    def test_a_token_of_a_disabled_account_is_refused(self):
        with patch.object(frappe, "get_request_header", return_value="Bearer synthetic"):
            frappe.set_user(self.user)
            sessions.guard_token()
            self.assertEqual(frappe.session.user, self.user)
            frappe.db.set_value("User", self.user, "enabled", 0)
            self.assertRaises(frappe.AuthenticationError, sessions.guard_token)
            self.assertEqual(frappe.session.user, "Guest")

    def test_ending_sessions_also_closes_the_live_connections_of_that_account(self):
        mine = self._open(self.user)
        with patch("frappe.utils.background_jobs.get_redis_connection_without_auth") as connection:
            sessions.end_sessions(self.user)
        channel, text = connection.return_value.publish.call_args.args
        self.assertEqual((channel, json.loads(text)), ("egid_sessions_ended", {"namespace": frappe.local.site, "user": self.user, "sessions": [mine]}))

    def test_deleting_an_account_ends_its_sessions(self):
        mine = [self._open(self.user) for _ in range(105)]
        frappe.delete_doc("User", self.user, ignore_permissions=True, force=True)
        frappe.db.after_commit.run()
        self.assertEqual(self._stored(*mine), 0)

    # -- the database itself ends a session ------------------------------------------------
    def test_a_stop_in_the_database_ends_the_session_for_good(self):
        mine, kept = self._open(self.user), self._open(self.other)
        frappe.db.set_value("User", self.user, "last_name", "Changed")
        self.assertEqual(permits.ended([mine, kept]), set())
        frappe.db.set_value("User", self.user, "enabled", 0)
        self.assertTrue(self._ended(mine))
        frappe.db.set_value("User", self.user, "enabled", 1)
        self.assertTrue(self._ended(mine))
        self.assertEqual(permits.ended([kept]), set())
        self.assertRaises(frappe.SessionExpired, self._request, self.user, mine)
        self.assertEqual(permits.ended([self._open(self.user)]), set())  # signing in again works

    def test_a_stop_that_is_undone_ends_nothing(self):
        mine = self._open(self.user)
        frappe.db.savepoint("before_stop")
        frappe.db.set_value("User", self.user, "enabled", 0)
        self.assertTrue(self._ended(mine))
        frappe.db.rollback(save_point="before_stop")
        self.assertEqual(permits.ended([mine]), set())

    def test_every_account_behind_a_session_counts(self):
        first, second = (self._user("EGID Project Manager", "System User") for _ in range(2))
        for stopped in (first, second):
            last, own = self._open(self.other, first, second), self._open(self.other)
            frappe.db.set_value("User", stopped, "enabled", 0)
            frappe.db.set_value("User", stopped, "enabled", 1)
            self.assertTrue(self._ended(last))
            self.assertEqual(permits.ended([own]), set())

    def test_a_session_without_a_permit_or_with_part_of_one_is_refused(self):
        stopped = self._user()
        frappe.db.set_value("User", stopped, "enabled", 0)
        mine = self._open(self.user, stopped)  # a stopped account gets no permit
        self.assertEqual(permits.hold_permits(mine), {self.user})
        permits.forget([mine])
        self.assertTrue(self._ended(mine, hash_sid("never stored")))
        self.assertRaises(frappe.SessionExpired, self._request, self.user, mine)

    def test_a_session_that_is_opening_right_now_is_not_tidied_away(self):
        opening, forgotten = self._open(self.user), self._open(self.other)
        permits.forget([opening, forgotten])
        table = frappe.qb.DocType("Sessions")
        frappe.qb.update(table).set(table.lastupdate, frappe.utils.add_to_date(None, minutes=-6)).where(table.sid == forgotten).run()
        sessions.clear_ended_sessions()
        self.assertEqual((self._stored(opening), self._stored(forgotten)), (1, 0))

    # -- a write that is already running ---------------------------------------------------
    def test_a_write_is_refused_when_its_account_was_stopped_while_it_ran(self):
        for change in ({"enabled": (0,)}, {"enabled": (0, 1)}):
            user = self._user()
            access = self._access(user, self._open(user))
            sessions._confirm(access)
            for value in change["enabled"]:
                frappe.db.set_value("User", user, "enabled", value)
            with patch.object(frappe.db, "rollback") as rollback:
                self.assertRaises(sessions.AccessEnded, sessions._confirm, access)
            rollback.assert_called_once()

    def test_a_write_is_refused_when_a_role_was_taken_while_it_ran(self):
        access = self._access(self.user, self._open(self.user))
        frappe.db.delete("Has Role", {"parent": self.user, "role": "EGID Client"})
        with patch.object(frappe.db, "rollback"), self.assertRaises(sessions.AccessEnded) as refused:
            sessions._confirm(access)
        self.assertEqual(refused.exception.code, 403)

    def test_a_write_is_refused_when_its_sessions_were_ended_while_it_ran(self):
        access = self._access(self.user, self._open(self.user))
        frappe.local.egid_access = None  # another request does this
        sessions.end_sessions(self.user)
        with patch.object(frappe.db, "rollback"):
            self.assertRaises(sessions.AccessEnded, sessions._confirm, access)

    def test_people_may_stop_their_own_account_and_drop_their_own_role(self):
        access = self._access(self.user, self._open(self.user))
        frappe.get_doc("User", self.user).remove_roles("EGID Client")
        sessions._confirm(access)
        self._enable(self.user, 0)
        sessions._confirm(access)
        sessions.end_sessions(self.user)
        self.assertIsNone(frappe.local.egid_access)

    # -- work that waits in the queue ------------------------------------------------------
    def _job(self, method, **kwargs):
        from frappe.utils.background_jobs import execute_job

        with patch.object(frappe.db, "rollback"):
            return execute_job(frappe.local.site, method, None, method, kwargs, user=self.user, is_async=False)

    def test_a_queued_job_of_a_stopped_account_does_not_run(self):
        self.addCleanup(frappe.set_user, "Administrator")
        run = "frappe.utils.now"
        self.assertTrue(self._job(run))
        self.assertIsNone(frappe.local.egid_access)
        frappe.db.set_value("User", self.user, "enabled", 0)
        with patch(run) as work:
            self.assertRaises(frappe.PermissionError, self._job, run)
        work.assert_not_called()

    def test_a_job_that_tries_again_is_checked_again(self):
        self.addCleanup(frappe.set_user, "Administrator")
        tries = []

        def work():
            tries.append(1)
            frappe.db.set_value("User", self.user, "enabled", 0)
            raise frappe.RetryBackgroundJobError

        with patch("frappe.utils.now", work), patch("time.sleep"):
            self.assertRaises(frappe.PermissionError, self._job, "frappe.utils.now")
        self.assertEqual(len(tries), 1)

    def test_work_queued_before_a_stop_stays_ended_when_the_account_opens_again(self):
        self.addCleanup(frappe.set_user, "Administrator")
        run = "frappe.utils.now"
        permits.renew_account_permit(self.user)
        for stop in (lambda on: frappe.db.set_value("User", self.user, "enabled", on), self._switch):
            queued = time.time()
            stop(0)
            stop(1)
            for _again in range(2):
                with patch.object(sessions, "_queued", return_value=(queued, None)):
                    self.assertRaises(frappe.PermissionError, self._job, run)
                permits.renew_account_permit(self.user)  # as a new sign-in does
            with patch.object(sessions, "_queued", return_value=(time.time(), None)):
                self.assertTrue(self._job(run))

    def _switch(self, on):
        doc = frappe.get_doc("User", self.user)
        doc.enabled = on
        doc.save(ignore_permissions=True)

    def test_a_running_job_does_not_outlive_a_stop_that_was_taken_back(self):
        frappe.local.job = frappe._dict(user=self.user)
        sessions.guard_job("demo")
        access = frappe.local.egid_access
        sessions._confirm(access)
        frappe.local.egid_access = None  # the stop comes from somebody else's request
        self._switch(0)
        self._switch(1)
        with patch.object(frappe.db, "rollback"):
            self.assertRaises(sessions.AccessEnded, sessions._confirm, access)

    def test_a_job_under_another_name_keeps_the_person_who_asked(self):
        self.addCleanup(frappe.set_user, "Administrator")
        frappe.local.egid_access = frappe._dict(user=self.user)
        with patch("rq.Queue.create_job", side_effect=RuntimeError) as create:
            self.assertRaises(RuntimeError, sessions.Queue.enqueue_call, sessions.Queue("demo", connection=MagicMock()), "demo")
        self.assertIn({sessions.ORIGIN: self.user}, [*create.call_args.args, *create.call_args.kwargs.values()])
        frappe.local.egid_access = None
        frappe.local.job = frappe._dict(user="Administrator")
        with patch.object(sessions, "_queued", return_value=(time.time(), self.user)):
            sessions.guard_job("demo")
            self.assertEqual(frappe.local.egid_access.accounts, {self.user})
            frappe.db.set_value("User", self.user, "enabled", 0)
            self.assertRaises(frappe.PermissionError, sessions.guard_job, "demo")

    def test_tidying_up_keeps_the_permit_of_the_account(self):
        permit = permits.renew_account_permit(self.user)
        permits.forget_signed_out()
        self.assertEqual(permits.account_permit(self.user).id, permit.id)

    def test_repeated_work_of_a_stopped_account_pauses(self):
        def report(user):
            doc = frappe.new_doc("Auto Email Report")
            doc.update({"name": frappe.generate_hash(), "user": user, "enabled": 1})
            doc.db_insert()
            return doc.name

        mine, other = report(self.user), report(self.other)
        repeat = frappe.new_doc("Auto Repeat")
        repeat.update({"name": frappe.generate_hash(), "reference_doctype": "ToDo", "status": "Active"})
        repeat.db_insert()
        frappe.db.set_value("Auto Repeat", repeat.name, "owner", self.user)
        frappe.db.set_value("User", self.user, "enabled", 0)
        frappe.local.job = frappe._dict(user="Administrator")
        sessions.guard_job("run", kwargs={"scheduled_job_type": "demo"})
        self.assertEqual([frappe.db.get_value("Auto Email Report", name, "enabled") for name in (mine, other)], [0, 1])
        self.assertEqual(frappe.db.get_value("Auto Repeat", repeat.name, ["disabled", "status"]), (1, "Disabled"))

    def test_the_job_of_a_deleted_account_gets_a_plain_refusal(self):
        frappe.local.job = frappe._dict(user=f"gone-{frappe.generate_hash(length=8)}@example.test")
        self.assertRaises(frappe.PermissionError, sessions.guard_job, "demo")

    def test_a_running_job_stores_nothing_once_its_account_is_stopped(self):
        frappe.local.job = frappe._dict(user=self.user)
        sessions.guard_job("demo")
        frappe.db.set_value("User", self.user, "enabled", 0)
        with patch.object(frappe.db, "rollback") as rollback:
            self.assertRaises(sessions.AccessEnded, sessions._confirm, frappe.local.egid_access)
        rollback.assert_called_once()

    # -- the question of the live-updates server -------------------------------------------
    def test_only_the_live_server_may_ask_which_sessions_ended(self):
        mine, other = self._open(self.user), self._open(self.other)
        frappe.db.set_value("User", self.user, "enabled", 0)
        for given in (None, "", "wrong"):
            with patch.object(frappe, "get_request_header", return_value=given):
                self.assertRaises(frappe.PermissionError, live_sessions.ended, sessions=[mine])
        with patch.object(live_sessions, "from_live_server", return_value=True):
            self.assertEqual(live_sessions.ended(sessions=json.dumps([mine, other]), accounts=[self.user, self.other]),
                             {"sessions": [mine], "accounts": [self.user]})
            for wrong in ({"a": 1}, [1], ["x"] * (live_sessions.MOST + 1)):
                self.assertRaises(frappe.ValidationError, live_sessions.ended, sessions=wrong)
