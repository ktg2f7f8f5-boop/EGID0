# Stage 14: the site works in somebody else's name

**Goal:** no program of the site works with the rights of a person who did not write it. Found in the reverse review of stages 01 to 06.
**Date:** 28 December 2026 (UTC). **State:** TESTED by its own authors. Not VERIFIED by anyone independent, not ACCEPTED_BY_OWNER. Synthetic data only.
**Base:** stage 13.

## What was open

Frappe brings assistants that work with an outside language model ("Flow"). An administrator of accounts could write the address of the model, the tools, and **"run as: the owner"**. The assistant then started as the owner, with every tool approved beforehand.

- **It read a payment with the owner's eyes, and handed the text to the outside model.**
- **It could not approve the payment.** The confirmed seat of [stage 07](STAGE-07.md) refused, because no password had opened that session.
- A report by e-mail worked with the rights of any person named in it. The administrator read payments that way, and could also redirect or download the reports of others.
- The e-mail summary of the books showed the bank balance, income and expenses to the administrator, without asking who reads.

| Raw output before the repair | SHA-256 |
|---|---|
| `before-repair-assistants-real-way.txt` | `490deef0c541a505b93ed679b8b2c52dddb489a1aae84c7a485bee6db4ba66be` |
| `before-repair-reports.txt` | `bc2ed3f5a6644eb96f2b3a3a0a4483ac0b6ed51dc31645c30a0e1886fd6f891c` |
| `before-repair-assistants.txt`: **wrong, see below** | `ced6acc87966825fef857165e2f335c0844f2d92c696f5002335be6fa242f709` |

**The first proof was wrong.** It says that the payment was approved. There the check had called the step from inside the server, where the rule about the password does not apply. The second one asks the same address that the assistant's program asks. The outside model itself was not connected: the check sent the requests that such a model would cause.

## The repair

- `site_code.py`: nobody sets up an assistant, its model, its tools or its triggers on the running site.
- A report by e-mail works only in the name of its writer, and only that person opens or changes it.
- The summary of the books is for those who may read the books.
- The management page lists what was set up before the update.

## What stays open

- A finance officer can still send an own report, or the summary, to any address. That is the officer's right to read, passed on: a rule about recipients is a decision of the owner.
- E-mails were not sent: **NOT RUN**, no e-mail is connected.
