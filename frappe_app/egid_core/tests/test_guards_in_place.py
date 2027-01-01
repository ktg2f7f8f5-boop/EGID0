"""Every guard stands where it was put. A guard that is taken out, or moved, is noticed here at once and needs a reason in the review."""
import frappe
from frappe.tests.utils import FrappeTestCase

EACH = ("setup_wizard_complete", "before_request", "after_request", "auth_hooks", "before_login", "on_login", "on_session_creation", "before_job", "after_job")
NAMED = ("has_permission", "permission_query_conditions", "override_whitelisted_methods", "override_doctype_class", "extend_doctype_class")
BANKS = (
    "Bank", "Bank Account", "Bank Account Balance", "Bank Clearance", "Bank Guarantee", "Bank Reconciliation Tool", "Bank Statement Import", "Bank Statement Import Log", "Bank Transaction Rule",
    "Account Closing Balance", "Bisect Accounting Statements", "Bisect Nodes", "Budget", "Cashier Closing", "Dunning", "Exchange Rate Revaluation", "Invoice Discounting", "Journal Entry Template",
    "Ledger Health", "Ledger Merge", "Loyalty Point Entry", "Opening Invoice Creation Tool", "Party Link", "Payment Order", "Payment Reconciliation", "Period Closing Voucher", "POS Closing Entry",
    "POS Invoice", "POS Invoice Merge Log", "POS Opening Entry", "Process Deferred Accounting", "Process Payment Reconciliation", "Process Payment Reconciliation Log", "Process Period Closing Voucher",
    "Process Statement Of Accounts", "Process Subscription", "Repost Accounting Ledger", "Repost Payment Ledger", "Share Transfer", "Shareholder", "Subscription", "Unreconcile Payment")
TELL = ("governance.", "notices.", "site_content.")  # the log and the notices have their own test
# guard: where it stands
GUARDS = {
    "control_center.guard_new": "* before_insert",
    "owner_identity.administrator_signs_in": "on_login",
    "owner_identity.administrator_asks": "auth_hooks",
    "account_phone.normalize_user_phone": "User validate",
    "account_sessions.after_account_change": "User on_update",
    "account_sessions.after_account_delete": "User after_delete",
    "account_sessions.after_job": "after_job",
    "account_sessions.after_request": "after_request",
    "account_sessions.after_sign_in": "on_session_creation",
    "account_sessions.before_account_enabled": "User validate",
    "account_sessions.guard_job": "before_job",
    "account_sessions.guard_session": "before_request",
    "account_sessions.guard_token": "auth_hooks",
    "api.v1.money_seats.update_password": "override_whitelisted_methods frappe.core.doctype.user.user.update_password",
    "behind_tables.FairComparison": "override_doctype_class Audit Trail",
    "behind_tables.NamedJob": "override_doctype_class RQ Job",
    "bot_shield.guard_api_keys": "auth_hooks",
    "bot_shield.guard_request": "before_request",
    "bot_shield.record_key_use": "after_request",
    "deal_check.deal_has_permission": "has_permission EGID Brokerage Deal",
    "deal_check.deal_query": "permission_query_conditions EGID Brokerage Deal",
    "exports.deleted_query": "permission_query_conditions Deleted Document",
    "exports.guard_exports": "before_request",
    "exports.mail_has_permission": "has_permission Email Queue",
    "exports.mail_query": "permission_query_conditions Email Queue",
    "exports.trail_has_permission": "has_permission Version, has_permission Deleted Document",
    "exports.version_query": "permission_query_conditions Version",
    "finance_readers.bank_has_permission": ", ".join(f"has_permission {kind}" for kind in BANKS),
    "finance_readers.bank_query": ", ".join(f"permission_query_conditions {kind}" for kind in BANKS),
    "finance_readers.change_has_permission": "has_permission EGID Company Bank Change, has_permission EGID Supplier Change",
    "finance_readers.change_query": "permission_query_conditions EGID Company Bank Change, permission_query_conditions EGID Supplier Change",
    "finance_readers.guard_calls": "before_request",
    "finance_readers.stored_report_has_permission": "has_permission Prepared Report",
    "finance_readers.stored_report_query": "permission_query_conditions Prepared Report",
    "http_headers.apply": "after_request",
    "master_data.guard_bank": "Bank before_rename",
    "master_data.guard_bank_account": "Bank Account validate",
    "master_data.guard_bank_account_delete": "Bank Account on_trash",
    "master_data.guard_books_wipe": ("Transaction Deletion Record before_insert, Transaction Deletion Record validate, Transaction Deletion Record before_submit, "
        "Transaction Deletion Record before_update_after_submit"),
    "master_data.guard_company_merge": "Company before_rename",
    "master_data.guard_customer": "Customer before_insert",
    "master_data.guard_ledger": "Account validate",
    "master_data.guard_ledger_entry": "GL Entry validate",
    "master_data.guard_ledger_merge": "Account before_rename",
    "master_data.guard_merge": "Customer before_rename, Supplier before_rename, Bank Account before_rename",
    "master_data.guard_payment": ("Payment Entry validate, Payment Entry on_submit, Payment Entry before_update_after_submit, Payment Request validate, "
        "Payment Request on_submit, Payment Request before_update_after_submit, Payment Order validate, Payment Order on_submit, "
        "Payment Order before_update_after_submit, Journal Entry validate, Journal Entry on_submit, Journal Entry before_update_after_submit, "
        "Purchase Invoice validate, Purchase Invoice on_submit, Purchase Invoice before_update_after_submit"),
    "master_data.guard_payment_cancel": "Sales Invoice before_cancel, Payment Entry before_cancel, Journal Entry before_cancel",
    "master_data.guard_supplier": "Supplier validate",
    "money_seats.after_sign_in": "on_session_creation",
    "role_grants.account_goes": "User on_trash, User before_rename",
    "role_grants.first_administrator": "setup_wizard_complete",
    "role_grants.guard_job": "before_job",
    "export_rights.guard_job": "before_job",
    "role_grants.guard_step": "auth_hooks",
    "role_grants.line_written": "Has Role on_trash, Has Role after_insert",
    "role_grants.roles_asked": "User before_validate, User validate, Has Role before_validate",
    "role_grants.roles_written": "User on_update",
    "owner_identity.domains_kept": "Domain Settings validate",
    "owner_identity.impersonate": "override_whitelisted_methods frappe.core.doctype.user.user.impersonate",
    "owner_identity.reset_otp_secret": "override_whitelisted_methods frappe.twofactor.reset_otp_secret",
    "owner_identity.owner_changed": "User on_update",
    "site_code.sign_in_kept": ", ".join(f"{one} {event}" for one in ("System Settings", "Social Login Key", "LDAP Settings", "SMS Settings", "Email Account", "Role") for event in ("before_validate", "validate")),
    "owner_identity.owner_kept": ("User before_validate, User validate, User on_trash, User before_rename, Has Role before_validate, Has Role on_trash, User Role Profile before_validate, "
        "User Role Profile on_trash, User Social Login before_validate, User Social Login on_trash, Role Profile before_validate"),
    "money_files.MoneyFile": "extend_doctype_class File",
    "money_files.guard_uploads": "before_request",
    "money_files.no_public_paper": "* validate, * before_update_after_submit",
    "papers.keep": "File before_validate, File on_trash",
    "papers.no_share": "DocShare validate, Document Share Key validate",
    "permissions.asset_inquiry_has_permission": "has_permission EGID Asset Inquiry",
    "permissions.asset_inquiry_query": "permission_query_conditions EGID Asset Inquiry",
    "permissions.egid_comment_has_permission": "has_permission Comment",
    "permissions.egid_finance_record_has_permission": ("has_permission EGID Supplier Payment, has_permission EGID Payment Release, has_permission EGID Brokerage Commission, "
        "has_permission EGID Brokerage Payment Receipt, has_permission EGID Consultation Payment Receipt"),
    "permissions.egid_project_has_permission": "has_permission EGID Project",
    "permissions.egid_project_query": "permission_query_conditions EGID Project",
    "permissions.erpnext_financial_record_has_permission": ("has_permission Sales Invoice, has_permission Purchase Invoice, has_permission Payment Entry, has_permission Journal Entry, "
        "has_permission GL Entry, has_permission Bank Transaction, has_permission Payment Request, has_permission Expense Claim, "
        "has_permission Sales Order, has_permission Purchase Order, has_permission Quotation, has_permission Supplier Quotation, "
        "has_permission Payment Ledger Entry, has_permission Advance Payment Ledger Entry"),
    "permissions.erpnext_financial_record_query": ("permission_query_conditions Sales Invoice, permission_query_conditions Purchase Invoice, permission_query_conditions Payment Entry, "
        "permission_query_conditions Journal Entry, permission_query_conditions GL Entry, permission_query_conditions Bank Transaction, "
        "permission_query_conditions Payment Request, permission_query_conditions Expense Claim, permission_query_conditions Sales Order, "
        "permission_query_conditions Purchase Order, permission_query_conditions Quotation, permission_query_conditions Supplier Quotation, "
        "permission_query_conditions Payment Ledger Entry, permission_query_conditions Advance Payment Ledger Entry"),
    "permissions.erpnext_financial_report_has_permission": "has_permission Report",
    "permissions.erpnext_financial_report_query": "permission_query_conditions Report",
    "permissions.expert_availability_has_permission": "has_permission EGID Expert Availability",
    "permissions.expert_availability_query": "permission_query_conditions EGID Expert Availability",
    "permissions.expert_session_has_permission": "has_permission EGID Expert Session",
    "permissions.expert_session_query": "permission_query_conditions EGID Expert Session",
    "permissions.license_compliance_has_permission": "has_permission EGID License Compliance Record",
    "permissions.license_compliance_query": "permission_query_conditions EGID License Compliance Record",
    "permissions.service_request_has_permission": "has_permission EGID Service Request",
    "permissions.service_request_query": "permission_query_conditions EGID Service Request",
    "permissions.staff_record_has_permission": "has_permission EGID Request Message, has_permission EGID Company Message, has_permission EGID Client Requirement",
    "permissions.staff_record_query": ("permission_query_conditions EGID Request Message, permission_query_conditions EGID Company Message, "
        "permission_query_conditions EGID Client Requirement"),
    "permissions.user_directory_query": "permission_query_conditions User",
    "refusals.after_job": "after_job",
    "refusals.after_request": "after_request",
    "refusals.import_ended": "Data Import on_change",
    "money_trail.after_job": "after_job",
    "money_trail.after_request": "after_request",
    "money_trail.letter_queued": "Email Queue after_insert",
    "report_mail.LinkedReport": "override_doctype_class Auto Email Report",
    "report_mail.guard_mail": "Email Queue before_insert",
    "security.restrict_file_upload": "File before_insert",
    "sign_in_guard.set_visitor_address": "before_request, before_login",
    "sign_in_guard.use_code_once": "on_login",
    "site_code.digest": "has_permission Email Digest",
    "site_code.own_report": "has_permission Auto Email Report",
    "site_code.own_report_query": "permission_query_conditions Auto Email Report",
    "site_code.protection_changed": ("System Settings on_update, Social Login Key on_update, LDAP Settings on_update, SMS Settings on_update, Email Account on_update, "
        "Role on_update"),
    "site_code.reset_rights": "override_whitelisted_methods frappe.core.page.permission_manager.permission_manager.reset",
    "site_code.rights_kept": "Role on_trash, Role before_rename, Custom DocPerm on_trash, Custom DocPerm before_rename",
    "site_code.site_code": "* validate",
    "site_code.unchecked": "* before_validate",
    "egid_projects.controlled_record.lines_of_another": "* before_validate, * before_update_after_submit, * before_cancel",
    "egid_projects.controlled_record.line_alone": "* before_validate, * on_trash",
    "templates.guard_templates": "before_request, before_job",
}


class TestGuardsInPlace(FrappeTestCase):
    def test_each_guard_stands_in_its_place(self):
        found = {}

        def note(functions, place):
            for function in functions if isinstance(functions, list | tuple) else [functions]:
                name = function.removeprefix("egid_core.")
                if name != function and not name.startswith(TELL):
                    found.setdefault(name, set()).add(place)

        for kind in EACH:
            note(frappe.get_hooks(kind), kind)
        for kind in NAMED:
            for key, functions in frappe.get_hooks(kind).items():
                note(functions, f"{kind} {key}")
        for doctype, events in frappe.get_hooks("doc_events").items():
            for event, functions in events.items():
                for one in doctype if isinstance(doctype, tuple) else [doctype]:
                    note(functions, f"{one} {event}")
        self.assertEqual({name: set(places.split(", ")) for name, places in GUARDS.items()}, found)

    def test_each_step_of_money_asks_the_database_first(self):
        """These stand in the code and not in the hooks. That they refuse is in test_database_setting."""
        from inspect import getsource, unwrap

        for name in ("money_seats.require_seat", "money_seats.store", "api.v1.money_seats.decide_money_seat", "api.v1.money_seats.close_money_seat", "master_data.guard_payment", "master_data.guard_payment_cancel", "owner_recovery.recover"):
            asked = getsource(unwrap(frappe.get_attr("egid_core." + name)))
            self.assertRegex(asked, r"\n\s+(require_safe_database\(|if wrong := database_setting\.differs\(\):)", name)

    def test_each_guard_exists(self):
        for name in GUARDS:
            self.assertTrue(callable(frappe.get_attr("egid_core." + name)), name)
