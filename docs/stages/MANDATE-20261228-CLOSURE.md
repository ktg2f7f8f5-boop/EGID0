# The owner's instruction of 28 December 2026: closure readiness of the whole project

Kept word for word, so that it does not depend on any conversation. It replaces earlier messages about scope and priority. Earlier technical requirements still apply.
Where the work stands: [RESUME.md](RESUME.md). **Stage 8:** `OPEN`. **`production_ready`:** `false`.

> The goal is closure readiness of the WHOLE EGID project, not one stage. Do not stop or discard running work. Save this message in the stage record so it survives context compaction. It replaces earlier scope and priority messages; earlier technical requirements still apply.
>
> First, when you reach a safe point, confirm receipt briefly: your understanding, your plan, anything you disagree with, and where P0 stands (commit SHA, done, running, remaining). Then continue without waiting for my reply.
>
> PHASE 1: finish P0, in this order:
> 1. get_roles paths that take "user" from the request. Fix any leak in its own commit, with a test that fails without the fix.
> 2. MariaDB ON support: full rollback, persistent refusal record, clear conflict response, money and deal concurrency under ON and OFF. Requiring OFF stays provisional.
> 3. Recovery failure tests.
> 4. Remaining guard-removal runs (isolated, in the background), changes to old acceptance tests, identical and empty evidence files, evidence archive.
>
> PHASE 2: project-wide closure audit. It may run alongside Phase 1 only as read-only work in a separate copy, and must not slow P0. It finds and records; it does not fix.
> Cover: architecture and ADRs; identity, sessions, MFA, recovery; tenant isolation on every path (API, Desk, reports, files, exports, jobs, imports, bulk); brokerage, deals, commissions, duplicate sales; money, refunds, cancellations, accounting; roles and separation of duties; AI agent permissions; attachments, notifications, data leakage; concurrency and integrity; backup, restore, retention; CI, tests, dependency and security scans; deployment, monitoring, runbooks.
> Keep one closure register: ID, requirement or invariant, files, test and real result, evidence, commit SHA, dependencies, risk, status (PASS, FAIL, BLOCKED, INCOMPLETE, NOT TESTED). Include every earlier P1/P2 and open finding. A stage report saying PASS is not evidence. Keep separate: implemented, tested, independently evidenced, approved by owner, ready for production. Your own review is not independent.
>
> Early in Phase 2, send me one list of all decisions only the owner can make, each with options and your safer default.
>
> Sequence and limits: merging P0 does not by itself close it; it also needs review of the evidence and verification of the merged commit. D3, M17 and M12 implementation (PR #2) starts only after that, with my approval. No merge or ADR or policy change without approval. Do not touch main, PR #137, protected tags or branches, RC1, Run #43, Artifact 17905149852 or prior evidence. Never weaken or remove an assertion. Keep failed and invalid runs.
>
> Efficiency: usage may run out. Highest risk first; do not rerun what passed on unchanged code; after a change run affected suites, then one full run on the final commit; commit and push each finished item; keep a resume note (done, running, remaining, SHA, how to continue). Report only at milestones.
>
> Keep Stage 8 = OPEN and production_ready = false.

Sent shortly before, about commit `cfb9f5e7`:

> The second commit is fine as WIP. It does not settle the MariaDB decision: item 1 (try to support ON first) still applies. State in the stage record that requiring OFF is provisional. Report the commit SHA, and the counts for money and deal concurrency under each setting.
