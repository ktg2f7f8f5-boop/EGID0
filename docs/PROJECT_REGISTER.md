# Project register

**Date:** 31 December 2026. **Stage 8:** `OPEN`. **`production_ready`:** `false`. **Project complete:** no.

The requirements, each with its state, evidence, risk, next step and acceptance rule, are in [`requirements.json`](requirements.json).
A test fails when one says TESTED without proof, or names a file that is not there. Parts and open risks in words: [`EGID_ACCEPTANCE_REGISTER.md`](EGID_ACCEPTANCE_REGISTER.md).

## What the application contains

| Module | Records |
|---|---|
| Core | industrial asset, inquiry, classification, control center, site texts, sections, items and examples, document template |
| Governance | client onboarding, client company, company member, shared access, money seat, role grant, report recipient, report link, governance log, log seal |
| Brokerage | case, mandate, viewing, offer, deal, deal link, deal rule, commission, payment receipt |
| Finance | finance policy, customer request, supplier change, supplier payment, company bank change, payment release |
| Projects | project, stage and workflow templates, contractor, bill, bid, drawing, handover |
| Services | service catalogue, request, messages, consultation receipt, experts, sessions, reviews, client requirement, store product, partner company, its assignments and messages |
| Compliance | licence record |
| Operations | assistant, ready answer |

Outside the application: Frappe v16, ERPNext v16 and Frappe CRM v16 on MariaDB. `agent-runtime/` is a separate service that is off.
Exact rights: [`security/AUTHORIZATION_MATRIX.md`](security/AUTHORIZATION_MATRIX.md).

## Which test proves what

| Kind | Where | Runs |
|---|---|---|
| Rules, rights, separation of duties, workflow, locks | `frappe_app/egid_core/tests/` | runtime workflow |
| A stranger, a client, a company and each staff role over real HTTP; stopped accounts; one full deal | `frappe_app/egid_core/tests/tenant_acceptance.py` (T, S, V, C, L and D cases) | browser workflow |
| Browser: both languages, phone width, sign-in, main journeys | `tests/e2e/` | browser workflow |
| Contracts between browser and server, matrix, this register | `tests/*.test.mjs` | core checks |
| Secrets, unsafe code | CodeQL and secret scanning | on each pull request |
| Restore with the owner, on one machine | `frappe_app/egid_core/tests/owner_restore_acceptance.py` | browser workflow |
| Upgrade from the version before, going back a version, restore on a second server | [`OPERATIONS_RUNBOOK.md`](OPERATIONS_RUNBOOK.md) | by hand. A second server: not tested |
| Load on a real server, outside penetration test, real iPhone | nowhere yet | needs a server |

### Load, measured once on a local bench

27 December 2026, Gunicorn with 4 processes and 2 threads, on 4 cores that also ran the database and the test program. A first idea, not a promise for a real server.

| Page | People at once | Requests a second | Middle | 95% under |
|---|---|---|---|---|
| Home page | 1 | 25 | 35 ms | 43 ms |
| Home page | 10 | 107 | 77 ms | 163 ms |
| Home page | 30 | 114 | 296 ms | 363 ms |
| A signed-in question | 10 | 416 | 16 ms | 33 ms |

No request failed. The rate limit answered 429 to every address and account that went over its share, as it should. The numbers of the signed-in question count only the answers before that.

### Tests of other applications

The CRM's own suite skips 11 tests on our bench. One needs an ERPNext company, a customer, a fiscal year and a price list: with these in place its file passed, 25 of 25, on 27 December 2026.
The other 10 need the WhatsApp application, which EGID does not install. They count as not run. They have to pass before WhatsApp is ever switched on.

## Old GitHub issues

None was closed. Closing needs the owner's word.

| Issues | About | Suggestion |
|---|---|---|
| 35, 36 | Supabase and PostGIS | close: not part of the platform since ADR-002 |
| 94, 95, 97 | restoring an earlier preview, Copilot setup, an audit of 12 old commits | close: superseded |
| 17, 18, 21, 22 | agent control plane | close, or keep one for after launch |
| 2, 3, 4 | uploaded starter files | read once, then close |
| 98 | a GitHub Pages deployment that nobody approved | the owner checks the Pages setting, then closes |
| 99 | a temporary Administrator probe | close without doing it: it would weaken access |
