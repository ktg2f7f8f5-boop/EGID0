# EGID0 Live Integration & Security Reconciliation — 2026-12-06

## Scope and safety
- Repository: `ktg2f7f8f5-boop/EGID0`
- Review branch: `audit/initial-baseline`
- Supabase project: EGID0 (`pijmlbzwbwldsqdsgrsx`), read-only inspection only
- Main/Pages, EGID1, and EGID3 were not modified.
- No database DDL, migration, seed, role assignment, storage mutation, or deployment was performed.
- No customer row contents or user identifiers were queried.

## 1. Brand and preview status
- The current `main` application has a text-only EG mark and no committed logo asset.
- The review branch contains `public/egid-primary-emblem.jpg`, a 192×192 web derivative, and integrates it in the sidebar, hero, and print header.
- The implementation uses Vite `BASE_URL` for the asset path.
- Draft PR #27 contains the preview-only logo integration: https://github.com/ktg2f7f8f5-boop/EGID0/pull/27
- CI run 47664486631 for branch head `ef048f3eab0d07ddded8bbf3da5091f1d8094880` completed successfully. Steps passed: dependency installation, `npm test`, TypeScript check, and Vite production build.
- This is not a live preview URL. GitHub Pages deploys only on pushes to `main`; Vercel deployment context returned no available teams. Do not merge or push to `main` to make the logo appear until an isolated preview/release gate is available.

## 2. Live Supabase inventory (metadata only)
- Project status: `ACTIVE_HEALTHY`; PostgreSQL 17.12.0.002.
- Applied migration history: 20 migrations, through `20261203214209_egid0_official_reply_rpc_invoker_hardening_v1`.
- Public schema tables: 34 total; 33 have RLS enabled; `public.spatial_ref_sys` is the sole table with RLS disabled.
- All 33 RLS-enabled public tables have at least one policy according to `pg_policies`.
- Storage: one bucket, `egid-voice-evidence`, private, configured 25 MiB file-size limit.
- Edge Functions: none deployed.

## 3. Critical and high-priority findings
### CRITICAL — PostGIS metadata table exposed without RLS
Supabase Security Advisor reports `public.spatial_ref_sys` as RLS-disabled. This is PostGIS extension metadata (8500 rows in table metadata). Do not blindly enable RLS: Supabase warns that enabling it without a deliberate access policy can break expected spatial-reference lookups. Requires owner-reviewed remediation and regression test.

### HIGH — Platform owner bootstrap is absent
Metadata-only counts returned:
- `platform_ownership` rows: 0
- `user_roles` rows with `platform_owner` or `platform_admin`: 0

The application checks these tables to authorize the owner/admin area. Do not create or assign an owner automatically. The owner must complete a controlled bootstrap after confirming the intended account identity through the secure Supabase Dashboard; then test with separate accounts.

### HIGH — Three public PostGIS SECURITY DEFINER overloads remain executable
The three overloads of `public.st_estimatedextent` remain `SECURITY DEFINER` and their ACLs grant EXECUTE to PUBLIC, `anon`, and `authenticated`. The project advisor flags these. The migration history includes a PostGIS RPC restriction migration, but the live ACLs still show public execution. Requires exact overload-by-overload review against PostGIS dependencies and owner approval; do not revoke or alter extension-owned functions automatically.

### MEDIUM — PostGIS extension schema
PostGIS is installed in `public`, and Supabase Advisor reports this as a warning. Any move is a controlled extension/schema migration, not a cosmetic change.

## 4. Other observations
- The single voice-evidence bucket is private; this does not by itself prove that its object policies, retention, signed URL lifetimes, or malware controls are correct.
- The application code and table policies exist, but live positive/negative tests with two distinct customer accounts have not been run.
- The 20 applied migrations are evidence of migration history, not proof that every application workflow is correct.
- No Edge Functions currently exist; server-side workflow logic appears to rely on database functions/RPCs and Supabase policies. Review each privileged RPC and its grants.

## 5. Next execution sequence
1. Keep PR #27 draft and run visual QA once a separate preview host is configured.
2. Configure an isolated Vercel team/project and preview-only environment variables; the current Vercel connection returned no teams, so this requires owner-side connection/setup.
3. Complete owner bootstrap through the secure Dashboard, then verify owner-only access and denial for all other roles.
4. Resolve the `spatial_ref_sys` RLS finding with a PostGIS-aware, owner-approved policy plan.
5. Reconcile all three `st_estimatedextent` overloads, extension ownership, ACLs, and intended callers.
6. Run isolated integration tests for two customers, expert, operations, finance, reviewer/approver, and owner; verify cross-account denial.
7. Audit the private voice bucket policies, object path ownership, signed URLs, consent, retention, and deletion workflow.
8. Establish a committed npm lockfile and `npm ci` in CI (the repository baseline review reports no root lockfile).
9. Run browser E2E, responsive RTL/LTR, accessibility, and deployment smoke tests against the isolated preview.
10. Only after evidence review, ask the owner to decide whether to merge PRs and release.

## 6. Release decision
**NOT READY for production.** Frontend CI passes on the logo review branch, but the public preview is not configured and live database security has unresolved critical/high findings. No live changes were made during this audit.
