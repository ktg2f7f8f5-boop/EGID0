# EGID0 — بوابة مصر للتنمية الصناعية

EGID0 is the independent development and preview workspace for **بوابة مصر للتنمية الصناعية**, with the first release focused on managed industrial real-estate brokerage.

> **Environment:** test / preview only. This repository is not production-certified. Do not use real customer data until the release gates in `docs/RELEASE_READINESS_2026-12-06.md` are closed.

## Project boundaries
- `EGID0`: active development and controlled preview workspace.
- `EGID1`: protected reference repository; do not modify it.
- `EGID3`: separate project; do not mix its source, assets, secrets, or database with EGID0.

## Application foundation
- React 19 + TypeScript + Vite 7.
- Supabase JS client using the public/publishable browser key; PostgreSQL RLS is the authorization boundary.
- Arabic-first RTL interface with English language switching.
- Industrial properties, service catalogue, experts, service requests, project files, bookings, dictionary/translation, and owner/admin surfaces.
- GitHub Pages preview via `.github/workflows/pages.yml`.

## Local development
```bash
npm install
npm test
npm run build
npm run dev
```

Copy `.env.example` to a local `.env` and provide the Supabase project URL and publishable key only. Never put a Supabase service-role key or another secret in a `VITE_*` variable.

## Preview
https://ktg2f7f8f5-boop.github.io/EGID0/

The Pages workflow deploys when changes reach `main`. Work branches and pull requests are used for controlled review; do not merge merely because the static build succeeds.

## Brand assets
The repository currently has no approved primary logo image in `public/`. The existing `EG` tile is a temporary text mark, **not** the approved project logo. Do not redraw, replace, or claim integration of the approved logo until the final user-approved PNG/SVG is available and visually verified. See `docs/BRAND_ASSET_INTEGRATION.md`.

## Release gates
See `docs/RELEASE_READINESS_2026-12-06.md`, `SECURITY_BASELINE.md`, `POSTGIS_OWNER_REMEDIATION.md`, and `ACCEPTANCE_CRITERIA.md`.

A passing frontend CI run is not a security certification, a backend integration test, or production approval.
