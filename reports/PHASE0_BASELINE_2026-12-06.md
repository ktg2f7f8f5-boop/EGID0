# EGID0 — Phase 0 Baseline Audit
**Audit date:** 2026-12-06  
**Repository:** ktg2f7f8f5-boop/EGID0  
**Audited ref:** main  
**Audited commit:** 381125055dcd2865d2991d9d8ee741466d1565f9  
**Status:** Baseline captured; no application code or production branch modified.

## 1. Repository identity and access
- Repository exists and is public.
- Default branch: `main`.
- Repository size reported by GitHub: 483 KB.
- Current integration has read/write repository permission.
- Working branch created for this audit: `audit/phase0-baseline-2026-12-06`.
- EGID1 and EGID3 were not accessed or modified in this audit.

## 2. Current build and deployment configuration
- Stack: React 19, TypeScript 5.9, Vite 7, Supabase JS.
- Node runtime configured in Actions: Node 22.
- Build command: `tsc -b && vite build`.
- Test command: `node --test`.
- Current workflow: `.github/workflows/pages.yml`.
- Workflow triggers on pushes to `main` and manual dispatch.
- Workflow deploys the build artifact to the repository's GitHub Pages environment.
- Latest observed Pages workflow run: #29, run ID 47653090808, conclusion `success`, head commit above.
- Existing preview URL in prior project documentation: https://ktg2f7f8f5-boop.github.io/EGID0/

## 3. Confirmed findings
### P0 — Main branch is connected to Pages deployment
A push to `main` triggers the Pages workflow and can replace the currently served GitHub Pages artifact. Therefore, implementation changes must not be pushed to `main` while the explicit requirement is to preserve the current site and use an isolated preview. The audit branch itself does not trigger the current push workflow.

### P1 — README.md is not a README
The GitHub tree reports the same blob SHA for `README.md` and `.github/workflows/pages.yml` (`2f254c03bac6fa25985cbb94e23a984d9175d42a`). Fetching README returns the Pages workflow YAML. Replace README with actual project onboarding documentation in a reviewed branch; do not silently alter main.

### P1 — Dependency installation is not lockfile-pinned
The root tree contains `package.json` but no `package-lock.json`. The Pages workflow uses `npm install`, so dependency resolution is not reproducible from a committed npm lockfile. Add and commit a lockfile after validating the intended dependency graph, then use `npm ci` in CI.

### P1 — Existing security and production blockers remain open
The committed readiness/security records (2026-12-03) explicitly identify unresolved PostGIS owner-level Security Advisor findings, pending owner bootstrap, missing authenticated two-account E2E verification, and other workflow/security gates. These are historical records and must be revalidated against the current Supabase project before relying on their status. Do not treat the system as production-ready.

## 4. Existing documentation and test assets
Observed in repository:
- `PROJECT_CHARTER.md`, `IMPLEMENTATION-BASELINE.md`, `DOMAIN_REQUIREMENTS.md`, `MODULES.md`
- `SECURITY_BASELINE.md`, `security-review.md`, `POSTGIS_OWNER_REMEDIATION.md`
- `ACCEPTANCE_CRITERIA.md`, `CURRENT_READINESS_2026-12-03.md`
- `tests/password-policy.test.mjs`, `tests/security-contracts.test.mjs`
- Supabase schema/migration assets and demo seed material.

The presence of these files does not establish that all requirements are implemented or that tests currently pass.

## 5. Decisions for safe continuation
1. Keep `main` unchanged during implementation and preview preparation.
2. Use feature/audit branches and pull requests; do not merge or deploy without explicit release approval.
3. Repair README and establish a committed lockfile on a reviewed branch.
4. Inspect the complete app, SQL migrations, Supabase policies, and tests before classifying modules as implemented.
5. Re-run CI against the exact candidate commit and retain build/test evidence.
6. Use a preview target isolated from the existing GitHub Pages deployment. Do not repurpose the current Pages environment for a second deployment.
7. Keep all real customer data and credentials out of demo and preview environments.

## 6. Scope limitations
This audit inspected repository metadata, root tree, key configuration and governance documents, and the latest visible Pages workflow run. It did not run the code locally, execute the test suite, inspect every source file, query the live Supabase project, or perform penetration testing. No claims of those activities are made.

**Phase 0 outcome:** repository identity and deployment coupling confirmed; an isolated audit branch created; two repository hygiene issues recorded; further implementation remains gated on deeper code/database review.
