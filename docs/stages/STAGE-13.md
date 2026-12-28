# Stage 13: the whole site in one download

**Goal:** an administrator of accounts reads what the rule of each record allows, and no more. Found in the reverse review of stages 01 to 06.
**Date:** 28 December 2026 (UTC). **State:** TESTED by its own authors. Not VERIFIED by anyone independent, not ACCEPTED_BY_OWNER. Synthetic data only.
**Base:** stage 12.

## What was open

The rule of a payment refused the administrator with 403. The same administrator could go around it, with functions that Frappe gives to every System Manager:

- **Download the backup of the whole site**, and with it the site's configuration: the key that opens the stored secrets, and the password of the database.
- **Ask the database directly through the "System Console"**, on both versions of the API. The account of a receiver, and the list of stored sign-in codes, came back.
- **Read the old text of a payment in the list of changes and in the list of deleted records.** A marked payment was searched for in every table, with the eyes of eleven roles. Only the administrator of accounts found it, and only there.

| Raw output | SHA-256 |
|---|---|
| `before-repair-backups.txt` | `a9f0977eddd8a2216b75e745878ec6981a40e64270d6782009487fa949671916` |
| `before-repair-console-all-ways.txt` | `fcf55ddb46dda85c2734834446250f5f3045e11af9ef903197c9e251ace85314` |
| `before-repair-owner-key.txt` | `e65ea4366f497cee6a72fb0b751d608cb454ed6631f935779d98ab2433d3a41d` |
| `before-repair-trail.txt` | `3992179ae31799de527edfa484f183364d4dc45deadd1a4c2945b91b0a0966dd` |

**What did not work, also before the repair:** approving a payment with the key of the owner's own program, taken out of the backup. The answer was 401. Why was not examined, so it is no proof that such a key is useless. Sessions could not be taken either, because Frappe stores only their fingerprint.

## The repair (`egid_core/exports.py`)

The running site refuses backups, their key, and the console to everybody, `Administrator` included, and records each try. Backups are made and carried by whoever holds the server, as [stage 05](STAGE-05.md) describes.

The lists of changes and of deleted records leave out every kind of money record that the reader may not read. Finance still sees the changes beside each payment.

## What stays open

- **If this ran anywhere with real data, whoever administered accounts may have a copy.** No such site is known: the project has run on synthetic data only.
- Whoever holds the server has all of it. The copy outside the server should be encrypted, with the key kept apart.
- An administrator still reads the accounts of people and other records of Frappe. That is the job.
