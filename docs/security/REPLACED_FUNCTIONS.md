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
| `frappe.permissions` | `get_roles` | `(user, with_standard)` | the role of the owner counts for the owner only, and a role that reads money only with a [seat](MONEY_SEATS.md) | `frappe.get_roles`, all rights | `test_owner_identity`, `owner_identity_acceptance`, `test_finance_readers`, `finance_reader_acceptance` |
| `frappe.utils.user` | `get_users_with_role` | `(role)` | finds only the one owner, and of finance and the auditors only confirmed people | notices of a workflow | `test_owner_identity`, `test_finance_readers` |
| `frappe.core.doctype.role.role` | `get_users` | `(role)` | the same | `StockLedgerEntry` of ERPNext | `test_owner_identity` |
| `frappe.core.doctype.role.role` | `get_info_based_on_role` | `(role, field, ignore_permissions)` | the same | standard notices | `test_owner_identity`, `handed` |
| `frappe.core.doctype.file.file` | `has_permission` | `(doc, ptype, user, debug)` | a private file about money opens for its maker only as long as what it belongs to opens | `File.is_downloadable`, each download | `test_finance_readers`, `finance_reader_acceptance` |
| `frappe.desk.form.assign_to` | `_add` | `(args, *, ignore_permissions, validate_assignees)` | while a task is made, the question whether the owner may read gets the true answer. So nothing is shared that the role reads anyway | `assign_to.add` | `handed`, `test_replaced_functions` |
| `frappe.desk.page.setup_wizard.setup_wizard` | `_get_default_roles` | `()` | the first person of a new site administers it and gets no role of EGID and none about money | `create_or_update_user` | `test_finance_readers` |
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
