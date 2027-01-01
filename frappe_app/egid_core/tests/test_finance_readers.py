import frappe
import frappe.core.doctype.file.file as file_module
import frappe.core.doctype.role.role as role_module
import frappe.utils.user
from frappe.desk import query_report
from frappe.model.db_query import DatabaseQuery
from frappe.tests import IntegrationTestCase
from frappe.utils.password import update_password
from unittest.mock import patch

from egid_core import finance_readers, money_seats, owner_identity, role_grants
from egid_core.security import INTERNAL_ACTOR_ROLES, UNCONFIRMED_AUDITOR, UNCONFIRMED_FINANCE, has_conflicted_egid_roles
from egid_core.tests.owners import approved, keep_file, seated


class TestFinanceReaders(IntegrationTestCase):
    """The rule itself. Every door over HTTP is in finance_reader_acceptance."""

    def setUp(self):
        frappe.set_user("Administrator")
        allowed = patch.dict(frappe.local.conf, throttle_user_limit=100000)  # more people than Frappe lets one make in an hour
        allowed.start()
        self.addCleanup(allowed.stop)
        keep_file(self)
        self.people = {role: self._user(role) for role in finance_readers.SEATED}
        self.addCleanup(frappe.set_user, "Administrator")

    def _user(self, *roles):
        name = frappe.get_doc({"doctype": "User", "email": f"reads-{frappe.generate_hash(length=8)}@egid.test", "first_name": "Demo", "send_welcome_email": 0, "roles": [{"role": role} for role in roles]}).insert(ignore_permissions=True).name
        update_password(name, "Seat-" + frappe.generate_hash(length=12))
        approved(name)
        return name

    def in_a_request(self, by_password=True):
        """What a request sees, without one."""
        for name, value in (("live", True), ("by_password", by_password)):
            change = patch.object(owner_identity, name, return_value=value)
            change.start()
            self.addCleanup(change.stop)
        owner_identity.forget()

    def roles_as(self, account):
        frappe.set_user(account)
        owner_identity.forget()
        return set(frappe.get_roles())

    def test_a_role_about_money_counts_only_with_a_seat(self):
        self.in_a_request()
        for role, account in self.people.items():
            with self.subTest(role=role):
                self.assertNotIn(role, self.roles_as(account))
                frappe.set_user("Administrator")
                seated(account)
                self.assertIn(role, self.roles_as(account))
                frappe.set_user("Administrator")
                money_seats.store(account, "Awaiting Owner")
                self.assertNotIn(role, self.roles_as(account))

    def test_a_long_job_notices_that_the_seat_ended(self):
        """Nobody calls forget() here, only the time passes."""
        account = self.people[finance_readers.FINANCE]
        seated(account)
        owner_identity.forget()
        self.assertTrue(finance_readers.seated(account))
        now = finance_readers.time.monotonic()
        with patch.object(money_seats, "confirmed", return_value=False):  # as another connection has stored it
            self.assertTrue(finance_readers.seated(account))
            with patch.object(finance_readers.time, "monotonic", return_value=now + 6):
                self.assertFalse(finance_readers.seated(account))

    def test_the_account_of_the_site_is_open_only_before_the_setup(self):
        """A new site has a file without an owner, and somebody has to set it up in the browser. Nothing else opens it."""
        new = {"owner": None, "generations": {}}
        for label, anchor, setup, holder, shut in (("a new site", new, False, None, False), ("set up", new, True, None, True), ("somebody has the role of the owner", new, False, "x", True),
                                                   ("an owner", {**new, "owner": "x"}, False, None, True), ("somebody was confirmed", {**new, "generations": {"x": 1}}, False, None, True),
                                                   ("the file is lost", {**new, "generations": None}, True, None, True)):
            with self.subTest(label), patch.object(owner_identity, "anchor", return_value=anchor), patch.object(frappe, "is_setup_complete", return_value=setup), patch.object(frappe.db, "exists", return_value=holder):
                self.assertEqual(owner_identity.administrator_is_shut(), shut)

    def test_the_first_person_of_a_new_site_administers_it(self):
        """The step of Frappe's own wizard, as it runs in the browser. It gives no role of EGID and none about money, and the site can be set up."""
        from frappe.desk.page.setup_wizard.setup_wizard import create_or_update_user

        email = f"first-{frappe.generate_hash(length=8)}@egid.test"
        with patch.object(owner_identity, "live", return_value=True):  # as in a request
            create_or_update_user(frappe._dict(email=email, full_name="Synthetic First", password="Demo-" + frappe.generate_hash(length=20)))
        roles = set(frappe.get_all("Has Role", {"parent": email, "parenttype": "User"}, pluck="role"))
        self.assertIn("System Manager", roles)
        self.assertEqual({role for role in roles if role_grants.sensitive(role)}, {"System Manager"})
        self.assertEqual({role for role in roles if role.startswith("EGID") or role in finance_readers.SEATED}, set())

    def test_a_file_in_a_field_of_a_record_about_money_does_not_become_public(self):
        """Also where the list of files does not know the record, as for a row of a table."""
        from egid_core import money_files

        file = frappe.get_doc({"doctype": "File", "file_name": f"f{frappe.generate_hash(length=8)}.txt", "content": frappe.generate_hash(length=20), "is_private": 1}).insert(ignore_permissions=True)
        file.is_private = 0
        money_files.papers_kept(file)  # nothing rests on it yet
        frappe.get_doc({"doctype": "EGID Industrial Asset", "name": frappe.generate_hash(length=10), "asset_title": "Demo", "asset_type": "Factory", "cad_source_file": file.file_url}).db_insert()
        with self.assertRaisesRegex(frappe.PermissionError, "about money are private"):
            money_files.papers_kept(file)

    def test_menus_are_made_anew_when_the_same_person_comes_with_or_without_a_seat(self):
        """Asked before every request, because Frappe keeps them for the person and not for the session."""
        account = self.people[finance_readers.FINANCE]
        self.addCleanup(frappe.cache.delete_value, f"egid:reads:{account}")
        frappe.set_user(account)
        request = frappe._dict(path="/api/method/ping")
        with patch.object(frappe.local, "request", request, create=True), patch.object(frappe.local, "form_dict", frappe._dict()), patch.object(frappe, "clear_cache") as cleared:
            for reads, times in ((False, 1), (False, 1), (True, 2), (True, 2), (False, 3)):
                with patch.object(finance_readers, "confirmed_reader", return_value=reads):
                    finance_readers.guard_calls()
                self.assertEqual(cleared.call_count, times)

    def test_our_own_rule_for_a_stored_report(self):
        """Frappe and the site have rules of their own before this one, so it is asked by itself."""
        account = self.people[finance_readers.FINANCE]
        report = frappe._dict(doctype="Prepared Report", name="x", owner=account, report_name="General Ledger")
        self.addCleanup(frappe.db.rollback)
        frappe.get_doc({"doctype": "Prepared Report", "name": frappe.generate_hash(length=10), "report_name": "General Ledger", "owner": account}).db_insert()
        frappe.db.set_value("Prepared Report", {"report_name": "General Ledger", "owner": "Administrator"}, "owner", account)
        self.assertTrue(frappe.db.exists("Prepared Report", {"owner": account}))
        for opens in (True, False):
            with self.subTest(opens=opens), patch.object(finance_readers, "report_opens", return_value=opens):
                self.assertEqual(finance_readers.stored_report_has_permission(report, "read", account), opens)
                self.assertFalse(finance_readers.stored_report_has_permission(report, "read", self.people["Auditor"]))
                self.assertEqual("General Ledger" in finance_readers.stored_report_query(account), opens)
                self.assertEqual(finance_readers.stored_report_query(self.people["Auditor"]), "1=0")

    def test_a_session_without_the_password_reads_nothing(self):
        for account in self.people.values():
            seated(account)
        self.in_a_request(by_password=False)
        for role, account in self.people.items():
            with self.subTest(role=role):
                self.assertNotIn(role, self.roles_as(account))

    def test_the_name_of_a_confirmed_person_alone_brings_nothing(self):
        account = self.people[finance_readers.FINANCE]
        seated(account)
        self.in_a_request()
        for person in ("Administrator", self._user("System Manager"), "Guest"):
            frappe.set_user(person)
            owner_identity.forget()
            with self.subTest(person=person):
                self.assertNotIn(finance_readers.FINANCE, frappe.get_roles(account))
                self.assertFalse(frappe.has_permission("GL Entry", "read", user=account))

    def test_the_other_names_give_nothing_and_still_exclude(self):
        for name, role in ((UNCONFIRMED_FINANCE, "EGID Verification Officer"), (UNCONFIRMED_AUDITOR, "EGID Client")):
            self.assertIn(name, INTERNAL_ACTOR_ROLES)
            self.assertTrue(has_conflicted_egid_roles({name, role}))
            self.assertFalse(frappe.db.exists("Role", name))
            for table in ("DocPerm", "Custom DocPerm", "Has Role"):
                self.assertFalse(frappe.db.exists(table, {"role": name}))

    def test_the_shared_list_of_roles_is_never_changed(self):
        roles = ["Desk User", finance_readers.FINANCE]
        frappe.set_user(self.people[finance_readers.FINANCE])
        owner_identity.forget()
        self.assertEqual(finance_readers.without_a_seat(roles, frappe.session.user), ["Desk User", UNCONFIRMED_FINANCE])
        self.assertEqual(roles, ["Desk User", finance_readers.FINANCE])

    def test_any_error_means_no(self):
        account = self.people[finance_readers.FINANCE]
        seated(account)
        self.in_a_request()
        frappe.set_user(account)
        with patch("egid_core.money_seats.confirmed", side_effect=RuntimeError):
            owner_identity.forget()
            self.assertNotIn(finance_readers.FINANCE, frappe.get_roles())
        with patch.object(owner_identity, "by_password", side_effect=RuntimeError):
            owner_identity.forget()
            self.assertNotIn(finance_readers.FINANCE, frappe.get_roles())

    def test_searches_by_role_find_only_confirmed_people(self):
        """Notifications and mails of Frappe look into the table of roles themselves."""
        role = finance_readers.FINANCE
        inside, outside = self.people[role], self._user(role)
        seated(inside)
        self.in_a_request()
        for found in (frappe.utils.user.get_users_with_role(role), role_module.get_users(role), role_module.get_info_based_on_role(role, "email", ignore_permissions=True)):
            self.assertIn(inside, found)
            self.assertNotIn(outside, found)
        from egid_core.notices import _staff

        frappe.set_user(self._user("EGID Project Manager"))  # whoever does something that finance is told about
        self.assertIn(inside, _staff(role))
        self.assertNotIn(outside, _staff(role))

    def test_a_private_file_opens_only_as_long_as_what_it_belongs_to(self):
        """Frappe gives a file to whoever made it, for good."""
        account = self.people[finance_readers.FINANCE]
        seated(account)
        made = lambda kind, name: frappe._dict(name="x", owner=account, is_private=1, attached_to_doctype=kind, attached_to_name=name)
        about, other = made("Report", "GL Entry"), made(None, None)
        self.in_a_request()
        frappe.set_user(account)
        opens = lambda doc: bool(file_module.has_permission(doc, "read", account))
        self.assertEqual((opens(about), opens(other)), (True, True))
        frappe.set_user("Administrator")
        money_seats.store(account, "Awaiting Owner")
        frappe.set_user(account)
        frappe.local.role_permissions = {}
        self.assertEqual((opens(about), opens(other)), (False, True))

    def test_no_stored_report_is_an_empty_list_and_no_error(self):
        """Frappe asks for `in ()` when no report opens for somebody."""
        import frappe.core.doctype.prepared_report.prepared_report as stored

        with patch("frappe.utils.user.UserPermissions.get_all_reports", return_value={}):
            condition = stored.get_permission_query_condition(self._user("Prepared Report User"))
            self.assertNotIn("in ()", condition)
            self.assertEqual(frappe.db.sql(f"select name from `tabPrepared Report` where {condition}"), ())
        with patch("frappe.utils.user.UserPermissions.get_all_reports", return_value={"General Ledger": {}}):
            self.assertIn("General Ledger", stored.get_permission_query_condition(self._user("Prepared Report User")))
        self.assertIsNone(stored.get_permission_query_condition("Administrator"))

    def test_a_second_record_for_the_same_file_opens_nothing(self):
        account = self.people[finance_readers.FINANCE]
        seated(account)
        first = frappe.get_doc({"doctype": "File", "file_name": f"x{frappe.generate_hash(length=6)}.csv", "content": "Synthetic " + frappe.generate_hash(), "is_private": 1}).insert(ignore_permissions=True)
        frappe.db.set_value("File", first.name, {"owner": account, "attached_to_doctype": "Report", "attached_to_name": "GL Entry"})
        second = frappe._dict(name="y", owner=account, is_private=1, file_url=first.file_url)
        self.in_a_request()
        frappe.set_user(account)
        self.assertTrue(file_module.has_permission(second, "read", account))
        frappe.set_user("Administrator")
        money_seats.store(account, "Awaiting Owner")
        frappe.set_user(account)
        frappe.local.role_permissions = {}
        self.assertFalse(file_module.has_permission(second, "read", account))
        for url in (frappe.utils.get_url(first.file_url), "HTTPS://other.test" + first.file_url, first.file_url.replace("/files/", "//files/"), first.file_url.replace("private", "%70rivate"),
                    first.file_url.replace("/files/", "/files/./"), "/files/../.." + first.file_url, "http://other.test/files/x/../../" + first.file_url.lstrip("/")):
            for private in (1, 0):
                with self.subTest(url=url, private=private):
                    self.assertFalse(file_module.has_permission(frappe._dict(second, file_url=url, is_private=private), "read", account))
        name = first.file_url.rpartition("/")[2]
        for bare in ({"file_url": None, "file_name": name}, {"file_url": "", "file_name": name}, {"file_url": name, "file_name": "x"}):
            with self.subTest(bare=bare):
                self.assertFalse(file_module.has_permission(frappe._dict(second, **bare), "read", account))
        for odd in ("a%41.csv", "a#b.csv", "a?b.csv", "a b.csv", "ملف.csv", "a\\b.csv"):
            frappe.set_user("Administrator")
            frappe.db.set_value("File", first.name, "file_url", "/private/files/" + odd)
            frappe.set_user(account)
            with self.subTest(odd=odd):
                self.assertFalse(file_module.has_permission(frappe._dict(second, file_url="/private/files/" + odd), "read", account))
                self.assertTrue(file_module.has_permission(frappe._dict(second, file_url="/private/files/other" + frappe.generate_hash(length=5) + odd[-4:]), "read", account))
        self.assertTrue(file_module.has_permission(frappe._dict(second, file_url="/files/logo.png", is_private=0), "read", account))

    def test_a_paper_of_money_whose_record_is_gone_stays_shut(self):
        account = self.people[finance_readers.FINANCE]
        self.in_a_request()
        frappe.set_user(account)
        for kind in ("Journal Entry", "Sales Order", "Bank Statement Import Log", "Prepared Report"):
            with self.subTest(kind):
                self.assertFalse(file_module.has_permission(frappe._dict(name="x", owner=account, is_private=1, attached_to_doctype=kind, attached_to_name="gone"), "read", account))

    def test_every_kind_of_the_accounting_module_has_an_answer(self):
        """A new version of ERPNext may bring a new one. Then this fails until somebody decides."""
        hooks = frappe.get_hooks("permission_query_conditions"), frappe.get_hooks("has_permission")
        kinds = set(frappe.get_all("DocType", {"module": "Accounts", "istable": 0, "custom": 0}, pluck="name"))
        self.assertGreater(len(kinds), 70)
        self.assertEqual(sorted(kind for kind in kinds if kind not in finance_readers.OPEN and not all(kind in asked for asked in hooks)), [])
        self.assertFalse(set(finance_readers.OPEN) & set(finance_readers.BANKS))
        self.in_a_request()
        frappe.set_user(self._user("System Manager", "Sales Manager", "Purchase Manager"))
        owner_identity.forget()
        self.assertEqual([kind for kind in finance_readers.BANKS if frappe.has_permission(kind, "read", doc=frappe.new_doc(kind))], [])
        self.assertEqual([kind for kind in finance_readers.BANKS if "1=0" not in (DatabaseQuery(kind).get_permission_query_conditions() or "")], [])

    def test_a_question_about_a_whole_kind_gets_the_same_answer(self):
        """ERPNext asks it before it adds up the invoices of a customer or a supplier."""
        from erpnext.accounts.party import get_dashboard_info

        account = self._user("Accounts User", "Purchase User", "Sales User")
        kinds = ("Sales Invoice", "Purchase Invoice", "Payment Entry", "GL Entry", "Bank Account")
        for kind in ("Purchase Invoice", "Sales Invoice"):
            frappe.get_doc({"doctype": "Custom DocPerm", "parent": kind, "role": "Purchase User", "permlevel": 0, **dict.fromkeys(("read", "select", "report", "export", "print", "email"), 1)}).db_insert()
        frappe.clear_cache()
        self.addCleanup(frappe.clear_cache)
        self.addCleanup(frappe.db.rollback)
        self.in_a_request()
        frappe.set_user(account)
        owner_identity.forget()
        self.assertEqual([kind for kind in kinds if frappe.has_permission(kind, "read")], [])
        self.assertIsNone(get_dashboard_info("Supplier", "Synthetic"))
        self.assertIsNone(get_dashboard_info("Customer", "Synthetic"))
        self.assertEqual([(kind, step) for kind in kinds for step in ("read", "report", "export", "print", "email") if frappe.has_permission(kind, step)], [])
        self.assertEqual(frappe.get_list("Purchase Invoice"), [])  # a list stays an empty list, also when the site gave the role this right
        for report in ("Accounts Payable", "Purchase Register", "Accounts Receivable", "Sales Register"):
            with self.subTest(report), self.assertRaises(frappe.PermissionError):
                query_report.run(report, {"company": "Synthetic"})
        self.assertTrue(frappe.has_permission("Item", "read"))
        frappe.set_user("Administrator")
        seated(account)
        frappe.set_user(account)
        owner_identity.forget()
        self.assertEqual([kind for kind in kinds if not frappe.has_permission(kind, "read")], [])

    def test_work_is_given_to_a_confirmed_person_of_finance(self):
        """Whoever plans a project sees what the other person is. That lends the planner nothing."""
        from egid_core.security import validate_project_assignee

        account = self.people[finance_readers.FINANCE]
        seated(account)
        self.in_a_request()
        frappe.set_user(self._user("EGID Project Manager"))
        owner_identity.forget()
        self.assertEqual(validate_project_assignee(account, {"EGID Finance Officer"}), account)
        self.assertNotIn(finance_readers.FINANCE, frappe.get_roles(account))
        frappe.set_user("Administrator")
        money_seats.store(account, "Awaiting Owner")
        frappe.set_user(self._user("EGID Project Manager"))
        owner_identity.forget()
        with self.assertRaises(frappe.PermissionError):
            validate_project_assignee(account, {"EGID Finance Officer"})

    def test_a_second_role_does_not_help_whoever_has_no_seat(self):
        from egid_core.permissions import _has_separated_compliance_role
        from egid_core.security import restrict_file_upload

        self.assertTrue(_has_separated_compliance_role({"EGID Project Manager"}))
        for role in (UNCONFIRMED_FINANCE, UNCONFIRMED_AUDITOR):
            self.assertFalse(_has_separated_compliance_role({"EGID Project Manager", role}))
        self.in_a_request()
        frappe.set_user(self.people["EGID Read Only Auditor"])
        owner_identity.forget()
        with self.assertRaises(frappe.PermissionError):
            restrict_file_upload(frappe._dict())

    def test_a_function_counts_and_not_the_name_that_was_used(self):
        self.assertTrue(finance_readers.about_money("erpnext.accounts.utils.get_account_balances_coa"))
        self.assertTrue(finance_readers.about_money("erpnext.setup.doctype.email_digest.email_digest.get_balance_on"))
        self.assertTrue(finance_readers.about_money("Bank Account/get_closing_balance_as_per_statement"))
        self.assertTrue(finance_readers.about_money("Payment Entry/get_party_details"), "the same name as a harmless one, and it answers with a balance")
        self.assertTrue(finance_readers.about_money("erpnext.selling.doctype.customer.customer.send_emails"))
        self.assertTrue(finance_readers.about_money("Customer/send_emails"))
        self.assertTrue(finance_readers.about_money("Bank Account/no_such_function"))
        self.assertFalse(finance_readers.about_money("ToDo/no_such_function"))
        self.assertTrue(finance_readers.about_money("erpnext.accounts.no_such_function"))
        for name in ("frappe.client.get_list", "egid_core.api.v1.bootstrap.get_context", "login", "erpnext.accounts.doctype.accounting_dimension.accounting_dimension.get_dimensions",
                     "erpnext.accounts.doctype.accounting_dimension.accounting_dimension.get_dimensions_for_user", "erpnext.accounts.party.get_party_details", "erpnext.accounts.utils.get_fiscal_year"):
            self.assertFalse(finance_readers.about_money(name), name)

    def test_nobody_is_confirmed_by_the_version_itself(self):
        """The seats are asked for and confirmed one by one, by the owner."""
        before = frappe.db.count(money_seats.SEAT, {"status": "Confirmed"})
        owner_identity.report_candidates()
        self.assertEqual(frappe.db.count(money_seats.SEAT, {"status": "Confirmed"}), before)
        for account in self.people.values():
            self.assertFalse(money_seats.confirmed(account))
