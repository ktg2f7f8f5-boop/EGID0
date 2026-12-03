# EGID0 Engineering Audit — 2026-12-03

## Scope and baseline

- Repository: `ktg2f7f8f5-boop/EGID0`
- Current main commit after the verified messaging/security merge: `65e3779dea53762b1247a1a7b28684edba9f01ff`
- EGID1 is explicitly out of scope and was not modified.
- This is a repository and configuration audit, not a penetration-test certificate.

## Verified repository and CI state

- Stack: React 19, TypeScript 5.9, Vite 7, Supabase JS 2.
- The official-reply messaging/security change set is merged into `main` through PR #6.
- Latest-head CI run `47209886921` completed successfully on the exact merged PR head: all 14 Node contract tests passed, TypeScript checks and Vite production build passed, and the build artifact was uploaded.
- The PR changes include request-scoped client messages, separate official replies, typed reply transitions, Realtime registration, invoker/RLS hardening, and regression coverage.
- A green build validates compilation and static contracts; it does not replace live authenticated workflow tests.
- The repository has no `package-lock.json`; CI currently uses `npm install`, not `npm ci`.

## Verified live Supabase state

The following migrations are recorded in the live EGID0 migration history and were checked after application:

| Version | Migration | Verified effect |
|---|---|---|
| `20261203214102` | Official reply approval gate v2 | Reply/event tables, approval RPCs, and client-owned message insert policy |
| `20261203214208` | Request Realtime publication | `messages` and `official_replies` registered in `supabase_realtime` |
| `20261203214209` | Official-reply invoker/RLS hardening | Eight RPCs converted to SECURITY INVOKER, pinned `search_path`, admin-only write policies |

Post-migration catalog checks confirmed:
- Client message insertion requires the authenticated user to own the linked service request.
- The eight official-reply RPCs are SECURITY INVOKER and use `search_path = pg_catalog`.
- Official-reply and event-table writes are constrained by `private.is_platform_admin()` RLS policies and explicit authenticated grants.
- The Realtime publication contains `messages` and `official_replies`.
- The official-reply RPCs no longer appear in the Security Advisor SECURITY DEFINER findings.

Additional checks:
- 33 public application tables were inspected; `public.spatial_ref_sys` is the only public table reported without RLS.
- The `egid-voice-evidence` bucket is private, capped at 25 MiB, and restricted to approved audio MIME types.
- Voice Storage policies scope upload/read to the user's folder or authorized admins; deletion is admin-only.
- The project currently has zero Auth users. No owner bootstrap or cross-account runtime authorization test has been completed.

## Remaining critical and warning findings

### 1. PostGIS owner-controlled findings — production blocker

Supabase Security Advisor still reports:
- Critical: RLS disabled on `public.spatial_ref_sys`.
- Three `public.ST_EstimatedExtent` SECURITY DEFINER overloads remain executable by `anon` and `authenticated`.
- PostGIS remains installed in the exposed `public` schema.

These objects are owned by `supabase_admin`; the connected role cannot safely change ownership or extension-managed ACL/RLS settings. Do not attempt ownership bypass, destructive extension changes, or improvised relocation. Obtain a supported Supabase owner/Support remediation, preserve required spatial lookups, and rerun ACL, RLS, dependency, and Security Advisor checks.

The SQL statement commonly considered for the RLS finding is:

```sql
ALTER TABLE public.spatial_ref_sys ENABLE ROW LEVEL SECURITY;
```

**Do not run this statement by itself.** Enabling RLS without an intentional read policy can break spatial-reference lookups, and the current database role does not own the table. The extension owner must decide and apply the correct policy and grants as part of the supported remediation.

### 2. Owner bootstrap and runtime authorization

- No verified platform-owner account is recorded.
- Do not seed a privileged account or add a browser-side bootstrap secret.
- Register and verify the intended owner, then grant the role through a controlled owner-level process.
- Test with separate client, author, reviewer, approver, unrelated-user, and administrator identities in an isolated EGID0 environment.

### 3. Voice and restricted media

- Audio upload is an explicit-consent, private-storage exception; general customer image, video, and file uploads remain out of scope.
- Transcription is manual and requires admin review; no external speech-to-text provider is deployed.
- Retention/deletion automation, access-event auditing, orphan cleanup, and expiry tests remain release gates.
- Do not enable a third-party transcription provider until the provider, Egyptian privacy/legal notice, retention, and server-side secret handling are approved.

### 4. End-to-end and operational verification

Still required:
- Cross-user and cross-request RLS tests with distinct Auth identities.
- Official-reply draft/review/approval/send runtime tests against an isolated Supabase environment.
- Booking/payment verification and duplicate-active-transfer negative tests.
- Audio upload/read/delete, signed URL expiry, retention, and access audit tests.
- Arabic RTL / English LTR and bilingual print/export QA on iPhone and desktop.
- Backup restoration, dependency/security scans, and independent penetration testing.

## Repository organization and configuration notes

- `ARCHITECTURE.md` and `architecture.md` are case-only filename variants with distinct content; similarly `SECURITY_REVIEW.md` and `security-review.md`. This can cause checkout collisions on case-insensitive filesystems. Normalize these names in a dedicated documentation cleanup after references are checked.
- Keep real credentials out of Git. The Supabase URL and publishable/anon key are public browser configuration; service-role keys and other privileged secrets must never be placed in `VITE_*` variables or committed files.
- Keep `.env` ignored and maintain only non-secret placeholders in `.env.example`.
- Keep synthetic demo records separate from production data.
- GitHub Pages is a preview/development surface only; production hosting, domain, secrets, backups, and monitoring remain independently managed.

## Release decision

**EGID0 remains test-stage / not production-ready.** The official-reply and messaging database changes are applied and the frontend CI passed, but PostGIS owner-level findings, owner bootstrap, authenticated cross-account testing, voice retention, full bilingual print/export QA, backup/restore, and independent security testing remain open.

## Next execution order

1. Resolve PostGIS findings through the supported Supabase owner/Support path.
2. Complete verified owner bootstrap and isolated multi-account authorization tests.
3. Implement and test voice retention, deletion, access auditing, and approved transcription.
4. Add a reproducible dependency lockfile and move CI to `npm ci`.
5. Complete booking/payment, bilingual export, iPhone/desktop, and backup-restore QA.
6. Perform an independent penetration test before any production decision.
