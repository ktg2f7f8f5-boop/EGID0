"""A stopped account keeps no open session. The same rules run over real HTTP sessions in tenant_acceptance.py (S01-S08)."""
import json
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import frappe
from frappe.sessions import hash_sid
from frappe.tests.utils import FrappeTestCase

from egid_core import account_sessions as sessions


class TestAccountSessions(FrappeTestCase):
    def setUp(self):
        # Frappe commits when it deletes a session; nothing from these tests may stay on the site.
        for part in (patch.object(frappe.db, "commit"), patch.dict(frappe.local.conf, {"throttle_user_limit": 10000})):
            part.start()
            self.addCleanup(part.stop)
        self.addCleanup(frappe.db.after_commit.reset)
        self.addCleanup(frappe.set_user, "Administrator")
        frappe.set_user("Administrator")
        self.user, self.other = self._user(), self._user()

    def _user(self, role="EGID Client", user_type="Website User"):
        return frappe.get_doc({
            "doctype": "User", "email": f"sessions-{frappe.generate_hash(length=10)}@example.test", "first_name": "Sessions",
            "user_type": user_type, "send_welcome_email": 0, "roles": [{"role": role}]}).insert(ignore_permissions=True).name

    def _open(self, user, impersonated_by=None):
        sid = frappe.generate_hash(length=40)
        data = {"user": user, **({"impersonated_by": impersonated_by} if impersonated_by else {})}
        table = frappe.qb.DocType("Sessions")
        frappe.qb.into(table).columns(table.sid, table.user, table.sessiondata, table.lastupdate, table.status).insert(
            (hash_sid(sid), user, frappe.as_json(data, indent=None), frappe.utils.now(), "Active")).run()
        return hash_sid(sid)

    def _stored(self, *hashes):
        table = frappe.qb.DocType("Sessions")
        return len(frappe.qb.from_(table).select(table.sid).where(table.sid.isin(hashes)).run())

    def _enable(self, user, value):
        doc = frappe.get_doc("User", user)
        doc.enabled = value
        doc.save(ignore_permissions=True)

    def _request(self, user, sid_hash, path="/api/method/ping"):
        manager = MagicMock()
        local = {"request": SimpleNamespace(path=path), "session": frappe._dict(user=user, sid="x", data=frappe._dict()),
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
        borrowed, own = self._open(self.other, impersonated_by=staff), self._open(self.other)
        self._request(self.other, borrowed)
        frappe.db.set_value("User", staff, "enabled", 0)
        self.assertRaises(frappe.SessionExpired, self._request, self.other, borrowed)
        self.assertEqual((self._stored(borrowed), self._stored(own)), (0, 1))

    def test_a_session_opened_through_a_second_user_ends_too(self):
        staff, second = (self._user("EGID Project Manager", "System User") for _ in range(2))
        through, last = self._open(second, impersonated_by=staff), self._open(self.other, impersonated_by=second)
        own, unrelated = self._open(second), self._open(self.other, impersonated_by=self.user)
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
        with patch("frappe.utils.background_jobs.get_redis_connection_without_auth") as connection:
            sessions.end_sessions(self.user)
        channel, text = connection.return_value.publish.call_args.args
        self.assertEqual((channel, json.loads(text)), ("egid_sessions_ended", {"namespace": frappe.local.site, "user": self.user}))

    def test_deleting_an_account_ends_its_sessions(self):
        mine = [self._open(self.user) for _ in range(105)]
        frappe.delete_doc("User", self.user, ignore_permissions=True, force=True)
        frappe.db.after_commit.run()
        self.assertEqual(self._stored(*mine), 0)
