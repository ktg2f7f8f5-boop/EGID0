# Supplier payments, queued work and API keys

**Date:** 27 December 2026. **State:** TESTED. Not reviewed by an outside specialist, and not accepted by the owner yet.

These checks are part of the EGID test set. They run on every pull request, on the pushed commit, in the workflow
`EGID Frappe v16 browser acceptance`. Each prints one line for each case with the server's own words. They use synthetic data only.

| Check | What it does |
|---|---|
| `egid_core.tests.payment_acceptance.run` | Every way to pay a supplier: real ERPNext documents, real HTTP, two processes with two database connections |
| `egid_core.tests.queue_acceptance.run` | Real workers: a stopped account, a crash after the effect, a second delivery, two runs at once |
| `egid_core.tests.tenant_acceptance.run`, case S12 | An API key before and after its account is stopped, beside a session, revoked, with a role taken, and in the middle of a request |

## The rule for payments

> No stored payment to a supplier names an account that was not approved and open when the payment was submitted. A refused payment leaves
> nothing in the books.

`Payments.invariant` checks this over everything that the run stored. The guard is `guard_payment` in `master_data.py`.

**What counts as approved.** Being on the supplier's file proves nothing. There must be an applied `EGID Supplier Change` for this account and this
supplier, and the bank, IBAN, account number and branch of the account must still be the approved ones.

| State | Meaning | Can it be paid? |
|---|---|---|
| Approved | An applied change says the same as the account | yes |
| Never Approved | On file from before the guards, or made in the database | no |
| Changed After Approval | The account no longer says what was approved | no |
| Closed | Replaced by a newer account | no |

**Where it runs.** On every save, again on submitting, and on a change after submitting. This covers the forms, the API, file import and code that switches
the checks of a save off.

| Way | Rule |
|---|---|
| Payment Entry that pays | an approved account is required |
| Payment Request | an approved account is required. Bank data typed by hand is refused, or replaced by the approved data |
| Payment Order | each row needs its supplier and an approved account. The journal entry that it writes takes the account from the row |
| Journal Entry | required when a supplier's row is debited and a bank or cash account is credited |
| Purchase Invoice marked as paid | refused. It would pay with no bank account at all |

**Two at the same moment.** The payment locks the row of the bank account (`select … for update`) until it is stored, and an approved change locks the same row.
If the change comes first, the payment waits, sees the closed account and is refused. If the payment comes first, the change waits and closes the
account afterwards. Both orders are checked, with the order of the steps.

**Accounts from before.** Nothing was approved or moved automatically. The report *EGID Supplier Accounts* lists each account with its state, and the
management page counts those that cannot be paid. The way back is an ordinary `EGID Supplier Change` with its three people. It closes the old
account and opens an approved one.

### What stays open

Each of these is a way that the rule above does **not** cover: a direct expense, a clearing account, another party type, our own bank accounts, and the database password.

- **The finance officer cannot record a payment alone.** The role may submit payments but cannot read the ledger accounts, and ERPNext's `Accounts User` alone
  is refused by EGID. A person needs both. This is closed and safe, but the owner has to decide who pays.
- A direct expense entry that names no supplier (debit an expense, credit the bank) cannot be recognised as a payment to a supplier. The same goes for
  two entries through a clearing account, and for a supplier who is paid under another party type.
- EGID sends no money. The bank transfer itself happens outside, so whoever makes it has to read the account from the submitted payment.
- The password of the database goes around all of this.
- Our own company's bank accounts have no approval step.

## Queued and repeated work

| Kind | Whose work it is | When that account is stopped |
|---|---|---|
| Queued by a person | that person | refused, also when the account was opened again before it starts. A running one stores nothing |
| Queued by a person's work after it switched to Administrator | the person, noted on the job as `egid_origin` and passed on | the same |
| Auto Repeat and Auto Email Report of a person, which the scheduler runs as Administrator | the owner of the record | paused before the scheduler's next job. Somebody has to turn it on again |
| EGID's own scheduler work | nobody | not affected |

EGID's own scheduler work: licence expiry, late steps, recovery codes, consultation start, weekly summary, log seal, clearing of ended sessions.

**Once only.** Reminders and the log seal lock one row first and then read past the start of their transaction, so two runs at the same moment give one
result. Before this, two runs told a person twice, and two seals over the same hours made the log look broken. A recovery message leaves the system and cannot be taken
back, so each request carries a ticket that works once. If the worker dies between using the ticket and sending, the person asks again.

After a stop and a new start in the database itself, queued work stays refused until the person signs in or uses their key again.

## API keys

Keys are closed unless the server names the account (`egid_api_users`). Every request with a key passes the same place before anything runs:
Frappe checks the key, then `bot_shield.guard_api_keys`, then `account_sessions.guard_token`. The account is checked again inside the transaction, just
before a write is stored. In that same place the key itself is asked about again, under a lock: a key that was replaced or removed, or an OAuth token that was
revoked, while its request ran, gets 401 and stores nothing. `egid_shield.log` gets the account, the address, the path and the result of each such request, and no part of the key.

**Found on the way:** outside development Frappe keeps errors only, so `egid_shield.log` and `egid_security.log` stayed empty on a real server although the code
wrote to them. `logs.py` now sets their level itself. S12 causes a known harmless event and reads it back from the right file, because an empty log proves nothing.
The files are readable for the server's own account and its group only (`0640`; they took the machine's default before), each event is one line, and S12 looks for every key
it made in all log files of the server and in seven log tables of the site.

## Live connections

A connection closes at once when EGID stops the account, and usually within about 2 seconds when the database did. **It is not immediate in every case.**
If the live-updates server cannot get an answer about the account (the web server or Redis is down), it waits 60 seconds and then closes every
connection. In that time a stopped account can still receive live messages. It cannot read or write anything through the web server.
