# EGID0 — Controlled Implementation Baseline

**Workspace:** `ktg2f7f8f5-boop/EGID0`  
**Implementation branch:** `codex/egid0-controlled-implementation`  
**Protected reference:** EGID1 is out of scope and must not be modified.

## Verified repository facts

- The application uses Vite, React 19 and TypeScript.
- The production build script runs TypeScript project checks before Vite bundling.
- Supabase JS is installed. The browser client reads only `VITE_SUPABASE_URL` and `VITE_SUPABASE_PUBLISHABLE_KEY`.
- The UI includes guest-preview/demo data and multiple user-facing modules.
- The password preflight helper is a client-side usability mirror; Supabase Auth server settings remain authoritative.
- A GitHub Pages deployment workflow is present. Its presence is not proof that a deployment succeeded.

## Implementation guardrails

1. Never place a Supabase service-role key, owner token, private key or secret in browser code or any `VITE_*` variable.
2. Treat PostgreSQL Row Level Security (RLS) and server-side authorization as the security boundary. Hiding an admin screen in React is not authorization.
3. Keep owner/admin access deny-by-default until a server-verified role and matching RLS policies exist.
4. Keep industrial property records unpublished until ownership/authorization, documents and review state have been verified.
5. Preserve EGID-administered brokerage workflows; do not introduce unrestricted self-service publication.
6. Keep official customer responses subject to human review.
7. Do not claim production readiness until migrations, RLS, storage policies, integration tests, backup/restore and deployment checks have evidence.

## Release acceptance gates

| Workstream | Required evidence |
|---|---|
| Build/runtime | Clean dependency install, TypeScript check, production build and browser smoke test |
| Authentication | Sign-up/sign-in/session refresh/sign-out tests; server-side role verification |
| Authorization | RLS enabled and tested for every exposed table; cross-user access denied |
| Industrial brokerage | Owner verification, asset review, approval, matching, viewing, negotiation, closure and commission audit trail |
| Project lifecycle | Unified project record, responsible party, dependencies, statuses, outputs and timestamps |
| Services/experts | Provider approval, scope, availability, assignment and completion evidence |
| Files/voice | Private buckets, MIME/size limits, short-lived signed URLs, retention and access tests |
| Operations | Error monitoring, audit logs, backup schedule and demonstrated restore test |
| Release | Green CI, preview smoke test, reviewed pull request and rollback plan |

## Current branch status

The branch is reserved for controlled implementation. Existing unit tests are retained; this baseline records verified facts and release gates for subsequent changes.

## Limitation

This document does not establish that the backend, RLS, storage, owner account or production deployment are complete. Those require inspection and execution against the actual Supabase project and deployment environment.

## Follow-up security review — 2026-12-06

### Finding: inbound message INSERT policy was broader than the approval workflow

A later historical migration created an INSERT policy that allowed platform administrators to insert directly into `public.messages`. This conflicted with the intended separation between inbound client messages and outbound official platform replies, which are handled through the approval-gated `public.official_replies` workflow.

### Corrective change

The controlled implementation branch adds `supabase/migrations/20261206000100_restore_client_only_message_insert.sql`. It removes the historical message INSERT policy names and recreates a single authenticated-client policy requiring both:
- `sender_user_id = auth.uid()`
- the linked service request's `requester_user_id = auth.uid()`

Official platform replies remain on the separate `official_replies` workflow and must not be inserted directly into the inbound `messages` table.

A regression contract test was added to `tests/security-contracts.test.mjs` to check the corrective migration and preserve the separation.

### Validation status

- GitHub Actions CI passed for the initial baseline commit `4b54c82f9c09a9a049d91211a364498f1597423a`; the recorded run completed test, TypeScript build, and artifact packaging successfully.
- The corrective migration and regression test were committed afterward. No CI run for the latest branch head was visible at the time of this note; therefore the new test is not yet reported as executed.
- The migration has not been applied to a connected Supabase project in this workflow. Its runtime effect, existing deployed policy state, and live RLS behavior remain to be verified before production use.
- Local execution was unavailable because the execution environment could not resolve GitHub's host. Do not treat static inspection as a substitute for running the migration against a disposable Supabase test project.

## Live Supabase read-only audit — 2026-12-06

Project: `EGID0` (`pijmlbzwbwldsqdsgrsx`), status observed as `ACTIVE_HEALTHY`, PostgreSQL 17.12.0.002. No production database changes were made during this audit.

### Migration and policy state

- The connected database migration history currently ends at `20261203214209`.
- The repository contains later source migrations `20261203220000_...` and `20261203225000_...`, which are not present in the connected database migration history.
- The live `public.messages` INSERT policy observed in `pg_policies` is `messages_client_create`, restricted to the authenticated sender who owns the linked service request. The live read policy is separately scoped to sender, request owner, or platform admin.
- Therefore the corrective message-policy migration added to this branch is a source-history safeguard for the later repository migrations; it is not a repair of a currently observed live admin INSERT policy.

### Critical and warning findings from Supabase security checks

1. **Critical — `public.spatial_ref_sys` has RLS disabled.** The live table grants broad privileges to `anon` and `authenticated`; no RLS policy was returned for it. The table contains spatial reference metadata. Do not enable RLS without a deliberate read policy, because that can break legitimate SRID lookups.
2. **Warning — three public PostGIS `st_estimatedextent` overloads are SECURITY DEFINER and executable by both `anon` and `authenticated`.** Their signatures are `(text,text)`, `(text,text,text)`, and `(text,text,text,boolean)`. Confirm whether any client workflow depends on these RPCs before revoking execution or moving the extension functions.
3. **Warning — PostGIS is installed in the exposed `public` schema.** Moving an extension is a coordinated migration and must account for dependent objects and application SQL; do not move it as an isolated quick fix.

### Candidate least-privilege treatment for spatial_ref_sys (not applied)

If the application only needs public read access to SRID metadata, review this candidate with a database owner before applying:

```sql
REVOKE ALL ON TABLE public.spatial_ref_sys FROM PUBLIC, anon, authenticated;
GRANT SELECT ON TABLE public.spatial_ref_sys TO anon, authenticated;
ALTER TABLE public.spatial_ref_sys ENABLE ROW LEVEL SECURITY;
CREATE POLICY spatial_ref_sys_read_only
ON public.spatial_ref_sys
FOR SELECT
TO anon, authenticated
USING (true);
```

This preserves read-only metadata access while preventing client-side writes. It is a proposal only; validate PostGIS behavior and the exact required access model in a disposable database before production.

### Performance observations

- Four foreign keys on the official-reply tables were reported without covering indexes.
- Forty-six indexes were reported unused at audit time. Because this is an early-stage database with low observed row counts, do not remove them based only on this snapshot; collect representative workload statistics first.

### Verification limits

The live database was inspected read-only. No SQL migration, RLS policy, grant, extension move, or function privilege change was applied. The source migration and regression test added to this branch still need a CI run on the latest branch head and a disposable-database migration test. The production database must remain unchanged until the proposed spatial metadata policy and PostGIS RPC impact are approved.


## Cost governance — free tiers only

The project owner has directed that EGID0 work use free plans only. Apply these controls to all future implementation and operations:

1. Do not create paid projects, paid branches, additional compute, or any resource with a non-zero quoted recurring or one-time cost.
2. Do not upgrade Supabase, GitHub, Vercel, domains, monitoring, storage, AI APIs, or other services without a separate explicit approval; the current project scope is free-tier-only.
3. Prefer tests that run in the existing repository's free CI allowance and local disposable environments. Do not create a Supabase development branch where hourly compute charges apply.
4. Use the existing EGID0 Supabase project only for read-only inspection unless a separate, explicitly approved free-tier-safe change is identified. Never use EGID1.
5. Before any operation that could incur charges, inspect its price/plan impact and stop if it is not demonstrably free. Do not infer that a feature is free merely because a provider offers a free plan.
6. If a required test cannot be completed within free resources, document it as blocked/unverified and present a no-cost alternative; never silently substitute a paid resource.


## Free-tier implementation actions and CI evidence — 2026-12-06

- The owner-approved operating constraint is **free plans only**. No paid Supabase branch was created; the Supabase project branch list was empty at the time of inspection.
- The optional Datadog Synthetic workflow was removed from this implementation branch so pull-request activity cannot invoke a third-party synthetic-testing service whose billing status is not established. Core repository CI remains enabled.
- The CI run for commit `c7d83ba1c6f9f5b183ca77f5a1fe7cb1848deb55` completed successfully: all 27 contract tests passed, TypeScript/Vite build passed, and both build and source-delivery artifacts were assembled and uploaded.
- The first two attempts exposed test-harness assumptions about SQL capitalization; the contract test was corrected to normalize SQL before assertions. The migration itself was not applied to production.
- A later commit removes the optional Datadog workflow. CI evidence for that exact final commit is still pending; do not represent the current PR head as independently green until its run completes.
- No paid plan, paid compute, Supabase development branch, production SQL change, or EGID1 modification was performed.


## spatial_ref_sys remediation — execution blocked by database ownership

The approved read-only client policy is now versioned in `supabase/migrations/20261206000200_spatial_ref_sys_read_only_rls.sql`.

The attempted application through both the SQL execution and migration interfaces was rejected by PostgreSQL with:

`ERROR: 42501: must be owner of table spatial_ref_sys`

No change to the live table was made by those attempts. The migration is committed to this development branch but is **not applied** to the production database. It requires an authorized database-owner connection or a Supabase-supported migration execution context with ownership of the PostGIS catalog table. Do not attempt to work around this by changing ownership or weakening database protections.

After an authorized application, verify:
- `relrowsecurity = true` for `public.spatial_ref_sys`;
- `anon` and `authenticated` have SELECT only (no INSERT, UPDATE, DELETE, TRUNCATE, REFERENCES, or TRIGGER);
- the `spatial_ref_sys_read_only` SELECT policy exists for `anon, authenticated`;
- basic PostGIS SRID lookup and geometry transformation calls used by the app still work.

The three SECURITY DEFINER `st_estimatedextent` overloads and the PostGIS extension schema placement remain separate findings. No function privileges or extension schema were changed.
