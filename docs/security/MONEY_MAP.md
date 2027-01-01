# How money can move, and where each way is checked

**State:** TESTED by the people who wrote it, on synthetic data. This is an internal attack on our own code. It is not an independent penetration test.
Every line of the lists below is a case in `egid_core.tests.money_attack_acceptance`, or in the check that the line names. The attackers there are finance officers with ERPNext's
widest accounting rights, and no permission check is switched off for them.

## The points where rights are enforced

| Point | Code | What passes here |
|---|---|---|
| Role of the person | `security.require_*`, permission hooks | each step of an EGID request, each read and write of a financial document |
| The request | `EGID Supplier Payment`, `EGID Payment Release`, `EGID Company Bank Change`, `EGID Supplier Change` | who asks, who reviews, who decides |
| The document | `guard_payment` on Payment Entry, Journal Entry, Payment Request, Payment Order, Purchase Invoice | saving, submitting, a change after submitting |
| Cancelling | `guard_payment_cancel` | Payment Entry, Journal Entry |
| The ledger entry | `guard_ledger_entry` on GL Entry | **every** document that books, also one that nobody thought of |
| Every record, whoever writes it | `site_code.site_code`, `site_code.unchecked` | no code, no message, task rule or tracker on money, no import that skips the checks |
| The papers | `papers.keep`, `papers.no_share` | a file behind a record stays, and no record is opened by a share or a link |
| Each request and job | `exports.guard_exports`, `templates.py`, `behind_tables.py` | no copy of the whole site, no template beyond the rights of its reader |
| What stands behind | `guard_bank_account`, `guard_ledger`, `guard_supplier` and the rename guards | bank accounts, ledgers, suppliers, banks, companies |

## The ways, and what stops them

| Way | One person | Two accountants, no owner | Changing the receiver |
|---|---|---|---|
| Payment to a supplier | refused | refused, only through its request | the approved account is compared again at the payment |
| Expense without a supplier, by journal or payment entry | refused | refused, only through a release | the draft is sealed, and compared at each step |
| Clearing account: a supplier's debt moved there | refused | possible, and moves no money; the money that leaves later needs a release | the same |
| Party type changed to customer, shareholder or employee | refused | refused; a release refuses a receiver that is a supplier | the same |
| Payment Request, Bank Reconciliation Tool, file import, Auto Repeat | refused | they end in the documents above | the same |
| Returned sale paid out, change given on a sale | refused | refused: only a payment entry or a journal entry takes money out | |
| Purchase invoice marked as paid | refused | refused | |
| Payment Reconciliation, credit note, debit note | they match, and move no money | | receiver, ledgers and amounts of a booked payment cannot change |
| Cash sale booked, then cancelled so that the cash disappears from the books | refused: somebody else has to cancel it | possible, by the second person | |
| Server scripts and the system console | server scripts are off and are not written on the running site, the console is closed to everybody but the server's holder | | |
| Ledger of a payment written again (Repost Accounting Ledger) | accounts, amounts and receiver stay the same | | |
| Cancel | a released or requested payment: the owner only. Others: not by the person who booked it | | |
| Cancel and amend | refused | refused, the amended draft needs its own release | |
| Ledger of a cash account given another kind | refused once it holds entries | refused | |
| Wiping or joining the books of a company | refused for everybody | refused | |
| An administrator of accounts takes the owner's or finance's account, or gives the role to their own | refused: every step needs a [money seat](MONEY_SEATS.md) that the owner confirmed | refused | |
| A script, a setting, a package, a message or a template that acts for somebody else | refused, [stages 11 to 17](../stages/README.md) | refused | refused |
| Database password | **open** (M2) | | the state of an account shows it afterwards |

## What no software here can stop

- Three people who agree with each other, one of them the owner.
- A supplier under a new name, a new account and no tax number. The reviewer and the owner have to notice it.
- Money received in cash and never written down. Only counting and the bank's own statement show it.
- A transfer between our accounts whose two amounts do not fit, in two currencies. A second person submits it, and the bank's statement shows it.
- Whoever has the database password or the server.
