# Attack on the way money leaves: report

**What it is:** an authorised attack by the project on its own code, in a separate test environment with synthetic data. No real payment, no production data.
**What it is not:** an independent penetration test. Nobody outside has reviewed it. **Stage 8 stays open, and the project is not ready for production.**
**Question:** can money leave without the owner, or go to somebody other than the person who was approved?

## Found and repaired

| # | Finding | Severity | Repair | Pull request | Proof |
|---|---|---|---|---|---|
| 1 | Our own bank accounts could be changed without approval | high | entry, independent review, owner | #151 | `company_bank_acceptance` |
| 2 | One accountant could pay out through documents that are not payments: returned sale, change on a sale, bank reconciliation tool, file import, Auto Repeat | critical | guards on the documents and on the ledger entry itself | #152 | `money_attack_acceptance` |
| 3 | The contents could be changed in the call that submits, or in a booked entry, so that the receiver changed | critical | contents compared; receiver, ledgers and amounts are fixed after submitting | #152 | same |
| 4 | Two accountants could pay anybody but a supplier without the owner: direct expense, shareholder, employee, customer, clearing account | critical | `EGID Payment Release`, sealed contents, only the server submits | #153 | same, with two processes at once and a killed process |
| 5 | A refused attempt left a passing trace or none, also in bulk actions and imports | high | one lasting record for each, written apart from the request | #154 | `refusal_acceptance` |
| 6 | One administrator of accounts could take the owner's place and approve alone, in seven of nine ways | critical | `EGID Money Seat`, confirmed by the owner with a code from the holder | #155 | `takeover_acceptance` |
| 7 | Whoever booked a cash sale could cancel it alone and hide the cash | high | somebody else has to cancel it | #156 | `money_attack_acceptance` |
| 8 | One administrator writes a script or a setting, and a payment is approved in the owner's name. Found later than the rest of this report, in the [reverse review](../stages/STAGE-11.md) | critical | [no code on the running site](SITE_CODE.md) | #159 | `site_code_acceptance`, and a real browser |
| 9 | The proof behind an approved payment could be deleted or replaced by whoever uploaded it. Found in the [reverse review](../stages/STAGE-12.md) | high | a file that a record rests on stays | #160 | `evidence_acceptance` |
| 10 | Every administrator of accounts could download the whole database with its key, or read it through the console. Found in the [reverse review](../stages/STAGE-13.md) | critical | only whoever holds the server | #161 | `export_acceptance` |
| 11 | An assistant with an outside model, or a report by e-mail, worked with the rights of the owner or of finance. It could read, not approve. Found in the [reverse review](../stages/STAGE-14.md) | critical | nothing works in another person's name | #162 | `other_name_acceptance` |
| 12 | One administrator replaced a waiting payment by an approved one with an uploaded package, past every guard. Found in the [reverse review](../stages/STAGE-15.md) | critical | no import without checks | #163 | `messenger_acceptance` |
| 13 | One administrator approved a waiting payment with a text, past every guard, and read payments, the owner's key and the link for a new password. Found in the [reverse review](../stages/STAGE-16.md) | critical | templates with the rights of their reader | #164 | `template_acceptance` |
| 14 | An administrator read sign-in codes in waiting jobs, and a payment through a comparison. Found in the [reverse review](../stages/STAGE-17.md) | high | names only, and the rights of the reader | #165 | `tool_acceptance` |
| 15 | One administrator shut the owner out of waiting decisions, or opened a supplier's bank data, with one line of rights. Found in the [closing review](../stages/STAGE-18.md) | high | rights come with the application | #166 | `rights_acceptance` |
| 16 | One administrator took the owner's role, stopped the account, or set its password, and nothing was recorded. An account that only held the role read the money records, and an old confirmation put back into the database counted again. Left open in stage 19, repair in progress in [stage 20](../stages/STAGE-20.md) | high | the server names one owner, and the role alone gives nothing | #168 | `owner_role_acceptance`, `owner_identity_acceptance` |

**Mistakes in our own checks,** found and corrected on the way, because a wrong check is worse than none:

- Some attacks stopped at an earlier step after a repair and proved nothing any more. Each now has to reach its own step and to be refused by the rule named for it.
- In a clean environment two of the thirteen takeovers were counted as refused although Frappe's limit on new accounts had stopped them. Each takeover now names what has to stop it.
- One test still expected that a second accountant is enough for an expense. It was rewritten for the owner's release, and the old rule has a test of its own where it still holds.

The findings on a sale and on the earlier stages are told in [STAGE-09.md](../stages/STAGE-09.md) (#157) and [STAGE-10.md](../stages/STAGE-10.md) (#158).

Each finding was reproduced by a test on the unrepaired code first. Each pull request carries the results of its exact commit, with the SHA-256 of the raw output. The stages are told in [STAGE-07.md](../stages/STAGE-07.md), all ways in [MONEY_MAP.md](MONEY_MAP.md).

## Would anybody notice?

Each of 138 guards was taken out of the test version. For 126 an attack or a check of behaviour noticed it, for 12 only the list that pins each guard to its place. Details and the tool's own mistakes: [STAGE-19.md](../stages/STAGE-19.md).

## The owner's criteria

| Criterion | Result | Limit |
|---|---|---|
| No way around the approval, or to another receiver | none left among the ways that were tried | a way that nobody thought of |
| Nobody approves their own request | held, also when a role is given in between | people who agree with each other |
| No payment before all approvals | held, also with two requests at once and after a killed process | |
| Every refusal leaves a clear record and no half-booked money | held, also when the recording itself fails | database and disk failing together: only the server's error output |
| Lawful work still works | expense, refund, wages, transfer, advance, correction, return, cancelling, two-step sign-in | small expenses need the owner too |

## Still open

| Risk | State | Who |
|---|---|---|
| The database password, or the server, bypasses all of this. The daily seal shows it afterwards, unless the site's key is taken too | OPEN | hosting: who holds them, and a copy of the log outside |
| Records of the last hour are not sealed yet | OPEN, accepted by nobody yet | owner |
| A supplier under a new name, a new account and no tax number | OPEN, only people can notice it | reviewer and owner |
| A transfer in two currencies whose amounts do not fit | OPEN, a second person submits it | reviewer, bank statement |
| Server scripts are off by default and have to stay off, and so does `egid_allow_site_code` | condition of operation | whoever holds the server |

## Not tested, and therefore not passed

| What | State | What it needs |
|---|---|---|
| A real bank, a payment provider, a real bank statement | DEFERRED | contracts and a test account |
| The e-mail with the link for a new password, through a real mail server | BLOCKED, the link itself was tested | hosting and mail |
| Copy of the governance log and of the backups outside the server | DEFERRED | the storage that the owner chooses |
| The network, the servers and their access rights in production | DEFERRED | hosting |
| Point of sale invoices with an opened till | NOT RUN. By reading the code, their money is booked by a sales invoice, which was attacked | a till that is set up |
| Independent penetration test | DEFERRED | an outside firm |
