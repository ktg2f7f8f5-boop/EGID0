# Where the work stands

Updated with each finished item. The instruction it follows: [MANDATE-20261228-CLOSURE.md](MANDATE-20261228-CLOSURE.md).
**Branch:** `security/p0-owner-role-protection-20261228`, from `90b6450bd17b59d8ea38740d3f0fc90376744287` of `EGID-UNIFIED-FRAPPE-CORE`. No pull request yet, nothing merged. **Stage 8:** `OPEN`. **`production_ready`:** `false`.

**Phase:** 1 of 3, the owner protection (P0). **Last commit with code:** `a67b08395d441f02c2211804ef85f3e85b27f8c5`. There is no untested code on this branch.

## Done

- The first scope: binding, sign-in, reading rights, sessions, recovery on the server.
- The owner's rights work in the owner's own session only.
- The recovery, broken off at each point and run again.
- Two people in the same moment: undone whole, on record, 409.
- Work behind a commit: what has to end, ends.
- The application sets the database option of its own connections. This is a candidate, not the final policy.
- Each guard of this stage taken out once, and noticed.

## Remaining

- Both configurations of [STAGE-20.md](STAGE-20.md) ran on `a67b0839` and reached their end mark. Neither is all green, so P0 is not ready for review. The list of what differs is with the owner. Next: clear it up, then repeat the affected suites.
- Backup with restore test, the last evidence archive, then the review by the owner.
- Phase 2: the read-only audit of the whole project, with a register outside this repository.
- Phase 3: design notes only, outside this repository.

## How to go on from here

1. Check out the branch. The base branch must still stand at the commit above. If it moved, stop and report.
2. Take the first item above that is not finished. Each repair is a commit of its own, with a test that fails without it.
3. After a change, run the suites that touch it. At the end, one full run on the last commit in both configurations.
4. Raw results and open findings are not in this repository. They go to the owner as one archive with its SHA-256.
