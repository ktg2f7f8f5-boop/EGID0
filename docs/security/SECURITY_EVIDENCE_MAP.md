# Security evidence map

**Status:** draft for the reviewer. This is not one of the audit documents 01–08. Those start only after the Pre-Audit gate is opened, and only the owner opens it.

Each row names a control, the code that enforces it and the test that proves it. Paths are inside `frappe_app/egid_core` unless they start with `tests/` at the repository root.
A passing test proves the case that it checks, not the absence of every weakness.

| Control | Code | Test |
|---|---|---|
| One client never reads or changes another client's records | `permissions.py`, every client API | `tests/tenant_acceptance.py` (real HTTP sessions), `test_shared_access.py` |
| A company sees only its own assignments, never the client | `api/v1/partners.py` | `test_partners.py`, `tests/tenant_acceptance.py` |
| Contact details do not pass between client and company | `contact_filter.py` | `test_partners.py` |
| One account does not hold conflicting duties | `security.py` | `test_egid_security_controls.py`, `test_panels.py` |
| Client uploads are refused by default | `hooks.py`, `privacy.py` | `test_external_upload_denied.py` |
| Evidence files are private | record controllers | `test_egid_compliance.py`, `test_egid_project.py` |
| Two-step sign-in and single-use recovery codes | `api/v1/account_security.py` | `test_account_security.py` |
| A stopped account keeps no open session, also after it is enabled again | `account_sessions.py`, `session_permits.py`, `hooks.py`, `frappe_app/realtime/handlers.js` | `test_account_sessions.py`, `tests/egid-live-updates.test.mjs`, `tests/tenant_acceptance.py` (S01–S11, real HTTP sessions) |
| A two-step code signs in once, and a visitor cannot forge an address | `sign_in_guard.py` | `test_sign_in_guard.py`, `tests/tenant_acceptance.py` (L01) |
| Only a verification officer or the system manager gives, suspends and returns the client role | `api/v1/onboarding.py` | `test_egid_client_onboarding.py`, `tests/tenant_acceptance.py` (V01) |
| One company never reads another company's records or files | `permissions.py` | `tests/tenant_acceptance.py` (C01) |
| The governance log is not edited, deleted or forged | `governance.py`, `log_seal.py`, `refusals.py` | `test_governance.py`, `refusal_acceptance.py` |
| A sale moves only by the role of each step, and no commission invoice is issued yet | `api/v1/brokerage.py`, record controllers | `tests/tenant_acceptance.py` (D01) |
| Money needs finance review, then the owner | `api/v1/finance*.py`, `api/v1/brokerage.py` | `test_egid_finance_approval_gate.py`, `test_financial_disclosure_approvals.py` |
| AI crawlers, API keys and request floods are refused | `bot_shield.py` | `test_bot_shield.py` |
| The assistant is limited and read-only | `api/v1/assistant.py` | `test_assistant.py`, `tests/test_egid_assistant_endpoint.py` |

## Open before production

| Item | Needs |
|---|---|
| Stage 8 closure and audit documents 01–08 | the owner's decision on the Pre-Audit gate |
| Independent penetration test | an outside specialist |
| Firewall with bot detection, TLS, monitoring and server backups | hosting |
| Two-step sign-in switched on for all staff | outgoing email or SMS on the live server |
| Passkeys (WebAuthn) | the final domain name, because a passkey is bound to it |
| Comments retention | stays `UNVERIFIED_REMAINING` until a reviewed decision |
| Retention period for evidence archives (ZIP) | a policy approved by the owner |
