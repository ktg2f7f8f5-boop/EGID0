# Acceptance register

**Date:** 27 December 2026. **Stage 8:** `OPEN`. **`production_ready`:** `false`.

One row for each part of the system, with the highest state that has evidence:

- **IMPLEMENTED**: the code exists.
- **TESTED**: its automated tests pass on the approved branch.
- **VERIFIED**: someone who did not write it also read the code and the results. That reader was a second AI session, not an outside specialist.
- **ACCEPTED**: the owner accepted it on a running site. Merging a change is not acceptance.

Every record here is synthetic. A passing test proves the case that it checks.

## Parts that can be built in the repository

| Part | State | Evidence | What is missing |
|---|---|---|---|
| Client registration, review, suspension, return | TESTED | `test_egid_client_onboarding.py`, V01 | acceptance |
| Ending the sessions of a stopped account | VERIFIED | `test_account_sessions.py`, S01–S08. Read by a separate automated reviewer at `bc3fed7f` | see "Open risks" |
| A two-step code signs in once; the address of a visitor | VERIFIED | `test_sign_in_guard.py`, L01. Read by the same reviewer at `ae3065bc` | a check of `egid_proxy_hops` on the live server |
| Two-step sign-in and recovery codes | TESTED | `test_account_security.py` | switched on for staff on the live server |
| Separation between clients, companies and roles | TESTED | T01–T15, C01, `security/AUTHORIZATION_MATRIX.md` | outside penetration test |
| Assets, their review steps and publication | TESTED | `test_egid_full_project_lifecycle.py`, `test_asset_steps.py`, D01 (which fills the review steps in directly) | acceptance |
| Brokerage from inquiry to completed deal | TESTED | `test_egid_brokerage_workflow.py`, D01 | contract texts from the lawyer |
| Commission record and receipts, finance then owner | TESTED | `test_egid_brokerage_owner_approval.py`; D01 covers the commission record only | rates approved by the owner |
| Projects, stages, licences, handover | TESTED | `test_egid_full_project_lifecycle.py`, `test_egid_project.py` | acceptance |
| Partner companies and their work | TESTED | `test_partners.py` | acceptance |
| Company store, without checkout | TESTED | `test_company_store.py` | real products from the owner |
| Site content, sections and examples | TESTED | browser acceptance | final texts from the owner |
| Governance log and its seal | TESTED | `test_governance.py`, D01 | acceptance |
| Checks on pull requests to `main` | TESTED | run on the open pull request to `main` | branch protection, which is the owner's setting |
| Assistants inside the site | TESTED | `test_assistant.py` | acceptance |
| Which system owns each record | IMPLEMENTED | `MASTER_DATA_OWNERSHIP.md` | three decisions of the owner |

## Off on purpose

| Part | State | Opens when |
|---|---|---|
| Commission invoice (`issue_commission_invoice`) | DEFERRED | ERPNext company, tax and accounts are checked by the accountant |
| Outside AI helpers and the 17 agents | DEFERRED | the owner decides |
| Uploads by clients | DEFERRED | after the first launch |
| Masked calls | DEFERRED | a telephone provider is chosen |
| Boundary of plot 18 | UNVERIFIED | CAD calibration and an independent reviewer |

## Needs someone or something outside the repository

| Item | State | Who |
|---|---|---|
| Hosting, domain, TLS, outgoing mail, firewall, monitoring | BLOCKED | owner |
| Restore test on another server | BLOCKED | needs hosting |
| Penetration test | BLOCKED | outside specialist |
| Legal texts and commission rates | BLOCKED | lawyer, accountant, owner |
| Test on a real iPhone with Safari | BLOCKED | owner |
| Updating `main` | BLOCKED | the owner's explicit approval |

## Open risks

1. A request that is already running when an account is stopped can finish.
2. A live connection that opens at the same moment, or was opened as another user, can last up to five minutes.
3. An account that is stopped and opened again by direct database writes, with no request in between, keeps its session.
4. If C was opened from B, and B from A, and A is stopped by a direct database write, C works until a session of A or B is used.
5. The live part needs Frappe's Node server. The optional Python server has no EGID handler.
6. `egid_proxy_hops` has to match the real servers, and can only be checked there.
