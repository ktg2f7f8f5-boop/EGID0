# Stage 02: a key taken back while its request runs, and the security logs

**Goal:** the same API key stops for good, also in the middle of a request, and the security logs prove what they claim.
**Date:** 27 December 2026 (UTC). **State:** TESTED. Not VERIFIED by anyone independent, not ACCEPTED_BY_OWNER.
**Base:** `8a19ecfcadf252dd9e0d9cedaebd840f9e84923e` (stage 01 with the repair of its failed GitHub runs).

## Faults found, cause, repair

| Fault | Cause | Repair | Proof |
|---|---|---|---|
| A write was stored although its key was replaced or removed while it ran | only the account was asked about again, not the key | the key is read again under a lock, just before storing | S12: "key replaced", "key removed" |
| The same with a revoked OAuth token | the same | the same | S12: "bearer" |
| The security logs could be read and changed by every account of the server | Frappe creates them with the machine's default rights | `0640`, set again after each new file | S12: "is closed to other accounts" |
| One refusal took ten lines in the log | the record was written indented | one event, one line | S12 finds account and action on one line |

## What S12 does with one key

1. The key works. Its account is stopped, in the application or in the database. The same key is refused in four ways, as `token` and as `basic`, also beside an open session.
2. The key is replaced, then removed. The old and the new one are refused, while the account stays open.
3. The account loses its role, before and during a request.
4. Six programs write with one key at the same moment and the key is taken. Every stored row was answered with success, no row is stored afterwards, and every later answer is 401.
5. A known event goes to each log file and is read back. No key is in any log file or log table.

## Repairs of the checks themselves

- The first version expected the refusal of an ERPNext list in EGID's log. Frappe refuses that one itself, so the check uses an EGID action now.
- Refused keys count as a visitor, so the shield answered 429 in place of 401. The check clears that counter first.
- The search for keys read whole log tables and did not end. The keys are made in the run, so rows from before it are left out.

## What stays open

- Nobody watches the logs yet: there is no server. Moving them off the server is part of the hosting work.
- A key works from any address. A list of allowed addresses for each key belongs to the hosting work too.
