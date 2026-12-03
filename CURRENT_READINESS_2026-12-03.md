# EGID0 — Current Readiness and Follow-up Audit

Audit date: 2026-12-03  
Scope: EGID0 repository and Supabase project `pijmlbzwbwldsqdsgrsx` only. EGID1 is out of scope and was not modified.

## Deployment and build

- Latest verified commit at audit start: `ca87da35c526dac2e539d75a05c1edaa15fe8e3b`.
- EGID0 CI run `47196696636`: completed successfully.
- GitHub Pages deployment run `47196693255`: completed successfully.
- These results verify TypeScript/build and Pages deployment. They do not establish browser-level or authenticated end-to-end correctness.
- Live test URL: https://ktg2f7f8f5-boop.github.io/EGID0/

## Live database inventory

- Supabase project reports `ACTIVE_HEALTHY`.
- 14 migrations are recorded as applied.
- 29 inspected application tables in `public` have RLS enabled.
- PostGIS-managed `public.spatial_ref_sys` is the exception: owner `supabase_admin`, RLS disabled.
- PostGIS 3.3.7 is installed in `public` and owned by `supabase_admin`.
- The voice evidence bucket `egid-voice-evidence` is private, limited to 25 MiB, and restricted to supported audio MIME types.
- Storage policies permit a signed-in user to upload only into their own UID folder, read their own recordings, and allow platform admins to read/delete.
- Current account/data counts: 0 Auth users, 0 platform ownership records, 0 platform admin roles, 0 bookings, 0 payment records, and 0 voice records. Consequently, authenticated workflow behavior has not yet been exercised against real test accounts.

## Current Security Advisor findings

The latest Security Advisor security check completed and returned:

1. **Critical:** RLS disabled on `public.spatial_ref_sys`.
2. **Warning:** three `public.ST_EstimatedExtent` overloads are `SECURITY DEFINER` and executable by both `anon` and `authenticated`.
3. **Warning:** PostGIS is installed in the exposed `public` schema.

Catalog inspection confirms the PostGIS table and functions are owned by `supabase_admin`. The connected database role cannot safely perform owner-controlled remediation. No ownership bypass, destructive extension operation, or unreviewed relocation was attempted.

**Launch gate:** Do not enable real public data or production users until Supabase Support / the extension owner completes the owner-level remediation, followed by a fresh Advisor and ACL/RLS verification. See [POSTGIS_OWNER_REMEDIATION.md](./POSTGIS_OWNER_REMEDIATION.md).

## Additional implementation gaps found during read-only review

1. **Owner bootstrap remains absent.** No Auth user or owner record exists. The platform owner must register and complete identity verification; do not create an owner by inserting a guessed account or exposing privileged bootstrap logic in the browser.
2. **Official platform replies need a controlled write path.** Current `messages` RLS policies allow client message creation and scoped reading, but no admin INSERT policy was found. Implement a narrowly scoped server-side/admin-authorized reply path before enabling official written responses.
3. **Duplicate active booking payments are not database-constrained.** The UI suppresses a second transfer action when it sees an existing non-rejected transfer, but the database has no unique active-payment constraint for a booking. A safe migration should be designed and checked against existing records before real payments are enabled.
4. **Voice transcription is manual only.** No speech-to-text provider or Edge Function is deployed. The original recording remains private; no external transcription processing should be enabled until provider, privacy notice, and server-side secret handling are approved.
5. **Retention automation is not implemented.** The private voice workflow remains test-only until retention/deletion scheduling and audit behavior are implemented.
6. **End-to-end verification is pending.** There are currently no real Auth users, bookings, payments, or voice records with which to exercise cross-account RLS and workflow tests.

## Safe next sequence

1. Obtain Supabase Support / owner-level remediation for PostGIS and verify the exact three findings are cleared.
2. Register and verify the platform owner through the intended Auth flow; then grant owner capability through a controlled administrative process.
3. Add the server-authorized official-message path and a database-level duplicate-payment guard through reviewed migrations.
4. Implement approved voice transcription and retention controls without exposing provider credentials to the browser.
5. Run two-account positive/negative RLS tests, booking/payment tests, audio access tests, bilingual print/export tests, and iPhone browser QA.
6. Only then make a production-readiness decision.

## Scope and integrity

This is an engineering status record, not a security certification or penetration-test report. No database changes were made during this audit. EGID1 was not modified.
