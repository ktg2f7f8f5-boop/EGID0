# EGID0 — Security review snapshot (2026-12-03)

This is a point-in-time inspection of the connected Supabase project `EGID0` (`pijmlbzwbwldsqdsgrsx`). It is not a penetration test or production certification.

## Confirmed
- Supabase project status: ACTIVE_HEALTHY.
- 12 migrations are recorded in the remote migration history.
- Application tables inspected have RLS enabled and named policies. `public.spatial_ref_sys` is the exception because it is owned by the PostGIS extension.
- The voice bucket `egid-voice-evidence` is private and accepts audio MIME types only. Storage policies scope upload/read to the user's folder and admin access.
- No Auth users, profiles, user_roles, or platform_ownership records existed at inspection time. The owner/admin bootstrap therefore remains pending.
- Public demo data currently includes 3 industrial properties, 6 services, 22 dictionary terms, 42 translation entries, and 10 settings.

## Important PostGIS finding
PostGIS is installed in `public`. The Supabase Security Advisor reports `spatial_ref_sys` RLS disabled, PostGIS in public, and `st_estimatedextent` SECURITY DEFINER execute warnings. The live check showed `anon` can write to `public.spatial_ref_sys`; no updates/deletes were recorded in table statistics at inspection time.

Do not blindly run `ALTER TABLE public.spatial_ref_sys ENABLE ROW LEVEL SECURITY`. Supabase's current guidance explains that the extension owns this table and the `postgres` role cannot enable RLS on it. Because EGID0 has geography columns, do not drop/recreate PostGIS casually: that can drop dependent columns, indexes, views and functions. Preferred remediation: prepare and request Supabase Support to move PostGIS into the non-exposed `extensions` schema, then restart/retest connections and spatial queries. Review the official KB first:
https://supabase.com/kb/troubleshooting/security-advisor-flags-spatial_ref_sys-and-other-postgis-objects-in-the-public-schema-f9d408

## Owner bootstrap
Do not assign ownership to an arbitrary account or hardcode an email in a migration. Create the intended owner account, verify it, then apply a one-time privileged ownership assignment using that exact Auth user UUID. Record the action in audit evidence and verify that a normal authenticated user cannot grant themselves roles.

## Release gates
1. Complete owner bootstrap and test role isolation.
2. Test all RLS policies as anon, client, expert, operations, finance, platform_admin and platform_owner.
3. Confirm public tables and RPC grants; do not expose service-role or secret keys to browser code.
4. Confirm storage denies all non-audio client uploads and cross-user voice access.
5. Set recording consent, retention/deletion, access logging and incident process before enabling voice capture.
6. Complete bilingual document rendering and Arabic font/embed testing.
7. Run dependency audit, static checks, build, browser/mobile QA and backup/restore test.

## Live re-audit — 2026-12-06

This update is based on read-only inspection of the live EGID0 Supabase project and the public GitHub Pages preview. No database rows, grants, policies, or migrations were changed during this audit.

### Current project and application state
- Supabase project: ACTIVE_HEALTHY; PostgreSQL 17.12; PostGIS 3.3.7 installed in the public schema.
- Public schema inventory: 34 tables; 33 have RLS enabled. The only RLS-disabled table is public.spatial_ref_sys.
- Data counts: 3 industrial properties, 2 projects, 2 investment opportunities, 22 dictionary terms, 42 translation entries, 6 service catalog entries, and 5 audit-log rows.
- Auth bootstrap remains pending: auth.users, profiles, user_roles, and platform_ownership each contain 0 rows. No platform owner account is configured.
- The public Pages preview renders and identifies itself as an independent demo. A fresh selector check found the conditional `.entry-config-note` warning absent, which is consistent with the Vite Supabase URL and publishable-key variables being present in the deployed build. The guest-preview disclaimer applies only to guest mode. However, no signup/sign-in was attempted and successful Auth or server-side persistence remains unverified.

### Confirmed live security findings
1. CRITICAL — public.spatial_ref_sys is exposed without RLS. The live privilege check confirmed anon and authenticated both have SELECT and INSERT privileges. Do not attempt to fix this by blindly enabling RLS on the extension-owned table. Follow the controlled PostGIS relocation path and verify with Supabase Support guidance before any production change.
2. WARNING — PostGIS RPC execution remains public. Three public.st_estimatedextent overloads are SECURITY DEFINER; live ACL checks show execution available to PUBLIC, anon, and authenticated. This remains true despite the remote migration history containing a migration named egid0_restrict_postgis_estimatedextent_rpc_v1; the effective grants must be reconciled, not assumed from the migration name.
3. WARNING — PostGIS remains installed in public. This is the source of the catalog/RPC exposure concerns above.
4. PERFORMANCE — the advisor reports 4 unindexed foreign keys and 46 unused indexes. Treat unused-index results as observational until representative production query traffic exists; do not bulk-drop indexes.

### Required release blockers
- Resolve the PostGIS catalog and RPC exposure with a reviewed, reversible plan and post-change privilege checks.
- Reconcile the remote migration history with version-controlled migration files before applying any further schema change.
- Configure the Pages build with the intended EGID0 Supabase URL and publishable key; never use a service-role or secret key in browser code.
- Create and verify the intended owner account, then perform the controlled one-time owner bootstrap and test that ordinary users cannot grant themselves roles.
- Run positive and negative RLS tests for anon, client, expert, operations, finance, platform_admin, and platform_owner.
- Verify signup, email confirmation, password reset, sign-in, session restoration, and sign-out against the deployed preview.

This remains a point-in-time configuration review, not a penetration test or production certification.
