# Stage 17: what stands in no table

**Goal:** the pages of Frappe that read past the tables show no more than their reader may see. Found by looking at the pages that the marker search of [stage 13](STAGE-13.md) could not cover.
**Date:** 28 December 2026 (UTC). **State:** TESTED by its own authors. Not VERIFIED by anyone independent, not ACCEPTED_BY_OWNER. Synthetic data only.
**Base:** stage 16.

## What was open

- An administrator of accounts read the contents of waiting jobs. A sign-in code sent to somebody's phone stands in such a job. Shown with a synthetic message; no real gateway was used.
- An administrator of accounts read a payment that the account may not open, by comparing it with its earlier version.

| Raw output before the repair | SHA-256 |
|---|---|
| `before-repair-jobs.txt` | `efac9e80670fb668ed8235dc668c5324ade32058bd5dfac44a92e2528c4511ee` |
| `before-repair-comparison.txt` | `f90234fdefcc730e032596411895efcc35948924f70a994e669235e6353e1275` |

**Looked at, and not open:** a waiting job could not be cancelled this way, because Frappe does not offer that function to a page. The recorder of all questions to the database is for the server's holder only. No field of our money rules is a custom field, so renaming a field does not reach them.

## The repair (`egid_core/behind_tables.py`)

- A job shows its name, queue and state. Its contents and error text are for whoever holds the server.
- A comparison opens only records that the reader may open. A refusal is recorded.

## What stays open

- An administrator can still stop a running job or clear the failed ones. It was not tried whether a warning to the owner can be stopped in time: **NOT RUN**.
- An administrator can order a copy of a table for faster reports (DuckDB Sync). The copy stays on the server and no way to read it from the site was found by reading the code. It was not tried: **NOT RUN**.
