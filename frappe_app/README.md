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
| EGID Read Only Auditor | Yes | Read-only audit access (DocType permissions still need final audit) |\n| EGID AI Operations Manager | Yes | Assign agent managers and view operations across the registry |\n| EGID AI Agent Supervisor | Yes | Review only tasks and agents assigned to that human principal |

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

## AI Operations Desk page

The EGID Core module includes a restricted **EGID AI Operations** Desk page for:
- viewing all registered agents and their direct/backup human managers;
- assigning or changing managers with a reason and review scope;
- viewing manager-owned task outputs awaiting review;
- confirming, returning, or escalating a task with a recorded human reason.

The page is accessible to System Manager, EGID AI Operations Manager, and EGID AI Agent Supervisor. The app provisions both EGID roles idempotently. Supervisors see only agents and review items assigned to their Frappe user principal; only System Manager and EGID AI Operations Manager can assign or change managers.

### Private runtime connection

Configure the following keys in the Frappe site's private `site_config.json` (never in Git or browser configuration):

```json
{
  "egid_agent_runtime_url": "https://PRIVATE-RUNTIME-HOST",
  "egid_agent_admin_token": "SET_FROM_SECRET_MANAGER",
  "egid_agent_proxy_secret": "SAME_HIGH_ENTROPY_SECRET_AS_EGID_TRUSTED_PROXY_SECRET"
}
```

Set matching `EGID_AGENT_ADMIN_TOKEN` and `EGID_TRUSTED_PROXY_SECRET` in the runtime host's secret manager. The Frappe bridge signs the logged-in Frappe user, timestamp, HTTP method and route using HMAC-SHA256. The runtime rejects privileged writes without a valid, unexpired signed human principal. The browser receives neither runtime secret. Configure the owner/senior-management allowlist in the runtime as `EGID_AGENT_OWNER_PRINCIPALS=human:user@example.com,...`; optionally configure `EGID_AGENT_SUPERVISION_ADMIN_PRINCIPALS` for authorized AI Operations administrators who may view all supervision records and review queues. Only real, authorized Frappe user IDs may be listed.

The Desk page is an operational interface, not evidence of a deployed runtime. Until a Frappe site and private runtime are provisioned and connected, the page will report the connection as unavailable. GitHub Pages is a static preview and cannot perform these operations.
