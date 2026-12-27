# Stage 03: paying a supplier with three people and one server

**Goal:** a finance officer asks for a payment without any right on the chart of accounts, and nobody but the authorised way on the server writes the payment entry.
**Date:** 27 December 2026 (UTC). **State:** TESTED. Not VERIFIED by anyone independent, not ACCEPTED_BY_OWNER. No real payment was made: the data is synthetic.
**Base:** stage 02.

## Faults found, cause, repair

| Fault | Cause | Repair | Proof |
|---|---|---|---|
| One person could record a payment to a supplier | the guard checked the account, not the people | `EGID Supplier Payment`: write, review, decide, pay | payment check, "request step" |
| Paying needed rights on the whole ledger | ERPNext checks the ledger for whoever saves the entry | the server books, the person is named on the entry | payment check, "ledger" |
| Other money could leave through one person | nothing asked for a second one | whoever wrote the entry cannot submit it | payment check, "second person" |

## What was tried

- Each step by each of eight people, first directly, then over HTTP with a session and with an API key. Every refusal left the books as they were.
- The ledger read in five ways, apart from asking and approving. Finance gets 403 on all of them.
- One request paid twice at the same moment, paid and withdrawn at the same moment, the same paper sent twice at the same moment.
- The process dies, or fails, after the entry was written. Nothing is left, and the next try books it once.
- The supplier's account changes after the approval, before and during the payment.
- A key of a stopped account cannot pay. Another officer's key can.
- The whole way in the Desk itself with six people: 18 checks, by hand of a browser.

## Repairs of the checks themselves

- One count looked for an empty voucher name and found 43 old rows that have none. It looks for a name that no entry has.
- One line asked for "at least 8" payments, a number that belonged to the old check. It compares with the number of paid requests now.

## What stays open

See the table in [PAYMENTS_AND_JOBS.md](../security/PAYMENTS_AND_JOBS.md): direct expenses, clearing accounts, other party types, our own bank accounts, the database password, money received.
The owner has to name two finance officers. Only payments in the company's own currency are supported.
