# EGID0 — Historical database & security review snapshot (2026-12-03)

> Historical point-in-time review. This document contains findings that were later remediated or superseded; do not use it as the current status or execute its SQL examples without revalidation. The canonical current status is [ENGINEERING_AUDIT_2026-12-03.md](ENGINEERING_AUDIT_2026-12-03.md).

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



## 7. Additional privilege and Storage-policy inspection

### Critical — direct table grants on public.spatial_ref_sys

A read-only privilege check confirms that both `anon` and `authenticated` currently have **SELECT and INSERT** privileges on `public.spatial_ref_sys`. Combined with RLS being disabled, this is a real exposed write surface, not merely an advisor warning.

Do not expose this table to the client roles. Immediate containment should be prioritized after checking PostGIS runtime dependencies. Candidate SQL for review (not executed):

```sql
REVOKE ALL PRIVILEGES ON TABLE public.spatial_ref_sys FROM anon, authenticated;
```

Then validate the application and PostGIS functions that may read the reference table. Keep any required access on a narrowly scoped trusted role; do not restore broad client grants.

### Storage policies — voice evidence

The inspected Storage policies on `storage.objects` are:

- SELECT: authenticated user can read objects in their own first-level UID folder, or a platform admin can read the voice bucket.
- INSERT: authenticated user can insert only into their own first-level UID folder in the voice bucket.
- DELETE: platform admin only, scoped to the voice bucket.
- No UPDATE policy was found for this bucket in the inspected policy list.

This is a promising least-privilege shape, but it still needs runtime tests for path spoofing, signed URL expiry, cross-user access, object metadata/MIME bypass, and unauthorized bucket writes. Policy inspection alone is not a penetration test.



## 8. Functional control gap — official platform replies are not approval-gated

The current `RequestMessages.tsx` component inserts messages directly into `public.messages` for both client and admin modes. The live `messages` table has no draft/review/approval/delivery status fields. The current RLS INSERT policy allows an authenticated platform admin to insert directly into a service request, and the UI labels this as an official management reply.

This does **not** implement the required workflow that an EGID reply must be drafted, reviewed, approved, and only then delivered to the client.

Required design before this is accepted:
1. Separate inbound client messages from outbound official replies.
2. Outbound reply lifecycle: `draft → pending_review → approved → sent`; include `rejected` and `withdrawn` where appropriate.
3. Only a reviewer with the designated approval permission may transition a reply to `approved`.
4. Only an approved reply may be delivered or become visible to the client.
5. Store author, reviewer, approver, timestamps, revision history, and reason for rejection.
6. Prevent the author from approving their own reply unless a documented exception is configured.
7. Enforce transitions in database functions/RLS, not only by hiding frontend buttons.
8. Keep all official platform replies text-only.

This is a confirmed implementation gap based on the current frontend component and live database schema/policies. No messages or database records were changed during this inspection.


## 9. Remediation execution status — 2026-12-03

A migration named `egid0_revoke_client_postgis_catalog_and_rpc_access_v1` was recorded as successfully applied by the Supabase migration tool. However, independent post-migration inspection still showed the prior ACL entries on `public.spatial_ref_sys` for `PUBLIC`, `anon`, and `authenticated`, and EXECUTE ACL entries for those client roles on all three `st_estimatedextent` overloads.

A direct follow-up `REVOKE` statement also returned without an error, but a subsequent catalog inspection still showed the grants. Therefore the intended privilege revocation is **NOT verified and must be treated as NOT REMEDIATED**. Do not mark this issue resolved or release based on the migration history alone.

Required next action:
1. Inspect `current_user`, object ownership, `pg_class.relacl`, role membership, and extension ownership.
2. Confirm whether the SQL execution path is applying DDL to the expected database and transaction.
3. Reconcile the recorded migration with live catalog ACLs; create a corrective migration only after the cause is established.
4. Re-run catalog and effective-privilege checks after correction.

No claim is made that the PostGIS permissions have been fixed.


## 10. Root cause identified for the failed PostGIS ACL change

Further catalog inspection established:

- SQL session identity: `current_user = postgres`, `session_user = postgres`.
- `public.spatial_ref_sys` owner: `supabase_admin`.
- `supabase_admin` is a superuser role, but `postgres` is not a member of `supabase_admin`.
- The table ACL still contains explicit grants to `anon` and `authenticated`, plus SELECT to `PUBLIC`.
- The three function ACLs still contain EXECUTE for `PUBLIC`, `anon`, and `authenticated`.

This explains why a REVOKE executed as `postgres` did not remove ACL entries on objects owned by `supabase_admin`. The migration record alone is not proof of successful privilege remediation.

**Corrective path:** use an authorized owner-level Supabase administrative execution context for these extension-owned objects, or obtain Supabase platform-owner assistance. Do not attempt to transfer extension ownership or grant elevated role membership as a workaround. After an owner-authorized change, verify both raw ACLs and effective privileges, then run PostGIS smoke tests.

