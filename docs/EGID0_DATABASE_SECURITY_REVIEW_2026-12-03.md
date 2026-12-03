# EGID0 — Database & Security Review

**Review date:** 2026-12-03  
**Environment:** EGID0 (independent test project)  
**Supabase project ref:** `pijmlbzwbwldsqdsgrsx`  
**Repository:** `ktg2f7f8f5-boop/EGID0`  
**Scope:** Read-only inspection. No database schema, policies, grants, storage settings, or production deployment were changed during this review.

## 1. Confirmed architecture and scope

- EGID0 is a separate GitHub repository and a separate Supabase project from EGID1.
- The repository describes a React 19 + TypeScript + Vite 7 client using Supabase Auth and database access.
- The existing migration history is present. Do not replay or duplicate migrations.
- Public application tables include profiles, roles, expert profiles, service catalog, service requests, projects, bookings, messages, voice records, transcriptions, payments, invoices, industrial properties, brokerage records, bilingual dictionaries/documents, system settings, and audit logs.
- All inspected application tables in the `public` schema have RLS enabled **except** the PostGIS-managed `public.spatial_ref_sys` table.
- The `egid-voice-evidence` bucket exists, is private, has a 25 MiB limit, and allows audio MIME types only.

## 2. Security findings

### Critical — public.spatial_ref_sys has RLS disabled

The Supabase security advisor reports `rls_disabled_in_public`. Direct database inspection confirms `public.spatial_ref_sys.relrowsecurity = false`.

**Important:** Do not blindly enable RLS on this extension-managed reference table. Enabling RLS without appropriate policies can break legitimate PostGIS operations. First determine whether the table needs to be exposed through the Data API, inspect table grants and application usage, and review the PostGIS extension schema/dependency plan.

Potential containment to evaluate after dependency review: revoke direct table privileges from `anon` and `authenticated` if the application does not require direct access. Do not apply until the usage and grants have been verified.

### High — PostGIS SECURITY DEFINER RPC overloads are executable by anon and authenticated

The security advisor reports three exposed `public.st_estimatedextent` overloads. Direct privilege inspection confirms all three are SECURITY DEFINER and executable by both `anon` and `authenticated`:

- `public.st_estimatedextent(text,text)`
- `public.st_estimatedextent(text,text,text)`
- `public.st_estimatedextent(text,text,text,boolean)`

The migration history includes `egid0_restrict_postgis_estimatedextent_rpc_v1`, but the live grants still show execution rights. Review the migration body and extension ownership before applying a corrective migration.

Candidate revocation SQL for review only (not executed):

```sql
REVOKE EXECUTE ON FUNCTION public.st_estimatedextent(text, text) FROM PUBLIC, anon, authenticated;
REVOKE EXECUTE ON FUNCTION public.st_estimatedextent(text, text, text) FROM PUBLIC, anon, authenticated;
REVOKE EXECUTE ON FUNCTION public.st_estimatedextent(text, text, text, boolean) FROM PUBLIC, anon, authenticated;
```

Before using this SQL, confirm that no client workflow legitimately calls these RPCs. If a trusted server-side workflow needs them, grant only to the narrow server role after testing.

### Warning — PostGIS extension is installed in public

The security advisor reports `extension_in_public` for PostGIS. Moving an existing extension requires dependency-aware planning and a tested migration; do not move it during routine UI work.

### Informational — unused indexes

The performance advisor reports 43 unused indexes. This is expected in a new/demo environment with little query traffic. Do not drop them based only on this observation. Reassess after representative workloads and query-plan analysis.

## 3. Voice evidence storage

Verified bucket configuration:

- Bucket: `egid-voice-evidence`
- Public: `false`
- Maximum object size: 25 MiB
- MIME allowlist: audio/webm, audio/ogg, audio/mpeg, audio/mp4, audio/wav, audio/aac

This confirms the bucket-level configuration only. It does **not** prove that every Storage policy is correct. Storage object policies, signed URL issuance, retention/deletion automation, and owner-scoping still require dedicated tests.

## 4. Existing migration history

The EGID0 database already contains migrations for core foundation, bilingual catalog/demo seed, auth bootstrap/function hardening, RLS hardening, index optimization, PostGIS RPC restriction, admin policy changes, project RLS recursion fixes, bilingual documents/translations, platform defaults, payment hardening, industrial property license tracking, official replies/payment guard, and message policy consolidation.

**Rule:** inspect the live migration history and current schema before proposing any new migration. Never replay historical migrations.

## 5. Required next checks

1. Inspect table grants on `public.spatial_ref_sys` and confirm whether it is exposed through the Data API.
2. Inspect the exact SQL body of `egid0_restrict_postgis_estimatedextent_rpc_v1` and reconcile it with current function privileges.
3. Inspect all Storage policies for `egid-voice-evidence`, including SELECT, INSERT, UPDATE, and DELETE.
4. Test that a client cannot read another client's voice record or request.
5. Test that no client can create arbitrary objects in other buckets or upload image/video/general files.
6. Verify that a voice signed URL is short-lived and never stored as a durable public URL.
7. Review all SECURITY DEFINER functions, their search_path, ownership, and grants.
8. Run the TypeScript checks, test suite, and Vite production build against the current repository revision.

## 6. Release gate

EGID0 is **not security-cleared for production** based on this review. The two exposed PostGIS RPC grants and the public-schema PostGIS finding require resolution or a documented, reviewed exception. No penetration test has been performed. No legal compliance certification is implied by this document.

