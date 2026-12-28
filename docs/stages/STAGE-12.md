# Stage 12: the papers behind an approval

**Goal:** what was approved can still be read as it was, and a record is read only by those whom its own rule allows. Found in the reverse review of stages 01 to 08.
**Date:** 28 December 2026 (UTC). **State:** TESTED by its own authors. Not VERIFIED by anyone independent, not ACCEPTED_BY_OWNER. Synthetic data only.
**Base:** stage 11, `2b94fe667af54db4408bbe166710333bf324b405`.

## What was open

- **The finance officer who uploaded the proof of a payment could delete it, put another paper under the same name, or make it public.** The second officer and the owner had approved it by then, and the receipt still pointed at the same address. Nothing recorded it.
- The project manager could do the same with the decision of an authority behind an approved licence.
- **An administrator of accounts could open one client's request to another client, or to everybody with an account.**
- A public link to a record could be created. In our try the page itself did not show the request, but the link had been stored.

| Raw output before the repair | SHA-256 |
|---|---|
| `before-repair-papers.txt` | `e2ff5c7794f691ae252743379f714368b29af84158818fa9855f32675cb1c11d` |
| `before-repair-shared.txt` | `0d864423dbcecb45ce05d24019783f31948bcdb2f2fe441a1ba7cd4831a94407` |

In `before-repair-shared.txt`, every line after the first says `harm=True`, also where the answer was a refusal. The first share had opened the request already, and all lines used the same one. Only the two lines of the administrator are real. The check now takes a new request for each try.

## The repair (`egid_core/papers.py`)

- A file that a record rests on is not deleted, replaced, made public or moved. Whoever needs another paper puts it into the record first, and the record's own rule decides whether that is still possible.
- Records of EGID, and those of the accounts, are not opened by a share or a link.
- Frappe refuses some of these tries before our guard is asked. They are in the record of refusals as well.
- The management page shows whether something was shared before the update.

## Faults on the way

- The first version compared too late: Frappe moves a file while it validates it. "Made public" still worked, the check showed it, and the guard now runs earlier.
- The first version also ended in an error of its own instead of a refusal.

## What stays open

- Whoever holds the server can still change files on the disk. A changed file no longer fits the fingerprint that Frappe stored with it, but nobody compares the two regularly: **OPEN**.
- An assignment to somebody who may not read the record is now refused, instead of opening the record to that person.
- An e-mail with a public link to one of these records is refused too: **NOT RUN**, no e-mail is connected.

## A failed attempt, kept

The clean run on `a4daabba` failed in 13 of 27 evidence checks, and so did GitHub's browser run 52197808776, although every attack was refused, recorded and without harm. The check looked for the Arabic words of the refusal only, and a new site answers in English. It now accepts both languages, and was run in both.
