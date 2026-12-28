# Stage 19: closing review

**Goal:** go through the finished version once more and ask of every guard: would anybody notice if it were gone?
**Date:** 28 December 2026 (UTC). **State:** TESTED by its own authors. Not VERIFIED by anyone independent, not ACCEPTED_BY_OWNER. Synthetic data only.
**Base:** stage 18.

This is not the release gate that is called Stage 8. That one is open.

## Every guard taken out, one at a time

138 rules that are attached to records, requests and jobs were taken out of the test version one by one. The checks then had to notice.

| Result | Guards |
|---|---|
| An attack or a check of behaviour notices that the guard is gone | 126 |
| Only a comparison with the list of guards notices it | 12 |
| Nobody notices it | 0 |

It took three passes. In the first one, 32 results went unnoticed, and others were noticed only because an older check compares a list. The missing checks were written, and those guards were taken out again.

The 12 that only a list notices:

- Two for expense claims, which are not installed here, and one for `LDAP Settings`, because there is no LDAP server here.
- Submitting, and changing after submitting, for payment requests, payment orders and purchase invoices. The same rule on saving was noticed by an attack.
- Two on lines of rights. Another guard refuses the same attack before them.
- One that only tidies up after a request.

For these 12 no harm was shown without them. That is not a proof that there is none.

New checks: joining two customers, headers of a real answer, counting requests by the true address, a bulk action done by a worker, reports of others, a renamed role, a deleted line of rights, and older lines of rights or two roles that may not be together on 25 kinds of records. `test_guards_in_place` lists each guard and where it stands. Whoever moves one has to change that list, and the review sees it.

| Raw output | SHA-256 |
|---|---|
| `sweep-pass-one.jsonl` | `97806f7615270b6907537fb7d4ae6f3c70a9150429e57a9ff5eee940e65e3966` |
| `sweep-pass-two.jsonl` | `7ff47dbc427ff9d097d30a0cb2ff2c8071f03df8894d53d77af3107b5f7a344d` |
| `sweep-pass-three.jsonl` | `0681cf43f398a7f52a24ef0245193d89cb5b6c3ed7597a713558bbbf1600cf9a` |

**Mistakes of the tool itself,** all kept beside the results: some rules shared one list, so that taking out one took out all; an older rule came back from the cache; Frappe's limit on new accounts and a deadlock were counted as "noticed"; one check left a role renamed. Each affected row was repeated. The tool now proves before and after each check that the guard is really absent.

## What was open

One administrator could hide a waiting payment from the owner in three steps, also after stage 18: take the owner's role away, write a limit to another record, give the role back. All three steps were answered with 200.

| Raw output | SHA-256 |
|---|---|
| `before-repair-shut-out.txt` | `aa06dd503b7afba2c6c7bbb63d18cdaeca45feb2aec493eb81a1705dff976770` |
| `after-repair-shut_out.txt` | `be447c4d02aac400c49b74e29fe4d37644710650a91c1195712c299dcb4c07e3` |

**The repair** (`egid_core/site_code.py`): an account with a limit does not get a role of the staff. The management page shows whether staff accounts with an older limit exist. ERPNext ticks such a limit by itself on the page of an employee. The page is then refused and says which box to clear. Without the box the employee is registered.

## What the guards cost

Measured in the test environment: the rule that looks at every record takes 0.004 ms for a small record and 0.6 ms for an invoice of 50 lines (medians). Saving a small record takes about 1.8 ms.

## What stays open

- Taking the role from the owner's account is still possible for an administrator. [Stage 20](STAGE-20.md) closes that.
- Rules inside a function were not taken out line by line, only the 138 places where a guard is attached.
- No outside reviewer has seen any of this.
