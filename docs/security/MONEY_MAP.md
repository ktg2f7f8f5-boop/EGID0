# How money can move, and where each way is checked

**State:** TESTED by the people who wrote it, on synthetic data. This is an internal attack on our own code. It is not an independent penetration test.
Every line of the lists below is a case in `egid_core.tests.money_attack_acceptance`, or in the check that the line names. The attackers there are finance officers with ERPNext's
widest accounting rights, and no permission check is switched off for them.

## The points where rights are enforced

| Point | Code | What passes here |
|---|---|---|
| Role of the person | `security.require_*`, permission hooks | each step of an EGID request, each read and write of a financial document |
| The request | `EGID Supplier Payment`, `EGID Company Bank Change`, `EGID Supplier Change` | who asks, who reviews, who decides |
| The document | `guard_payment` on Payment Entry, Journal Entry, Payment Request, Payment Order, Purchase Invoice | saving, submitting, a change after submitting |
| Cancelling | `guard_payment_cancel` | Payment Entry, Journal Entry |
| The ledger entry | `guard_ledger_entry` on GL Entry | **every** document that books, also one that nobody thought of |
| What stands behind | `guard_bank_account`, `guard_ledger`, `guard_supplier` and the rename guards | bank accounts, ledgers, suppliers, banks, companies |

## The ways, and what stops them

| Way | One person | Two accountants, no owner | Changing the receiver |
|---|---|---|---|
| Payment to a supplier | refused | refused, only through the request | the approved account is compared again at the payment |
| Expense without a supplier, by journal | refused | **open**, see below | contents changed in the submitting call: refused |
| Clearing account: a supplier's debt moved there | refused | **open** for the money that leaves later | the same |
| Party type changed to customer, shareholder or employee | refused | **open** | the same |
| Payment Request, Bank Reconciliation Tool, file import, Auto Repeat | refused | they end in the documents above | the same |
| Returned sale paid out, change given on a sale | refused | refused: only a payment entry or a journal entry takes money out | |
| Purchase invoice marked as paid | refused | refused | |
| Payment Reconciliation, credit note, debit note | they match, and move no money | | receiver, ledgers and amounts of a booked payment cannot change |
| Cancel | not by the person who booked it | | |
| Cancel and amend | refused | **open** for an expense | |
| Ledger of a cash account given another kind | refused once it holds entries | refused | |
| Wiping or joining the books of a company | refused for everybody | refused | |
| Database password | **open** (M2) | | the state of an account shows it afterwards |

## Open after this package

Seven attacks still succeed with **two** accountants and without the owner. The run prints each as `STILL OPEN` and does not count it as passed. They need an approval by the owner for every
payment that is not for a supplier, which is the next package.
