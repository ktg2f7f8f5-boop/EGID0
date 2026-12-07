# EGID0 — Engineering Checkpoint (2026-12-07)

## Scope and safety
- Work performed only on `audit/initial-baseline`.
- No changes to `main`, EGID1, GitHub Pages deployment configuration, or the live Supabase project.
- No merge or deployment was performed.

## Repository inspection
- Confirmed the application entry point is the root `main.tsx`, which mounts the React application from `App.tsx`.
- Confirmed the Vite build uses a relative base path (`./`) for repository-subpath hosting.
- Confirmed the app includes Arabic/English state, Supabase client initialization using publishable browser credentials only, role/ownership lookups for administrative access, industrial-property catalogue and brokerage-case data access, service requests, projects, bookings, expert profiles, and admin review flows.
- Confirmed `public/preview/realistic-simulation.html` is a separate client-side simulation with illustrative data; it is not the same thing as the React application and does not persist to Supabase.

## Change made
- Updated `.github/workflows/ci.yml` so push and pull-request validation also target `audit/initial-baseline`, in addition to `main`.
- This enables CI checks on the active development branch without publishing it to GitHub Pages.

## Commit
- `5e1e44e988b57c554f39b66023cede6eea75f051`
- Message: `ci(egid0): validate audit branch changes`

## Verification
- Re-fetched `.github/workflows/ci.yml` from `audit/initial-baseline` and confirmed the branch filters include `main` and `audit/initial-baseline`.
- Queried workflow runs for the new commit with event `push`; no run was returned at the time of this checkpoint. Therefore this change is committed and verified in source, but its CI execution is not yet confirmed.

## Published site
- The known GitHub Pages URL remains `https://ktg2f7f8f5-boop.github.io/EGID0/`.
- It is still the existing published deployment, not the latest `audit/initial-baseline` code.
- The latest development branch has not been deployed. Do not describe it as live or production-ready.
