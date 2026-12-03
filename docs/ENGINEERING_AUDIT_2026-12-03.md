# EGID0 Engineering Audit — 2026-12-03

## Scope and verified baseline

- Repository: `ktg2f7f8f5-boop/EGID0`.
- Main baseline inspected: `93ced4def9440a964c004b941de02506c27625e9`.
- EGID0 is independent of EGID1. EGID1 was not modified.
- This is a repository/configuration review, not a penetration-test certificate or production security certification.

## Repository, CI, and preview

- Stack: React 19, TypeScript 5.9, Vite 7, Supabase JS 2.
- PR #6 (official-reply RPC security regression coverage) is merged to main at `65e3779dea53762b1247a1a7b28684edba9f01ff`.
- Main CI run `47211082162` (run 150) completed successfully. The contract-test step and TypeScript/production-build step both passed.
- GitHub Pages preview run `47211082169` completed successfully, including Vite build, artifact upload, and deployment.
- These results validate static contract tests, compilation, and preview deployment only. They do not prove browser-level or authenticated cross-account correctness.
- The repository has no `package-lock.json`; CI uses `npm install`, not `npm ci`.
- PR #7 was closed without merging. Its audit notes are not treated as merged implementation.

## Verified live Supabase state

The live-state evidence recorded in the project audit identifies these three migrations as applied and checked after application:

| Version | Migration | Verified effect |
|---|---|---|
| `20261203214102` | Official reply approval gate v2 | Reply/event tables, approval RPCs, and client-owned message insert policy |
| `20261203214208` | Request Realtime publication | `messages` and `official_replies` registered in `supabase_realtime` |
| `20261203214209` | Official-reply SECURITY INVOKER and RLS hardening | Eight RPCs converted to SECURITY INVOKER, pinned `search_path`, admin-only write policies |

Post-migration catalog checks recorded in the audit confirmed:
- The official-reply RPCs are SECURITY INVOKER and use `search_path = pg_catalog`.
- Official-reply/event-table writes are constrained by `private.is_platform_admin()` RLS policies and explicit grants.
- The Realtime publication contains `messages` and `official_replies`.
- The official-reply RPCs no longer appear in the Security Advisor SECURITY DEFINER findings.

Additional recorded checks:
- 33 public application tables were inspected; `public.spatial_ref_sys` is the only public table reported without RLS.
- The `egid-voice-evidence` bucket is private, capped at 25 MiB, and restricted to approved audio MIME types.
- Voice Storage policies scope upload/read to the user's folder or authorized admins; deletion is admin-only.
- The project had zero Auth users at the recorded inspection, so no owner bootstrap or cross-account runtime authorization test has been completed.

**Migration-history caution:** the repository contains later payment/message migrations (`20261203220000` and `20261203225000`) beyond the three versions listed above. Their live application status must be checked directly in the EGID0 migration history before applying anything. A SQL file existing in Git is not evidence that it is live.

## Newly identified security issue — inbound message policy

Review of `20261203225000_egid0_consolidate_message_insert_policy_v1.sql` found that its consolidated `messages` INSERT policy permits either the request owner **or a platform admin** to insert into `public.messages`. The frontend now uses the separate approval-gated `official_replies` RPC workflow for official replies, so this admin alternative creates a database-level bypass of the intended approval workflow.

A corrective migration has been prepared on branch `fix/egid0-message-insert-approval-boundary`:

- `20261203235500_egid0_restore_client_only_message_insert.sql`
- It drops the known consolidated/client/admin message INSERT policies and restores owner-only insertion into `public.messages`.
- A regression test asserts that the final policy contains the request-owner check and no admin alternative, while the UI continues to call `create_official_reply` for official replies.
- This corrective migration is **not yet merged or applied to the live database**. CI must pass, and the migration history must be reconciled before application.

## Remaining critical and warning findings

### 1. PostGIS owner-controlled findings — production blocker

The recorded Supabase Security Advisor findings remain:
- Critical: RLS disabled on `public.spatial_ref_sys`.
- Three `public.ST_EstimatedExtent` SECURITY DEFINER overloads remain executable by `PUBLIC`, `anon`, and `authenticated`.
- PostGIS remains installed in the exposed `public` schema.

The table/functions are owned by `supabase_admin`; the connected database role cannot safely change owner-controlled extension settings. Do not attempt ownership bypass, destructive extension changes, or improvised relocation. Obtain supported Supabase owner/Support remediation, preserve spatial lookups, then rerun ACL, RLS, dependency, and Security Advisor checks.

Do not run `ALTER TABLE public.spatial_ref_sys ENABLE ROW LEVEL SECURITY` by itself. RLS without a reviewed read policy can break legitimate spatial-reference lookups.

### 2. Owner bootstrap and runtime authorization

- No verified platform-owner account was recorded.
- Do not seed a privileged account or add a browser-side bootstrap secret.
- Register and verify the intended owner, then grant the role through a controlled owner-level process.
- Test separate client, author, reviewer, approver, unrelated-user, and administrator identities in an isolated EGID0 environment.

### 3. Voice and restricted media

- Audio upload is an explicit-consent, private-storage exception; general customer image/video/file uploads remain out of scope.
- Transcription is manual and requires admin review; no external speech-to-text provider is deployed.
- Retention/deletion automation, access-event auditing, orphan cleanup, and expiry tests remain release gates.
- Do not enable a third-party transcription provider until the provider, Egyptian privacy/legal notice, retention, and server-side secret handling are approved.

### 4. Reproducibility and end-to-end verification

Still required:
- Generate and commit a reviewed dependency lockfile, then use `npm ci`.
- Cross-user/cross-request RLS tests with distinct Auth identities.
- Official-reply draft/review/approval/send runtime tests.
- Booking/payment verification and duplicate-active-transfer negative tests.
- Audio upload/read/delete, signed URL expiry, retention, and access-audit tests.
- Arabic RTL / English LTR and bilingual print/export QA on iPhone and desktop.
- Backup restoration, dependency/security scans, and independent penetration testing.

## Configuration and file organization

- `.env.example` contains only browser-public Supabase URL/publishable-key configuration; no service-role key is intended for the browser.
- `.env` and local environment files are ignored by Git.
- Demo records must remain synthetic and separate from production listings/business records.
- GitHub Pages is a preview surface only; production hosting, domain, secrets, backups, and monitoring remain independently managed.
- `docs/ENGINEERING_AUDIT_2026-12-03.md` is the canonical current audit. Root-level readiness/security/database inventory files are retained as dated historical snapshots or pointers and must not override this audit.

## Release decision

**EGID0 remains test-stage and is not production-ready.** The official-reply workflow and its hardening are merged, and the latest main CI/Pages workflows passed. The PostGIS findings, owner bootstrap, authenticated multi-account tests, voice retention, bilingual export QA, backup/restore, reproducible dependency install, and independent security testing remain open. The admin-to-inbound-message policy bypass also requires the corrective migration to pass CI and be applied/verified before the official-reply workflow is considered fully protected.

## Next execution order

1. Pass CI for the corrective message-policy migration and regression test.
2. Reconcile live Supabase migration history; apply the reviewed correction and verify the effective `messages` INSERT policy.
3. Resolve PostGIS findings through the supported Supabase owner/Support path.
4. Complete verified owner bootstrap and isolated multi-account authorization tests.
5. Implement/test voice retention, deletion, access auditing, and approved transcription.
6. Add the dependency lockfile and use `npm ci`.
7. Complete booking/payment, bilingual export, iPhone/desktop, and backup-restore QA.
8. Perform an independent penetration test before any production decision.
