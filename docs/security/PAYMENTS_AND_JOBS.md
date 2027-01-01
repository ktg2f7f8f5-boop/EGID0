# Supplier payments, queued work and API keys

**Date:** 27 December 2026. **State:** TESTED. Not reviewed by an outside specialist, and not accepted by the owner yet.

These checks are part of the EGID test set. They run on every pull request, on the pushed commit, in the workflow
`EGID Frappe v16 browser acceptance`. Each prints one line for each case with the server's own words. They use synthetic data only.

| Check | What it does |
|---|---|
| `egid_core.tests.payment_acceptance.run` | Every way to pay a supplier: real ERPNext documents, real HTTP, two processes with two database connections |
| `egid_core.tests.company_bank_acceptance.run` | Our own bank accounts: every kind of change, every way around it, and every way to pay with an account that is not approved |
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

**Three people, and the server writes.** A supplier is paid through an `EGID Supplier Payment`. Nobody can write the ERPNext payment entry by hand, whatever ERPNext rights they have.

| Step | Who | What the server checks |
|---|---|---|
| Write and submit | a finance officer | our own open bank account, an approved account of the supplier, the invoice and what is still owed, no second request for the same paper |
| Review | a second finance officer, never the writer | |
| Decide | the owner, who took no earlier step | |
| Pay | a finance officer | everything again, under locks, at the moment of booking. The account must still be the one that was approved |
| Withdraw | finance, before it is paid | |
| Reverse | the owner | ERPNext keeps the entry and its reversal |

**No right on the chart of accounts.** The finance officer cannot read, list or open ledger accounts, and cannot create a payment entry. The ledgers come from our bank account and from the
supplier. The server books as itself for those lines of code only, and the entry names the person who paid. Reading the ledger is tested apart from asking and from approving.

**Asked twice.** Paying again answers with the payment that is already there. Two people who pay at the same moment book one entry. If the process dies after the entry was written and
before it was stored, nothing is left, and a new try books it once.

| Other way for money to leave | Rule |
|---|---|
| Payment Entry to a supplier, written by hand | refused |
| Journal Entry that debits a supplier and credits a bank or cash account | refused |
| Purchase Invoice marked as paid | refused |
| Payment Request, Payment Order | an approved account is required. They move no money in the books |
| Any other Payment Entry that pays, and any other Journal Entry that credits a bank or cash account | only the server submits it, after an `EGID Payment Release` |
| Transfer into an approved bank account of ours | somebody other than its writer has to submit it, without changing its contents |
| Journal Entry that lowers what we owe a supplier | the same |
| Any other document that would credit a bank or cash account, such as a returned sale paid out | refused |

The guard runs on every save, again on submitting, and on a change after submitting. This covers the forms, the API, file import and code that switches the checks of a save off.

**Two at the same moment.** The payment locks the row of the bank account (`select … for update`) until it is stored, and an approved change locks the same row.
If the change comes first, the payment waits, sees the closed account and is refused. If the payment comes first, the change waits and closes the
account afterwards. Both orders are checked, with the order of the steps.

**Accounts from before.** Nothing was approved or moved automatically. The report *EGID Supplier Accounts* lists each account with its state, and the
management page counts those that cannot be paid. The way back is an ordinary `EGID Supplier Change` with its three people. It closes the old
account and opens an approved one.

### What stays open

| Way | What protects it now | What is left |
|---|---|---|
| Direct expense that names no supplier | a second person has to submit it | nothing recognises that the money really goes to a supplier |
| Two entries through a clearing account | the entry that takes the money out needs a second person | the two entries are not connected |
| The supplier entered as another party type | a second person | the same person or company under two names is not recognised |
| Our own bank accounts | three people, see below | the bank's paper is checked by a person. Nothing asks the bank itself |
| Cash accounts | a second person when money leaves | no approval step for adding a cash ledger |
| Password of the database | nothing in the application | who holds it, and changing it after use, belongs to the hosting work |
| Money received | ERPNext's own rights, as before | no EGID step |
| The bank transfer itself | EGID sends no money | whoever makes it reads the account from the booked payment |

A company needs **two finance officers and an owner** to pay a supplier. The owner has to name them.

All ways together, with what stops each: [MONEY_MAP.md](MONEY_MAP.md). What was refused, and by which rule: [REFUSAL_LOG.md](REFUSAL_LOG.md).

## Money for anybody but a supplier

Expenses, wages, refunds to customers, owners' drawings and cash taken from the bank.

| Step of an `EGID Payment Release` | Who |
|---|---|
| Write the Journal Entry or Payment Entry as a draft | an accountant |
| Ask, naming the receiver, the receiver's account, the reason and the paper | a finance officer |
| Compare draft and paper | another finance officer, who neither wrote nor changed the draft |
| Decide | the owner, who took no earlier step |
| Submit that draft, once | the server, when finance presses "Pay Now" |
| Reverse a wrong booking | the owner |

- What is approved is the draft itself. Receiver, ledgers and amounts are sealed when finance asks and compared at the review, the decision and the payment, and once more after ERPNext submitted.
- The reviewer and the owner read the entries as the server takes them from the draft.
- A receiver that is a supplier, by name, bank account or tax number, is refused: suppliers are paid through their own request, where the account was approved.
- One paper is paid once in a company.
- Between our own approved accounts nothing leaves the company, so there a second person is enough.

## Our own bank accounts

> No money moves in the books on a bank ledger, in or out, unless it belongs to an account of ours that the owner approved and that still says what was approved.

| Step of an `EGID Company Bank Change` | Who |
|---|---|
| Write and submit, with a reason and where the bank's letter is kept | a finance officer |
| Check it against the bank's letter | a verification officer, who took no earlier step |
| Decide | the owner, who took no earlier step |
| Write to ERPNext | the server alone, in the same transaction as the decision |

| Change | What happens |
|---|---|
| New Account | the bank account and its ledger open when the owner agrees. Nothing exists before |
| Change Account: bank, IBAN, number, branch, currency | a new account with its own ledger opens and the old one closes. Its data and its entries stay as they were |
| Confirm Account | for accounts from before this step: the owner approves one as it stands |
| Make Default, Disable, Enable Again | on the account itself |
| Delete | only when nothing ever used the account. Otherwise it is disabled |

The record keeps the old and the new data, the default account before, the reason, and who did what and when. The next person is told at each step, and the people before are told of the
result. One change at a time waits for an account, and an account that changed while a request waited cannot be approved.

**What the guards refuse to everybody,** also with every ERPNext right and with permission checks off: adding, changing, renaming, joining or deleting one of our accounts, by form, API, import or
ERPNext's own bank connection; renaming its bank; changing the currency or kind of its ledger, or joining that ledger with another; joining two
companies; and ERPNext's Transaction Deletion Record, with which one system manager could delete the ledger, the accounts and their approvals together.

**The last gate** is on the ledger entry itself (`guard_ledger_entry`). Whatever document writes to a bank ledger passes it, also a kind that nobody thought of.

- A **closed** account may still hold money. It leaves for an approved account of ours only, and somebody other than its writer submits that.
- An old payment can still be **cancelled** after its account closed.
- After a Change Account the **balance stays on the old ledger** until somebody books that transfer.

**Accounts from before this step can move no money until the owner confirms them,** and neither can a bank ledger that has no bank account. The management page counts them.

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
If the live-updates server cannot get an answer about the account, because the web server or Redis is down or hangs, it waits 60 seconds and then closes every
connection. In that time a stopped account can still receive live messages. It cannot read or write anything through the web server.
Tried with a web server that was really stopped and a Redis that was really frozen: [stage 04](../stages/STAGE-04.md).
