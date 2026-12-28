# Stage 15: past the guards, in a package or a message

**Goal:** nothing reaches a record without the checks of that record, nobody is told a payment by a side way, and nobody quietly opens another door or stops a watchman. Found by going through every kind of record that an administrator of accounts can write.
**Date:** 28 December 2026 (UTC). **State:** TESTED by its own authors. Not VERIFIED by anyone independent, not ACCEPTED_BY_OWNER. Synthetic data only.
**Base:** stage 14.

## What was open

- **An administrator of accounts uploaded a package, and a payment that waited for the owner was "Approved".** Frappe's import of packages stores records without their checks, so none of our guards was asked. Shown over HTTP. Whether the money could then have been booked was not tried.
- A notice inside the site told the administrator the receiver of a payment.
- A rule that hands out tasks, written on payments, stopped every payment with an error. That was a side effect of [stage 12](STAGE-12.md).
- The daily seal of the log could be stopped or skipped, and any function without arguments could be added as a scheduled job.
- Sign-in through another service, the e-mail and phone gateways, and the scheduler could be changed without a lasting record.

| Raw output before the repair | SHA-256 |
|---|---|
| `before-repair-packages.txt` | `b3671a245f102634628f94400cb9a7605058c7c7ec36976d5400abd557aa7446` |
| `before-repair-messages-second.txt` | `2b8d954485731566f397791920ddc44ba26577a65ab7ee7ea897b1167a6b6b3d` |
| `before-repair-jobs.txt` | `173b1422b2ce609989723f1d7625b3accfe2dc15bc429d63dd55ed92d9c506c5` |
| `before-repair-doors.txt` | `d9e1e11c19fb1cdba0eac5d8fb95ecec43a21ab7133ef5e4601b36ab78e1239c` |

## The repair (`egid_core/site_code.py`)

- Packages are not imported on the running site. Behind that door, an import without checks is refused for every record of EGID, every record of the accounts, and all code.
- Notices, task rules and trackers are not written on records of EGID or on payments. The application's own notices are not touched.
- Scheduled jobs of this application do not change on the running site, and no job is added there.
- Changed sign-in services, e-mail accounts, phone gateways and the scheduler leave a line in the governance log, and the owner is told. They are not refused, because somebody has to set them up.
- The management page lists such rules from before the update.

## What stays open

- **An administrator can still set up a sign-in service or a new account with a finance role, and read as finance.** It is recorded, and money stays closed: that account has no confirmed seat. The alternative is that the owner confirms every role of finance before it may read. That is a decision of the owner.
- The task rule and the tracker were refused after the repair. That they told a payment before was not shown: the first one ended in the error above.
- LDAP is in the same list but was not tried: **NOT RUN**, it needs a directory server.
