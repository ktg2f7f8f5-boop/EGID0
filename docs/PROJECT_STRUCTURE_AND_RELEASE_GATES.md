# EGID0 project structure and release controls

## Scope and environment

EGID0 is an independent test/build repository. EGID1 is not a dependency and must not be edited from this workflow.

- Frontend: React 19 + TypeScript + Vite 7.
- Runtime data/authentication: Supabase project EGID0.
- Languages: Arabic/English; the document root switches RTL/LTR at runtime.
- Browser credentials: Supabase URL and publishable/anon key only. Never expose a service-role key, database password, JWT signing secret, or other server secret through a `VITE_*` variable.

## Source map

| Path | Responsibility |
|---|---|
| `App.tsx` | Application shell, navigation, authentication state, user/admin workflows |
| `RequestMessages.tsx` | Text-only client messages and approval-gated official replies |
| `VoiceNoteRecorder.tsx` | Optional audio-only capture and private upload |
| `AdminVoiceInbox.tsx` | Restricted review of voice records and transcripts |
| `data.ts` | Bilingual labels and non-production demonstration data |
| `supabase.ts` | Browser Supabase client using public configuration only |
| `styles.css` | Responsive and RTL/LTR presentation |
| `supabase/migrations/` | Ordered database changes; never replay migrations already recorded as applied |
| `tests/` | Node contract tests for authorization and workflow invariants |
| `.github/workflows/ci.yml` | Test, TypeScript build, and build artifact workflow |

## Local configuration

1. Use Node.js 22 or later.
2. Copy `.env.example` to `.env.local`.
3. Set `VITE_SUPABASE_URL` and `VITE_SUPABASE_PUBLISHABLE_KEY` for the EGID0 project.
4. Run `npm install`, `npm test`, and `npm run build`.

The current repository does not contain a `package-lock.json`. CI therefore uses `npm install`, not `npm ci`. Before production release, generate and commit a lockfile from a clean dependency resolution, then change CI to `npm ci` for reproducible builds.

## Authorization boundaries

- UI visibility is not authorization. RLS and server-side RPC checks are the security boundary.
- Client messages may be inserted only by the owner of the linked service request.
- Official platform replies are stored separately and become visible to clients only when sent.
- Draft author, reviewer, and approver must be distinct identities; the sender must be the recorded approver.
- Voice storage must remain private. Storage object paths are scoped to the authenticated user's ID; voice-record rows must also be scoped to the request owner or authorized admin.
- No general client image, video, or document upload is in scope. Audio notes are the only current client-upload exception.

## Database migration order and current blockers

The official-reply workflow migration is `20261203233000_egid0_official_reply_approval_gate_v2.sql`. The request Realtime registration migration follows it as `20261203235500_egid0_request_realtime_publication_v1.sql`.

The live EGID0 database currently reports migration history ending at `20261203210223`; neither of these later migrations has been applied. The live `supabase_realtime` publication exists, but the inspected publication table list was empty for `messages`, `official_replies`, and `voice_records`. The new migration registers `messages` and `official_replies` only, with existence guards.

Do not apply these migrations to the live project until they have been applied and verified in a separate EGID0 test branch/database, including authorization tests using at least two distinct admin identities and a client identity.

## Outstanding platform security findings

The live database still reports:

- Critical: RLS disabled on `public.spatial_ref_sys`.
- Three PostGIS `public.st_estimatedextent` SECURITY DEFINER overloads remain executable by PUBLIC, anon, and authenticated.
- PostGIS remains installed in `public`.

The inspected table/functions are owned by `supabase_admin`. Do not attempt ownership changes, extension relocation, or ACL modifications from an unprivileged application role. Resolve through a supported Supabase owner/admin path, validate PostGIS-dependent features, and rerun the Supabase Security Advisor afterward.

## Release gate

A passing frontend CI run does not prove database migrations, RLS, Storage policies, or runtime authorization. Before promoting EGID0:

1. Commit the dependency lockfile and use `npm ci`.
2. Apply pending migrations only to an isolated test database first.
3. Verify message and reply Realtime events.
4. Test client, author, reviewer, approver, and unrelated-user access separately.
5. Verify private audio access, signed URL expiry, object deletion, and orphan cleanup.
6. Resolve the PostGIS findings through the database owner.
7. Rerun CI and Supabase Security Advisor.
8. Keep EGID1 untouched.
