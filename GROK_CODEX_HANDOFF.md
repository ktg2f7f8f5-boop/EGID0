# EGID0 — Multi-Agent Work Order (Grok + Codex)

This work order supplements `CLAUDE_HANDOFF.md`. Follow `AGENTS.md` first.

## Assignment
Perform an independent, evidence-based engineering and security review of EGID0. Your role is a second-opinion reviewer and implementation assistant, not an authority to merge or deploy.

## Start here
- Repository: `ktg2f7f8f5-boop/EGID0`
- Required branch: `audit/initial-baseline`
- Read: `AGENTS.md`, `CLAUDE_HANDOFF.md`, then all project reference documents named by the handoff.
- Confirm the current branch and commit before touching files.

## Work to perform
A. Independently map the application architecture, database schema/migrations, authentication, authorization, RLS, storage/audio handling, messaging workflow, payments, admin controls, localization, exports, and responsive UI.

B. Validate the project's accepted rules:
- Arabic and English on all relevant screens, with correct RTL/LTR.
- Bilingual Arabic/English print and export.
- Client may submit text or voice; voice is transcribed while the original recording remains in a protected, access-controlled channel.
- Platform replies are written only, formal, and cannot be sent before authorized approval.
- No public client uploads of images, video, or arbitrary files; any narrowly approved registration-data exception must be validated, reviewed, and monitored.
- Admin controls what is public versus internal.
- License status includes valid, renewed, and renewal required.
- Area is represented by minimum and maximum values.
- Authorization must be enforced server-side and through database policies, not merely hidden UI controls.

C. Report concrete vulnerabilities and defects with file paths, line references, reproducible evidence, severity, and remediation. Distinguish verified issues from questions or hypotheses.

D. Run available automated checks. At minimum attempt `npm test` and `npm run build` if scripts exist; also run lint/typecheck if defined. Record actual outputs and exit codes.

E. Make only small, safe code/test/documentation fixes on `audit/initial-baseline` when the fix is clearly supported. If a fix requires a production DB change, migration, secret, new dependency, or product decision, do not implement it; document the issue and proposed safe plan.

## Coordination and non-duplication
- Do not assume another agent's report is correct; independently verify important claims.
- Do not overwrite another agent's changes. Inspect git status and recent commits before editing.
- If Claude has already committed changes, review them first and build on them without reverting unrelated work.
- Leave findings in `reports/agent-reviews/GROK-REVIEW.md` or `reports/agent-reviews/CODEX-REVIEW.md`, according to your identity.
- Commit your report and any safe fixes to this branch, then provide the commit SHA and a concise summary in a GitHub PR/issue comment if one exists. If no PR/issue exists, provide the report path and commit SHA in your final response.
- Do not create or merge a PR unless the owner explicitly requests it.

## Hard prohibitions
- Never access or modify EGID1.
- Never commit to or modify `main`.
- Never deploy.
- Never mutate the live Supabase project, apply migrations, change RLS/policies, users, roles, storage, or secrets.
- Never add real customer, identity, financial, or credential data.
- Never claim execution or test success without actual evidence.

## Final response required
Return: branch, base/final SHA, report path, changed files, findings by severity, exact tests and outcomes, unresolved risks, and explicit confirmation that all hard prohibitions were respected.
