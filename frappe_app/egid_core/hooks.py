from egid_core.finance_readers import BANKS, CHANGES
from egid_core.governance import GOVERNED
from egid_core.notices import CONTRACTING, MASTER_DATA

app_name = "egid_core"
app_title = "EGID Core"
app_publisher = "EGID"
app_description = "Integrated industrial development, brokerage and project operations"
app_email = ""
app_license = "MIT"

# EGID's approved runtime is Frappe + ERPNext + Frappe CRM; do not install
# this application as a parallel or standalone business backend.
required_apps = ["erpnext", "crm"]

before_install = "egid_core.install.before_install"
after_install = "egid_core.install.after_install"
before_uninstall = "egid_core.session_permits.drop_table"
# Frappe runs this hook after site migrations; keep EGID operational roles deterministic.
after_migrate = "egid_core.install.after_migrate"

# Customer records are owner-scoped; authorized EGID staff use controlled queues.
permission_query_conditions = {
    **dict.fromkeys(BANKS, "egid_core.finance_readers.bank_query"),
    **dict.fromkeys(CHANGES, "egid_core.finance_readers.change_query"),
    "Prepared Report": "egid_core.finance_readers.stored_report_query",
    "Version": "egid_core.exports.version_query",
    "Deleted Document": "egid_core.exports.deleted_query",
    "Email Queue": "egid_core.exports.mail_query",
    "Auto Email Report": "egid_core.site_code.own_report_query",
    # Frappe lets every Desk account select any User; keep customer accounts need-to-know.
    "User": "egid_core.permissions.user_directory_query",
    "Report": "egid_core.permissions.erpnext_financial_report_query",
    "Sales Invoice": "egid_core.permissions.erpnext_financial_record_query",
    "Purchase Invoice": "egid_core.permissions.erpnext_financial_record_query",
    "Payment Entry": "egid_core.permissions.erpnext_financial_record_query",
    "Journal Entry": "egid_core.permissions.erpnext_financial_record_query",
    "GL Entry": "egid_core.permissions.erpnext_financial_record_query",
    "Bank Transaction": "egid_core.permissions.erpnext_financial_record_query",
    "Payment Request": "egid_core.permissions.erpnext_financial_record_query",
    "Expense Claim": "egid_core.permissions.erpnext_financial_record_query",
    "Sales Order": "egid_core.permissions.erpnext_financial_record_query",
    "Purchase Order": "egid_core.permissions.erpnext_financial_record_query",
    "Quotation": "egid_core.permissions.erpnext_financial_record_query",
    "Supplier Quotation": "egid_core.permissions.erpnext_financial_record_query",
    "Payment Ledger Entry": "egid_core.permissions.erpnext_financial_record_query",
    "Advance Payment Ledger Entry": "egid_core.permissions.erpnext_financial_record_query",
    "EGID Project": "egid_core.permissions.egid_project_query",
    "EGID Brokerage Deal": "egid_core.deal_check.deal_query",
    "EGID License Compliance Record": "egid_core.permissions.license_compliance_query",
    "EGID Asset Inquiry": "egid_core.permissions.asset_inquiry_query",
    "EGID Service Request": "egid_core.permissions.service_request_query",
    "EGID Request Message": "egid_core.permissions.staff_record_query",
    "EGID Company Message": "egid_core.permissions.staff_record_query",
    "EGID Client Requirement": "egid_core.permissions.staff_record_query",
    "EGID Expert Session": "egid_core.permissions.expert_session_query",
    "EGID Expert Availability": "egid_core.permissions.expert_availability_query",
}
has_permission = {
    **dict.fromkeys(BANKS, "egid_core.finance_readers.bank_has_permission"),
    **dict.fromkeys(CHANGES, "egid_core.finance_readers.change_has_permission"),
    "Prepared Report": "egid_core.finance_readers.stored_report_has_permission",
    "Email Queue": "egid_core.exports.mail_has_permission",
    "Report": "egid_core.permissions.erpnext_financial_report_has_permission",
    "Sales Invoice": "egid_core.permissions.erpnext_financial_record_has_permission",
    "Purchase Invoice": "egid_core.permissions.erpnext_financial_record_has_permission",
    "Payment Entry": "egid_core.permissions.erpnext_financial_record_has_permission",
    "Journal Entry": "egid_core.permissions.erpnext_financial_record_has_permission",
    "GL Entry": "egid_core.permissions.erpnext_financial_record_has_permission",
    "Bank Transaction": "egid_core.permissions.erpnext_financial_record_has_permission",
    "Payment Request": "egid_core.permissions.erpnext_financial_record_has_permission",
    "Expense Claim": "egid_core.permissions.erpnext_financial_record_has_permission",
    "Sales Order": "egid_core.permissions.erpnext_financial_record_has_permission",
    "Purchase Order": "egid_core.permissions.erpnext_financial_record_has_permission",
    "Quotation": "egid_core.permissions.erpnext_financial_record_has_permission",
    "Supplier Quotation": "egid_core.permissions.erpnext_financial_record_has_permission",
    "Payment Ledger Entry": "egid_core.permissions.erpnext_financial_record_has_permission",
    "Advance Payment Ledger Entry": "egid_core.permissions.erpnext_financial_record_has_permission",
    "EGID Project": "egid_core.permissions.egid_project_has_permission",
    "EGID Brokerage Deal": "egid_core.deal_check.deal_has_permission",
    "EGID License Compliance Record": "egid_core.permissions.license_compliance_has_permission",
    "EGID Asset Inquiry": "egid_core.permissions.asset_inquiry_has_permission",
    "EGID Service Request": "egid_core.permissions.service_request_has_permission",
    "EGID Request Message": "egid_core.permissions.staff_record_has_permission",
    "EGID Company Message": "egid_core.permissions.staff_record_has_permission",
    "EGID Client Requirement": "egid_core.permissions.staff_record_has_permission",
    "EGID Expert Session": "egid_core.permissions.expert_session_has_permission",
    "EGID Expert Availability": "egid_core.permissions.expert_availability_has_permission",
    "EGID Supplier Payment": "egid_core.permissions.egid_finance_record_has_permission",
    "EGID Payment Release": "egid_core.permissions.egid_finance_record_has_permission",
    "EGID Brokerage Commission": "egid_core.permissions.egid_finance_record_has_permission",
    "EGID Brokerage Payment Receipt": "egid_core.permissions.egid_finance_record_has_permission",
    "EGID Consultation Payment Receipt": "egid_core.permissions.egid_finance_record_has_permission",
    # Deny customer access to staff timeline entries on customer-readable records.
    "Comment": "egid_core.permissions.egid_comment_has_permission",
    **dict.fromkeys(("Version", "Deleted Document"), "egid_core.exports.trail_has_permission"),
    "Auto Email Report": "egid_core.site_code.own_report",
    "Email Digest": "egid_core.site_code.digest",
}

add_to_apps_screen = [
    {
        "name": app_name,
        "logo": "/assets/egid_core/portal/icon-192.png",
        "title": "EGID",
        "route": "/desk/egid-core/egid",
        "has_permission": "egid_core.permissions.can_open_desk_app",
    }
]

scheduler_events = {
    "daily": ["egid_core.reminders.licence_expiry", "egid_core.reminders.late_steps", "egid_core.reminders.recovery_codes", "egid_core.log_seal.daily", "egid_core.owner_identity.daily", "egid_core.role_grants.daily"],
    "weekly": ["egid_core.reminders.weekly_summary"],
    "hourly": ["egid_core.refusals.store_waiting"],
    "cron": {"*/5 * * * *": ["egid_core.reminders.consultation_start", "egid_core.account_sessions.clear_ended_sessions", "egid_core.agent_runtime.sync", "egid_core.control_center.turn"]},
}

# Two pages of Frappe that read past the rules of the records.
extend_doctype_class = {"File": "egid_core.money_files.MoneyFile"}
override_doctype_class = {"Auto Email Report": "egid_core.report_mail.LinkedReport", "RQ Job": "egid_core.behind_tables.NamedJob", "Audit Trail": "egid_core.behind_tables.FairComparison"}

doc_events = {
    # Covers every upload route, including Frappe's own upload_file endpoint.
    "File": {"before_insert": "egid_core.security.restrict_file_upload", "before_validate": "egid_core.papers.keep", "on_trash": "egid_core.papers.keep"},
    **dict.fromkeys(("DocShare", "Document Share Key"), {"validate": "egid_core.papers.no_share"}),
    "Email Queue": {"before_insert": "egid_core.report_mail.guard_mail", "after_insert": "egid_core.money_trail.letter_queued"},
    # A new language for the site dictionary reaches visitors at once.
    "Translation": {"on_update": ["egid_core.site_content.on_translation", "egid_core.governance.record_save"],
                    "after_delete": ["egid_core.site_content.on_translation", "egid_core.governance.record_delete"]},
    # Code comes with a reviewed version of the application, never from a form of the running site.
    # A line of our records is written with its record.
    "*": {"before_insert": "egid_core.control_center.guard_new", "before_validate": ["egid_core.site_code.unchecked", "egid_core.egid_projects.controlled_record.line_alone", "egid_core.egid_projects.controlled_record.lines_of_another"], "validate": ["egid_core.site_code.site_code", "egid_core.money_files.no_public_paper"],
          "before_update_after_submit": ["egid_core.egid_projects.controlled_record.lines_of_another", "egid_core.money_files.no_public_paper"], "before_cancel": "egid_core.egid_projects.controlled_record.lines_of_another",
          "on_trash": "egid_core.egid_projects.controlled_record.line_alone"},
    **dict.fromkeys(("System Settings", "Social Login Key", "LDAP Settings", "SMS Settings", "Email Account"),
                    {**dict.fromkeys(("before_validate", "validate"), "egid_core.site_code.sign_in_kept"), "on_update": "egid_core.site_code.protection_changed"}),
    "Role": {**dict.fromkeys(("before_validate", "validate"), "egid_core.site_code.sign_in_kept"), "on_update": "egid_core.site_code.protection_changed", **dict.fromkeys(("on_trash", "before_rename"), "egid_core.site_code.rights_kept")},
    "Custom DocPerm": dict.fromkeys(("on_trash", "before_rename"), "egid_core.site_code.rights_kept"),
    # A stopped account keeps no open session.
    # A confirmed owner stays the owner, on the record, its lines and its profile.
    # A sensitive role is a request until the owner approved it.
    "User": {"before_validate": ["egid_core.owner_identity.owner_kept", "egid_core.role_grants.roles_asked"],
             **dict.fromkeys(("on_trash", "before_rename"), ["egid_core.owner_identity.owner_kept", "egid_core.role_grants.account_goes"]),
             "validate": ["egid_core.owner_identity.owner_kept", "egid_core.role_grants.roles_asked", "egid_core.account_phone.normalize_user_phone", "egid_core.account_sessions.before_account_enabled"],
             "on_update": ["egid_core.owner_identity.owner_changed", "egid_core.role_grants.roles_written", "egid_core.account_sessions.after_account_change"],
             "after_delete": "egid_core.account_sessions.after_account_delete"},
    **{doctype: dict.fromkeys(("before_validate", "on_trash"), "egid_core.owner_identity.owner_kept") for doctype in ("User Role Profile", "User Social Login")},
    "Has Role": {"before_validate": ["egid_core.owner_identity.owner_kept", "egid_core.role_grants.roles_asked"], "on_trash": ["egid_core.owner_identity.owner_kept", "egid_core.role_grants.line_written"], "after_insert": "egid_core.role_grants.line_written"},
    "Domain Settings": {"validate": "egid_core.owner_identity.domains_kept"},
    "Role Profile": {"before_validate": "egid_core.owner_identity.owner_kept"},
    # ERPNext customers and the bank and tax data of suppliers change only through their approved EGID record.
    "Customer": {"before_insert": "egid_core.master_data.guard_customer", "before_rename": "egid_core.master_data.guard_merge"},
    "Supplier": {"validate": "egid_core.master_data.guard_supplier", "before_rename": "egid_core.master_data.guard_merge"},
    "Bank Account": {"validate": "egid_core.master_data.guard_bank_account", "on_trash": "egid_core.master_data.guard_bank_account_delete",
                     "before_rename": "egid_core.master_data.guard_merge"},
    "Data Import": {"on_change": "egid_core.refusals.import_ended"},
    "Bank": {"before_rename": "egid_core.master_data.guard_bank"},
    "Account": {"validate": "egid_core.master_data.guard_ledger", "before_rename": "egid_core.master_data.guard_ledger_merge"},
    "GL Entry": {"validate": "egid_core.master_data.guard_ledger_entry"},
    # Cash that a sale brought in is not hidden again by the person who booked it.
    "Sales Invoice": {"before_cancel": "egid_core.master_data.guard_payment_cancel"},
    "Company": {"before_rename": "egid_core.master_data.guard_company_merge"},
    "Transaction Deletion Record": dict.fromkeys(("before_insert", "validate", "before_submit", "before_update_after_submit"), "egid_core.master_data.guard_books_wipe"),
    **{doctype: {**dict.fromkeys(("validate", "on_submit", "before_update_after_submit"), "egid_core.master_data.guard_payment"),
                 **({"before_cancel": "egid_core.master_data.guard_payment_cancel"} if doctype in ("Payment Entry", "Journal Entry") else {})}
       for doctype in ("Payment Entry", "Payment Request", "Payment Order", "Journal Entry", "Purchase Invoice")},
    # Every EGID record writes its steps to the append-only governance log.
    **{
        doctype: {"on_update": "egid_core.governance.record_save", "after_delete": "egid_core.governance.record_delete"}
        for doctype in GOVERNED
    },
    # These also tell the people concerned, after the step is logged.
    **{
        doctype: {"on_update": ["egid_core.governance.record_save", f"egid_core.notices.{handler}"],
                  "after_delete": "egid_core.governance.record_delete"}
        for doctype, handler in {"EGID Service Request": "on_service_request", "EGID Request Message": "on_request_message",
                                 "EGID Project": "on_project", "EGID Asset Inquiry": "on_asset_inquiry",
                                 "EGID Brokerage Viewing": "on_viewing", "EGID Brokerage Deal": "on_deal", "EGID Report Recipient": "on_report_recipient", "EGID Industrial Asset": "on_asset", "EGID Money Seat": "on_money_seat", "EGID Role Grant": "on_role_grant",
                                 "EGID Partner Company": "on_partner_company", "EGID Company Assignment": "on_company_assignment",
                                 "EGID Company Message": "on_company_message",
                                 **dict.fromkeys(CONTRACTING, "on_contracting"), **dict.fromkeys(MASTER_DATA, "on_master_data")}.items()
    },
}

# Frappe Desk is the primary staff/administration interface. Frappe Web Portal is
# the default customer/expert experience; do not add parallel frontend workflows.
home_page = "index"
page_renderer = ["egid_core.manifest_renderer.ManifestRenderer", "egid_core.seo.SitemapRenderer", "egid_core.bot_shield.RobotsRenderer"]
website_route_rules = [{"from_route": "/services/<service_code>", "to_route": "egid-service"}]
before_login = ["egid_core.sign_in_guard.set_visitor_address"]
on_login = ["egid_core.owner_identity.administrator_signs_in", "egid_core.sign_in_guard.use_code_once"]
on_session_creation = ["egid_core.account_sessions.after_sign_in", "egid_core.money_seats.after_sign_in"]
# A holder who changes the password with the old one keeps the right to move money.
override_whitelisted_methods = {"frappe.core.doctype.user.user.impersonate": "egid_core.owner_identity.impersonate",
                                 "frappe.twofactor.reset_otp_secret": "egid_core.owner_identity.reset_otp_secret",
                                 "frappe.core.doctype.user.user.update_password": "egid_core.api.v1.money_seats.update_password",
                                 "frappe.core.page.permission_manager.permission_manager.reset": "egid_core.site_code.reset_rights"}
setup_wizard_complete = "egid_core.role_grants.first_administrator"
extend_bootinfo = ["egid_core.export_rights.no_button"]
before_request = ["egid_core.sign_in_guard.set_visitor_address", "egid_core.bot_shield.guard_request", "egid_core.account_sessions.guard_session", "egid_core.exports.guard_exports", "egid_core.finance_readers.guard_calls", "egid_core.money_files.guard_uploads", "egid_core.templates.guard_templates"]
auth_hooks = ["egid_core.owner_identity.administrator_asks", "egid_core.role_grants.guard_step", "egid_core.bot_shield.guard_api_keys", "egid_core.account_sessions.guard_token"]
before_job = ["egid_core.account_sessions.guard_job", "egid_core.role_grants.guard_job", "egid_core.export_rights.guard_job", "egid_core.templates.guard_templates"]
after_job = ["egid_core.refusals.after_job", "egid_core.money_trail.after_job", "egid_core.account_sessions.after_job"]
after_request = ["egid_core.http_headers.apply", "egid_core.bot_shield.record_key_use", "egid_core.refusals.after_request", "egid_core.money_trail.after_request", "egid_core.account_sessions.after_request"]

standard_portal_menu_items = [
    {
        "title": "بوابة EGID / My EGID",
        "route": "/egid-portal",
        "reference_doctype": "EGID Service Request",
        "role": "EGID Client",
    }
]

web_include_js = [
    "/assets/egid_core/js/egid-portal-rc7-catalog.js",
    "/assets/egid_core/portal/frontend/egid-frappe-client.js",
    "/assets/egid_core/portal/frontend/egid-site-content.js",
    "/assets/egid_core/js/egid-login.js",
]
web_include_css = ["/assets/egid_core/css/egid-portal-rc7-catalog.css"]

doctype_list_js = {
    "EGID Governance Log": "public/js/egid-governance-log-list.js",
    "EGID Log Seal": "public/js/egid-governance-log-list.js",
    "EGID Store Product": "public/js/egid-store-product-list.js",
    "EGID Site Example": "public/js/egid-site-example-list.js",
    "EGID AI Assistant": "public/js/egid-ai-assistant-list.js",
    "EGID Deal Rule": "public/js/egid-deal-rule-list.js",
}
STEPS = "public/js/egid-record-actions.js"
doctype_js = {
    "EGID Request Message": ["public/js/egid-request-message.js", STEPS],
    "EGID Service Request": ["public/js/egid-service-request.js", STEPS],
    "EGID Project": "public/js/egid-project.js",
    "Auto Email Report": "public/js/egid-auto-email-report.js",
    "EGID License Compliance Record": "public/js/egid-license-compliance-record.js",
    "EGID Industrial Asset": ["public/js/egid-industrial-asset.js", STEPS],
    "EGID Classification": "public/js/egid-classification.js",
    "EGID Control Center": "public/js/egid-control-center.js",
    "User": "public/js/egid-user.js",
    "EGID Client Requirement": "public/js/egid-client-requirement.js",
    "EGID Store Product": "public/js/egid-store-product.js",
    "EGID Shared Access": "public/js/egid-shared-access.js",
    "EGID Company Member": "public/js/egid-shared-access.js",
    "EGID Client Onboarding": "public/js/egid-client-onboarding.js",
    **{doctype: STEPS for doctype in (
        "EGID Asset Inquiry", "EGID Brokerage Case", "EGID Brokerage Mandate",
        "EGID Brokerage Viewing", "EGID Brokerage Offer", "EGID Brokerage Deal",
        "EGID Brokerage Commission", "EGID Brokerage Payment Receipt", "EGID Expert Session", "EGID License Compliance Record",
        "EGID Service Catalog Item", "EGID Finance Policy", "EGID Document Template",
        "EGID Site Item", "EGID Session Review", "EGID Project Stage Template", "EGID Operating Workflow Template",
        "EGID Partner Company", "EGID Company Assignment", "EGID Company Message", "EGID AI Assistant", "EGID AI Answer", "EGID Money Seat", "EGID Role Grant", "EGID Report Recipient", "EGID Report Link", *CONTRACTING, *MASTER_DATA,
    )},
}
