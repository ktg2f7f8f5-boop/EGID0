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
| `.github/workflows/pages.yml` | Vite build and controlled GitHub Pages preview deployment |

## Local configuration

1. Use Node.js 22 or later.
2. Copy `.env.example` to `.env.local`.
3. Set `VITE_SUPABASE_URL` and `VITE_SUPABASE_PUBLISHABLE_KEY` for the EGID0 project.
4. Run `npm install`, `npm test`, and `npm run build`.

The current repository does not contain a `package-lock.json`. CI and the Pages preview therefore use `npm install`, not `npm ci`. Before production release, generate and commit a lockfile from a clean dependency resolution, then change CI to `npm ci` for reproducible builds.

## GitHub Pages preview

The Pages preview must deploy Vite's compiled `dist/` directory, not the repository root through the default Jekyll builder. The Vite base is set to `./` so generated assets resolve under both the repository subpath and an independently hosted root domain. `public/.nojekyll` is copied into the artifact.

After merging the Pages workflow, set the repository's **Settings → Pages → Build and deployment → Source** to **GitHub Actions**. This is a preview convenience only; production hosting, domain, secrets, backups, and monitoring remain independently managed. A successful Pages deployment does not clear any database or security release gate.

## Authorization boundaries

- UI visibility is not authorization. RLS and database permissions are the security boundary.
- Client messages may be inserted only by the owner of the linked service request.
- Official platform replies are stored separately and become visible to clients only when sent.
- Draft author, reviewer, and approver must be distinct identities; the sender must be the recorded approver.
- Official-reply RPCs run as SECURITY INVOKER with a pinned `pg_catalog` search path; admin-only table RLS policies and explicit grants constrain writes.
- Voice storage must remain private. Storage object paths are scoped to the authenticated user's ID; voice-record rows must also be scoped to the request owner or authorized admin.
- No general client image, video, or document upload is in scope. Audio notes are the only current client-upload exception.

## Database migration order and applied state

The following migrations are recorded as applied in the live EGID0 Supabase project:

| Version | Migration |
|---|---|
| `20261203203610` | Active booking-transfer uniqueness guard and temporary admin message INSERT policy |
| `20261203204114` | Consolidated client-owner-only message INSERT policy; drops the temporary admin message policy |
| `20261203214102` | Official reply approval gate v2 |
| `20261203214208` | Request message and official-reply Realtime publication |
| `20261203214209` | Official-reply SECURITY INVOKER and admin-only RLS hardening |

The repository filenames use these exact applied versions to prevent migration-history drift. The Realtime publication includes `messages` and `official_replies`; voice records remain outside this request-thread publication.

The two original migration files were restored to `audit/initial-baseline` from the read-only reference branch `fix/egid0-message-insert-approval-boundary`, with their original contents preserved. The later branch files `20261203220000` and `20261203225000` are not in the live applied ledger and contain overlapping message-policy logic; `20261203225000` would reintroduce an admin insert path through a combined policy. They have now been moved byte-for-byte out of `supabase/migrations/` into `docs/archive/unapplied-migration-drift/`, so they remain available for provenance review but are no longer in the active Supabase migration directory. Do not apply or replay either archived file. The schema and policies were verified after application. However, the project currently has zero Auth users, so cross-account authorization and actual reply transitions have not been exercised with distinct client, author, reviewer, and approver accounts. Complete those tests in an isolated EGID0 test project before production use.

## Outstanding platform security findings

The latest Supabase Security Advisor still reports:

- Critical: RLS disabled on `public.spatial_ref_sys`.
- Three PostGIS `public.st_estimatedextent` SECURITY DEFINER overloads remain executable by PUBLIC, anon, and authenticated.
- PostGIS remains installed in `public`.

The inspected table/functions are owned by `supabase_admin`. Do not attempt ownership changes, extension relocation, or ACL modifications from an unprivileged application role. Resolve through a supported Supabase owner/admin path, validate PostGIS-dependent features, and rerun the Supabase Security Advisor afterward. The official-reply RPC functions no longer appear in the SECURITY DEFINER findings.

## Release gate

A passing frontend CI run does not prove database migrations, RLS, Storage policies, or runtime authorization. Before promoting EGID0:

1. Commit the dependency lockfile and use `npm ci`.
2. Test client, author, reviewer, approver, and unrelated-user access separately in an isolated environment.
3. Verify message and reply Realtime events with authenticated sessions.
4. Verify private audio access, signed URL expiry, object deletion, retention scheduling, and orphan cleanup.
5. Resolve the PostGIS findings through the database owner.
6. Complete owner bootstrap only after registration and identity verification.
7. Rerun CI and Supabase Security Advisor.
8. Complete bilingual print/export, iPhone and desktop browser QA, backup restore testing, and independent penetration testing.
9. Keep EGID1 untouched.
