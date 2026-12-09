# EGID0 — Frappe Security Fix Execution Update

- Date: 2026-12-09 (UTC)
- PR: https://github.com/ktg2f7f8f5-boop/EGID0/pull/58
- Working branch: `fix/frappe-permission-ci-2026-12-09`
- Current head: `1fab9d3151865575f742c4e56a36b5199f42f162`
- Previous full review report: `reports/agent-reviews/2026-12-09-comprehensive-security-recheck.md`

## Important correction to the initial P1 assessment

The original Frappe #75 failure was caused by an invalid test assertion, not yet proof of a live IDOR:
- The test created project documents with `insert(ignore_permissions=True)`.
- Frappe's `Document.has_permission()` explicitly returns True when the document object retains `flags.ignore_permissions`.
- The test then checked permission on the same object, so it bypassed the controller permission hook.
- The correct validation is to re-fetch the document after switching to the customer identity and exercise the resource endpoint.

This corrects the earlier report's classification: the initial failed assertion is a test-artifact diagnosis pending runtime confirmation. Tenant isolation remains a critical security gate until the corrected tests pass.

## Changes implemented on PR #58

1. `frappe_app/egid_core/api.py`
   - `create_service_request` now declares `@frappe.whitelist(methods=["POST"])`.
   - `get_public_catalogue` now declares GET only while retaining `allow_guest=True`.
   - `get_my_service_requests` now declares GET only.
   - Frappe v16 adds QUERY automatically when GET is allowed; tests accept GET and QUERY for read-only functions, and POST only for the mutating endpoint.

2. `frappe_app/egid_core/tests/test_service_request_permission_integration.py`
   - Re-fetches protected records after switching to the customer, avoiding the `ignore_permissions` object flag.
   - Tests direct document permission denial and `frappe.client.get` denial for Organization, Industrial Project, Investor Profile, Project Phase, and Project Task across organizations.
   - Retains a positive membership case for the customer's own project.
   - Adds a runtime assertion for whitelisted HTTP method allowlists.

3. `tests/frappe-api-contracts.test.mjs`
   - Updates static contract assertions to require the explicit GET/POST method declarations.

## Commits

- `3dacc6587c6de012a0aa031f512f44a713789604` — restrict portal API HTTP methods.
- `7bc9b841a6f16c5d061dddfcb9e98bfd59439c17` — test tenant isolation on fresh direct reads.
- `5e90aa4d08f2a7f509a690c42c81d7616cd09978` — account for Frappe 16's safe QUERY addition.
- `1fab9d3151865575f742c4e56a36b5199f42f162` — assert portal API HTTP method allowlists in Node contract tests.

## Verification status at report time

- General CI run #513 on current head: PASS. 54/54 Node tests passed; Frappe static/package checks, Vite type-check/build, and delivery packaging completed successfully.
  - https://github.com/ktg2f7f8f5-boop/EGID0/actions/runs/48415735819
- Frappe compatibility run #78: IN PROGRESS at report time; Frappe 15/MariaDB 10.11 and Frappe 16/MariaDB 11.8 jobs were provisioning isolated benches. No runtime pass is claimed.
  - https://github.com/ktg2f7f8f5-boop/EGID0/actions/runs/48415735854
- Codex review: review request posted against current head `1fab9d3151865575f742c4e56a36b5199f42f162`; latest visible summary still showed the earlier `5e90aa4` review running. No completed review is claimed.

## Remaining blockers

- Confirm Frappe 15 and 16 runtime results, especially the new direct-document and direct-resource tests.
- Obtain completed Codex code and security review against the exact current head.
- Add rate limiting/abuse controls for customer intake after selecting a supported Frappe-native strategy and tests.
- Continue separate review of role escalation, membership administration, audit-event immutability, and all DocType direct-access paths.
- Reconcile Supabase migrations and resolve PostGIS owner-managed findings in approved isolated/owner-level processes.
- Do not merge, deploy, or modify production Supabase.

## Integrity

- Only the authorized PR #58 working branch was modified.
- PR #58 remains draft.
- No merge or deployment.
- No production Supabase or real customer data touched.
- No changes to EGID1.
