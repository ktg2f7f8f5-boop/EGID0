# Where the work stands

Updated with each finished item. The instruction it follows: [MANDATE-20261228-CLOSURE.md](MANDATE-20261228-CLOSURE.md).
**Branch:** `security/p0-owner-role-protection-20261228`, from `90b6450bd17b59d8ea38740d3f0fc90376744287` of `EGID-UNIFIED-FRAPPE-CORE`. No pull request yet, nothing merged. **Stage 8:** `OPEN`. **`production_ready`:** `false`.

## Phase 1: P0

| Item | State | Commit |
|---|---|---|
| Owner binding, sign-in, reading rights, sessions, recovery (first scope) | implemented, suites passed one by one, full run on the final commit open | `75192abed75eedd55c1a46908aa8e0e1765cb95e` |
| Steps of money stop on a server that is set up otherwise. **Requiring `innodb_snapshot_isolation = OFF` is provisional** | tested, to be replaced by support for ON if that holds | `cfb9f5e7f94d3287c65017bc5bc6a4c0acf4c80a` |
| 1. `get_roles` for a person named in the request | under way | |
| 2. Support for `innodb_snapshot_isolation = ON` | written, being tested | |
| 3. The recovery fails half way | open | |
| 4. Guards taken out one by one | running on the two commits above. Two results so far were not noticed by the tests (line of a role profile, before change and before deletion): the comparison of states did not read those lines | |
| 4. Changes to old acceptance tests, identical and empty evidence files, evidence archive | open | |

Measured before the support for ON, on `75192abe`, same script:

| | ON | OFF |
|---|---|---|
| Decisions and revocations at once | 5 of 5 | 5 of 5 |
| Deals at once | 0 of 18: one winner each time, but the loser got "HTTP 500" | 18 of 18 |
| Payments, all attacks | 281 of 284 | 284 of 284 |

## Phase 2: the whole project

Not started. It reads and records in [the closure register](CLOSURE_REGISTER.md) once that file exists. It repairs nothing.

## How to go on from here

1. Check out the branch. The base branch must still stand at the commit above. If it moved, stop and report.
2. Take the first item above that is not finished. Each repair is a commit of its own, with a test that fails without it.
3. After a change, run the suites that touch it. At the end, one full run on the last commit, with `innodb_snapshot_isolation` ON and OFF.
4. Raw results are not in this repository. They go to the owner as one archive with its SHA-256.
