# Stage 18: who may do what

**Goal:** the rights on the records of EGID and of money do not change on the running site. Found in the closing review, by accident: a check that was stopped halfway left one line of rights behind, and the owner could no longer confirm an account.
**Date:** 28 December 2026 (UTC). **State:** TESTED by its own authors. Not VERIFIED by anyone independent, not ACCEPTED_BY_OWNER. Synthetic data only.
**Base:** stage 17.

This is not the release gate that is called Stage 8. That one is open.

## What was open

An administrator of accounts could do this alone, and our governance log kept nothing of it:

- With one line, take from the owner the requests for a money seat. Frappe puts such a line in place of all rights that came with the application.
- Take from the owner a payment that waits for the owner's decision.
- Hide that payment from the owner by a limit to another single record.
- Switch off the role of the owner.
- Open to themselves the request that changes a supplier's bank data, also under a new role with a harmless name.
- Put the rights of a booked payment back to those of ERPNext.

Payments, supplier payments, receipts and commissions stayed closed to the administrator even then, because a second rule asks for the role by name.

| Raw output before the repair | SHA-256 |
|---|---|
| `before-repair-opened-second.txt` | `b0640526bd2158406e94ae1053bdbbfed89351e30e271f16b8f508dfbc6861b7` |
| `before-repair-shut_out-second.txt` | `b83d9e3101a568dc1a2b44e379a2f0b209a7ba21a77ea1923d9a6fad8fef34db` |

**Did not work before the repair either:** deleting the role of the auditor. Frappe stops it because records point to it.

## The repair (`egid_core/site_code.py`)

- Lines of rights on records of EGID and of money are not written, removed or reset on the running site. They come with the application.
- A role of EGID is not switched off, deleted or renamed there.
- Nobody of the staff is limited to single records.
- Each refusal is recorded. Rights on other records, new roles, and limits for other people work as before.

## Corrected checks

- Synthetic accounts now have one language. Before, 56 lines in three suites (sale 42, earlier stages 9, company accounts 5) compared English words and failed on an Arabic site. In each of them the attack was refused without harm.
- The check of the log seal counted seals. It now measures whether two seals cover the same hours, which is the question. One run had found two seals. The likely cause, read in the code, is that the second sealed the seconds after the first. That run did not print the hours, so this is not proven.

## What stays open

- A limit to single records that was written before somebody joined the staff stays. The management page does not show it yet.
- Taking the role from the owner's account is still possible for an administrator. The seat ends with it.
