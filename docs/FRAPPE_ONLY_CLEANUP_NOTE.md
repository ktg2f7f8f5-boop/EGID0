# Frappe-only cleanup note

**Branch:** `chore/frappe-only-strip-legacy-ui`  
**Base:** `EGID-UNIFIED-FRAPPE-CORE` @ `e18bd720…`  
**Date:** 2026-12-20

## Intent

Remove legacy **React / Vite / Supabase client & migrations** from the **git tree** so the product path is Frappe-only (`frappe_app` / `egid_core`).

## Removed (git files only)

- Root: `App.tsx`, `main.tsx`, other `*.tsx`, `data.ts`, `package.json`, `tsconfig.json`, `vite.config.ts`, `vite-env.d.ts`, `supabase.ts`
- Directory: `frontend/` (all files)
- Directory: `src/app-entry.html`
- Directory: `supabase/migrations/*` (all SQL migrations)
- Corrected: `README.md` (was misfiled GitHub Pages Vite workflow YAML)
- Corrected: `.env.example` (removed `VITE_SUPABASE_*` and example publishable key)

## Preserved

- `frappe_app/` unchanged
- Historical data ownership and any live Supabase project are **out of scope** (ADR-002)
- Static preview assets (`index.html`, icons, `content/`) may remain as non-product reference

## Not done on this branch

- Merge into `EGID-UNIFIED-FRAPPE-CORE` or `main`
- Disable/rewrite all CI workflows that still call `npm run build` (review `.github/` before merge)
- Drop of remote Supabase project or live RLS policies

## Related

- PR #104 (`chore/frappe-only-repository-cleanup`) — parallel cleanup intent
- Quality gates and Stage 8 transfer remain required before production cutover
