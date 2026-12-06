# EGID0 PostGIS privilege re-check — 2026-12-07

## Verified outcome

A separate migration named `revoke_public_postgis_estimatedextent_rpc_access_v1` was accepted and recorded as migration version `20261206224202`. However, a direct catalog re-check shows that it did **not** remove the effective grants:

| Function | SECURITY DEFINER | anon EXECUTE | authenticated EXECUTE |
|---|---:|---:|---:|
| public.st_estimatedextent(text,text) | yes | yes | yes |
| public.st_estimatedextent(text,text,text) | yes | yes | yes |
| public.st_estimatedextent(text,text,text,boolean) | yes | yes | yes |

The recorded ACL for each overload still contains PUBLIC, anon, authenticated, and service_role grants, with owner `supabase_admin`. The Supabase Security Advisor continues to report all six anon/authenticated function findings.

The same live advisor still reports:
- Critical: RLS disabled on `public.spatial_ref_sys`.
- Warning: PostGIS extension installed in exposed `public` schema.

A previous attempt to enable RLS on `spatial_ref_sys` failed with SQLSTATE 42501 (`must be owner of table spatial_ref_sys`) and rolled back. Do not treat the accepted REVOKE migration as a successful remediation; catalog evidence proves otherwise.

## Current safe disposition

- No claim of closure: these PostGIS findings remain open.
- Do not alter extension ownership, drop/recreate PostGIS, or move the extension blindly; these actions may break dependent objects and application queries.
- Escalate to Supabase Support / a role with the actual extension-object ownership to perform supported ACL and schema remediation.
- After remediation, verify `pg_proc.proacl`, `has_function_privilege`, `pg_class.relrowsecurity`, then rerun the Supabase Security Advisor.
- EGID1 remains untouched. No production data or application table changes were made by this re-check.
