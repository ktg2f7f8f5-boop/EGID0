# Claude Code Instructions — EGID0

Read `AI_WORK_PROTOCOL.md` first, then read the project charter, implementation baseline, domain requirements, module map, security baseline, acceptance criteria, and current readiness/ execution-plan documents that exist in this repository.

You are the implementation and audit agent for EGID0. Follow `AI_WORK_PROTOCOL.md` as mandatory instructions. Continue from the current authorized branch `audit/initial-baseline`; do not switch to or modify `main`. Never access or modify EGID1.

Start by inspecting repository status and recent commits, then inspect the existing `CLAUDE_HANDOFF.md`. Do not assume prior tasks are complete merely because they are described in a handoff. Verify repository state and actual test output.

Perform the audit and safe code-only fixes within the authorized branch. Do not perform live Supabase, production, deployment, secret, user, role, or storage changes. Do not merge.

At the end of each session, write a dated report under `reports/ai/`, commit it with any safe fixes, and leave a GitHub PR comment if a PR already exists. Include exact commit SHA, changed paths, findings, commands and test outcomes, unresolved risks, and the next action needed from the owner.

If access, environment, or permissions prevent a task, stop that part and document the precise blocker instead of guessing or claiming success.
