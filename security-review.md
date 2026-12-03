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
