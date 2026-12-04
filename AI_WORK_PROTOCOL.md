# EGID0 — AI Engineering Work Protocol

This repository is EGID0, an independent project. EGID1 is a separate protected project and must never be accessed or modified as part of this task.

## Authority and scope
- Work only in this repository and only on branch `audit/initial-baseline`, unless the project owner explicitly authorizes a different EGID0 branch in writing.
- Never modify `main`, EGID1, production hosting, production secrets, or live Supabase configuration.
- Do not merge pull requests. Prepare reviewable commits and a pull request only when asked.
- Treat the project reference documents as the source of truth. If code conflicts with an approved requirement, report the conflict before making a risky architectural change.
- Use demo/test data only. Never add real personal, identity, payment, credential, or customer data.

## Approved product requirements
- Arabic and English throughout the platform; persistent language switching; correct RTL/LTR behavior.
- Printed/exported documents are bilingual Arabic + English by default.
- Client input is structured choices, markers, arrows, and optional text/voice notes where specified.
- Voice notes are transcribed to text while the original recording is retained only in a dedicated restricted-access channel, subject to approved retention and access controls.
- Platform replies to clients are written, formal, and require approval before sending.
- Clients must not have general image, video, or file upload controls. The platform primarily receives structured data. Any narrowly approved registration exception must be validated, monitored, reviewed, and secured.
- Administrative controls decide which indicators, recommendations, and sections are visible externally versus internal-only.
- License status must distinguish valid/current, renewed, and renewal required. Area/property requirements support minimum and maximum values.
- Support sector inventories, complementary-industry relationships, entrepreneur discovery/recommendations, opportunities, and future brand/market capabilities.
- All roles and permissions must be enforced server-side; hiding UI controls is not authorization.

## Mandatory engineering and security checks
1. Inspect the repository instructions and all project reference documents before changing code.
2. Map the application, database schema/migrations, auth flows, RLS policies, storage, RPCs, and tests.
3. Check authentication, owner/admin bootstrap, role escalation, request ownership, cross-account access, message insertion, official-reply approval states, duplicate payment submissions, voice recording access, module pause enforcement, and bilingual exports.
4. Verify there are no client-facing general file/image/video upload paths or public buckets that contradict policy.
5. Check secrets and sensitive data exposure; do not print secrets into logs or reports.
6. Check SQL/RLS and PostGIS findings carefully. Do not blindly ALTER/DROP managed extension objects or weaken policies to silence an advisor.
7. Add regression tests for each meaningful fix.
8. Run the actual available test, typecheck, lint, and production build commands. Record exact commands and exit statuses. Never claim a test passed unless it ran and passed.
9. Prefer minimal, reversible changes. Do not add dependencies without approval.

## Restricted operations — do not perform
- No production database DDL, migration application, seed against live data, storage-policy changes, auth-user/role changes, secret rotation, or deployment.
- No destructive commands, mass rewrites, dependency upgrades, or schema redesign without explicit owner approval.
- Do not bypass failing tests or disable security controls to make CI green.

## Required handoff after every work session
Create or update a dated Markdown report under `reports/ai/` containing:
- Summary and scope/branch/commit SHA.
- Files inspected and files changed.
- Findings classified Critical / High / Medium / Low, with evidence and affected paths.
- Fixes made and rationale; unresolved risks and owner decisions required.
- Exact test/build commands, results, and limitations.
- Security review notes, including what was not tested.
- Next recommended tasks, ordered by priority.

Also:
- Commit work to the authorized branch with a descriptive message.
- If a pull request exists, leave a concise status comment with report path, commit SHA, test status, and blockers.
- If no pull request exists, do not create one unless requested; the report in the branch is the durable handoff.
- Never say work is complete when any required test or security check remains unverified.

## Communication
Be precise, distinguish verified facts from assumptions, and ask the owner before any irreversible or production-impacting action. The owner makes final product and release decisions.
