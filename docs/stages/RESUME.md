# Where the work stands

Updated with each finished item. The instruction it follows: [MANDATE-20261228-CLOSURE.md](MANDATE-20261228-CLOSURE.md).
**Branch:** `security/p0-owner-role-protection-20261228`, from `90b6450bd17b59d8ea38740d3f0fc90376744287` of `EGID-UNIFIED-FRAPPE-CORE`. No pull request yet, nothing merged. **Stage 8:** `OPEN`. **`production_ready`:** `false`.

## Phase 1: P0

| Item | State | Commit |
|---|---|---|
| Owner binding, sign-in, reading rights, sessions, recovery (first scope) | implemented, suites passed one by one, full run on the final commit open | `75192abed75eedd55c1a46908aa8e0e1765cb95e` |
| Steps of money stop on a server that is set up otherwise. **Requiring `innodb_snapshot_isolation = OFF` is provisional** | tested, to be replaced by support for ON if that holds | `cfb9f5e7f94d3287c65017bc5bc6a4c0acf4c80a` |
| 1. The owner's rights work in the owner's own session only | done, with its tests | the commit before this one |
| 2. Support for `innodb_snapshot_isolation = ON` | written, being tested | |
| 3. The recovery is broken off at each point, and run again | done: 43 checks, one repair (a full disk) | the commit "The recovery says what to do when the disk is full" |
| 4. Guards taken out one by one, changes to older acceptance tests, evidence archive | under way | |

Measured before the support for ON, on `75192abe`, same script:

| | ON | OFF |
|---|---|---|
| Decisions and revocations at once | 5 of 5 | 5 of 5 |
| Deals at once | 0 of 18: one winner each time, but the loser got "HTTP 500" | 18 of 18 |
| Payments, all attacks | 281 of 284 | 284 of 284 |

## Phase 2: the whole project

It reads and records, and repairs nothing. This repository is public, so the register of what is open is not in it: the owner gets it as a file, with its SHA-256.

## How to go on from here

1. Check out the branch. The base branch must still stand at the commit above. If it moved, stop and report.
2. Take the first item above that is not finished. Each repair is a commit of its own, with a test that fails without it.
3. After a change, run the suites that touch it. At the end, one full run on the last commit, with `innodb_snapshot_isolation` ON and OFF.
4. Raw results and open findings are not in this repository. They go to the owner as one archive with its SHA-256.
