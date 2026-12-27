# Stage 05: restore in a second environment

**Goal:** restore a backup where nothing of the first environment is at hand, with the key carried apart, and measure the time.
**Date:** 27 December 2026 (UTC). **State:** TESTED on one machine. On an independent server it is `DEFERRED / EXTERNAL_DEPENDENCY`.
**Commit restored:** `32ae4f6d47bf4ec19baad37015211d625a2cff66`.

The second environment has its own network, database server, passwords and Redis, and shares no folder with the first. Both are containers on one machine with synthetic data.

## What was tried

1. The backup travels without its configuration. The configuration travels encrypted (AES-256, PBKDF2 with 600,000 rounds), and its passphrase in a third place. The key is in neither part as text.
2. 906 tables and 71 files have the same checksums after the restore. The one difference is the time that Frappe writes on System Settings as its last step.
3. Without the configuration a saved secret cannot be read. With the decrypted one it can. A wrong passphrase opens nothing.
4. The restored site migrates and passes the installation check.

| Measured here | Time |
|---|---|
| Backup with checksums | 8 s |
| New site and restore | 51 s |
| Migrate and check | 13 s |
| From the files to a checked site | **66 s** |

This is a small synthetic site, so the times say nothing about a real one. What is lost is everything written after the last backup. There is no schedule without a server, so no promise is made.

## Found on the way

**A restore into a new site leaves the scheduler off**, also when it was on at the source. Frappe takes the state of the new, empty site. Nothing fails, but reminders, the log seal and the clearing of ended
sessions stop. The runbook has the step now, and the launch checklist too. Shown by a run with the scheduler on at the source: the only other row that differs is `enable_scheduler`.

## Repairs of the check itself

The first run counted the time on System Settings as a difference without naming it. The check prints each differing row now, and accepts that single row only. All earlier runs are kept.

## Merges into the core branch, 27 December 2026 (UTC)

Each head had all four workflows successful before its merge. #144 had failed runs on its own head `7b394310`, so it came in only as part of #146.

| Time | PR | Head | Merge commit | Workflows on the head: core, CodeQL, runtime, browser |
|---|---|---|---|---|
| 18:03:16 | #143 | `fbd95dbd` | `ccd0e33e` | 52128132282, …344, …273, …322 |
| 18:03:25 | #145 | `cfbae787` | `a04e6a49` | 52131644463, …519, …459, …469 |
| 18:03:35 | #146 with #144 | `f4721e50` | `dcd8fb2f` | 52147552781, …775, …762, …910 |
| 18:16 | #147 | `ff6a8594` | `995fbdab` | 52148542318, …319, …329, …328 |
| 18:16 | #148 | `2b72abbe` | `359406e9` | 52148564861, …967, …909, …873 |
| 18:16 | #149 | `32ae4f6d` | `89925e91` | 52148567668, …602, …488, …584 |

- After #146 and after #149 the tree of the core branch is the same as the tested tree (`fab0e26b`, `471e0dbe`).
- On `dcd8fb2f` itself: 52149409239, 52149409119, 52149409094 and 52149409177, all successful.
- GitHub cancelled the runs on the merge commits in between, because the next merge followed. They count as not run.
- `main` stayed at `8183dd73`. PR #137 was not edited or merged. Its source is the core branch, so GitHub shows the new commits in it.
