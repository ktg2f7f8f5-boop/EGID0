# EGID0 — Frappe Validation Follow-up

- Agent/model: ChatGPT GPT-6
- Date: 2026-12-09 (UTC)
- Repository: `ktg2f7f8f5-boop/EGID0`
- Reporting branch: `audit/initial-baseline`
- Related implementation PR: [#57](https://github.com/ktg2f7f8f5-boop/EGID0/pull/57)
- Related fix PR: [#58](https://github.com/ktg2f7f8f5-boop/EGID0/pull/58)
- Latest observed fix head: `789ddf1f8635e3d366295043662bf3e02fcb56f5`

## Scope

This is a read-only cross-review of the Frappe implementation and its stacked test-fix PR. No changes were made to PR #57 or PR #58 during this review session. The existing #58 branch already contains four commits, including the latest integration-test adjustment. This report is committed only to the designated `audit/initial-baseline` branch in accordance with repository instructions.

## Verified observations

1. PR #57 is still draft/open and GitHub reports `mergeable=false`. It is not a release candidate.
2. PR #58 is draft/open, targets `codex/egid-core-frappe-mariadb`, and GitHub reports `mergeable=true`. This is GitHub's mergeability calculation only; it is not evidence that tests pass.
3. The PR #57 Frappe compatibility workflow is `.github/workflows/frappe-compatibility.yml`. It defines disposable Frappe 15/MariaDB 10.11 and Frappe 16/MariaDB 11.8 jobs and triggers for pushes and pull requests targeting `codex/egid-core-frappe-mariadb`.
4. No workflow runs were returned for PR #58 head `789ddf1f8635e3d366295043662bf3e02fcb56f5` for either `push` or `pull_request`; the commit status endpoint returned `pending` with zero statuses. Therefore the updated code has not been shown to pass the runtime matrix.
5. The current `permissions.py` implementation scopes non-Operations internal Service Request list queries through active `Organization Member` rows and applies document-level membership checks. `EGID Operations` and `System Manager` retain platform-wide access. This addresses the earlier review finding in implementation shape, but acceptance still depends on runtime cross-organization tests.
6. The current `App.tsx` expert catalogue logic uses demo fixtures only when `guestPreview` is true; live query errors or empty results return an empty list outside guest preview. This addresses the earlier demo-expert fallback concern in the inspected code.
7. The latest PR #58 change updates the migration integration test to call `after_migrate()` as the website customer rather than switching to Administrator. The install hook now appends the customer role and saves with `ignore_permissions=True`. This must still be exercised in the Frappe runtime matrix.
8. A request for independent Codex review was posted on PR #58, anchored to the latest observed head. The PR remains draft.

## Files inspected

- `AGENTS.md`, `CLAUDE_HANDOFF.md`
- `README.md`, `PROJECT_CHARTER.md`, `IMPLEMENTATION-BASELINE.md`, `DOMAIN_REQUIREMENTS.md`, `MODULES.md`, `SECURITY_BASELINE.md`, `ACCEPTANCE_CRITERIA.md`, `CURRENT_READINESS_2026-12-03.md`, `CODEX_EXECUTION_PLAN.md`, `package.json`
- `.github/workflows/ci.yml`, `.github/workflows/frappe-compatibility.yml`
- `frappe_app/egid_core/permissions.py`
- `frappe_app/egid_core/install.py`
- `frappe_app/egid_core/tests/test_service_request_permissions.py`
- `frappe_app/egid_core/tests/test_service_request_permission_integration.py`
- Relevant PR #57 and PR #58 metadata and diffs.

## Tests and execution evidence

- `npm test`: **not run**. The current execution container does not contain a checked-out EGID0 repository.
- `npm run build`: **not run** for the same reason.
- `bench --site egid0-test.local run-tests --app egid_core`: **not run locally**; no disposable Frappe Bench/MariaDB environment is available in this execution context.
- GitHub Actions for the latest PR #58 head: no runs surfaced; no pass is claimed.
- No CI/test output has been fabricated or inferred from older commits.

## Required next steps

1. Diagnose why the compatibility workflow has not surfaced a run for PR #58, then run the matrix against the exact latest head.
2. Require both Frappe 15 and Frappe 16 runtime jobs to pass before considering PR #58 mergeable in practice.
3. Preserve explicit negative tests for staff without membership and for staff belonging to a different organization. Validate both list queries and direct document reads using real Frappe ORM permissions.
4. Keep PR #57 and PR #58 draft until CI and independent review complete.
5. Do not retarget PR #58 to `main`, merge either PR, or deploy. PR #57's own description documents automatic Pages deployment on pushes to its source branch; avoid pushes to that branch.
6. Keep Supabase production read-only. PostGIS owner-level findings and migration-history reconciliation remain separate release blockers.

## Scope and integrity confirmation

- EGID1 untouched.
- `main` untouched.
- This report was written only to `audit/initial-baseline`.
- No production Supabase schema, policy, storage, user, role, secret, or data mutation performed.
- No secrets or real customer data added.
- No merge or deployment performed.


## Addendum — Select option defect and rerun (2026-12-09 UTC)

A later Frappe 15 runtime run (#67, earlier PR #58 head) completed the app installation and ran 37 tests. Thirty-six passed; one integration test errored when inserting the synthetic Organization fixtures. The exact failure was a Select validation error on `Organization.organization_type = "Company"`. Inspection of the parsed DocType JSON showed that multiple Select `options` values contained literal backslash-n characters rather than actual newline separators.

The same malformed encoding was found in six DocType JSON files and corrected on the isolated PR #58 branch:
- `expert_provider/expert_provider.json`
- `industrial_property/industrial_property.json`
- `investor_profile/investor_profile.json`
- `organization/organization.json`
- `project_phase/project_phase.json`
- `project_task/project_task.json`

Regression coverage was added to `tests/frappe-package.test.mjs` to inspect parsed DocType JSON and reject literal backslash-n sequences in Select options. The existing property-type contract test in `tests/frappe-api-contracts.test.mjs` was changed to parse the JSON and validate the actual option value, rather than asserting an escaped source substring.

A full CI run on the immediately preceding head then exposed that stale source-string assertion (53/54 Node tests passed); that assertion was corrected. The general CI workflow pull-request filter was also extended to include the stacked Frappe feature base branch.

Latest observed PR #58 head: `35805b78d5325b98cf97bc235596bd0d158019c4`.
Latest workflow runs created for that exact head:
- EGID0 CI run #507 — pending at the time of this addendum.
- EGID0 Frappe compatibility run #75 — pending at the time of this addendum.

No results from those latest runs are claimed here. The PR remains draft and must stay unmerged until both jobs complete successfully and independent review is complete.


### Latest CI update — head `35805b78d5325b98cf97bc235596bd0d158019c4`

- **EGID0 CI run #507** (`48413669179`) completed successfully. The recorded steps passed: Frappe Python/DocType JSON validation, Node security/workflow contract tests (including the new Select-option regression test), standalone Frappe package assembly, TypeScript/Vite production build, and delivery artifact packaging.
- **Frappe compatibility run #75** (`48413669272`) was still in progress in both matrix jobs at the time of this update. Neither Frappe 15 nor Frappe 16 runtime acceptance is claimed yet.
- Independent Codex review was requested for this exact head and was still running.
