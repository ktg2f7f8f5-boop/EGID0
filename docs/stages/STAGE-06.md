# Stage 06: our own bank accounts with three people

**Goal:** nobody alone opens, changes, closes or deletes one of the company's own bank accounts, and an account that the owner did not approve moves no money.
**Date:** 27 December 2026 (UTC). **State:** TESTED. Not VERIFIED by anyone independent, not ACCEPTED_BY_OWNER. Synthetic data only.
**Base:** `efde6d98ca0b7cefb8c8966e763057c65d517d40`, with its four workflows successful: 52153010924, 52153010944, 52153010843, 52153010898.

The rules are in [PAYMENTS_AND_JOBS.md](../security/PAYMENTS_AND_JOBS.md#our-own-bank-accounts).

## Faults found, cause, repair

| Fault | Cause | Repair | Proof |
|---|---|---|---|
| Whoever had the ERPNext right could change where our money sits | the guard looked at suppliers' accounts only | `EGID Company Bank Change`, and the guard covers our accounts | "form", "client", "file import", "bank connection" |
| Payments took any account that was marked as ours | nobody asked who approved it | every payment document asks, and the ledger entry asks again | "payment" cases, each with an approved account beside it |
| A closed account could still get money through code that writes to the ledger under a journal's name | the first version of the last gate trusted the kind of document | money only leaves a closed account, by a document that names that ledger itself | "entries written straight to the ledger" |
| One system manager could delete the ledger, the bank accounts and their approvals with one request | ERPNext's Transaction Deletion Record deletes in the database, past every check of a record | refused, for everybody | "wipe of all records" |
| A payment stored while a deletion waited would not have been seen | an ordinary read shows the start of the transaction | locking reads before a deletion | "Delete, payment first" |

## Repairs of the check itself

In its first run four ways were "refused" by a fault in the test's own data and not by the guard, and the same ways with an approved account failed too. That is how it showed.
A refusal counts only when the reason is the rule that is tested. The runs are kept.

## What stays open

- Somebody with the database password goes around it (M2). The account shows "Changed After Approval" then and moves no money, unless that person also writes an approval into the database.
- The verification officer compares with the bank's letter. Nothing asks the bank.
- Cash ledgers have no such step. A second person submits when money leaves them.
- After a Change Account somebody has to book the transfer of the balance.
- **Before the first payment the owner confirms each account that exists already.**
