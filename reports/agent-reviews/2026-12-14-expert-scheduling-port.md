# EGID expert scheduling — selective EGID3 port and validation record

Date: 2026-12-14
Canonical repository: `ktg2f7f8f5-boop/EGID0`
Canonical branch: `EGID-UNIFIED-FRAPPE-CORE`

## Source review

Reviewed EGID3's `Expert Session`, `Expert Availability`, `egid/api/expert_sessions.py`, and source-contract tests. The EGID3 implementation was not copied wholesale because it depends on the legacy `EGID Investor` and `Professional Service Request` model.

## EGID0 adaptation committed

- Added `EGID Expert Session` linked to `EGID Service Request` and `client_user`.
- Added `EGID Expert Availability` with weekday, hours, effective dates, mode, and enabled flag.
- Added private `provider_user` mapping on `EGID Expert Profile`; only EGID review roles may link it, the account must hold `EGID Expert`, and a user cannot be linked to two profiles.
- Added API methods: `request_expert_session`, `get_my_expert_sessions`, `manage_expert_session`, `get_my_expert_availability`, `save_expert_availability`, and `delete_expert_availability`.
- Client requests must reference a service request owned by the authenticated `EGID Client`; clients cannot nominate or assign experts.
- Only staff can assign/reassign experts, and only profiles with `approval_status=Approved` and a linked EGID Expert user can be assigned.
- Assigned experts can manage only their own sessions; clients can read only their own session records.
- Added row/query-level permission hooks for sessions, availability, and expert-assigned service requests.
- Added status-transition validation, HTTPS-only meeting links, expert-specific overlap detection, and required matching weekly availability before confirmation.
- Reused the existing transaction-scoped consultation-day lock before conflict checks to reduce concurrent double-booking risk.

## Current safety boundaries

- This feature does not collect or initiate payments.
- It does not expose expert private phone/email to clients.
- It does not auto-send external email or messages; official communication remains under EGID control.
- It does not yet provide a customer-facing visual calendar, expert leave/holiday rules, or reminder delivery.
- A time-zone policy still needs to be selected before public scheduling; all datetime display/entry must use one approved EGID time zone.
- Source/CI checks do not establish production readiness.

## Tests added

`frappe_app/egid_core/tests/test_egid_expert_session_contract.py` includes Frappe runtime checks for owner/request linkage, expert approval mapping, transition/conflict/availability rules, HTTPS meeting links, and invalid availability ranges.

## CI status at record creation

The changes trigger:
- Static checks workflow run 1464.
- Frappe v16 + MariaDB 11.8 runtime workflow run 810.

Both were queued at the time this report was written. Do not mark the feature accepted until both workflows complete successfully and the Frappe app installation/migration/test job is green.

## Follow-up acceptance

1. Verify the current branch head with Python compile, DocType JSON validation, static checks, Frappe v16 install/migrate, and all app tests.
2. Add browser/portal UI for client session requests and expert availability/session management using native Frappe UI; no React layer.
3. Add concurrency integration test proving overlapping confirmations cannot both commit.
4. Define EGID's canonical timezone and test daylight-saving/time conversion boundaries.
5. Add in-app notification routing after EGID communication policy is approved.


## Post-review update — runtime failure found and corrected

The first Frappe v16 runtime attempt (run 810) completed installation and migration, then ran 141 app tests with one failure in the pre-existing brokerage receipt reconciliation test. Its mocked `frappe.get_all` returned ordinary dictionaries while the production path accessed result rows as attribute objects. The reconciliation code now accepts both mapping rows and Frappe row objects for currency and amount fields.

The expert scheduling code also gained DocType-controller enforcement in addition to API checks:
- A client can create only a Requested session for their own service request and cannot nominate an expert.
- An expert can update only a session already assigned to that same expert; the controller blocks reassignment and changes to client/request/profile linkage.
- Availability records are writable only by the linked approved expert or authorized EGID staff.
- Service-request row permissions expose only requests assigned to the expert.

The brokerage compatibility fix and expert-controller hardening are present on the canonical branch. Current static workflow run 1486 and Frappe runtime run 832 are queued; the latest queued run must be allowed to complete before acceptance. The Pages workflow is also queued/cancelled during repeated branch pushes; no deployment is claimed.
