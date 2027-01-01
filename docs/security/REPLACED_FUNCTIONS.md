# Functions of Frappe that EGID puts its own in the place of

**Version read:** Frappe `16.63.0`, pinned in [the runtime lock](../frappe-runtime-lock.md). With another version `test_replaced_functions.py` fails on purpose. Then each line here is read again, before anything else.

For each: the test checks the version, the words that the function takes, that the old one is known nowhere in the process any more, and that the way in goes through ours. What ours does has a test of its own.

| Module | Function | Takes | Ours | The way in | Test of what it does |
|---|---|---|---|---|---|
| `frappe.database.database` | `Database.connect` | `()` | sets the option of the connection | every connection | `test_database_setting` |
| `frappe.database.database` | `Database.sql` | `(query, values, *, …)` | after a lost moment the connection only reads | every question | `test_conflicts` |
| `frappe.database.database` | `Database.commit` | `(*, chain)` | a lost step is not stored | `frappe.app.sync_database` | `test_conflicts` |
| `frappe.database.database` | `Database.rollback` | `(*, save_point, chain)` | the step is undone whole, then on record | `frappe.app.sync_database` | `test_conflicts` |
| `frappe.database.database` | `Database.run_after_transaction_callbacks` | `(callbacks)` | one piece that loses stops no other | `Database.commit` | `test_conflicts` |
| `frappe.api` | `handle` | `(request)` | 409 instead of a bare error | `frappe.app.application` | `test_conflicts` |
| `frappe.handler` | `handle` | `()` | the same | `frappe.app.application` | `test_conflicts` |
| `frappe.website.serve` | `get_response` | `(path, http_status_code)` | the same | `frappe.app.application` | `test_conflicts` |
| `frappe.utils.background_jobs` | `execute_job` | `(site, method, event, job_name, kwargs, user, is_async, retry)` | a job about money is not repeated by itself | `enqueue`, by its written path | `test_conflicts` |
| `frappe.permissions` | `get_roles` | `(user, with_standard)` | the role of the owner counts for the owner only, a role that reads money only with a [seat](MONEY_SEATS.md), and a sensitive role only with an [approval](ROLE_GRANTS.md) | `frappe.get_roles`, all rights | `test_owner_identity`, `owner_identity_acceptance`, `test_finance_readers`, `finance_reader_acceptance` |
| `frappe.utils.user` | `get_users_with_role` | `(role)` | finds only the one owner, and of finance and the auditors only confirmed people | notices of a workflow | `test_owner_identity`, `test_finance_readers` |
| `frappe.core.doctype.role.role` | `get_users` | `(role)` | the same | `StockLedgerEntry` of ERPNext | `test_owner_identity` |
| `frappe.core.doctype.role.role` | `get_info_based_on_role` | `(role, field, ignore_permissions)` | the same | standard notices | `test_owner_identity`, `handed` |
| `frappe.utils.user` | `get_system_managers` | `(only_name, *, only_email)` | letters for administrators go to those whom the owner approved | `frappe.email`, backups | `test_role_grants` |
| `erpnext.stock.reorder_item` | `get_email_list` | `(company)` | the same for the letter about stock | `send_email_notification` | `test_role_grants` |
| `erpnext.controllers.accounts_controller` | `AccountsController.validate_line_items` | `(ref_dt, ref_dn_field, ref_link_field)` | a role without an approval does not go past the limit of rates | orders and invoices between companies | `test_role_grants` |
| `frappe.permissions` | `can_export` | `(doctype, raise_exception, is_owner)` | an administrator of accounts exports no list of clients, assets, projects, requests or brokerage | every export of a list | `test_export_rights`, `export_acceptance` (`lists`) |
| `frappe.desk.reportview`, `frappe.desk.query_report` | `_export_query` | `(form_params, csv_params, populate_response)` | the same, also for what a report is made of | `export_query` | `test_export_rights`, `export_acceptance` (`lists`) |
| `frappe.desk.query_report` | `format_fields` | `(data, file_format_type)` | the same for the columns of a report | `_export_query` | `test_export_rights`, `export_acceptance` (`lists`) |
| `frappe.core.doctype.data_export.exporter` | `DataExporter.add_data` | `()` | the same. An empty template stays | the page for data export | `test_export_rights`, `export_acceptance` (`lists`) |
| `frappe.contacts.doctype.contact.contact` | `Contact.get_vcard` | `()` | the same | `download_vcard` | `test_export_rights`, `export_acceptance` (`lists`) |
| `frappe.core.doctype.prepared_report.prepared_report` | `PreparedReport.get_prepared_data` | `(with_file_name)` | the same for a stored report | its download | `test_export_rights`, `export_acceptance` (`lists`) |
| `frappe.utils.print_format` | `_get_multi_pdf_doc_count` | `(doctype, name)` | the same for many records printed into one file. One record is printed as before. The worker asks again before its work begins (`before_job`) | `download_multi_pdf`, `download_multi_pdf_async` | `test_export_rights`, `export_acceptance` (`printed`) |
| `frappe.utils.print_format` | `run`, in this module only | as in `frappe.desk.query_report` | the same for a report as a PDF | `download_report_pdf` | `test_export_rights`, `export_acceptance` (`printed`) |
| `frappe.handler` | `build_csv_response`, in this module only | `(data, filename)` | the same for the answer of a record as a file | `run_doc_method` | `test_export_rights`, `export_acceptance` (`printed`) |
| `frappe.core.doctype.file.file` | `File.zip_files` | `(files)` | the same for many files in one. Public pictures of the site stay possible | `frappe.core.api.file.zip_files` | `test_export_rights`, `export_acceptance` (`printed`) |
| `frappe.core.doctype.file.file` | `has_permission` | `(doc, ptype, user, debug)` | a private file about money opens for its maker only as long as what it belongs to opens | `File.is_downloadable`, each download | `test_finance_readers`, `finance_reader_acceptance` |
| `frappe.desk.form.assign_to` | `_add` | `(args, *, ignore_permissions, validate_assignees)` | while a task is made, the question whether the owner may read gets the true answer. So nothing is shared that the role reads anyway | `assign_to.add` | `handed`, `test_replaced_functions` |
| `frappe.desk.page.setup_wizard.setup_wizard` | `_get_default_roles` | `()` | the first person of a new site administers it and gets no other sensitive role, no role of EGID and none about money | `create_or_update_user` | `test_finance_readers` |
| `frappe.utils.safe_exec` | `render_safe_globals`, `is_render_exec_enabled` | `()` | a written template asks with the rights of its reader | every template | `test_guards_in_place`, `template_acceptance` |
| `frappe.email.doctype.notification.notification` | `get_safe_globals` (a name taken there) | `()` | the same | `get_context` | `template_acceptance` |
| `jinja2.sandbox` | `SandboxedEnvironment.is_safe_attribute` | `(self, obj, attr, value)` | a record in a template is not saved or deleted | every template | `template_acceptance` |

Replaced in the way that Frappe provides (`override_whitelisted_methods`), with the same words and no more ways to call them:

| Frappe's | Ours |
|---|---|
| `frappe.core.doctype.user.user.impersonate(user, reason)` | `owner_identity.impersonate` |
| `frappe.twofactor.reset_otp_secret(user)` | `owner_identity.reset_otp_secret` |
| `frappe.core.doctype.user.user.update_password(new_password, logout_all_sessions, key, old_password)` | `api.v1.money_seats.update_password` |
| `frappe.core.page.permission_manager.permission_manager.reset(doctype)` | `site_code.reset_rights` |

Classes (`override_doctype_class`): `RQ Job` and `Audit Trail`, in `behind_tables.py`.
