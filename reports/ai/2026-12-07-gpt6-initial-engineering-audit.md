# EGID0 Initial Engineering & Security Audit
**Date:** 2026-12-07 (UTC)  
**Agent:** GPT-6  
**Repository:** `ktg2f7f8f5-boop/EGID0`  
**Authorized branch:** `audit/initial-baseline`  
**Branch base SHA observed:** `6da8048203a4824ca118e867f9d939fa8cc3caaa`  
**Main SHA observed:** `88bc33ce84e0bcc1660c6574cae156399f7a8c2c`  
**Supabase project inspected read-only:** `pijmlbzwbwldsqdsgrsx`

## Scope and safety
Followed repository instructions in `AGENTS.md`, `CLAUDE_HANDOFF.md`, and `AI_WORK_PROTOCOL.md`. This was a read-only code/database audit plus documentation handoff. No application code, production database schema/data, Auth users/roles, storage policies, secrets, hosting, or deployment were changed. EGID1 was not accessed. Main was not modified.

## Files and evidence inspected
- Project context: `README.md`, `PROJECT_CHARTER.md`, `IMPLEMENTATION-BASELINE.md`, `DOMAIN_REQUIREMENTS.md`, `MODULES.md`, `SECURITY_BASELINE.md`, `ACCEPTANCE_CRITERIA.md`, `DECISIONS.md`, `API_CONTRACTS.md`, `CODEX_EXECUTION_PLAN.md`, `CURRENT_READINESS_2026-12-03.md`.
- Application: `App.tsx`, `supabase.ts`, `RequestMessages.tsx`, `AdminVoiceInbox.tsx`, `VoiceNoteRecorder.tsx`.
- SQL: seven files under `supabase/migrations/`, plus `001_initial_schema.sql`.
- Tests/CI: `tests/security-contracts.test.mjs`, `package.json`, `.github/workflows/ci.yml`.
- Live Supabase read-only catalog: RLS policies for `voice_records`, `transcriptions`, `service_requests`, `messages`, `official_replies`, `payments`; earlier catalog and Security Advisor checks for PostGIS.

## Findings

### CRITICAL — Managed PostGIS security findings remain open
Evidence: live Supabase Security Advisor and catalog checks recorded in the existing readiness and PostGIS re-check reports.
- `public.spatial_ref_sys` is owned by `supabase_admin` and RLS is disabled.
- Three `public.st_estimatedextent` SECURITY DEFINER overloads remain executable by `anon` and `authenticated`.
- PostGIS remains installed in `public`.
- A recorded REVOKE migration did not remove effective grants; direct ACL/privilege checks still showed access. Attempting ALTER TABLE on the extension-owned table failed with SQLSTATE 42501.
Impact: database linter/security exposure remains unresolved.  
Disposition: no unsafe ownership change, DROP EXTENSION, or speculative relocation attempted. Requires Supabase Support/extension-owner action and fresh Advisor + catalog verification. Production release remains blocked.

### HIGH — Owner bootstrap and authenticated workflow E2E are not verified
Evidence: live project inventory in `CURRENT_READINESS_2026-12-03.md` and previous live checks: zero Auth users, zero platform ownership records, zero privileged owner/admin role records, and no real test bookings/payments/voice records.
Impact: no evidence that the intended first owner can be safely established or that cross-account flows pass end-to-end.  
Disposition: register a verified owner through the intended Auth flow and use an audited grant procedure; then use two synthetic test accounts for positive/negative RLS tests. No guessed identity or browser-side privilege escalation.

### HIGH — Voice retention/deletion automation is absent
Evidence: `README.md` explicitly states voice-record retention automation is incomplete; `VoiceNoteRecorder.tsx` stores private originals and `AdminVoiceInbox.tsx` handles manual transcription. No deployed Edge Functions were found in the prior live inventory.
Impact: privacy/retention requirements are not satisfied for real customer recordings.  
Disposition: keep voice intake test-only until the owner approves a retention period and a server-side deletion/audit mechanism is implemented and tested.

### MEDIUM — Admin voice transcript editor depends on database RLS for all authorization
Evidence: `AdminVoiceInbox.tsx` directly upserts `transcriptions`; live `pg_policies` confirms INSERT/UPDATE/DELETE policies call `private.is_platform_admin()`, and SELECT is limited to platform admins or the sender owning the associated voice record.
Impact: current authorization boundary is database-side (good), but the UI marks records as reviewed after direct upsert and has no explicit review-event/audit table or separate reviewer identity in the component. Confirm that DB constraints/triggers record reviewer and review timestamp; current policy snapshot alone does not establish that.  
Disposition: before production, add an explicit audited review RPC/state transition or prove an existing trigger provides equivalent immutable evidence. Do not weaken RLS.

### MEDIUM — Official reply separation-of-duties is defined but not end-to-end proven
Evidence: migrations `20261203214102_...` and `20261203214209_...` define separate author/reviewer/approver fields, RPCs, and SECURITY INVOKER hardening; `RequestMessages.tsx` calls the workflow RPCs.  
Impact: static contracts do not prove that every state transition and Realtime notification behaves correctly under real distinct user identities.  
Disposition: exercise draft → submit → review → approve → send using at least three distinct synthetic admin identities where the intended governance requires separation; verify sent replies alone are customer-visible.

### MEDIUM — Messaging RLS is scoped, but admin message visibility is broad
Evidence: live `messages_scoped_read` policy allows `private.is_platform_admin()` to read all messages; `messages_client_create` limits inserts to the authenticated requester.  
Impact: all platform admins, not only assigned staff, can read messages. This may be an intentional central-admin model, but it is broader than least-privilege assignment scoping in the baseline.  
Disposition: owner decision required: confirm global admin visibility or add staff assignment/department scope before production. Do not change without that decision.

### MEDIUM — Build and tests were not executed in this environment
Evidence: repository scripts are `npm test` and `npm run build`; this session had GitHub file/API and Supabase read-only access but no checked-out working tree or Node runtime tied to the branch.  
Impact: no claim of passing tests, TypeScript, or production build can be made from source inspection alone.  
Disposition: run CI on `audit/initial-baseline` after a commit or run the exact commands in a controlled local checkout. Capture exit codes and run URLs.

### LOW — Historical readiness documents need reconciliation
Evidence: `CURRENT_READINESS_2026-12-03.md` contains follow-up notes, while later live migration history and security checks have evolved.  
Impact: readers may confuse historical state with current verification.  
Disposition: keep dated audit records immutable and link to the newest verified report from the documentation index.

## Verified positive controls
- Browser Supabase client reads only `VITE_SUPABASE_URL` and `VITE_SUPABASE_PUBLISHABLE_KEY`; no service-role key is present in `supabase.ts` or `.env.example`.
- Live `voice_records` insert policy binds `sender_user_id) and object path prefix to `auth.uid()` and requires ownership of the related service request.
- Live `transcriptions` insert/update/delete policies require `private.is_platform_admin()`; read access is admin or the owner of the associated recording.
- Live client message insert policy binds sender and request owner to `auth.uid()`.
- Live payment insert policy requires payer ownership, submitted bank-transfer state, reference text, and exact invoice/booking amount and currency.
- A partial unique index migration is present for one active submitted/under-review booking transfer.
- Private audio bucket settings were previously verified as private, with a 25 MiB cap and audio MIME allowlist.

## Tests and commands
- `npm test`: NOT RUN (no branch checkout/runtime in this session).
- `npm run build`: NOT RUN (no branch checkout/runtime in this session).
- Browser E2E, iPhone Safari/PWA, restore, penetration test: NOT RUN.
- No test is reported as passed by this audit.

## Required next actions (priority order)
1. Supabase Support resolves PostGIS ownership/ACL/schema findings; re-run Security Advisor and catalog checks.
2. Establish verified platform owner and two or more synthetic test accounts.
3. Approve voice retention policy and implement/test deletion + review audit.
4. Decide whether admin message visibility is global or assignment-scoped.
5. Run CI and end-to-end workflow tests with synthetic accounts.
6. Complete bilingual exports, mobile QA, backup restore, privacy review, and independent penetration testing before any production release.

## Integrity confirmation
EGID1 untouched. Main untouched. No production Supabase mutation. No secrets or real customer data added. No application code was changed in this audit.
