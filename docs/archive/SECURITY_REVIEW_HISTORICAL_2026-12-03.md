> **Historical snapshot — superseded.** This document preserves an earlier review and contains time-specific findings that may no longer reflect the live state. For current status, use `../ENGINEERING_AUDIT_2026-12-03.md`.

# EGID0 — Security and Readiness Review

Review date: 2026-12-03  
Scope: EGID0 repository and the connected Supabase project named EGID0 only. EGID1 was not modified.

## Confirmed state

- Supabase project: EGID0, region `eu-central-1`, status `ACTIVE_HEALTHY`.
- Existing migration history: 13 applied migrations (including `20261203194222_payment_submission_hardening`). Do not replay or duplicate them.
- Application tables: Row Level Security is enabled on the application tables inspected.
- Public catalog: 6 service catalog rows, 22 dictionary terms, and 42 translation entries.
- Demo listings: 3 industrial-property records.
- Voice evidence bucket: `egid-voice-evidence`, private, 25 MiB object limit, audio MIME types only.
- Voice storage policies restrict authenticated users to their own folder; admin-only deletion is configured.
- Client workflows now include Supabase email sign-in/sign-up, authenticated service requests, project-file creation, 60-minute consultation booking requests, and expert applications. These use existing RLS rules; expert profiles remain private until management approval.
- The admin dashboard checks platform ownership/admin roles through RLS-protected tables. It supports request/project review and expert approval/rejection; booking records are visible, but payment verification is intentionally not enabled without a controlled receipt-review process.
- Publicly approved expert profiles, the active service catalog, and bilingual dictionary terms/approved translation counts load from Supabase. A language-aware in-app back button and bilingual A4 print/PDF-ready report view have also been added.

## Voice transcription readiness

- Original voice recordings are uploaded to the private `egid-voice-evidence` bucket and linked to the authenticated user's service request.
- The admin inbox supports manual transcript entry and review while preserving the original audio.
- A machine-generated transcript, if present, is now clearly distinguished from a reviewed transcript in the admin inbox.
- **Automated speech-to-text is not yet connected.** No external transcription provider is configured. Before enabling one, EGID must approve the provider, the user-facing third-party-processing notice, and the required server-side secret. Do not place provider API keys in the browser or repository.

## Blocking security findings

Supabase Security Advisor currently reports:

1. **Critical — RLS disabled on `public.spatial_ref_sys`.** The table is PostGIS-managed. Inspection also found broad table grants to `anon` and `authenticated`, including write privileges. This must be corrected by the database/extension owner while preserving read-only spatial-reference lookups.
2. **Warning — three public `ST_EstimatedExtent` SECURITY DEFINER overloads** remain executable by `anon` and `authenticated`. They should be restricted to trusted roles if the application does not need them through PostgREST.
3. **Warning — PostGIS extension is installed in `public`.** Any schema relocation must be planned against the live PostGIS dependencies; do not move it as an unreviewed quick fix.

A hardening migration was attempted but PostgreSQL rejected it because the connected database role is not the owner of `spatial_ref_sys`. Direct SQL inspection confirmed the current role is `postgres` (not superuser) while the table and PostGIS extension are owned by `supabase_admin`. The transaction did not apply. No security change is claimed as completed. This requires an owner-level Supabase database/extension operation; do not try to bypass it by transferring extension objects casually. After owner-level remediation, rerun the security checks.

## Account and launch readiness

- No Auth users or platform-owner records existed at review time.
- The owner/admin account must be registered and identity-verified before granting `platform_owner` privileges.
- Do not grant owner privileges through browser code or public client-side state.
- The frontend remains a test build. Owner-account bootstrap, automated voice transcription, retention automation, payment receipt review, full bilingual document export, and browser-level QA still require implementation and verification. The admin dashboard code is present but cannot be entered until an authorized owner/admin account exists.
- CI run #34 completed successfully for commit `3702c35f9b240891e6e3341b309a245c16ca9e23`: dependency installation, TypeScript checks, and the Vite production build all passed. This verifies compilation/build only, not live browser behavior, print rendering in every browser, or deployment.
- A GitHub Actions build workflow has been added. Workflow run **#13** for commit `b486318cf5bceef3256c2c76126f64b02cd0c462` completed successfully: dependency installation, TypeScript checks, and the Vite production build all passed. This verifies compilation/build only, not runtime behavior or deployment.

## Operational safeguards

- Never expose a Supabase service-role key in the browser or any `VITE_*` variable.
- Keep the voice bucket private.
- Do not add general image, video, or document uploads to client workflows.
- Keep demo records clearly labeled and separate from real business records.
- Review all RLS policies and storage policies before enabling real users or production data.

## Follow-up verification — 2026-12-03

A fresh read-only inspection was performed against the live EGID0 project after the documentation commits:

- Supabase Security Advisor completed all security, performance, and health checks. The same four security findings remain: one critical RLS-disabled table (public.spatial_ref_sys), three public ST_EstimatedExtent SECURITY DEFINER overloads callable by anon and authenticated, and PostGIS installed in public.
- Direct catalog inspection confirms that public.spatial_ref_sys still has RLS disabled and broad table privileges for anon and authenticated, including INSERT, UPDATE, and DELETE. This is a confirmed unresolved exposure, not merely a stale warning. No attempt was made to bypass the extension/table owner boundary.
- All inspected EGID application tables have RLS enabled. The exception is the PostGIS-managed spatial_ref_sys table.
- The egid-voice-evidence bucket is confirmed private, limited to 25 MiB, and restricted to audio MIME types. Storage policies permit authenticated uploads only into the uploader's own user-ID folder, reads by the owner or platform admin, and deletion by platform admin. The database also has owner-scoped voice_records and transcriptions policies.
- Voice workflow progress: authenticated users can now record audio-only notes against an existing service request after accepting an explicit privacy notice. The frontend enforces supported audio MIME types, a 15-minute duration limit, and a 25 MiB file limit; it uploads only to the private bucket under the user's own folder, then inserts an owner-scoped voice_records row. If metadata insertion fails, the just-uploaded object is removed. Authorized admins can play recordings using 60-second signed URLs and save a manually reviewed transcript plus optional translation while preserving the original audio. No automated speech-to-text provider or Edge Function is deployed; recordings are not sent externally. Retention automation/deletion scheduling is not implemented, so this remains a test workflow and must not be treated as production-ready.
- Bank-transfer reference submission and admin review are implemented in the frontend. The payment record is text-only; no receipt or image upload is enabled. The RLS policy now requires the payer to own the linked booking/invoice, the exact management-set amount and currency, a bank-transfer method, a bounded non-empty reference, and null verification metadata on client inserts. Admin verification and booking confirmation are separate actions.
- Live account inspection returned 0 Auth users, 0 platform ownership records, and 0 platform admin roles. Owner bootstrap therefore remains blocked pending the owner's registration and identity confirmation.
- Supabase currently reports no deployed Edge Functions for this project.
- Latest verified GitHub Actions run at the time of this update: EGID0 CI #48, run ID 47185050069, for commit e04cbaccb152591f8cee40caf8ff1cbe012ebdd7; dependency installation, TypeScript check, and production build all succeeded. This verifies compilation/build only, not live browser behavior or end-to-end microphone/storage authorization.

### Current readiness decision

EGID0 is a working test-stage frontend and database foundation, not production-ready. The critical PostGIS exposure must be remediated by the Supabase extension/table owner before public launch. Owner bootstrap, browser-level QA, automated voice transcription and retention automation, automated voice transcription and retention automation, complete bilingual export, and end-to-end payment/browser QA are still open. EGID1 remains untouched.


## Follow-up implementation — bank transfer workflow

- The client booking view now displays the session price set by management and allows submission of a bank transfer reference as text only. No receipt, image, or general file is uploaded.
- The admin dashboard can set the session amount, review submitted transfer references, verify or reject a transfer, and separately confirm the booking only when a verified transfer exists.
- Payment inserts are governed by the new migration `20261203194222_payment_submission_hardening`: the authenticated payer must own the referenced booking or invoice, submit the exact configured amount and currency, use bank transfer, provide a 1–160 character reference, and leave verification metadata null. Payment reads are payer/admin scoped; updates are admin-only.
- Verifying a payment record does not update or confirm the booking. A separate explicit admin action updates the booking's payment and booking statuses together after a verified payment record exists.
- End-to-end payment behavior has not yet been exercised with real authenticated test accounts. CI build verification is pending for the latest commit at the time of this review.


## PostGIS owner-boundary confirmation — 2026-12-03

A fresh catalog inspection confirms the remaining PostGIS findings are owned by `supabase_admin`:

- `public.spatial_ref_sys` owner is `supabase_admin`; RLS remains disabled; `anon` has INSERT and `authenticated` has UPDATE privileges.
- All three exposed `public.ST_EstimatedExtent` overloads are `SECURITY DEFINER`, owned by `supabase_admin`, and their ACL explicitly grants EXECUTE to `PUBLIC`, `anon`, and `authenticated`.
- The connected `postgres` role cannot safely assume ownership or revoke owner-controlled ACLs in this state. No owner boundary was bypassed.

Supabase's current PostGIS guide explains that PostGIS 2.3+ is not ordinarily relocatable. The supported path requires a database backup, dependency planning, and a controlled extension migration; the guide also describes a Supabase Support-assisted relocation procedure. Do not run `DROP EXTENSION postgis CASCADE` or attempt an unreviewed relocation in EGID0. The next safe action is a Supabase Support request for owner-level remediation of `spatial_ref_sys` RLS/grants and the three `ST_EstimatedExtent` function ACLs, with spatial type compatibility preserved. Reference: https://supabase.com/docs/guides/database/extensions/postgis

The critical RLS exposure and three SECURITY DEFINER warnings remain open and block public launch.


## Latest CI verification — 2026-12-03

- Commit `629ca42017c07e2e12c46cade2b9ae1c8ef6e3cc` persists the selected Arabic/English interface language in browser storage while continuing to set the document language and RTL/LTR direction.
- GitHub Actions CI run **#82** completed successfully: dependency installation, TypeScript check, and Vite production build all passed. Run: https://github.com/ktg2f7f8f5-boop/EGID0/actions/runs/47190675329
- This is a successful compile/build gate only. It does not establish browser-level language persistence, print/export correctness, live authentication, RLS behavior under real user sessions, or deployment readiness.
- A fresh Supabase Security Advisor check still reports the same unresolved PostGIS findings. All inspected EGID application tables have RLS enabled; `public.spatial_ref_sys` remains the exception. The three PostGIS `ST_EstimatedExtent` overloads remain callable by `anon` and `authenticated`.
- No owner-boundary bypass or unreviewed PostGIS relocation was attempted. See `POSTGIS_OWNER_REMEDIATION.md` for a controlled owner-level remediation request and verification checklist.


## Follow-up database controls — 2026-12-03

- Applied and verified a narrowly scoped RLS INSERT policy for official platform replies in `messages`: authenticated identity, `private.is_platform_admin()`, matching sender UID, and an existing service request are all required.
- Added and verified a partial unique index preventing more than one active (`submitted` or `under_review`) bank-transfer payment per booking. Rejected/refunded history remains available.
- Added five Node security/workflow contract tests and made CI run them before the production build. The latest run must complete before reporting them green.
- The frontend still has no messages-table integration; admin reply composer and client thread are outstanding. The database policy is only the authorization foundation.
- PostGIS findings remain unresolved and continue to block production use: `spatial_ref_sys` RLS disabled; three public `ST_EstimatedExtent` SECURITY DEFINER overloads executable by `anon` and `authenticated`; extension remains in `public`.
