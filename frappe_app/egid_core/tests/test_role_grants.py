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
            with patch.object(owner_identity, "owner", return_value=owner), patch.object(role_grants, "live", return_value=True):
                role_grants.daily()
            self.assertEqual(sorted(frappe.get_all(role_grants.GRANT, {"account": name}, pluck="status")), left)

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
