# EGID0 — PostGIS owner-level security remediation

Status: **OPEN — do not treat as remediated**  
Project: EGID0 / `pijmlbzwbwldsqdsgrsx`  
Review date: 2026-12-03

## Why this is required

The live Supabase Security Advisor reports:

1. Critical: RLS is disabled on `public.spatial_ref_sys`.
2. Warning: three `SECURITY DEFINER` overloads of `public.st_estimatedextent` are executable by `PUBLIC`, `anon`, and `authenticated`.
3. Warning: PostGIS is installed in the exposed `public` schema.

Catalog inspection confirms that the table and extension objects are owned by `supabase_admin`, while the connected project database role cannot safely change ownership-controlled settings. A previous migration attempt was rejected and did not apply. The application does not call these RPC functions.

## Owner-level remediation requested

Ask Supabase Support / the PostGIS extension owner to perform the following as a controlled, owner-authorized operation, preserving PostGIS compatibility and spatial-reference lookups:

- Enable RLS on `public.spatial_ref_sys`.
- Remove all write privileges on that table from `anon` and `authenticated`; preserve only the read privilege needed for spatial-reference metadata.
- Add an explicit read-only RLS policy for `anon` and `authenticated` if those roles require reference lookups. The reference table contains public coordinate-system metadata, not EGID customer records.
- Revoke execution of the following RPC overloads from `PUBLIC`, `anon`, and `authenticated`, unless Supabase confirms a platform dependency that requires them:
  - `public.st_estimatedextent(text, text)`
  - `public.st_estimatedextent(text, text, text)`
  - `public.st_estimatedextent(text, text, text, boolean)`
- Review whether PostGIS can remain in `public` under the current Supabase-supported architecture. Do not relocate it as an improvised fix; plan any relocation with a database backup, dependency inventory, and Supabase guidance.

## Illustrative SQL for the authorized object owner only

This is a proposed least-privilege target, **not executed SQL**. Supabase Support must validate the grants, ownership, and platform dependencies before applying it.

```sql
ALTER TABLE public.spatial_ref_sys ENABLE ROW LEVEL SECURITY;

REVOKE INSERT, UPDATE, DELETE, TRUNCATE, REFERENCES, TRIGGER
ON TABLE public.spatial_ref_sys
FROM anon, authenticated;

GRANT SELECT ON TABLE public.spatial_ref_sys TO anon, authenticated;

CREATE POLICY spatial_ref_sys_read_only
ON public.spatial_ref_sys
FOR SELECT
TO anon, authenticated
USING (true);

REVOKE EXECUTE ON FUNCTION public.st_estimatedextent(text, text)
FROM PUBLIC, anon, authenticated;

REVOKE EXECUTE ON FUNCTION public.st_estimatedextent(text, text, text)
FROM PUBLIC, anon, authenticated;

REVOKE EXECUTE ON FUNCTION public.st_estimatedextent(text, text, text, boolean)
FROM PUBLIC, anon, authenticated;
```

Do not execute this from the current application migration role. The table/function owner or Supabase Support must apply and validate the changes.

## Post-remediation verification

1. Run Supabase Security Advisor again; the RLS-disabled finding and the three public SECURITY DEFINER findings must be absent.
2. Query `pg_class.relrowsecurity` for `public.spatial_ref_sys`; it must be true.
3. Query `information_schema.role_table_grants`; `anon` and `authenticated` must have SELECT only, with no write privileges.
4. Query `pg_proc.proacl` for all three overloads; `PUBLIC`, `anon`, and `authenticated` must not have EXECUTE.
5. Run a spatial-reference read test and the application's full database/RLS regression tests.
6. Record the support ticket, approved change, backup/restore point, and post-change advisor output in this repository.

## Release gate

EGID0 remains a test-stage system until the owner-level findings are closed and independently verified. Do not enable real customer data, public production traffic, or production uploads as a workaround. EGID1 is out of scope and must remain untouched.
