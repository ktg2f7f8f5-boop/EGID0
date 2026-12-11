# EGID Core implementation status

## Role lifecycle

The EGID Core app provisions its operational roles during both installation and migration:

- `before_install` and `after_install` call `egid_core.install.ensure_roles`.
- `after_migrate` calls `egid_core.install.after_migrate`, which re-applies the role definitions.
- Customer-facing roles retain `desk_access = False`; internal operational roles retain `desk_access = True`.

The role provisioning routine is idempotent: it creates missing roles and normalizes the Desk-access flag on existing roles.

## Verification boundaries

Automated repository checks validate Python compilation, DocType JSON, frontend adapter syntax, UI smoke tests, and the preview build. These checks do not constitute a live Frappe integration test.

A live Frappe site with MariaDB has not yet been provisioned for this branch. Therefore login/session behavior, actual role enforcement against a running site, migration execution, and end-to-end customer workflows remain pending runtime validation.

## Deployment boundaries

- Development continues on `EGID-UNIFIED-FRAPPE-CORE`.
- Do not merge this branch into `main` until the runtime acceptance tests pass.
- EGID1 remains outside the scope of this work.
- The existing static GitHub Pages preview is not a live Frappe backend and must not be represented as production authentication.
