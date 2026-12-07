# EGID0 — Active Execution Plan and Hosting/Domain Deferral

- Date: 2026-12-07
- Repository: `ktg2f7f8f5-boop/EGID0`
- Authorized branch: `audit/initial-baseline`
- Current verified base commit: `209620773367ccc11f085542a83b2cbeab8fc7b2`
- Scope: EGID0 only. EGID1 and `main` are protected and out of scope.
- Operating decision: continue implementation and testing now; defer the final hosting provider and domain purchase/configuration until the application is ready. This deferral must not block development.

## 1. Immediate engineering status

GitHub Actions run `47729170255` completed successfully on commit `209620773367ccc11f085542a83b2cbeab8fc7b2`. Job `146334321497` completed with conclusion `success`; the test step and TypeScript/Vite build step both completed successfully. The test log shows the canonical migration regression checks passing. This is a repository CI result, not a live multi-user authorization test or a production-readiness approval.

The active branch includes the recovered source files for the two migrations already recorded as applied in live Supabase, plus regression tests and release-gate documentation. No live Supabase changes, hosting changes, domain changes, merges, or deployments were performed.

## 2. Workstream order — continue without waiting for hosting

### A. Stabilize the current foundation
1. Reconcile the two unapplied duplicate migration artifacts `20261203220000` and `20261203225000` using provenance and live migration history. Do not apply either file to Supabase. Any removal/superseding change must remain branch-scoped and be explained in the review report.
2. Keep the applied migration lineage byte-for-byte aligned with the live migration ledger.
3. Add a committed dependency lockfile from a clean dependency resolution and move CI from `npm install` to `npm ci` only after verifying the lockfile and build.
4. Add reproducible checks for module boundaries, role-gated UI entry points, client request ownership assumptions, and demo-data isolation.

### B. Complete the industrial brokerage MVP
1. Treat industrial property brokerage as the first release scope; do not turn the platform into an unrestricted self-service listing marketplace.
2. Complete structured property fields: activity, property type, governorate, city, industrial zone, plot/block, land/building areas, dimensions, utilities, asking price/rent ranges, currency, license status, ownership/authorization, and verification state.
3. Implement the EGID-controlled lifecycle: intake → authority verification → property validation → internal review → publication approval → client inquiry → assignment → visit → negotiation → deal/closure → commission tracking.
4. Attribute every state transition to an authenticated actor and timestamp; keep internal notes and client-visible information separate.
5. Keep GIS/PostGIS-dependent features deferred. Use structured text location fields until the owner/admin PostGIS remediation path and isolated GIS tests are ready.

### C. Complete the client and operations workflows
1. Validate client registration/sign-in, request creation, ownership isolation, and request status transitions.
2. Keep client communications text-only. Preserve the separate official-reply workflow with distinct author, reviewer, approver, and sender transitions.
3. Finish the admin property verification queue, client qualification, brokerage assignment, visit outcomes, negotiation history, deal closure, and commission review.
4. Implement module availability states (active, scheduled/coming soon, under review/paused) with server-side enforcement; hiding a navigation item is not authorization.
5. Keep customer general file/image/video upload controls disabled. Voice remains a restricted exception pending retention, orphan cleanup, consent, and identity-based storage tests.

### D. Bilingual and device quality
1. Audit every MVP page for Arabic/English labels, persistent language switching, correct RTL/LTR direction, mixed-language names, numbers, and dates.
2. Validate responsive layouts at narrow iPhone widths, tablet, and desktop; include safe-area/notch, portrait/landscape, keyboard-open, long labels, and horizontal overflow checks.
3. Complete printable bilingual property sheets, inquiry summaries, visit reports, and deal/commission records. Do not claim exports are complete until output files are inspected in both languages.
4. Add form validation, empty/loading/error states, and accessible labels/focus behavior.

### E. Security and release candidate
1. Build an isolated test environment with synthetic client, property owner, operations, finance, author, reviewer, approver, and unrelated-user identities.
2. Test positive and negative RLS access, direct RPC calls, request ownership, property publication, official reply transitions, duplicate payment submissions, Realtime visibility, and private voice object access.
3. Add voice retention/orphan reconciliation and verify deletion and signed URL expiry.
4. Resolve outstanding PostGIS owner-level findings through a supported Supabase admin path; do not try to bypass ownership or change extension placement from the application role.
5. Run dependency/security scanning, secret scanning, backup/restore rehearsal, and independent penetration testing.
6. Produce a release-candidate report with all Critical/High findings resolved or explicitly accepted by the owner.

## 3. Hosting and domain — parallel preparation, not a development gate

No final host or domain is selected or activated in this phase. Development, tests, and previews continue on the authorized branch without waiting for either.

Prepare a portable deployment package and record the following requirements:
- Host supports the selected frontend build/runtime and a controlled deployment pipeline.
- Separate development, isolated test/staging, and production environments.
- Production secrets are stored only in the host's secret manager; never in source files or `VITE_*` browser variables.
- Custom domain supports DNS ownership verification, HTTPS/SSL, renewal, redirects, and a documented rollback path.
- Database region, backup frequency, restore objectives, monitoring, logging, and access boundaries are documented before production data is introduced.
- Supabase project separation and environment variables are verified; no production customer data is copied into test environments.
- Build artifact, environment variable inventory (names only), DNS plan, TLS checks, health checks, and rollback steps are prepared before cutover.

The existing GitHub Pages workflow is preview-only and targets pushes to `main` or manual dispatch. Do not trigger it as part of this branch work, change its target, or deploy this audit branch. A Pages success is not a production release gate.

### Cutover sequence (only after owner approval)
1. Select hosting and domain based on tested architecture, cost, region, backup, and security requirements.
2. Create staging first; validate build, auth callbacks, CORS, storage access, observability, and rollback.
3. Complete production security and backup review.
4. Configure domain DNS and HTTPS, then validate redirects and certificate renewal.
5. Run a controlled release and smoke tests.
6. Keep rollback available; do not retire the prior environment until acceptance is recorded.

## 4. Explicit non-actions and guardrails

- No change to EGID1 or `main`.
- No merge, production deployment, DNS change, domain purchase, or host migration.
- No live Supabase DDL, migration application, policy changes, auth-user/role changes, storage-policy changes, or secret rotation.
- No new external service integrations during this development phase.
- No real customer, identity, payment, or property-owner data in tests.
- No PostGIS object ownership or extension changes from an unprivileged role.
- Record blockers and proceed with independent work where safe; do not silently waive acceptance criteria.

## 5. Next execution checkpoint

The next implementation session should begin with the duplicate-migration provenance review, then the industrial brokerage lifecycle and admin queue. Each change must include a regression test, a branch-scoped commit, and an updated dated report under `reports/ai/`. The project is not complete and is not approved for production until the release gates above have evidence.
