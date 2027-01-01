# Stage 24: what leaves the site, and what comes back

**Date:** 31 December 2026 (UTC). **State:** IMPLEMENTED, tested by ourselves. No independent check. Merged as `74db67d0bb51fecfb9c3fa5395dbc98cacc20184` (PR #173). Not ready for production.
**Base:** `7a0acee829e640c2ce36bc8867c1169bda52f47c`. **Stage 8:** `OPEN`. **`production_ready`:** `false`.

| Part | What it does | Where it is tested |
|---|---|---|
| 1. [Money and e-mail](../security/REPORT_MAIL.md) | A scheduled report leaves as a link for approved staff of this site. An address outside is always refused | `test_report_mail`, `report_mail_acceptance` |
| 2. [What left the site](../security/REFUSAL_LOG.md#what-left-the-site) | Every export, download and letter about money is on record, refused ones too | `test_money_trail`, `report_mail_acceptance` (`trail`) |
| 3. Two revocations in the same moment | On the site both are refused and the owner is whole. On the server at most one signed revocation is done, whole and once | `owner_role_acceptance` (`same_moment`, `server_revokes`) |
| 4. [The owner after a restore](../OPERATIONS_RUNBOOK.md#backup-and-restore) | The key of the site and the owner file are saved together, encrypted, and put back | `owner_restore_acceptance`, a real backup and a second site |
| 5. The Datadog workflow | reads the code and nothing else. Its trigger is as before: `main` only | `tests/egid-workflow-permissions.test.mjs` |
| 6. These pages | say what is merged, and [the fingerprints of the raw results](EVIDENCE-SHA256.md) | read |
| 7. What a failed check says | the public log names the check, a private file on the own machine says why | `test_diagnostics` |

## Before and after

Parts 1, 2, 5 and 7 have tests that fail on the version before this one and pass now. Part 3 is a protection that stood already and was never tried in this way: the tests fail when the lock of the recovery, or the rule about the owner's own confirmation, is taken out. Part 4 shows both in one run: without the two files nobody is the owner, with them the same owner decides.

**Two of the runs on the version before broke off.** `recipients` and `trail` ask for functions that did not exist there, and stopped with an error after 7 and 19 failed checks. They show that these checks fail there, and nothing about the checks behind them. They are not whole runs.

**One rule had moved behind another.** GitHub's browser run on `3e4cd424` failed in `other_name_acceptance`: a report in somebody else's name was refused, but for its recipient and not for the name. The question about the name now comes first again, before anything of the report is read. The test did not change.

**What counts for this version** is the full run on the last commit: GitHub's checks, the same steps on our own bench, and the update from the base. The results of the single parts were taken while the commits were being arranged and only show each part before and after.

## Tests that changed

- `other_name_acceptance`: the lawful report lists the states of tasks and no names, because a report with names needs a confirmed recipient. One check more asks that names are refused. **Stricter.**
- `owner_role_acceptance`: the older pairs start behind a barrier too. Their checks stand word for word.
- The suites print less. Every check asks for what it asked before.

**Update:** `bench migrate` adds two kinds of record and two columns of the log. Scheduled reports that exist send nothing until the owner approves their recipients, and the owner is told.

## Not tested

- A real mail server: the tests stop at the queue.
- A second server: both sites of the restore stand on one machine.
- Datadog: it runs for `main` only, and no run was seen.
- A print as PDF over HTTP on our local benches: the program that draws it does not reach the site there. That the attempt is on record is checked.
