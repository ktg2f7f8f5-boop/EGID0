# Stage 01: ended sessions, master data, supplier payments, queued work, API keys

**Goal:** close the session risks R1 to R4, control who changes customers and supplier accounts, and pay a supplier only through an approved account.
**Date:** 27 December 2026 (UTC). **State:** TESTED. Not VERIFIED by anyone independent, not ACCEPTED_BY_OWNER.

| | |
|---|---|
| Base | `EGID-UNIFIED-FRAPPE-CORE` at `8eb8bf2861b9b47c96e3a561a1a0d03dcf8c5eb6` |
| Pull requests | #143 (sessions), #145 (tests that run alone), #144 (this one, holds both) |
| Commits before the last | #143 `fbd95dbd`, #144 `97d5194d`, #145 `cfbae787` |

## Faults found, cause, repair

| Fault | Cause | Repair | Proof |
|---|---|---|---|
| A payment with no bank account was accepted | the guard looked only at accounts that were named | an account is required | payment check: 42 of 113 cases open at `97d5194d`, 0 now |
| An old account that nobody approved was accepted | being on the supplier's file counted as approval | an applied supplier change must match the account | the same |
| Account data changed in the database was accepted | the approval was not compared with the account | compared at every step | the same |
| Work queued before a stop ran after the account was opened again | the check read only today's state | a permit of the account that any stop empties | queue check: 9 cases wrong at `97d5194d`, 0 of 20 now |
| Work that switched to Administrator escaped the check | the check read only the job's user | the original person is noted on the job | the same |
| A reminder arrived twice, and two log seals broke the seal | two runs read before either wrote | a lock first, then a fresh read | the same |
| A write with an API key was stored although its account was stopped and opened during it | the check read only today's state | the same permit | tenant check, case S12 |
| The security logs were empty outside development | Frappe drops everything below an error | the level is set by EGID | S12 reads the file |
| Six tests failed alone on an empty cache | mocks met a cold cache | the cache is filled first | 598 of 598, each file on an empty cache |

## The failed GitHub runs on `7b394310`

| Run | Result |
|---|---|
| Core checks 52139000788, CodeQL 52139000766 | success |
| Runtime 52139000770, Browser 52139000819 | **failure**, both in the step that runs all Frappe tests. The later steps (HTTP, tenants, queue, payments, browser) did not run |

- **Message:** `RecursionError: maximum recursion depth exceeded`, first in `test_stage7_payment_integration`, then in every later test that creates an account.
- **Cause:** a change of #144, not the runner and not Frappe's installation. A new test in `test_account_sessions.py` left its job (`frappe.local.job`) in the process, with an
  account that no longer existed. Frappe then looked for that account's language to translate "not found", did not find the account, and started again.
- **Why it was missed here:** the local run started a new process for each file. GitHub runs all files in one process.
- **Repair:** each test puts the job back. The guard for queued work also answers plainly when the account of a job was deleted, where Frappe itself would loop.
- **Second fault, found while repairing:** on a site with no payment yet, the payment check kept a database lock and made the web server wait for it (`QueryTimeoutError`). It now ends its
  transaction first.
- **Third:** the queue check emptied its queues without asking whose they are. It now removes only jobs of its own site, and stops when a worker runs or another site's jobs wait there.
- **A setting that matters:** MariaDB 11.8 starts with `innodb_snapshot_isolation=ON`, while GitHub's workflow switches it off. With `ON`, two decisions at the same moment still make one
  customer, but the second person sees a database conflict and not the plain message, so one test fails. A server has to run with `OFF`, as the workflow does.
- **Fourth, on `8a19ecfc`** (Browser 52143043911): all 599 tests passed there, then cases S12 and V01 of the tenant step failed. GitHub's machine is quicker, so the refused keys passed the
  shield's limit for visitors (300 a minute), and the refusals said 429 where the check expected 401 and 403. Nothing was stored. The check still accepts
  nothing but 401 and 403 there, and starts each case with a fresh minute. The limit has a case of its own, S13: 429, a new `Retry-After` header with the seconds to wait, and the same wrong key
  says 401 before and after. Seen here too with a lower limit: the same five checks failed on `8a19ecfc`, none after the repair.
- **Fifth, on `5377c740`** (Browser 52145338977): the tests and the HTTP, tenant, queue and payment steps passed there for the first time, then the browser step failed. The queue check had
  left its false message company in the site's settings, so the sign-in page offered recovery by phone where the browser test expects "not active yet". The check puts the settings back now,
  and the browser step runs here as well before a push.
- **From now on** the tests also run in one process, in a second environment with its own network, database and Redis, before a push.

Repairs of the checks themselves, kept apart from the above: a refusal by `PermissionError` was counted as a breakage, results were read from an old database
snapshot, a key was tried before the web server had read its settings, and the synthetic accounts passed Frappe's limit for new accounts.

## How to run it again

```
bench --site <site> run-tests --app egid_core
node --test tests/*.test.mjs
bench --site <site> execute egid_core.tests.tenant_acceptance.run
bench --site <site> execute egid_core.tests.payment_acceptance.run
bench --site <site> execute egid_core.tests.queue_acceptance.run
```

## What stays open

The list is in [the acceptance register](../EGID_ACCEPTANCE_REGISTER.md) and [PAYMENTS_AND_JOBS.md](../security/PAYMENTS_AND_JOBS.md). Next: preparing, reviewing and approving a payment
by three different people, with the smallest ERPNext rights for each.
