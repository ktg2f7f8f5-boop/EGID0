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
