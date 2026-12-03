# EGID0 — بوابة مصر للتنمية الصناعية والتجارية

Independent build and test environment for the EGID platform. This repository is separate from EGID1.

## Stack
- React 19 + TypeScript
- Vite 7
- Supabase JS client (publishable key only in the browser)
- Arabic / English interface with RTL / LTR layout

## Local setup
1. Install Node.js 22 or later.
2. Copy `.env.example` to `.env.local`.
3. Set `VITE_SUPABASE_URL` and `VITE_SUPABASE_PUBLISHABLE_KEY` using the EGID0 Supabase project settings.
4. Run:

```bash
npm install
npm run dev
```

Create a production build with `npm run build`.

## Security boundaries
- Never put a Supabase service-role key or other server secret in a `VITE_*` variable or browser bundle.
- Database authorization must be enforced by reviewed Row Level Security policies, not by frontend visibility.
- Voice evidence is stored in the private `egid-voice-evidence` bucket. Do not enable public access.
- General user image/video/file uploads are not part of the current platform scope.
- Admin privileges must be granted to a verified owner account through a controlled server-side/database process. Do not promote a user by changing client-side state.
- Treat demo records as test data only. Do not use them as real listings or business records.

## Implemented test workflows
- Email sign-up and sign-in through Supabase Auth.
- Authenticated service requests with owner-scoped request tracking.
- Client project files with Arabic and optional English titles.
- 60-minute consultation booking requests with management-set session pricing, text-only bank-transfer reference submission, admin verification/rejection, and a separate explicit booking-confirmation action. No receipt/image uploads and no automatic confirmation.
- Expert applications stored as private/pending profiles until management approval.
- Authenticated clients can record audio-only notes against an existing service request; originals are stored in a private bucket with owner-scoped access and a 15-minute / 25 MB limit.
- Authorized admins can play private recordings through short-lived signed URLs and save manually reviewed transcripts and optional translations while preserving the original audio.
- Live service catalog and bilingual dictionary data from Supabase.
- RLS-gated admin review dashboard for service requests, projects, and expert approval/rejection.
- Managed industrial property brokerage requests linked to public listing records where available, with client case tracking and admin qualification.
- Admin-managed industrial property inventory with bilingual fields, property classification, transaction type, area and indicative price, verification workflow, and publication gating. Only verified records can be published; draft and unverified records remain outside the public catalogue.
- Language-aware in-app back navigation.
- Bilingual A4 print/PDF-ready reports for the active module.

These are test-stage workflows. The admin dashboard requires a verified owner/admin account. Automated voice transcription, voice-record retention automation, and final bilingual document export are not yet complete. Admins can manually transcribe and review voice notes; no external transcription provider is called. Bank transfers are submitted as text references only and must be verified by an admin before a separate booking-confirmation action.

## Database
The connected Supabase project is named **EGID0**. It has an existing migration history; do not replay or duplicate those migrations. Twenty migrations are recorded as applied in the live project. The effective inbound-message INSERT policy is owner-only, official replies are separate, and the active booking-payment uniqueness index is present. However, direct admin UPDATE access on official replies still needs the database state-machine/event-integrity migration before the approval workflow is fully protected. The repository migration filenames/sources have required reconciliation; the current migration directory is not yet a complete reproducible history. Do not blindly apply all SQL files or use this repository to recreate a database until the missing historical sources and canonical schema baseline are restored. See [the current engineering audit](docs/ENGINEERING_AUDIT_2026-12-03.md).

## CI and preview
GitHub Actions runs the Node contract tests, TypeScript checks, and Vite production build for pushes and pull requests targeting `main`. A separate Pages workflow deploys the compiled `dist/` directory as a preview. GitHub Pages is not the production host. The repository currently has no `package-lock.json`, so CI uses `npm install`; reproducible lockfile-based installation remains a release task.

## Architecture and release checklist
See [docs/PROJECT_STRUCTURE_AND_RELEASE_GATES.md](docs/PROJECT_STRUCTURE_AND_RELEASE_GATES.md) for the source map, environment-variable boundaries, database migration order, outstanding PostGIS findings, and the pre-release verification checklist.

## Documentation
See [docs/INDEX.md](docs/INDEX.md) for the canonical documentation map, architecture references, current engineering audit, and historical records.
