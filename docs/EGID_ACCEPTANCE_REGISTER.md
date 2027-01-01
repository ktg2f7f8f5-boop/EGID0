# Acceptance register

**Date:** 31 December 2026. **Stage 8:** `OPEN`. **`production_ready`:** `false`.

One row for each part of the system, with the highest state that has evidence:

- **IMPLEMENTED**: the code exists.
- **TESTED**: its automated tests pass on the approved branch.
- **VERIFIED**: someone who did not write it also read the code and the results. That reader was a second AI session, not an outside specialist.
- **ACCEPTED_BY_OWNER**: the owner accepted it on a running site. Merging a change is not acceptance. Nothing has this state yet.

Every record here is synthetic. A passing test proves the case that it checks.

## Parts that can be built in the repository

| Part | State | Evidence | What is missing |
|---|---|---|---|
| Client registration, review, suspension, return | TESTED | `test_egid_client_onboarding.py`, V01 | acceptance |
| Ending the sessions of a stopped account | TESTED | `test_account_sessions.py`, S01–S11, `egid-live-updates.test.mjs`, [`security/SESSION_RISKS_R1_R4.md`](security/SESSION_RISKS_R1_R4.md). The version before this one was read by a separate automated reviewer; this one was not yet | independent review, see "Open risks" |
| A two-step code signs in once; the address of a visitor | VERIFIED | `test_sign_in_guard.py`, L01. Read by the same reviewer at `ae3065bc` | a check of `egid_proxy_hops` on the live server |
| Two-step sign-in and recovery codes | TESTED | `test_account_security.py` | switched on for staff on the live server |
| Separation between clients, companies and roles | TESTED | T01–T15, C01, `security/AUTHORIZATION_MATRIX.md` | outside penetration test |
| Assets, their review steps and publication | TESTED | `test_egid_full_project_lifecycle.py`, `test_asset_steps.py`, D01 (which fills the review steps in directly) | acceptance |
| Brokerage from inquiry to completed deal | TESTED | `test_egid_brokerage_workflow.py`, D01, `deal_attack_acceptance.py` | contract texts from the lawyer |
| Commission record and receipts, two finance officers then owner | TESTED | `deal_attack_acceptance.py` over HTTP, up to the paid commission; `test_egid_brokerage_owner_approval.py` | rates approved by the owner |
| Projects, stages, licences, handover | TESTED | `test_egid_full_project_lifecycle.py`, `test_egid_project.py` | acceptance |
| Partner companies and their work | TESTED | `test_partners.py` | acceptance |
| Company store, without checkout | TESTED | `test_company_store.py` | real products from the owner |
| Site content, sections and examples | TESTED | browser acceptance | final texts from the owner |
| Governance log and its seal | TESTED | `test_governance.py`, D01 | acceptance |
| Checks on pull requests to `main` | TESTED | run on the open pull request to `main` | branch protection, which is the owner's setting |
| Assistants inside the site | TESTED | `test_assistant.py` | acceptance |
| ERPNext customers, supplier bank and tax data, linked deals | TESTED | `test_master_data.py`, `MASTER_DATA_OWNERSHIP.md` | acceptance |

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

R1 to R4 have a fix that is TESTED. They close when someone independent has read it and the owner accepts it.
[`security/SESSION_RISKS_R1_R4.md`](security/SESSION_RISKS_R1_R4.md) shows each one before and after.

| Risk | State | What is left |
|---|---|---|
| R1. A request that is running when its account is stopped can finish | TESTED: nothing is stored, and a queued job does not run | Reading is not stopped |
| R2. A live connection outlives its account | TESTED: closes at once, or within seconds after a stop in the database | The database cannot send a message, so that case waits for the next question (every 2 seconds). When the web server or Redis is down or hangs, connections close after about a minute, not at once ([tried](stages/STAGE-04.md)) |
| R3. Stopped and opened again in the database, with no request in between | TESTED: the database ends the session in the same transaction | Someone who switches off foreign keys in the database goes around it |
| R4. A session opened through several users | TESTED: every account behind it counts | Whoever may act as somebody else can open such a session. Administrator no longer signs in |
| R5. The live part needs Frappe's Node server | OPEN, [outside](EXTERNAL_DEPENDENCIES.md) | The optional Python server has no EGID handler. Do not run it |
| R6. `egid_proxy_hops` has to match the real servers | OPEN, [outside](EXTERNAL_DEPENDENCIES.md) | Can only be checked there |
| R7. No outside penetration test | OPEN, [outside](EXTERNAL_DEPENDENCIES.md) | outside specialist |
| M1. A supplier is paid through an account that nobody approved, or through none | TESTED: refused on every payment document, [with proof](security/PAYMENTS_AND_JOBS.md) | See M5. Payments are not in use yet |
| M2. The database password goes around every guard of the application | OPEN | Two people hold it on the real server, and it is changed after use |
| M3. Supplier accounts from before the guards were never approved | TESTED: they cannot be paid, and a report lists them | Each needs its own supplier change. Customers from before the guards still need one review |
| M4. One person could record a payment, or needed rights on the whole ledger for it | TESTED: a finance officer asks, a second one reviews, the owner decides, and only the server books. Nobody needs the ledger. Checked over HTTP by session and by key, and in the Desk | The owner names two finance officers |
| M5. Money leaves in another way: direct expense, clearing account, another party type | TESTED: every payment to anybody but a supplier needs an `EGID Payment Release` with three people, [map of all ways](security/MONEY_MAP.md) | A supplier under a new name, a new account and no tax number. The reviewer and the owner have to notice it |
| M6. Our own bank accounts are added and changed without an approval | TESTED: finance asks, a verification officer reviews, the owner decides, and an account without that moves no money, [with proof](security/PAYMENTS_AND_JOBS.md#our-own-bank-accounts) | Existing accounts wait for the owner's confirmation. The database password (M2) goes around the guards, and the state of the account shows it afterwards |
| M7. One administrator of accounts takes the owner's place, or gives the owner role to an own account, and approves money | TESTED: every step of a payment needs a [money seat](security/MONEY_SEATS.md) that the owner confirms with a code from its holder | The owner has to recognise the person who gives the code. Whoever holds the server can confirm a seat |
| M17. Reading financial data | TESTED: [the owner, and people whom the owner confirmed](stages/STAGE-22.md) | Files that were public before stay so until the owner has looked at them |
| M18. Somebody holds the role of the owner without being the owner, or takes the owner's role, account or sign-in | TESTED: [merged with PR #168](stages/STAGE-20.md). The server names [one owner](security/OWNER_RECOVERY.md), and the owner [comes back after a restore](stages/STAGE-24.md) | Whoever holds the server is outside this. A copy of the recovery records outside the server is still to come |
| M16. An administrator takes the owner's rights away, or gives themselves the right to read | TESTED: [refused, and recorded](stages/STAGE-18.md) | [Also in three steps](stages/STAGE-19.md). For the owner's account see M18 |
| M15. A sign-in code is read in a waiting job, or a payment in a comparison | TESTED: [closed](stages/STAGE-17.md) | Stopping a running job not tried |
| M14. A template approves a waiting payment, or reads what its reader may not | TESTED: [refused, and recorded](stages/STAGE-16.md) | Pages of ERPNext without test data not printed |
| M13. A package replaces a waiting payment by an approved one | TESTED: [refused, and recorded](stages/STAGE-15.md) | The server's holder is above the rule |
| G1. An administrator of accounts gives a sensitive role, or takes over an account that has one | TESTED: [the role works after the owner approved it, and stops when somebody else changes the sign-in](security/ROLE_GRANTS.md). Merged with PR #174, more of it [in review](stages/STAGE-26.md) (PR #175) | The owner has to recognise the person. Whoever holds the server is outside this. Not checked by anyone independent |
| G2. An administrator of accounts takes whole lists of clients or projects out of the site | TESTED: [refused, and recorded](stages/STAGE-25.md). Merged with PR #174, printed files and files with many records [in review](stages/STAGE-26.md) (PR #175) | One record can still be read and printed, one after the other. Not checked by anyone independent |
| M12. An assistant or an automatic report works with the owner's or finance's rights, or money leaves by e-mail | TESTED: [refused, and recorded](stages/STAGE-14.md). A report goes [as a link to staff whom the owner approved](security/REPORT_MAIL.md), and [what left is on record](security/REFUSAL_LOG.md#what-left-the-site). Merged as `74db67d0` (PR #173) | A person can still type words about money into a letter. **NOT TESTED:** a real mail server. Still to come before any outside recipient: the owner's approval of each outside sending, with the recipients on record. |
| M11. An administrator of accounts downloads the whole database, or reads payments through the console | TESTED: [refused, and recorded](stages/STAGE-13.md) | The server's holder still has all of it |
| M10. The proof behind an approved payment is deleted or replaced | TESTED: [refused, and recorded](stages/STAGE-12.md) | Files on the server's disk are not compared with their fingerprint regularly |
| M9. One administrator writes a script or a setting, and a payment is approved in the owner's name | TESTED: [no code is written on the running site](security/SITE_CODE.md) | What was written before the update has to be read once. The server's holder is above the rule |
| M8. Whoever booked a cash sale cancels it alone, and the cash disappears from the books | TESTED: somebody else has to cancel it, [the whole assessment](security/RED_TEAM_REPORT.md) | Two people who agree with each other |
| D1. What was approved in a sale changes afterwards: commission, accepted price, published asset. Or a sale ends without a commission | TESTED: [refused, with a list of who decides what](security/DEAL_CHAIN.md) | See D3 |
| D2. One administrator of accounts makes a broker, or takes one over, and approves its mandate | TESTED: refused, the owner confirms each broker's account | The owner has to recognise the person |
| D3. One broker alone accepts the offer and completes the deal | TESTED: [somebody else compares the signed contract and confirms](security/DEAL_CHECK.md) | The owner sets the limit and names a substitute. Two people who agree with each other |
| D4. An approval of a consultation's cost, a policy, a published text, a licence or a project covers something else afterwards, or comes from whoever prepared it | TESTED: [35 ways found and refused](stages/STAGE-10.md) | Needs two finance officers and two verification officers. Two people who agree with each other |
| D5. A client's request is lost when two transactions meet | TESTED: notices are written after the request is stored | See the note on one unexplained error in stage 10 |
| L1. The security logs on the disk stayed empty outside development, and their files were open to every account of the server | TESTED: S12 causes a known event, reads it back, checks the file's rights and looks for keys | Nobody watches them yet: there is no server |
| L2. A refused attempt on money left a passing trace or none | TESTED: one record each in the governance log, also when the request is undone or its process killed, [with proof](security/REFUSAL_LOG.md) | Records of the last hour are not sealed yet. The database password together with the site's key can write a new seal: a copy outside the server is DEFERRED until the owner has chosen the storage |
| J1. Queued work outlives a stop, or runs twice | TESTED, [with proof](security/PAYMENTS_AND_JOBS.md) | EGID's own scheduler work belongs to no person |
| G1. `main` has no protection | OPEN | the owner's setting on GitHub |
