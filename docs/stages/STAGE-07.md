# Stage 07: attack on the way money leaves

**Goal:** find every way to pay without approval or to change who receives the money, prove it, close it, and keep lawful work running.
**Date:** 27 December 2026 (UTC). **State:** TESTED for the ways named as closed. Not VERIFIED by anyone independent, not ACCEPTED_BY_OWNER. Synthetic data only.
**Map:** [MONEY_MAP.md](../security/MONEY_MAP.md).

Each attack was written and run against the unrepaired code first. The list with the results before and after is kept with the evidence.

## Package 1: one person was enough, or contents changed after the check

| Fault | Cause | Repair |
|---|---|---|
| The second person could change receiver and amount in the call that submits | the guard asked who submits, not what changed | whoever changes the contents in that call counts as the writer |
| One accountant could refund a customer in cash or from the bank with a returned sales invoice, or take cash as "change" of a sale | the guard knew payment documents only | the ledger entry asks whether the document may take money out |
| The receiver's name in a booked payment could be changed | ERPNext lets those fields change after submitting | receiver, ledgers and amounts of a booked payment stay |
| One accountant could make a supplier's debt go away, or move it to a clearing account | no money left, so nobody asked | a second person submits it |
| One person could book money and then cancel the entry | cancelling had no rule outside supplier payments | somebody else cancels |
| A cash ledger could lose its kind and with it every check | the guard looked at our bank accounts only | a ledger that holds entries keeps its kind |
| A refused attempt left no trace: the person saw a message and nothing else | the guards refused without writing it down, and a database entry would go with the rollback | one line in the security log: who, which record, which rule. No amounts and no account numbers |
| **Lawful work was stopped:** an approved advance could not be matched with a later invoice | the guard refused every later change of a supplier payment | matching is allowed, because it changes neither receiver nor amount |

Package 1 left seven ways open, each printed as `STILL OPEN` by the run: an expense from the bank or from cash, money parked on a clearing account, a supplier paid as a customer, a payment to a
shareholder or an employee, and an amended entry with another receiver. All seven had one cause.

## Package 2: two accountants were enough, and the owner never saw it

**Cause:** outside suppliers, ERPNext knows no approval by an owner. A second accountant submitted, and that was all.
**Repair:** [`EGID Payment Release`](../security/PAYMENTS_AND_JOBS.md). The draft is sealed, a second finance officer and the owner decide on it, and only the server submits it.
The list of ways that are still open is empty after this package.

## Package 3: a refusal that nobody can find again is not proven

**Asked by the owner:** each refused attempt on money leaves one lasting record, nobody can change it, and the tests look for the record and for the right rule, not only for the message.
**Found on the way:**

| Fault | Repair |
|---|---|
| Refusals by our guards were a line in a file that is replaced after a while. Refusals by Frappe itself, in bulk actions and in imports left nothing | [one record each](../security/REFUSAL_LOG.md) in the governance log, by a connection of its own |
| Bulk actions answer 200 and hide what was refused | each failed document is recorded |
| A refusal for lack of a role did not say which document it was about | it does |
| The number of a refused new document goes to the next one, so the record seemed to be about that one | `(not stored)` |
| Administrator could add a false record to the governance log | only the code that writes the log can |
| Some attacks of package 1 were refused at an earlier step after package 2, so they proved nothing any more | each attack has to reach its own step, and the rule that must refuse is named for each |

## Package 4: the person behind the account

**Attack:** somebody who only administers accounts, alone, over HTTP. **Before the repair seven of nine ways ended with the owner's approval of a payment:** the owner's password set in two ways, the owner role given in three ways,
the owner's account renamed, and acting as the owner. A key and a token were refused already.
**Repair:** [money seats](../security/MONEY_SEATS.md). A role is not enough any more. The holder sets a password of their own, tells the owner a code, and the owner confirms.
Whatever changes the password, key, roles, address or name afterwards breaks the seat, in whichever way it was changed.
**Also tested:** a link from an e-mail, a seat written or moved by the administrator, two puppets that confirm each other, wrong codes, a change between asking and deciding, work in the queue, and the lawful way.

## Package 5: what was left on the list

**Found:** whoever booked a cash sale could cancel it alone, so that cash received disappears from the books. **Repair:** somebody else has to cancel it, as for other receipts. A credit sale is not affected.
**Tried and held:** a release imported from a file as already approved, the ledger of a payment written again, signing in with two steps.
The whole assessment is in [RED_TEAM_REPORT.md](../security/RED_TEAM_REPORT.md).
