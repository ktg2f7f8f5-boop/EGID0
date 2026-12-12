# EGID Agent Supervision Access Control

**Status:** implemented in the preview branch and covered by runtime unit tests. Production identity configuration remains an operator deployment task.

## Access boundaries

Every Frappe-to-runtime operations request carries both:
- the private runtime bearer token, held only in Frappe server configuration; and
- a short-lived HMAC assertion for the authenticated Frappe human principal, including HTTP method, exact raw path and query string, SHA-256 digest of the exact JSON request body, timestamp and one-time nonce.

The runtime rejects missing secrets, invalid signatures, expired assertions and replayed nonces.

## Supervision read access

- EGID owner principals and explicitly configured AI supervision administrators may view the full agent supervision register and history.
- A direct manager or backup manager may view only agents assigned to that principal.
- An unrelated operations user is denied access to another agent's supervision record or assignment history.
- The Frappe bridge independently requires an authenticated user with an approved EGID operations role.
- Browser code never receives the runtime bearer token or trusted-proxy signing secret.

## Supervision write access

- Manager assignment is limited to the Frappe System Manager or EGID AI Operations Manager roles.
- Selected managers must be enabled Frappe users with an approved human-supervisor role.
- The direct and backup manager must be different people.
- A reason and review scope are mandatory.
- The runtime records the authenticated human principal, not a browser-supplied actor identity.
- Reassignment of a manager transfers open review ownership in the same registry transaction and records an audit event.

## Task review and substitution

- Confirm/return requires the assigned manager, backup manager or configured EGID owner.
- Configured operations administrators may escalate, but cannot confirm or return another manager's task solely by virtue of their operations-admin role.
- Substitution is restricted to an eligible agent with the required capability and a direct human manager. Only the task's assigned manager, backup manager or configured EGID owner may reassign it.
- Every decision requires a reason and is recorded in the task audit.
- Human review does not enable external actions or business decision authority.

## Deployment configuration

Set these values only in the private runtime/Frappe server environment:
- `EGID_AGENT_ADMIN_TOKEN`
- `EGID_TRUSTED_PROXY_SECRET`
- `EGID_AGENT_OWNER_PRINCIPALS`
- `EGID_AGENT_SUPERVISION_ADMIN_PRINCIPALS`
- Frappe `egid_agent_runtime_url`
- Frappe `egid_agent_admin_token`
- Frappe `egid_agent_proxy_secret`

Use a high-entropy proxy secret, rotate it under a documented change process, restrict configuration access, enforce HTTPS, and monitor failed identity assertions. Do not put secrets in the frontend, Git, issue text, screenshots, or demo fixtures.

This document describes the code-level controls. It does not claim that the preview runtime is deployed, that SSO provisioning is complete, or that production identity and secret rotation have been configured.
