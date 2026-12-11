# EGID Core — Frappe application foundation

EGID Core is an independent custom Frappe app. EGID remains the customer-facing product identity; Frappe Desk is the operational back office and authoritative data/workflow layer.

## Current implemented vertical slice

- **EGID Industrial Asset** — industrial land, factories, warehouses, workshops, projects and opportunities; manual location and optional Google Maps share URL; verification and publication are separate.
- **EGID Asset Inquiry** — authenticated customer inquiry linked only to a verified and published asset.
- **Review queue** — restricted to System Manager and EGID Verification Officer; only unpublished assets are returned.
- **Brokerage queue** — restricted to System Manager and EGID Brokerage Officer; inquiry status and assignment updates are audited.
- **Public catalogue** — returns only verified + published records and a safe field projection.
- **Context API** — returns authentication, language and role-derived capabilities for the EGID frontend.

## Role model

| Role | Desk access | Intended use |
|---|---:|---|
| EGID Client | No | Customer-facing portal identity |
| EGID Verification Officer | Yes | Verify and publish industrial assets |
| EGID Brokerage Officer | Yes | Manage customer inquiries |
| EGID Project Manager | Yes | Future project operations |
| EGID Consultant | Yes | Future consulting operations |
| EGID Expert | No | External expert profile / portal |
| EGID Read Only Auditor | Yes | Read-only audit access (DocType permissions still need final audit) |

Roles are provisioned idempotently at install. Do not grant internal roles to customers.

## Install into a disposable Frappe bench

Confirm the Frappe major version and use a clean test site first:

    ./env/bin/pip install -e ./frappe_app
    bench --site <site-name> install-app egid_core
    bench --site <site-name> migrate

Run Frappe's own test runner against the installed app after adding a site fixture and test records. The repository CI currently validates Python syntax, DocType JSON, frontend adapter syntax, Node contract tests and the Vite preview build; it is not a substitute for a live Frappe integration test.

## Frontend connection contract

The browser adapter at `frontend/egid-frappe-client.js` uses same-origin Frappe session cookies and the CSRF token for writes. The EGID client must be served from the same origin as Frappe, or through a reverse proxy that exposes the Frappe API under the same origin. GitHub Pages is a static preview and cannot provide this same-origin authenticated backend.

The approved root preview remains independent until a Frappe staging host exists. Do not insert API keys, passwords, session identifiers or customer data into frontend files or local storage.

## Not production-ready yet

No Frappe bench, MariaDB site, reverse proxy, backup policy or live API endpoint has been provisioned by this repository change. The app still needs runtime installation, permission/E2E tests, rate limiting, notifications, file/document controls, and the remaining EGID modules before operational use.
