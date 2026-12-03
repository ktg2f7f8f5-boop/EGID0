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

## Public guest discovery mode
- Visitors can browse public sectors, approved expert profiles, verified and active industrial property listings, the service catalogue, and the bilingual dictionary without creating an account.
- Guest navigation excludes personal workspaces, submitted requests, projects, bookings, and administration.
- Guests can search and inspect public property listing details in read-only mode. The guest property detail view does not create an interest record, brokerage case, booking, or service request.
- Transactional actions (service requests, brokerage cases, expert applications, projects, and consultation bookings) remain account-gated and are not available in guest mode.
- This is a functional access mode; it does not constitute the later visual redesign of the navigation or page hierarchy.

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
The connected Supabase project is named **EGID0**. It has an existing migration history; do not replay or duplicate those migrations. Review the live schema, RLS policies, storage policies, PostGIS dependencies, and Supabase security findings before applying any further changes.

## CI
A GitHub Actions workflow runs TypeScript checks and a Vite production build for pushes and pull requests targeting `main`, then archives `dist/` as the `egid0-vite-dist` artifact for 14 days. This artifact is for controlled deployment/testing; GitHub Pages is not the production host.

## Architecture and release checklist

See [docs/PROJECT_STRUCTURE_AND_RELEASE_GATES.md](docs/PROJECT_STRUCTURE_AND_RELEASE_GATES.md) for the source map, environment-variable boundaries, database migration order, outstanding PostGIS findings, and the pre-release verification checklist. The request Realtime migration is staged after the official-reply workflow migration; neither is considered live until applied and verified in an isolated database.


## Documentation
See [`docs/INDEX.md`](docs/INDEX.md) for the canonical documentation map, architecture references, current engineering audit, and historical records.


## Separate administration and professional portals

EGID0 is being extended toward three distinct entry points: customer/guest discovery, a professional workforce portal, and an isolated administration/security portal. The workforce portal covers experts, consultants, engineers, contractors, department managers, and project managers through a separate application/invitation and approval flow. Privileged administration identities and grants are targeted for a separate control-plane project; backups and restore credentials are targeted for an independent recovery vault. These projects have **not** been provisioned, and the current admin dashboard remains inside the single React application shell. See [the portal and recovery separation architecture](docs/PORTAL_IDENTITY_RECOVERY_SEPARATION.md). Do not use real data or interpret this target architecture as an implemented security boundary.
