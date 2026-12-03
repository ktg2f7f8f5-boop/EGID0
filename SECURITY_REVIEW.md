# EGID0 — Security and Readiness Review

Review date: 2026-12-03  
Scope: EGID0 repository and the connected Supabase project named EGID0 only. EGID1 was not modified.

## Confirmed state

- Supabase project: EGID0, region `eu-central-1`, status `ACTIVE_HEALTHY`.
- Existing migration history: 12 applied migrations. Do not replay or duplicate them.
- Application tables: Row Level Security is enabled on the application tables inspected.
- Public catalog: 6 service catalog rows, 22 dictionary terms, and 42 translation entries.
- Demo listings: 3 industrial-property records.
- Voice evidence bucket: `egid-voice-evidence`, private, 25 MiB object limit, audio MIME types only.
- Voice storage policies restrict authenticated users to their own folder; admin-only deletion is configured.
- New client workflow: Supabase email sign-in/sign-up and authenticated service-request submission have been added to the frontend. The database policy requires the requester's own auth UID and `submitted` status.

## Blocking security findings

Supabase Security Advisor currently reports:

1. **Critical — RLS disabled on `public.spatial_ref_sys`.** The table is PostGIS-managed. Inspection also found broad table grants to `anon` and `authenticated`, including write privileges. This must be corrected by the database/extension owner while preserving read-only spatial-reference lookups.
2. **Warning — three public `ST_EstimatedExtent` SECURITY DEFINER overloads** remain executable by `anon` and `authenticated`. They should be restricted to trusted roles if the application does not need them through PostgREST.
3. **Warning — PostGIS extension is installed in `public`.** Any schema relocation must be planned against the live PostGIS dependencies; do not move it as an unreviewed quick fix.

A hardening migration was attempted but PostgreSQL rejected it because the connected database role is not the owner of `spatial_ref_sys`. The transaction did not apply. No security change is claimed as completed. Resolve the ownership limitation through the Supabase-supported database/extension administration path, then rerun the security checks.

## Account and launch readiness

- No Auth users or platform-owner records existed at review time.
- The owner/admin account must be registered and identity-verified before granting `platform_owner` privileges.
- Do not grant owner privileges through browser code or public client-side state.
- The frontend is still a test build. Projects, bookings, voice capture/transcription, owner administration, and full bilingual document export require implementation and verification.
- A GitHub Actions build workflow has been added. Workflow run **#13** for commit `b486318cf5bceef3256c2c76126f64b02cd0c462` completed successfully: dependency installation, TypeScript checks, and the Vite production build all passed. This verifies compilation/build only, not runtime behavior or deployment.

## Operational safeguards

- Never expose a Supabase service-role key in the browser or any `VITE_*` variable.
- Keep the voice bucket private.
- Do not add general image, video, or document uploads to client workflows.
- Keep demo records clearly labeled and separate from real business records.
- Review all RLS policies and storage policies before enabling real users or production data.
