import gc
import sys
from unittest.mock import patch

import frappe
import frappe.core.doctype.role.role as role_module
import frappe.permissions
import frappe.utils.user
from frappe.tests import IntegrationTestCase
from frappe.utils.password import update_password

from egid_core import money_seats, owner_identity
from egid_core.security import INTERNAL_ACTOR_ROLES, UNCONFIRMED
from egid_core.tests.owners import keep_file, seated


class TestOwnerIdentity(IntegrationTestCase):
    """The rule itself. Every way over HTTP is in owner_identity_acceptance."""

    def setUp(self):
        frappe.set_user("Administrator")
        keep_file(self)
        self.owner, self.other = self._user(owner_identity.OWNER), self._user(owner_identity.OWNER)
        seated(self.owner)
        self.addCleanup(frappe.set_user, "Administrator")

    def _user(self, role):
        name = frappe.get_doc({"doctype": "User", "email": f"one-{frappe.generate_hash(length=8)}@egid.test", "first_name": "Demo", "send_welcome_email": 0, "roles": [{"role": role}]}).insert(ignore_permissions=True).name
        update_password(name, "Seat-" + frappe.generate_hash(length=12))
        return name

    def in_a_request(self, by_password=True):
        """What a request sees, without one."""
        for name, value in (("live", True), ("by_password", by_password)):
            change = patch.object(owner_identity, name, return_value=value)
            change.start()
            self.addCleanup(change.stop)

    # -- get_roles ----------------------------------------------------------------------------------------------------
    def test_every_reference_to_the_old_function_is_replaced(self):
        """Also those that a module took by name before this one was loaded. Searched in the memory of the process, not in a list that somebody keeps."""
        for module, name in ((frappe.permissions, "get_roles"), (frappe.utils.user, "get_users_with_role"), (role_module, "get_users"), (role_module, "get_info_based_on_role")):
            new = getattr(module, name)
            old = new.egid
            with self.subTest(name=name):
                holders = [other.__name__ for other in list(sys.modules.values()) if hasattr(other, "__dict__") and any(value is old for value in vars(other).values())]
                self.assertEqual(holders, [])
                allowed = (id(new.__closure__), id(vars(new)))
                others = [where for where in gc.get_referrers(old) if id(where) not in allowed and type(where).__name__ not in ("cell", "frame", "list", "tuple", "function")]
                self.assertEqual([type(where).__name__ for where in others], [])

    def test_only_the_named_owner_in_a_session_with_the_password_is_one(self):
        self.in_a_request()
        for user, wanted in ((self.owner, owner_identity.OWNER), (self.other, UNCONFIRMED)):
            frappe.set_user(user)
            with self.subTest(user=user):
                self.assertIn(wanted, frappe.get_roles())
                self.assertEqual(len({owner_identity.OWNER, UNCONFIRMED}.intersection(frappe.get_roles())), 1)
        frappe.set_user(self.owner)
        with patch.object(owner_identity, "by_password", return_value=False):
            self.assertIn(UNCONFIRMED, frappe.get_roles())
        self.assertIn(owner_identity.OWNER, frappe.get_roles())  # asked again, not remembered

    def test_the_shared_list_of_roles_is_never_changed(self):
        self.in_a_request(by_password=False)
        frappe.get_roles(self.other)
        self.assertIn(owner_identity.OWNER, frappe.cache.hget("roles", self.other))
        self.assertNotIn(UNCONFIRMED, frappe.cache.hget("roles", self.other))

    def test_any_error_means_no(self):
        self.in_a_request()
        frappe.set_user(self.owner)
        for place, name in ((money_seats, "confirmed"), (owner_identity, "owner"), (owner_identity, "by_password")):
            owner_identity.forget()
            with self.subTest(name=name), patch.object(place, name, side_effect=RuntimeError("broken")):
                self.assertIn(UNCONFIRMED, frappe.get_roles())
                self.assertNotIn(owner_identity.OWNER, frappe.get_roles())

    def test_the_other_name_gives_nothing_and_still_excludes(self):
        self.assertIn(UNCONFIRMED, INTERNAL_ACTOR_ROLES)
        self.assertFalse(frappe.db.exists("Role", UNCONFIRMED))
        for table in ("DocPerm", "Custom DocPerm", "Has Role"):
            self.assertFalse(frappe.db.exists(table, {"role": UNCONFIRMED}))

    def test_searches_by_role_find_only_the_owner(self):
        """Notifications, workflow and mails of Frappe and ERPNext look into the table of roles themselves."""
        self.assertEqual(frappe.utils.user.get_users_with_role(owner_identity.OWNER), [self.owner])
        self.assertEqual(role_module.get_users(owner_identity.OWNER), [self.owner])
        self.assertEqual(role_module.get_info_based_on_role(owner_identity.OWNER, "email", ignore_permissions=True), [self.owner])
        from frappe.email.doctype.notification import notification

        self.assertIs(notification.get_info_based_on_role, role_module.get_info_based_on_role)
        from egid_core.notices import _staff

        self.assertIn(self.owner, _staff(owner_identity.OWNER))
        self.assertNotIn(self.other, _staff(owner_identity.OWNER))

    # -- the signature and the file --------------------------------------------------------------------------------------
    def seat(self):
        return frappe.get_doc(money_seats.SEAT, {"account": self.owner, "status": "Confirmed"})

    def test_each_part_of_a_confirmation_is_signed(self):
        self.assertTrue(owner_identity.bound(self.seat()))
        for field, value in {"generation": 99, "account": self.other, "roles": "EGID Finance Officer", "seal": "x", "decided_by": "somebody", "decided_on": "2020-01-01 00:00:00", "status": "Closed", "binding": "x", "name": "x"}.items():
            seat = self.seat()
            seat.set(field, value)
            with self.subTest(field=field):
                self.assertFalse(owner_identity.bound(seat))

    def test_an_old_generation_is_dead_and_only_after_the_work_was_stored(self):
        seat = self.seat()
        owner_identity.ended(self.owner)
        self.assertTrue(owner_identity.bound(seat))
        frappe.db.rollback()  # the work is taken back, so nothing ended
        self.assertTrue(owner_identity.bound(seat))
        owner_identity._keep(lambda data: owner_identity._raise(data, self.owner, seat.generation + 1))
        self.assertFalse(owner_identity.bound(seat))
        owner_identity._keep(lambda data: owner_identity._raise(data, self.owner, 1))  # never goes back
        self.assertFalse(owner_identity.bound(seat))

    def test_without_the_file_nobody_is_the_owner_and_the_account_stays_protected(self):
        with patch.object(owner_identity, "_read", side_effect=OSError):
            owner_identity.forget()
            self.assertFalse(owner_identity.bound(self.seat()))
            self.assertFalse(owner_identity.owner_ready())
            self.assertTrue(owner_identity.owner_account(self.owner))
            self.assertRaises(frappe.PermissionError, frappe.get_doc("User", self.owner).update({"enabled": 0}).save)
        owner_identity.forget()

    def test_nobody_names_an_owner_in_a_request(self):
        self.in_a_request()
        self.assertRaises(frappe.PermissionError, owner_identity.set_owner, self.other)
        self.assertEqual(owner_identity.owner(), self.owner)

    def test_a_recovery_sees_the_owner_it_is_about_to_name_until_it_ends(self):
        with owner_identity.as_if(self.other):
            owner_identity.forget()  # as each seat that is stored does
            self.assertEqual(owner_identity.owner(), self.other)
        self.assertEqual(owner_identity.owner(), self.owner)

    # -- an upgrade -------------------------------------------------------------------------------------------------------
    def test_a_migration_confirms_nobody(self):
        """A confirmation from before, and one that somebody wrote into the table in advance. Both are listed, and only the first can be signed by a person."""
        from egid_core import owner_recovery

        real = self.seat()
        frappe.db.set_value(money_seats.SEAT, real.name, {"binding": None, "generation": 0}, update_modified=False)
        forged = frappe.get_doc({"doctype": money_seats.SEAT, "account": self.other, "status": "Confirmed", "roles": owner_identity.OWNER, "decided_by": self.owner, "decided_on": frappe.utils.now_datetime(), "seal": money_seats.fingerprint(self.other)})
        forged.name = "FORGED-" + frappe.generate_hash(length=8)
        forged.db_insert()
        owner_identity.ensure_file()
        owner_identity.report_candidates()
        for account in (self.owner, self.other):
            self.assertFalse(money_seats.confirmed(account))
        found = {row["seat"]: row for row in owner_identity.candidates()}
        self.assertTrue(found[real.name]["in_the_governance_log"] and found[real.name]["account_unchanged_since"])
        self.assertEqual(found[forged.name]["in_the_governance_log"], [])
        with patch("egid_core.refusals.record"), patch.object(frappe.db, "rollback"):
            self.assertRaisesRegex(owner_recovery.Refused, "knows nothing", owner_recovery._worth_confirming, self.other, forged.name, "Administrator")
        owner_recovery._worth_confirming(self.owner, real.name, "Administrator")
        owner_recovery._confirm(real.name)
        self.assertTrue(money_seats.confirmed(self.owner))

    # -- a recovery record ------------------------------------------------------------------------------------------------
    def test_a_changed_or_missing_recovery_record_shows(self):
        from egid_core import owner_recovery as recovery

        first = {"step": "restore", "reason": "one"}
        first["integrity"] = recovery.integrity(first, None)
        second = {"step": "restore", "reason": "two"}
        second["integrity"] = recovery.integrity(second, first["integrity"]["seal"])
        for label, entries, wanted in (("whole", [first, second], []), ("changed", [{**first, "reason": "other"}, second], ["a"]), ("the first one is gone", [second], ["a"])):
            with self.subTest(label=label), patch.object(recovery, "_entries", return_value=list(zip("ab", entries, strict=False))):
                self.assertEqual(recovery.broken_records(), wanted)
