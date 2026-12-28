import errno
import gc
import json
import os
import stat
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

    def test_a_name_alone_gets_nothing(self):
        """The rights of the owner, asked for by anybody else. Every caller of Frappe that takes a name ends here."""
        officer = self._user("EGID Finance Officer")
        self.in_a_request()
        for person in ("Administrator", self.other, officer, self._user("System Manager"), self._user("Employee"), "Guest"):
            frappe.set_user(person)
            with self.subTest(person=person):
                self.assertIn(UNCONFIRMED, frappe.get_roles(self.owner))
                self.assertNotIn(owner_identity.OWNER, frappe.get_roles(self.owner))
                self.assertFalse(frappe.has_permission("EGID Payment Release", "read", user=self.owner))
        frappe.set_user(self.owner)
        frappe.local.role_permissions = {}
        self.assertIn(owner_identity.OWNER, frappe.get_roles())
        self.assertIn(owner_identity.OWNER, frappe.get_roles(self.owner))
        self.assertTrue(frappe.has_permission("EGID Payment Release", "read", user=self.owner))

    def test_only_the_scheduler_works_in_the_name_of_the_owner(self):
        from types import SimpleNamespace

        for meta, user, wanted in (({}, "Administrator", True), ({"egid_origin": "Administrator"}, "Administrator", False), ({"egid_origin": self.other}, "Administrator", False), ({}, self.other, False)):
            job = SimpleNamespace(meta=meta, created_at=None)
            with self.subTest(meta=meta, user=user), patch("rq.get_current_job", return_value=job), patch.object(frappe.local, "job", frappe._dict(user=user), create=True), patch.object(owner_identity, "live", return_value=True):
                frappe.set_user(user)
                owner_identity.forget()
                self.assertEqual(owner_identity.OWNER in frappe.get_roles(self.owner), wanted)

    def test_each_line_of_the_account_is_guarded_by_itself(self):
        """An account is saved as a whole, and the guard of the account answers first. A line that is written without its account meets only the guard on the line."""
        profile = lambda *roles: frappe.get_doc({"doctype": "Role Profile", "role_profile": "T " + frappe.generate_hash(length=8), "roles": [{"role": role} for role in roles]}).insert(ignore_permissions=True)
        mine, other = profile(owner_identity.OWNER), profile("Employee")
        line = lambda table, field, **values: frappe.get_doc({"doctype": table, "parent": self.owner, "parenttype": "User", "parentfield": field, **values})
        held, login = line("User Role Profile", "role_profiles", role_profile=mine.name), line("User Social Login", "social_logins", provider="google", userid="x")
        held.db_insert()
        login.db_insert()
        self.in_a_request()
        reload = lambda doc: frappe.get_doc(doc.doctype, doc.name)
        ways = {
            "a role that excludes it, written": lambda: line("Has Role", "roles", role="EGID Client").insert(ignore_permissions=True),
            "the role, turned into another one": lambda: frappe.get_doc("Has Role", {"parent": self.owner, "role": owner_identity.OWNER}).update({"role": "Employee"}).save(ignore_permissions=True),
            "the role, deleted": lambda: frappe.get_doc("Has Role", {"parent": self.owner, "role": owner_identity.OWNER}).delete(ignore_permissions=True),
            "the profile, turned into another one": lambda: reload(held).update({"role_profile": other.name}).save(ignore_permissions=True),
            "the profile, deleted beside another one": lambda: (line("User Role Profile", "role_profiles", role_profile=other.name).db_insert(), reload(held).delete(ignore_permissions=True)),
            "a sign-in service, written": lambda: line("User Social Login", "social_logins", provider="github", userid="y").insert(ignore_permissions=True),
            "a sign-in service, turned into another one": lambda: reload(login).update({"userid": "z"}).save(ignore_permissions=True),
            "a sign-in service, deleted": lambda: reload(login).delete(ignore_permissions=True),
            "the role, taken out of the profile": lambda: reload(mine).set("roles", [{"role": "Employee"}]) or frappe.get_doc("Role Profile", mine.name).update({"roles": [{"role": "Employee"}]}).save(ignore_permissions=True),
        }
        for label, way in ways.items():
            frappe.db.savepoint("line")
            with self.subTest(label), self.assertRaises(frappe.PermissionError) as refused:
                way()
            self.assertIn("owner", str(refused.exception).lower())
            frappe.db.rollback(save_point="line")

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

    def test_a_confirmation_ends_although_the_file_cannot_be_written(self):
        """A full disk behind the commit. What the step ended has ended all the same, also when the old row is put back afterwards with its status."""
        seat = self.seat()
        frappe.db.after_commit.run()  # what the preparation left
        with patch.object(owner_identity, "_keep", side_effect=OSError(28, "No space left on device")) as tried, patch.object(owner_identity.time, "sleep"), patch.object(frappe.db, "commit"):
            owner_identity.ended(self.owner)
            self.assertTrue(owner_identity.bound(self.seat()))  # the step is not stored yet
            frappe.db.after_commit.run()
        self.assertEqual(tried.call_count, 3)
        self.assertFalse(owner_identity.bound(self.seat()))
        self.assertTrue(frappe.db.exists("EGID Governance Log", {"record_type": money_seats.SEAT, "record_name": seat.name, "changes": ["like", "%could not be written%"]}))
        frappe.db.set_value(money_seats.SEAT, seat.name, "status", "Confirmed", update_modified=False)
        self.assertFalse(owner_identity.bound(self.seat()))
        seated(self.owner)  # and a new one counts
        self.assertTrue(owner_identity.bound(self.seat()))

    def _kept_with(self, folder=None):
        """What is asked of the disk while the file is written, in order. `folder`: the number of the error with which the folder answers."""
        steps, whole = [], {name: getattr(os, name) for name in ("fsync", "replace")}

        def fsync(number):
            kind = "folder" if stat.S_ISDIR(os.fstat(number).st_mode) else "file"
            steps.append(kind)
            if kind == "folder" and folder:
                raise OSError(folder, os.strerror(folder))
            whole["fsync"](number)

        def replace(one, other):
            steps.append("name")
            whole["replace"](one, other)

        with patch.object(owner_identity.os, "fsync", fsync), patch.object(owner_identity.os, "replace", replace):
            owner_identity._keep(lambda data: data["generations"].update({"somebody@egid.test": 7}))
        return steps

    def test_the_name_of_the_file_is_stored_too_and_last(self):
        self.assertEqual(self._kept_with(), ["file", "name", "folder"])
        self.assertEqual(owner_identity._read()["generations"]["somebody@egid.test"], 7)

    def test_a_disk_that_fails_is_no_success_and_one_that_cannot_store_a_folder_is(self):
        for number in (errno.EIO, errno.ENOSPC, errno.EROFS):
            with self.assertRaises(OSError):
                self._kept_with(number)
        for number in (errno.EINVAL, errno.ENOTSUP):
            self.assertEqual(self._kept_with(number), ["file", "name", "folder"])

    def test_with_an_owner_the_password_is_not_switched_off_whatever_the_site_allows_already(self):
        """A new site allows links by e-mail from its first day. So this field has to stop the step by itself."""
        from egid_core import site_code

        frappe.set_user("Administrator")
        frappe.db.set_single_value("System Settings", "login_with_email_link", 1)
        doc = frappe.get_doc("System Settings")
        doc.load_doc_before_save()
        doc.disable_user_pass_login = 1
        with patch.object(site_code, "_live", return_value=True), patch("egid_core.refusals.record") as kept:
            self.assertRaisesRegex(frappe.PermissionError, "weaken how the owner signs in", site_code.sign_in_kept, doc)
        self.assertEqual([call.args[0] for call in kept.call_args_list], ["sign_in_kept"])

    def test_the_password_stays_the_way_in_also_before_there_is_an_owner(self):
        """With an owner `sign_in_kept` answers first. On a site that has none yet, this older rule is the only one."""
        from egid_core import site_code

        doc = frappe.get_doc("System Settings")
        doc.load_doc_before_save()
        doc.disable_user_pass_login = 1
        with patch.object(site_code, "_live", return_value=True), patch.object(owner_identity, "anchor", return_value={"owner": None, "generations": {}}), patch("egid_core.refusals.record") as kept:
            site_code.sign_in_kept(doc)
            self.assertRaisesRegex(frappe.PermissionError, "signing in with their password", site_code.site_code, doc)
        self.assertEqual([call.args[0] for call in kept.call_args_list], ["site_code"])

    def test_a_true_confirmation_of_an_owner_counts_only_for_the_owner_of_the_file(self):
        """Signed, of the right generation, and still not the owner: two could otherwise hold one each."""
        seat = self.seat()
        with patch.object(owner_identity, "anchor", return_value={**owner_identity.anchor(), "owner": self.other}):
            self.assertFalse(owner_identity.bound(seat))
        self.assertTrue(owner_identity.bound(seat))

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

    def test_a_damaged_recovery_record_is_named_and_stops_no_recovery(self):
        """Read from the real table. The next record begins the chain again, and only the damaged one is named."""
        from egid_core import owner_recovery as recovery

        for damage in ('{"owner_recovery": {"step": "restore"}}', '{"owner_recovery": {"integrity": "x"}}', '{"owner_recovery": {"integrity": {"seal": 7}}}', '{"owner_recovery": {"integrity": {"after": null, "seal": "\u00e9"}}}',
                       '{"owner_recovery": ["x"]}', '{"owner_recovery"', '{"other": "\"owner_recovery\""}'):
            with self.subTest(damage=damage):
                frappe.db.savepoint("egid_records")
                frappe.db.delete("EGID Governance Log", {"changes": ["like", '%"owner_recovery"%']})  # what older test runs left. It comes back below
                written = []
                for changes in (damage, None):
                    if not changes:
                        entry = {"step": "restore", "reason": "the next one"}
                        entry["integrity"] = recovery.integrity(entry, recovery._last_integrity())
                        changes = json.dumps({"owner_recovery": entry})
                    row = frappe.get_doc({"doctype": "EGID Governance Log", "record_type": "User", "record_name": self.owner, "action": "State changed", "changes": changes})
                    row.name = f"damaged-{len(written)}-{frappe.generate_hash(length=8)}"
                    row.db_insert()
                    written.append(row.name)
                self.assertEqual(recovery.broken_records(), written[:1])
                frappe.db.rollback(save_point="egid_records")
