# Stage 10: the earlier stages, attacked again from the last to the first

**Goal:** every approval still covers what the approver saw, nobody approves their own work, and no request of a client is lost. This time in consultations, contents, policies, licences and projects, which stages 07 and 09 had not attacked.
**Date:** 27 and 28 December 2026 (UTC). **State:** TESTED by its own authors. Not VERIFIED by anyone independent, not ACCEPTED_BY_OWNER. Synthetic data only.
**Base:** `c37341e9d36e0dd77009063320e7ac78d3086cc3`, merged with #157 as `b6209778045213cc498e4d62bcac4bad9048bd3a`. Both have the tree `c30208c36b76f0edf55335c950fbd79df8582236`.

**Check:** `egid_core.tests.review_attack_acceptance`, over HTTP with a session for each role. The attacks were written and run before any repair.

## Faults found, before any repair

35 attacks changed the database.

| Raw output | Harmful | SHA-256 |
|---|---|---|
| `reverse-attacks-before-repair.txt` | 30 | `67ae235347e7b141e1f1902cd23d8f56f5482e9d7c37838799719b7696162308` |
| `texts-and-licences-before-repair.txt` | 3 | `913911ff5a1d04c7d6d452ce00292299b35a65e6c1f752eece5b106ac48f51f0` |
| `approved-licences-before-repair.txt` | 2 | `204e8e7ed98537bc947dc947bd92d4327ec15b1b7cf7ae628fa833c24ef71060` |

| Fault | Repair |
|---|---|
| Whoever writes a finance policy approves it, in the owner's name, in seven general ways, or stores it as approved | only its own step approves or retires it, by another person than the writer |
| The cost of a service changes after the owner approved it, and is still shown as approved | the approvals start again |
| One finance officer records the payment or the fee of a consultation and reviews it, also through the older address | another officer |
| One bank transfer counts for two consultations, or for a consultation and a commission | the other record's number has to be in the note |
| Texts of a service or a template change while they are reviewed, approved or published | the record goes back to draft and is reviewed again |
| Points of approved site content change without the owner, and the text tool replaces an approved line on the page | both wait for the owner. The text tool refuses such a line and names the record |
| Whoever writes a template publishes it | another person |
| The owner approves a contract text or an asset from a page that shows an older version | each button sends the version that was on the screen, and an older one is refused |
| The officer who prepares a licence approves it, or stores it as approved. The manager writes somebody else's name as the reviewer, of licences and of experts | another officer, and the server writes the reviewer |
| The broker rewrites a client's message and phone number | the client's words are fixed |
| A project manager hands a running project to another client | the owner does it, with a reason |

## Work that was not possible, or was lost

- **A client's request was lost with error 500** when another transaction wrote a notice for the same people at the same moment: `client-request-lost-before-repair.txt`, SHA-256 `354c4464cb3dc84b65a9e137bd140d7524db5d9f0601d19204370f6fa52cf94f`. Notices are now written after the request is stored, in one order, and tried again.
- **The owner was never told that somebody waits for a money seat.**
- A rejected consultation kept its hour in the calendar, and an appointment that the client moved stayed confirmed at the old time.
- Moving one of the two dates of a project, or of a licence, ended with error 500: a date was compared with text.

## Found by a scan

Every role tried to change every field in each state of the repaired kinds, and of an industrial asset. The fault with the reviewer's name came from it. A published asset gives way in its internal note only.

## Faults of the check itself

- A first run called the licence attack "no harm", because the scene had no decision document. An attack counts only when the right rule is named, so it was not counted, and was repeated with the document.
- One run of 24 requests at the same moment stored 23 and gave one error 500. It ran beside two other suites on a development site where every request notified about 2,800 synthetic accounts. The cause of that one error was **not recorded**. Alone, with old synthetic accounts switched off, 24 of 24 were stored. The check now prints the server's reason, and the clean environment decides.

- The clean run on `cb7e757d` found five unit tests and one check of our bank accounts that failed. Two called the licence rules without a stored record, one let the same finance officer record and review, which is now refused, one listed the database reads in a fixed order, and the check counted notices before the commit that writes them. The rules stayed as they were, except that a licence without a stored record no longer ends in a program error. The officer who recorded the money is now tried and refused in that test too.
- In the same run the new check left a published service behind, so the browser test counted 17 services in place of 16. The check now takes down what it published.
- One unit test of projects failed on the development site with a deadlock, while other suites ran there. It passes alone, and the clean run did not show it.

## Every address, with other people's records

214 addresses were called in process as each role, first with arguments that point to nothing, then with a real record of each of 47 kinds as client, company, expert, consultant, auditor and visitor, about 50,000 calls. Nobody from outside read or changed a record that was not theirs. `assistant.ask_gemini` was left out because it calls an outside service. This is a scan by its authors, not a penetration test.

## What changes for the staff

- **Two finance officers are needed for consultations too**, not only for commissions and payments.
- Whoever prepares a licence needs a second verification officer for the approval.
- An approved licence is corrected through "On Hold". Changing a published service or template takes it back to draft.
- `bench migrate` is needed: one new field and two indexes.

## What stays open

- A project manager writes down the bids and proposes the winner. The owner decides, and now sees which bids were changed after they were recorded, when and by whom. Nobody compares the numbers with the contractor's own paper.
- The decision of the owner from stage 09, on the signed contract.
- No outside penetration test. No journey was accepted by a real user.
