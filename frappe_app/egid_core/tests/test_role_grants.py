"""What a sensitive role is worth, asked in the way a request asks. Each way in is tried over HTTP in role_grant_acceptance."""
import json
import os
from contextlib import contextmanager
from pathlib import Path
from tempfile import mkdtemp
from types import SimpleNamespace
from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase

from egid_core import account_sessions, owner_identity, owner_recovery, report_mail, role_grants  # noqa: F401 (account_sessions puts ours in place)
from egid_core.finance_readers import SEATED
from egid_core.tests.owners import approved, keep_file

ADMIN, SALES, OFFICER = "System Manager", "Sales Manager", "EGID Verification Officer"
READ = {  # what each role of Frappe, ERPNext and CRM is, as the list for the owner says. A role that is not here is sensitive
    "sensitive": {ADMIN, "Script Manager", "Website Manager", "Workspace Manager", "Dashboard Manager", "Report Manager", "Flow User", "Translator", "EGID Project Manager", OFFICER, "EGID Brokerage Officer",
                  "EGID AI Operations Manager", "EGID AI Agent Supervisor", SALES, "Sales Master Manager", "Sales User", "Purchase Manager", "Purchase Master Manager", "Purchase User", "HR Manager", "HR User",
                  "Stock Manager", "Stock User", "Item Manager", "Quality Manager", "Manufacturing Manager", "Manufacturing User", "Projects Manager", "Projects User", "Maintenance Manager", "Maintenance User", "Delivery Manager", "Delivery User",
                  *(OPENS := {"Newsletter Manager": "Email Group Member", "Support Team": "Issue", "Inbox User": "Email Account", "Prepared Report User": "Prepared Report", "Fleet Manager": "Driver", "Marketing Manager": "UTM Campaign"})},
    "ordinary": role_grants.ORDINARY, "by a seat": set(SEATED), "the owner": {owner_identity.OWNER}}


@contextmanager
def asked():
    """As in a request. Outside of one, whoever works in the console is not asked."""
    with patch.object(owner_identity, "live", return_value=True), patch.object(role_grants, "live", return_value=True):
        role_grants.forget(frappe.session.user)
        yield


class TestRoleGrants(IntegrationTestCase):
    def setUp(self):
        keep_file(self)
        frappe.set_user("Administrator")
        allowed = patch.dict(frappe.local.conf, throttle_user_limit=100000)  # more people than Frappe lets one make in an hour
        allowed.start()
        self.addCleanup(allowed.stop)

    def person(self, *roles, grant=()):
        name = frappe.get_doc({"doctype": "User", "email": f"role-{frappe.generate_hash(length=8)}@egid.test", "first_name": "Synthetic", "send_welcome_email": 0, "roles": [{"role": role} for role in roles]}).insert(ignore_permissions=True).name
        if grant:
            approved(name, *grant)
        frappe.db.set_value("User", name, "creation", frappe.utils.add_days(frappe.utils.now_datetime(), -2), update_modified=False)  # they stay, and do not count for the hour of the tests after this one
        frappe.db.commit()  # nosemgrep: the file of the owner and the table have to say the same
        return name

    def test_each_role_was_read(self):
        self.assertTrue(all(map(role_grants.sensitive, READ["sensitive"])))
        self.assertFalse([role for kind in ("ordinary", "by a seat", "the owner") for role in READ[kind] if role_grants.sensitive(role)])
        known, shipped = set().union(*READ.values()), set(frappe.get_all("Role", {"is_custom": 0}, pluck="name"))
        self.assertTrue(role_grants.sensitive("A role from tomorrow"))
        self.assertFalse([role for role in shipped - known if not role_grants.sensitive(role)])

    def test_roles_that_open_letters_people_and_reports(self):
        """The owner counts these among the sensitive ones."""
        for role, kind in OPENS.items():
            with self.subTest(role=role):
                waits, works = self.person(role), self.person(role, grant=[role])
                with asked():
                    self.assertEqual([frappe.permissions.get_role_permissions(frappe.get_meta(kind), user=name).get("read") or 0 for name in (waits, works)], [0, 1])

    def test_the_two_places(self):
        name = self.person(ADMIN, SALES, "Knowledge Base Editor", grant=[SALES])
        with asked():
            roles = set(frappe.get_roles(name))
            self.assertEqual({SALES, "Knowledge Base Editor", ADMIN + " Unconfirmed"} - roles, set())
            self.assertNotIn(ADMIN, roles)
            self.assertEqual(role_grants.came_through(name), set())
            self.assertFalse(frappe.has_permission("Error Log", user=name))
            with patch.object(frappe, "get_roles", return_value=[ADMIN, SALES]):
                role_grants.forget(name)
                self.assertEqual(role_grants.came_through(name), {ADMIN})
                self.assertFalse(frappe.has_permission("Newsletter", user=name))  # the third question, about each right
                frappe.set_user(name)
                self.assertRaises(frappe.PermissionError, role_grants.guard_step)
                self.assertRaises(frappe.PermissionError, role_grants.guard_job, method="any", kwargs={})
            frappe.set_user("Administrator")

    def test_a_missing_file_approves_nobody(self):
        name = self.person(SALES, grant=[SALES])
        self.assertEqual(role_grants.approved_now(name), {SALES})
        with patch.object(owner_identity, "anchor", return_value={"owner": None, "generations": None}):
            self.assertEqual(role_grants.approved_now(name), set())

    def test_mail_for_administrators(self):
        from frappe.utils.user import get_system_managers

        yes, no = self.person(ADMIN, grant=[ADMIN]), self.person(ADMIN)
        for how in ({"only_name": True}, {"only_email": True}, {}):
            found = " ".join(get_system_managers(**how))
            self.assertIn(yes, found)
            self.assertNotIn(no, found)

    def test_mail_about_stock(self):
        from erpnext.stock import reorder_item

        yes, no = self.person("Stock Manager", grant=["Stock Manager"]), self.person("Stock Manager")
        with patch.object(reorder_item, "get_comapny_wise_users", return_value=[yes, no]):  # a new site has no company yet
            found = reorder_item.get_email_list("Synthetic")
        self.assertIn(yes, found)
        self.assertNotIn(no, found)

    def test_the_limit_of_rates(self):
        """ERPNext stops another rate than in the paper before, except for one role."""
        from erpnext.controllers.accounts_controller import AccountsController

        yes, no = self.person(SALES, grant=[SALES]), self.person(SALES)
        line = frappe._dict(idx=1, rate=50, ref="ROW", parenttype="Sales Order", paper="X", precision=lambda _field: 2)
        paper = SimpleNamespace(doctype="Sales Order", inter_company_invoice_reference="X", get_reference_details=lambda _names, _kind: {"ROW": 100}, get=lambda key, default=None: [line] if key == "items" else default)
        settings = lambda _kind, _name, fields: ("Stop", SALES) if isinstance(fields, list) else SALES
        with asked(), patch.object(frappe, "get_cached_value", side_effect=settings):
            frappe.set_user(yes)
            AccountsController.validate_line_items(paper, "Purchase Order", "paper", "ref")
            frappe.set_user(no)
            self.assertRaises(frappe.ValidationError, AccountsController.validate_line_items, paper, "Purchase Order", "paper", "ref")
            self.assertEqual(frappe.session.user, no)
        frappe.set_user("Administrator")

    def test_who_signs_for_a_recovery_and_gets_reports(self):
        yes, no = self.person(ADMIN, grant=[ADMIN]), self.person(ADMIN)
        self.assertEqual([bool(owner_recovery._administrator(name)) for name in (yes, no)], [True, False])
        with patch.object(frappe, "get_all", return_value=[]):  # nobody was ever approved
            for owner, answer in ((None, True), (yes, False)):
                with patch.object(owner_identity, "owner", return_value=owner):
                    self.assertEqual(bool(owner_recovery._administrator(no)), answer)
        yes, no = self.person(OFFICER, grant=[OFFICER]), self.person(OFFICER)
        self.assertEqual([report_mail._staff(name) for name in (yes, no)], [True, False])

    def test_a_role_that_waits_still_excludes_others(self):
        from egid_core.security import has_conflicted_egid_roles

        self.assertEqual([has_conflicted_egid_roles({"EGID Project Manager", role}) for role in (OFFICER, OFFICER + " Unconfirmed", "Knowledge Base Editor")], [True, True, False])

    def test_a_role_does_not_take_its_rights_to_another_name(self):
        role = frappe.get_doc({"doctype": "Role", "role_name": "Synthetic " + frappe.generate_hash(length=6)}).insert()
        with patch("egid_core.site_code._live", return_value=True):
            self.assertRaises(frappe.PermissionError, frappe.rename_doc, "Role", role.name, "Knowledge Base Editor", merge=True, force=True)

    def test_what_changed_past_every_page_is_asked_again(self):
        name = self.person(SALES, grant=[SALES])
        frappe.db.set_value("User", name, "api_key", frappe.generate_hash(length=15))
        self.assertEqual(role_grants.approved_now(name), set())
        for owner, left in ((None, ["Confirmed"]), ("owner@egid.test", ["Awaiting Owner", "Stopped"])):
            with patch.object(owner_identity, "owner", return_value=owner), patch.object(role_grants, "live", return_value=True), patch.object(account_sessions, "end_sessions_after_commit") as ends:
                role_grants.daily()
            self.assertEqual(name in [call.args[0] for call in ends.call_args_list], bool(owner))
            self.assertEqual(sorted(frappe.get_all(role_grants.GRANT, {"account": name}, pluck="status")), left)

    def test_what_could_not_be_read_is_no_change(self):
        """The daily look leaves such an account alone and says so. The next account is looked at all the same."""
        broken, changed = self.person(SALES, grant=[SALES]), self.person(SALES, grant=[SALES])
        frappe.db.set_value("User", changed, "api_key", frappe.generate_hash(length=15))
        real = role_grants.fingerprint

        def reads(account):
            if account == broken:
                raise frappe.QueryTimeoutError
            return real(account)
        status = lambda name: sorted(frappe.get_all(role_grants.GRANT, {"account": name}, pluck="status"))
        with patch.object(owner_identity, "owner", return_value="owner@egid.test"), patch.object(role_grants, "live", return_value=True), patch.object(account_sessions, "end_sessions_after_commit") as ends:
            with patch.object(role_grants, "fingerprint", reads), patch.object(frappe, "log_error") as said:
                self.assertEqual([role_grants.standing(name) for name in (broken, changed)], [(role_grants.UNREAD, set()), (role_grants.ENDED, set())])
                role_grants.daily()
            ended = [call.args[0] for call in ends.call_args_list]
            self.assertEqual((broken in ended, changed in ended, status(broken), status(changed)), (False, True, ["Confirmed"], ["Awaiting Owner", "Stopped"]))
            self.assertEqual([call.kwargs["reference_name"] for call in said.call_args_list], [broken])
            self.assertEqual(role_grants.standing(broken), (role_grants.SOUND, {SALES}))  # it can be read again, and the role works again
            role_grants.daily()
            self.assertEqual((status(broken), broken in [call.args[0] for call in ends.call_args_list]), (["Confirmed"], False))
            with patch.object(owner_identity, "anchor", return_value={"owner": "owner@egid.test", "generations": None}), patch.object(frappe, "log_error") as said:
                role_grants.daily()
            self.assertEqual((status(broken), broken in [call.kwargs["reference_name"] for call in said.call_args_list]), (["Confirmed"], True))

    def test_an_own_change_waits_while_the_approvals_cannot_be_read(self):
        """Otherwise the new password would end an approval that is sound, and nobody meant that."""
        from egid_core.api.v1 import money_seats as seats

        name = self.person(SALES, grant=[SALES])
        doc = frappe.get_doc("User", name)
        doc.mobile_no = f"010{int(frappe.generate_hash(length=7), 16) % 10**8:08d}"
        doc._doc_before_save = frappe.get_doc("User", name)
        broken = patch.object(role_grants, "fingerprint", side_effect=frappe.QueryTimeoutError)
        frappe.set_user(name)
        try:
            with asked(), patch.object(role_grants, "_own_hand", return_value=True), patch.object(seats.seats, "signed_in_with_password", return_value=True), patch.object(seats, "_change_password", return_value="/") as set_password:
                with broken:
                    self.assertRaises(frappe.ValidationError, role_grants.roles_asked, doc, "before_validate")
                    self.assertRaises(frappe.ValidationError, seats.update_password, "New-password-1", old_password="old")
                    self.assertFalse(set_password.called)
                role_grants.roles_asked(doc, "before_validate")
                role_grants.roles_asked(doc, "validate")
                seats.update_password("New-password-1", old_password="old")
                self.assertTrue(set_password.called)
        finally:
            frappe.set_user("Administrator")
        self.assertEqual(role_grants.standing(name), (role_grants.SOUND, {SALES}))

    def test_a_new_file_ends_every_approval(self):
        """A file that was lost is made anew and knows nobody. What was signed before does not come back with it."""
        name = self.person(SALES, grant=[SALES])
        os.remove(frappe.get_site_path(owner_identity.FILE))
        owner_identity.forget()
        self.assertEqual(role_grants.approved_now(name), set())
        owner_identity.ensure_file()
        owner_identity.forget()
        self.assertEqual(role_grants.approved_now(name), set())

    def test_a_file_that_cannot_be_written(self):
        """The signature goes instead, so that what ended has ended."""
        name = self.person(SALES, grant=[SALES])
        with patch.object(owner_identity, "_keep", side_effect=OSError):
            owner_identity._raise_surely(role_grants._key(name, SALES), 99)
        self.assertEqual(role_grants.approved_now(name), set())

    def test_everything_about_the_sign_in_is_in_the_seal(self):
        """Written past every page. The approval stops, and comes back when the value does."""
        name = self.person(SALES, grant=[SALES])
        field = lambda column, value: (f"update tabUser set `{column}` = %s where name = %s", (value, name), f"update tabUser set `{column}` = %s where name = %s", (frappe.db.get_value("User", name, column), name))
        secret = lambda kind: ("insert into `__Auth` (doctype, name, fieldname, password, encrypted) values ('User', %s, %s, 'x', 0) on duplicate key update password = 'x'", (name, kind),
                               "delete from `__Auth` where doctype = 'User' and name = %s and fieldname = %s", (name, kind))
        number = f"010{int(frappe.generate_hash(length=7), 16) % 10**8:08d}"
        steps = {
            "email": field("email", "other-" + name), "username": field("username", "u" + number), "mobile_no": field("mobile_no", number), "phone": field("phone", number), "api_key": field("api_key", number),
            "login_after": field("login_after", 5), "login_before": field("login_before", 22), "restrict_ip": field("restrict_ip", "192.0.2.1"), "bypass_restrict_ip_check_if_2fa_enabled": field("bypass_restrict_ip_check_if_2fa_enabled", 1),
            "the password": secret("password"), "api_secret": secret("api_secret"),
            "another door": ("insert into `tabUser Social Login` (name, parent, parenttype, parentfield, provider, userid) values (%s, %s, 'User', 'social_logins', 'google', 'x')", (number, name), "delete from `tabUser Social Login` where name = %s", (number,))}
        self.assertEqual({one for one in owner_identity.SIGN_IN if one not in steps}, {"reset_password_key"})
        for label, (change, values, back, old) in steps.items():
            with self.subTest(label):
                self.assertEqual(role_grants.approved_now(name), {SALES})
                frappe.db.sql(change, values)
                self.assertEqual(role_grants.approved_now(name), set())
                frappe.db.sql(back, old)
                self.assertEqual(role_grants.approved_now(name), {SALES})

    def test_what_is_not_a_change_of_the_sign_in(self):
        """A link that any visitor can ask for, and a field without a value that is stored in another way."""
        name = self.person(SALES, grant=[SALES])
        frappe.db.sql("update tabUser set reset_password_key = 'x' where name = %s", name)
        self.assertEqual(role_grants.approved_now(name), {SALES})
        for value in ("", None):
            for column in ("username", "mobile_no", "phone", "restrict_ip", "api_key"):
                frappe.db.sql(f"update tabUser set `{column}` = %s where name = %s", (None if column == "username" else value, name))  # no two accounts have the same username, also not an empty one
            role_grants.store(name, SALES, "Confirmed", "test", decided_by="test", decided_on=frappe.utils.now_datetime()) if value == "" else None
            self.assertEqual(role_grants.approved_now(name), {SALES})

    def test_the_update_seals_anew_once(self):
        """Approvals of the version before: a sound one goes on. One whose account changed, and one with a wrong signature, wait for the owner. The second time nothing is sealed."""
        with patch.object(role_grants, "fingerprint", role_grants._fingerprint_of_stage_25):
            sound, changed, forged, late = (self.person(SALES, grant=[SALES]) for _ in range(4))
            self.assertEqual(role_grants.approved_now(sound), {SALES})
        frappe.db.set_value("User", changed, "api_key", frappe.generate_hash(length=15))
        frappe.db.sql(f"update `tab{role_grants.GRANT}` set binding = 'x' where account = %s", forged)
        row = frappe.db.sql(f"select * from `tab{role_grants.GRANT}` where account = %s", late, as_dict=True)[0]
        frappe.db.sql(f"update `tab{role_grants.GRANT}` set status = 'Stopped' where account = %s", late)
        frappe.db.commit()
        people = (sound, changed, forged)
        self.assertEqual([role_grants.approved_now(name) for name in people], [set()] * 3)  # the old form counts nowhere
        owner_identity._keep(lambda data: data.pop(role_grants.SEALS, None))
        with patch.object(owner_identity, "owner", return_value="owner@egid.test"), patch.object(role_grants, "live", return_value=True):
            sealed = role_grants.reseal()
            self.assertEqual([(name, SALES) in sealed for name in people], [True, False, False])
            self.assertEqual([role_grants.approved_now(name) for name in people], [{SALES}, set(), set()])
            self.assertEqual([frappe.db.count(role_grants.GRANT, {"account": name, "status": "Awaiting Owner"}) for name in people], [0, 1, 1])
            self.assertTrue(owner_identity.anchor().get(role_grants.SEALS))
            frappe.db.sql(f"update `tab{role_grants.GRANT}` set status = 'Confirmed' where name = %s", row.name)  # sound in the old form, and too late
            self.assertEqual((role_grants.reseal(), role_grants.approved_now(late)), ([], set()))

    def test_the_list_of_the_update_is_made_once(self):
        account = self.person(ADMIN, OFFICER)
        known = {"owner": None, "generations": {}}
        stored = []
        with patch.object(frappe, "is_setup_complete", return_value=True), patch.object(owner_identity, "anchor", return_value=known), patch.object(frappe.db, "count", return_value=0), \
                patch.object(role_grants, "store", side_effect=lambda *values, **more: stored.append(values[:3])), patch.object(role_grants, "_closed", side_effect=lambda: known.update({role_grants.SINCE: "now"})):
            self.assertIn(account, role_grants.begin())
            self.assertEqual([row for row in stored if row[0] == account], [(account, ADMIN, "Confirmed"), (account, OFFICER, "Awaiting Owner")])
            self.assertEqual((role_grants.begin(), len(stored)), ([], len(stored)))

    def test_the_update_keeps_the_owner(self):
        """With the real file, written by the real function: the same owner and the same numbers before and after, and one line more that says the list is closed."""
        account, name, path = self.person(ADMIN), "Owner.Of.Before@egid.test", Path(mkdtemp()) / "identity.json"
        before = {"owner": name, "generations": {name: 7, "someone@egid.test": 3}}
        path.write_text(json.dumps(before))
        place = frappe.get_site_path
        self.addCleanup(owner_identity.forget)
        with patch.object(frappe, "get_site_path", side_effect=lambda *parts: str(path) if parts == (owner_identity.FILE,) else place(*parts)), patch.object(role_grants, "store"), \
                patch.object(frappe.db, "count", return_value=0), patch.object(frappe, "is_setup_complete", return_value=True):
            owner_identity.forget()
            self.assertEqual(owner_identity.owner(), name)
            self.assertIn(account, role_grants.begin())
            owner_identity.forget()
            self.assertEqual(owner_identity.owner(), name)
            after = json.loads(path.read_text())
            self.assertTrue(after.pop(role_grants.SINCE))
            self.assertEqual(after, before)

    def test_a_site_whose_setup_was_never_finished(self):
        """Who administers it goes on all the same. Only a site that nobody administers waits for its first person."""
        account = self.person(ADMIN)
        for stored, people in ((lambda name: {ADMIN} if name == account else set(), [account]), (lambda name: set(), [])):
            known = {"owner": None, "generations": {}}
            with patch.object(frappe, "is_setup_complete", return_value=False), patch.object(owner_identity, "anchor", return_value=known), patch.object(frappe.db, "count", return_value=0), \
                    patch.object(role_grants, "store"), patch.object(owner_identity, "stored_roles", side_effect=stored), patch.object(role_grants, "_closed") as closed:
                self.assertEqual((role_grants.begin(), closed.called), (people, bool(people)))
