"""Every function of Frappe that this application puts its own in the place of. The table for people is docs/security/REPLACED_FUNCTIONS.md

Four things for each: it is the version we read, it still takes the same words, ours really stands in its place wherever the old one was known, and the way in
that we mean goes through ours. What ours then does has a test of its own, named here. A new version of Frappe fails the first check, on purpose: then each is read again.
"""
import gc
import importlib
import inspect
import re
from pathlib import Path

import frappe
import frappe.app
from frappe.tests import IntegrationTestCase
from jinja2.sandbox import SandboxedEnvironment

import egid_core
from egid_core import account_sessions, templates  # noqa: F401 (loading them puts ours in place, as before each request and job)

FRAPPE = "16.63.0"
DB, UNKNOWN = "frappe.database.database:Database.", "<something>"
ANY_QUERY = "query: str | frappe.query_builder.builder.MariaDB | frappe.query_builder.builder.Postgres | frappe.query_builder.builder.SQLite"
# place: (its words, the ways in as "module:function" and the name that is asked for there, the test of what ours does)
REPLACED = {
    DB + "connect": ("(self)", [(DB + "sql", "connect")], "test_database_setting"),
    DB + "sql": (f"(self, {ANY_QUERY}, values: tuple | list | dict | None = {UNKNOWN}, *, as_dict=0, as_list=0, debug=0, ignore_ddl=0, auto_commit=0, update=None, explain=False, run=True, pluck=False, as_iterator=False)",
                 [("frappe.query_builder.utils:execute_query", "sql")], "test_conflicts.test_whoever_swallows_it_still_stores_nothing"),
    DB + "commit": ("(self, *, chain=False)", [("frappe.app:sync_database", "commit")], "test_conflicts.test_whoever_swallows_it_still_stores_nothing"),
    DB + "rollback": ("(self, *, save_point=None, chain=False)", [("frappe.app:sync_database", "rollback")], "test_conflicts.test_everything_of_the_step_is_undone"),
    DB + "run_after_transaction_callbacks": ("(self, callbacks: frappe.utils.CallbackManager)", [(DB + "commit", "run_after_transaction_callbacks")], "test_conflicts.test_what_runs_after_the_commit_does_not_stop_what_waits_behind_it"),
    "frappe.api:handle": ("(request: werkzeug.wrappers.request.Request)", [("frappe.app:application", "handle")], "test_conflicts.test_the_answer_of_a_request"),
    "frappe.handler:handle": ("()", [("frappe.app:application", "handle")], "test_conflicts.test_the_answer_of_a_request"),
    "frappe.website.serve:get_response": ("(path=None, http_status_code=200) -> werkzeug.wrappers.response.Response", [("frappe.app:application", "get_response")], "test_conflicts.test_the_answer_of_a_request"),
    "frappe.utils.background_jobs:execute_job": ("(site, method, event, job_name, kwargs, user=None, is_async=True, retry=0)", [("frappe.utils.background_jobs:enqueue", "frappe.utils.background_jobs.execute_job")], "test_conflicts.test_a_job_about_money_is_not_run_again_by_itself"),
    "frappe.permissions:get_roles": ("(user=None, with_standard=True)", [("frappe:get_roles", "get_roles"), ("frappe.permissions:get_role_permissions", "get_roles")], "test_owner_identity.test_only_the_named_owner_in_a_session_with_the_password_is_one"),
    "frappe.utils.user:get_users_with_role": ("(role: str) -> list[str]", [("frappe.workflow.doctype.workflow_action.workflow_action:get_users_next_action_data", None)], "test_owner_identity.test_searches_by_role_find_only_the_owner"),
    "frappe.core.doctype.role.role:get_users": ("(role)", [("erpnext.stock.doctype.stock_ledger_entry.stock_ledger_entry:StockLedgerEntry.validate_with_last_transaction_posting_time", "get_users")], "test_owner_identity.test_searches_by_role_find_only_the_owner"),
    "frappe.core.doctype.role.role:get_info_based_on_role": ("(role, field='email', ignore_permissions=False)", [("frappe.email.doctype.notification.notification:Notification.get_list_of_recipients", "get_info_based_on_role")], "test_owner_identity.test_searches_by_role_find_only_the_owner"),
    "frappe.utils.user:get_system_managers": ("(only_name: bool = False, *, only_email: bool = False) -> list[str]", [("frappe.email:get_system_managers", None)], "test_role_grants.test_mail_for_administrators"),
    "erpnext.stock.reorder_item:get_email_list": ("(company)", [("erpnext.stock.reorder_item:send_email_notification", "get_email_list")], "test_role_grants.test_mail_about_stock"),
    "erpnext.controllers.accounts_controller:AccountsController.validate_line_items": ("(self, ref_dt, ref_dn_field, ref_link_field)",
                                         [("erpnext.controllers.accounts_controller:AccountsController.validate_internal_transaction_based_on_voucher_type", "validate_line_items")], "test_role_grants.test_the_limit_of_rates"),
    "frappe.permissions:can_export": ("(doctype, raise_exception=False, is_owner=False)", [("frappe.desk.reportview:_export_query", "can_export")], "test_export_rights.test_what_a_list_and_a_report_are_made_of"),
    "frappe.desk.reportview:_export_query": ("(form_params, csv_params, populate_response=True)", [("frappe.desk.reportview:export_query", "_export_query")], "test_export_rights.test_what_a_list_and_a_report_are_made_of"),
    "frappe.desk.query_report:_export_query": ("(form_params, csv_params, populate_response=True)", [("frappe.desk.query_report:export_query", "_export_query")], "test_export_rights.test_what_a_list_and_a_report_are_made_of"),
    "frappe.desk.query_report:format_fields": ("(data: frappe.types.frappedict._dict, file_format_type: str | None = None) -> None", [("frappe.desk.query_report:_export_query", "format_fields")], "test_export_rights.test_what_a_list_and_a_report_are_made_of"),
    "frappe.core.doctype.data_export.exporter:DataExporter.add_data": ("(self)", [("frappe.core.doctype.data_export.exporter:DataExporter.build_response", "add_data")], "test_export_rights.test_what_a_list_and_a_report_are_made_of"),
    "frappe.contacts.doctype.contact.contact:Contact.get_vcard": ("(self)", [("frappe.contacts.doctype.contact.contact:download_vcard", "get_vcard")], "test_export_rights.test_what_a_list_and_a_report_are_made_of"),
    "frappe.core.doctype.prepared_report.prepared_report:PreparedReport.get_prepared_data": ("(self, with_file_name=False)", [("frappe.core.doctype.prepared_report.prepared_report:download_attachment", "get_prepared_data")], "test_export_rights.test_what_a_list_and_a_report_are_made_of"),
    "frappe.utils.print_format:_get_multi_pdf_doc_count": ("(doctype: str | dict[str, list[str]], name: str | list[str]) -> int",
                                                           [("frappe.utils.print_format:download_multi_pdf", "_get_multi_pdf_doc_count"), ("frappe.utils.print_format:download_multi_pdf_async", "_get_multi_pdf_doc_count")], "test_export_rights.test_many_records_printed_into_one_file"),
    "frappe.core.doctype.file.file:File.zip_files": ("(files)", [("frappe.core.api.file:zip_files", "zip_files")], "test_export_rights.test_many_files_in_one"),
    "frappe.core.doctype.file.file:has_permission": ("(doc, ptype=None, user=None, debug=False)", [("frappe.core.doctype.file.file:File.is_downloadable", "has_permission")], "test_finance_readers.test_a_private_file_opens_only_as_long_as_what_it_belongs_to"),
    "frappe.permissions:has_permission": ("(doctype, ptype='read', doc=None, user=None, *, parent_doctype=None, print_logs=True, debug=False, ignore_share_permissions=False) -> bool",
                                         [("frappe:has_permission", "has_permission"), ("frappe.model.document:Document.has_permission", "has_permission")], "test_finance_readers.test_a_question_about_a_whole_kind_gets_the_same_answer"),
    "frappe.core.doctype.prepared_report.prepared_report:get_permission_query_condition": ("(user)", [("frappe.core.doctype.prepared_report.prepared_report:has_permission", None)], "test_finance_readers.test_no_stored_report_is_an_empty_list_and_no_error"),
    "frappe.desk.page.setup_wizard.setup_wizard:_get_default_roles": ("() -> set[str]", [("frappe.desk.page.setup_wizard.setup_wizard:create_or_update_user", "_get_default_roles")], "test_finance_readers.test_the_first_person_of_a_new_site_administers_it"),
    "frappe.desk.form.assign_to:_add": ("(args=None, *, ignore_permissions=False, validate_assignees=False)", [("frappe.desk.form.assign_to:add", "_add")], "test_replaced_functions.test_while_a_task_is_made_the_question_about_the_owner_gets_the_true_answer"),
}
# Only in the module that is named. Its own place, where Frappe's goes on: (its words, the way in, the test of what ours does)
ONLY_HERE = {
    "frappe.utils.print_format:run": ("frappe.desk.query_report", "(report_name: str, filters: str | dict | None = None, user: str | None = None, ignore_prepared_report: bool = False, custom_columns: str | list | None = None, is_tree: bool = False, "
                                      "parent_field: str | None = None, are_default_filters: bool = True, js_filters: str | list | None = None) -> dict", "frappe.utils.print_format:download_report_pdf", "test_export_rights.test_a_report_as_a_pdf"),
    "frappe.handler:build_csv_response": ("frappe.utils.csvutils", "(data, filename)", "frappe.handler:run_doc_method", "test_export_rights.test_the_answer_of_a_record_as_a_file"),
}
# Frappe's own place for this: a function in the place of one that is called over HTTP.
OVER_HTTP = {
    "frappe.core.doctype.user.user.impersonate": ("(user: str, reason: str)", "test_replaced_functions.test_ours_over_http_takes_the_same_words"),
    "frappe.twofactor.reset_otp_secret": ("(user: str)", "test_replaced_functions.test_ours_over_http_takes_the_same_words"),
    "frappe.core.doctype.user.user.update_password": ("(new_password: str, logout_all_sessions: int = 0, key: str | None = None, old_password: str | None = None)", "test_replaced_functions.test_ours_over_http_takes_the_same_words"),
    "frappe.core.page.permission_manager.permission_manager.reset": ("(doctype: str)", "test_replaced_functions.test_ours_over_http_takes_the_same_words"),
}


def _at(place):
    module, names = place.split(":")
    found = importlib.import_module(module)
    for name in names.split("."):
        found = getattr(found, name)
    return found


def _words(function):
    return re.sub(r"<object object at 0x[0-9a-f]+>", UNKNOWN, str(inspect.signature(function)))


def _names(code):
    """What a function asks for, also in the functions inside it, and also by a written path."""
    found = set(code.co_names) | set(code.co_freevars) | {one for one in code.co_consts if isinstance(one, str) and one.startswith("frappe.")}
    for one in code.co_consts:
        if inspect.iscode(one):
            found |= _names(one)
    return found


def _own_code(function):
    """Behind the wrappers that Frappe puts around its own functions."""
    function = inspect.unwrap(getattr(function, "egid", function))
    inside = [cell.cell_contents for cell in function.__closure__ or () if inspect.isfunction(cell.cell_contents)]
    names = _names(function.__code__)
    for other in inside:
        names |= _own_code(other) if other is not function else set()
    return names


class TestReplacedFunctions(IntegrationTestCase):
    def test_this_is_the_version_that_was_read(self):
        self.assertEqual(frappe.__version__, FRAPPE)
        lock = Path(egid_core.__file__).parents[2] / "docs" / "frappe-runtime-lock.md"
        if lock.exists():  # not in the package that is installed
            self.assertIn(f"tag v{FRAPPE}", lock.read_text())

    def test_each_takes_the_words_that_we_know(self):
        for place, (words, _ways, _test) in REPLACED.items():
            with self.subTest(place):
                old = _at(place).egid
                self.assertEqual((_words(old), old.__module__, old.__qualname__), (words, *place.split(":")))
                self.assertEqual(_words(_at(place)), words)

    def test_the_old_one_is_known_nowhere_any_more(self):
        """Not in a module and not in a class. Whoever took it by name before would go past ours."""
        old = {id(_at(place).egid): place for place in REPLACED}
        for space in gc.get_objects():
            if type(space) is dict and "__name__" in space or isinstance(space, type):
                known = space if type(space) is dict else vars(space)
                self.assertEqual([(place, known.get("__name__")) for value in list(known.values()) if (place := old.get(id(value)))], [])

    def test_the_way_in_goes_through_ours(self):
        for place, (_words_, ways, _test) in REPLACED.items():
            for way, name in ways:
                with self.subTest(f"{way} asks for {place}"):
                    self.assertIn(name or place.rpartition(":")[2], _own_code(_at(way)) if name else vars(importlib.import_module(way.split(":")[0])))
                    taken = vars(importlib.import_module(way.split(":")[0])).get(place.rpartition(":")[2])
                    if inspect.isfunction(taken) and taken.__module__ == place.split(":")[0]:
                        self.assertIs(taken, _at(place))

    def test_ours_in_one_module_only(self):
        for place, (home, words, way, _test) in ONLY_HERE.items():
            with self.subTest(place):
                ours, name = _at(place), place.rpartition(":")[2]
                self.assertIs(ours.egid, _at(f"{home}:{name}"))
                self.assertIsNone(getattr(_at(f"{home}:{name}"), "egid", None))
                self.assertEqual((_words(ours.egid), _words(ours)), (words, words))
                self.assertIn(name, _own_code(_at(way)))

    def test_ours_over_http_takes_the_same_words(self):
        for old, (words, _test) in OVER_HTTP.items():
            with self.subTest(old):
                frappes, ours = frappe.get_attr(old), frappe.get_attr(frappe.get_hooks("override_whitelisted_methods")[old][-1])
                self.assertEqual(_words(frappes), words)
                self.assertEqual([(one.name, one.default) for one in inspect.signature(frappes).parameters.values()], [(one.name, one.default) for one in inspect.signature(ours).parameters.values()])
                self.assertIn(ours, frappe.whitelisted)
                self.assertTrue(ours.__module__.startswith("egid_core."))
                allowed = frappe.allowed_http_methods_for_whitelisted_func
                self.assertLessEqual(set(allowed[ours]), set(allowed[frappes]))
                self.assertEqual(ours in frappe.guest_methods, frappes in frappe.guest_methods)

    def test_the_names_and_attributes_of_a_template(self):
        """Four places without a function around them. What ours do with a written template is in template_acceptance and test_guards_in_place."""
        from frappe.email.doctype.notification import notification
        from frappe.utils import safe_exec

        self.assertEqual((_words(templates._all_names), templates._all_names.__module__), ("()", "frappe.utils.safe_exec"))
        self.assertEqual((_words(templates._safe_attribute), templates._safe_attribute.__module__), ("(self, obj: Any, attr: str, value: Any) -> bool", "jinja2.sandbox"))
        self.assertIs(safe_exec.render_safe_globals, templates.names)
        self.assertIs(notification.get_safe_globals, templates.names)
        self.assertIs(SandboxedEnvironment.is_safe_attribute, templates.safe_attribute)
        self.assertTrue(safe_exec.is_render_exec_enabled())
        self.assertIn("get_safe_globals", _names(notification.get_context.__code__))
        with self.assertRaises(Exception):
            frappe.render_template("{{ frappe.db.sql('select 1') }}", {})
        self.assertEqual(frappe.render_template("{{ frappe.utils.cint('7') }}", {}), "7")

    def test_while_a_task_is_made_the_question_about_the_owner_gets_the_true_answer(self):
        """Only then, only about the owner who stands now, and never about whoever is signed in. What Frappe remembers of it goes again."""
        from unittest.mock import patch

        import frappe.desk.form.assign_to as assign_to

        from egid_core import owner_identity

        name = frappe.get_doc({"doctype": "User", "email": f"task-{frappe.generate_hash(length=8)}@egid.test", "first_name": "Demo", "send_welcome_email": 0, "roles": [{"role": "Employee"}]}).insert(ignore_permissions=True).name
        real = assign_to._add
        cell = real.__closure__[real.__code__.co_freevars.index("add")]
        self.addCleanup(setattr, cell, "cell_contents", cell.cell_contents)
        self.addCleanup(frappe.set_user, "Administrator")
        roles = frappe.permissions.get_roles
        held = roles.__closure__[roles.__code__.co_freevars.index("held")]
        self.addCleanup(setattr, held, "cell_contents", held.cell_contents)
        held.cell_contents = lambda user=None, with_standard=True: ["Employee", owner_identity.OWNER]  # as if the account had the role
        seen = lambda: owner_identity.OWNER in frappe.get_roles(name)

        def asks():
            frappe.local.role_permissions["remembered"] = True
            return seen()

        cell.cell_contents = asks
        inside = lambda: frappe.local.role_permissions.update(before=True) or assign_to._add()
        with patch.object(owner_identity, "live", return_value=True), patch.object(owner_identity, "owner", return_value=name) as owner, patch.object(owner_identity, "owner_ready", return_value=True) as ready:
            self.assertEqual((seen(), inside(), seen()), (False, True, False))
            self.assertEqual(frappe.local.role_permissions, {})
            ready.return_value = False  # the confirmation is broken
            self.assertFalse(inside())
            ready.return_value = True
            owner.return_value = "somebody.else@egid.test"
            self.assertFalse(inside())
            owner.return_value = name
            frappe.set_user(name)  # signed in, and not with the password
            self.assertFalse(inside())

    def test_each_has_a_test_of_what_ours_does(self):
        for place, test in {**{place: row[2] for place, row in REPLACED.items()}, **{place: row[-1] for place, row in (OVER_HTTP | ONLY_HERE).items()}}.items():
            with self.subTest(place):
                module, _, name = test.partition(".")
                text = (Path(__file__).parent / f"{module}.py").read_text()
                self.assertTrue(not name or f"def {name}(" in text, test)
