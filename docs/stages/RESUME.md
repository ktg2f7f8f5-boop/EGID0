# Where the work stands

Updated with each finished item. The instruction it follows: [MANDATE-20261228-CLOSURE.md](MANDATE-20261228-CLOSURE.md).
**Branch:** `security/p0-owner-role-protection-20261228`, from `90b6450bd17b59d8ea38740d3f0fc90376744287` of `EGID-UNIFIED-FRAPPE-CORE`. No pull request yet, nothing merged. **Stage 8:** `OPEN`. **`production_ready`:** `false`.

**Phase:** 1 of 3, the owner protection (P0). **Last commit with code:** the one that brought this note. The suites it touches passed. The full run on it, in both configurations, is still to be read.

## Done

- The first scope: binding, sign-in, reading rights, sessions, recovery on the server.
- The owner's rights work in the owner's own session only.
- The recovery, broken off at each point and run again.
- Two people in the same moment: undone whole, on record, 409.
- Work behind a commit: what has to end, ends.
- The application sets the database option of its own connections. This is a candidate, not the final policy.
- Each guard of this stage taken out once, and noticed.

## Remaining

- [STAGE-21.md](STAGE-21.md), the price of an award, is a commit of its own behind P0. It needs `bench migrate`.
- One full run in each configuration of [STAGE-20.md](STAGE-20.md) on the last commit with code. A result counts only if its file ends with the end mark and names that commit.
- Why another guard than the expected one answered on a new site: found. The expected one looked at a second setting of the same step, which a new site has switched on from the start. Now it looks at the step itself, with a test on such a site.
- Rules for the older tests: only the scene may change, so that it makes a real bound owner. The checks on notices stay, and somebody with the role alone is told nothing. A direct write is reviewed and justified one by one, never just added to the list.
- Backup with restore test, the last evidence archive, then the review by the owner.
- Phase 2: the read-only audit of the whole project, with a register outside this repository.
- Phase 3: design notes only, outside this repository.

## How to go on from here

1. Check out the branch. The base branch must still stand at the commit above. If it moved, stop and report.
2. Take the first item above that is not finished. Each repair is a commit of its own, with a test that fails without it.
3. After a change, run the suites that touch it. At the end, one full run on the last commit in both configurations.
4. Raw results and open findings are not in this repository. They go to the owner as one archive with its SHA-256.
