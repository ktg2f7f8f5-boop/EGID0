# Stage 09: attack on a sale, from the published asset to the commission

**Goal:** what somebody approved in a sale stays as it was approved, nobody approves their own work, and no sale ends without its commission. The lawful way works from end to end.
**Date:** 27 December 2026 (UTC). **State:** TESTED by its own authors. Not VERIFIED by anyone independent, not ACCEPTED_BY_OWNER. Synthetic data only.
**Base:** `f4a03bbe486a4ee859a7ab67d3726ad3ba716855`, the end of stage 07, with its four workflows successful: 52175853093, 52175853082, 52175853080, 52175853092.

The rules are in [DEAL_CHAIN.md](../security/DEAL_CHAIN.md).

## Faults found, before any repair

Each attack ran on the unrepaired code first. 29 of them changed the database. The raw output is `deal-attacks-before-repair.txt`, SHA-256 `23daf983b60e4303603ec06c694aa3f2bc92e4a71b04a9055fb6c71d841b3ff2`.

| Fault | Cause | Repair |
|---|---|---|
| A broker alone lowers the commission of an approved mandate, in five general ways, also after the deal is complete | the list of fixed terms had left out the rate, basis, currency and dates | every term is fixed once the mandate is sent |
| A mandate changes while it waits, and the approver approves something else | nothing was fixed before the approval | the same, with a way back to draft. The button sends the version that was on the screen |
| The price of an accepted offer is lowered, and the deal follows it | only its status was guarded | fixed once accepted |
| A case is closed as won without a deal, so no commission is due | the list of steps allowed it | only a completed deal does that |
| The same asset is sold twice | nobody looked at other deals | refused until it is published again |
| An offer under a mandate that has ended | the date was never read | refused |
| Finance writes a payment date and an invoice on a commission by hand | the form hid the fields, the server took them | refused |
| One finance officer confirms the receipt that the same person wrote | nobody compared them | another officer |
| One transfer counts for two commissions, and nobody notices | the reference was compared within one commission only | the other commission's number has to be in the note |
| An administrator who takes the owner's account approves contract texts and publications | seats covered payments only | every decision of the owner needs a seat |
| An administrator of accounts makes a broker, or takes one over, and approves its mandate alone | the same person makes accounts and approves mandates | the owner confirms each broker's account once |
| Price, area, texts and place of a published asset change without the owner | only the steps were guarded | a pause and a new approval |
| Refusals in a sale left no record, and `frappe.client.bulk_update` hid refusals of payments too | the record covered payments, and one bulk action | both covered |

## Work that was not possible, and is now

These had passed their own tests, because the tests replaced a part or did not use the form.

- **The owner could not approve any commission receipt.** The approval also writes the commission, and that record accepted finance officers only. No commission could ever become "Paid".
- **The owner had no button for it either.** The step existed for programs only. A check now looks for steps of a sale or a payment without a button.
- **Nobody could pause a published asset in the Desk.** The step had no button. The new rule on published facts would have locked the officers out.
- **The Desk could not save an approved mandate or a reviewed asset**, not even a note. A date that the form sends as text counted as a change.

## Found afterwards, by a scan of the repaired code

Every role tried to change every field of each kind of record, in each state that the test site holds.

- **The first repair against a second sale could be avoided.** It exempts leases, and the broker could call the second case a lease. Now the approved mandate says what it is.
- A closed case could be changed, also who opened it.
- The approver's own button "Return to Draft" was refused by the server. The first check had tried it as the broker only.
- A case could not be closed as lost once its asset was paused.
- **The public site showed only the fifty newest assets.** The fifty-first pushed the oldest one out of sight. The clean run and GitHub run 52185404445 found it on `be1eecb7`: the attacks had published 56 assets, and the browser test missed its plot. Every page of the site now loads all of them. The attacks themselves had passed (101 checks).

## Faults of the check itself

In its first run assets were not stored before they were attacked, and one attack stopped at a wrong type. Both looked like "no harm". An attack passes only when the right rule is named, so they were not counted. That output is kept.

## The same moment

Six steps were pressed by two people at once, three turns each. No asset was sold twice, and no money was counted twice, already before this repair.
But the second sale of one asset was stopped by a deadlock in the database with error 500, not by the rule: `deal-same-moment-before-repair.txt`, SHA-256 `3cc20c16168bcd308a53d65195e5cb5a2d2b7a82d8d8f0e999b27608b2723f43`.
Now the asset is locked first, and the second one is told that it was already sold.

## What stays open

- **A decision of the owner:** whether a second person compares the signed contract before a deal counts as complete.
- No outside penetration test. No journey was accepted by a real user.
- Commission rates and contract texts wait for the lawyer and the owner.

## Stage 07, written down afterwards

Merged with #152 to #156, last commit `f4a03bbe486a4ee859a7ab67d3726ad3ba716855`, tree `9be012466230b11ccee669e228498f30d5f3c007`, the same tree that was tested as `92929ec9c1adb915ff9d8388734166787713279f`.

## Merge

Merged with #157 as `b6209778045213cc498e4d62bcac4bad9048bd3a`, the same tree that was tested as `c37341e9d36e0dd77009063320e7ac78d3086cc3`. Its workflows: 52187029383, 52187029454, 52187029409, 52187029386, all successful.
