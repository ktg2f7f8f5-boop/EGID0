# Stage 16: a text that acts

**Goal:** a written template shows the words of its record. It reads nothing that its reader may not open, and it changes nothing. Found by going through every function that Frappe keeps for administrators.
**Date:** 28 December 2026 (UTC). **State:** TESTED by its own authors. Not VERIFIED by anyone independent, not ACCEPTED_BY_OWNER. Synthetic data only.
**Base:** stage 15.

## What was open

- **An administrator of accounts sent one text, and a payment that waited for the owner was "Approved".** Frappe draws a template with its own functions at hand, and a record can be saved from inside the text. This worked at two doors: the preview of a page, and the preview of a notice that was never saved. Shown over HTTP. Whether the money could then have been booked was not tried.
- The same way stored a script that [stage 11](STAGE-11.md) refuses.
- The same way read the receiver of a payment: as a list, a value, a whole record and a question to the database, and through a stored letter.
- The administrator read the owner's stored key, and the link for a new password in the outgoing mail.
- The administrator could silence every message of the site, the owner's warnings included.

| Raw output before the repair | SHA-256 |
|---|---|
| `before-repair-direct-second.txt` | `d1e7b1b3a77accdc03a6ca45e7a1060594f1b8e36e40a0418e82cc45da0cbc85` |
| `before-repair-stored-third.txt` | `69781b0ceb4fddb86c71f013193eb9e6ad18fc12317c4be6fb0364fd23a9b20e` |
| `before-repair-secrets-second.txt` | `6a18f26967adf720fa831f822dbbe5914b0976e239ae0095fe48d6267c8bf3c0` |

**What did not work before the repair either:** three of the four ways to approve a payment from the first door. Frappe allows only reading there for its usual functions. Saving the record itself went past that. A request to another address failed too.

## The repair

- `egid_core/templates.py`: in every request and job, a template asks with the rights of the person who draws it. Free questions to the database and to other addresses are closed. A record in a template can be read and formatted, not saved or deleted.
- `egid_core/exports.py`: reading a stored password, drawing a page from any text and switching off all mail are refused and recorded. Outgoing mail is read only by whoever holds the server.
- `egid_core/site_code.py`: a text that asks the site for records is not stored on the running site, because a scheduled job would draw it with every right.

## What still works

The payment voucher and our mandate contract print the same words as before, compared by fingerprint with the guard loaded. The finance officer and the owner print a voucher over HTTP. Letters with the words of their record work.

## Mistakes in these checks, kept

- The first comparison of printed pages ran without the guard loaded and proved nothing. It was repeated with the guard loaded.
- One run stopped because the queue of the test environment was full (600 waiting jobs). The queue was emptied and the part repeated: `after-repair-lawful-queue-full.txt`.

## What stays open

- An administrator no longer sees whether a letter went out. Whoever holds the server does.
- Of the pages that come with ERPNext, only those with a record in the test data were printed. Sales pages and account statements are **NOT RUN** here.
- The guard replaces functions inside Frappe. After an update of Frappe, `template_acceptance` has to pass before the update is used.
