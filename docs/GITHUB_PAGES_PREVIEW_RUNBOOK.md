# EGID0 GitHub Pages Preview Runbook

This workflow intentionally deploys only when an authorized operator starts it manually.

## One-time repository configuration

1. In GitHub, open **Settings → Pages → Build and deployment**.
2. Set **Source** to **GitHub Actions**. Do not select branch-root publishing.
3. In **Settings → Secrets and variables → Actions → Variables**, define:
   - `VITE_SUPABASE_URL`: the intended preview Supabase project URL.
   - `VITE_SUPABASE_PUBLISHABLE_KEY`: that project's public publishable key.
4. These `VITE_*` values are browser-visible by design. Never place a service-role key, database password, Frappe API token, or other secret in them.

## Manual preview release

1. Open **Actions → Deploy EGID0 preview**.
2. Select **Run workflow** on the reviewed branch/commit.
3. Wait for both build validation and Pages deployment to pass.
4. Verify the deployed page loads, that its JavaScript and CSS assets return HTTP 200, and that the page uses the intended guest-preview/authentication behavior.

The workflow validates that the artifact contains a compiled Vite asset reference and rejects an unbuilt `main.tsx` entry. It does not run automatically on merge or push.

## Rollback

Re-run the workflow from the last known-good reviewed commit. Do not change the Pages source to branch-root publishing as a workaround.
