# EGID0 — GitHub Pages Preview State

## Current deployment configuration
- Workflow: `.github/workflows/pages.yml`.
- Build artifact: Vite `dist/` (not the repository root and not the legacy standalone HTML).
- Trigger: `workflow_dispatch` only. Automatic deployment on pushes to `main` was deliberately stopped by commit `0c50e3f5641d584950c5e00a498ae027a018b543` (`Stop deploying EGID0 preview from main`).
- Manual deployment requires explicit owner approval. Do not dispatch the workflow as part of ordinary code reconciliation.

## Last verified deployment
- Latest successful Pages run: [48855763164](https://github.com/ktg2f7f8f5-boop/EGID0/actions/runs/48855763164).
- Deployed commit: `0c50e3f5641d584950c5e00a498ae027a018b543`.
- Run completed: 2026-12-11 19:13 UTC.
- Current `main` head: `52b8afbeb01711e15a1de67a45a93a1015264e17`, which merged PR #65 at 2026-12-11 19:20 UTC. Therefore the latest Pages artifact predates the EGID-V3 merge and does not include that merge.
- Draft PR #66 is not deployed.

## Preview URL and limits
- Configured preview URL: https://ktg2f7f8f5-boop.github.io/EGID0/
- The URL may still serve the older artifact. The current content has not been verified in a real browser in this reconciliation session.
- Build success, source tests, and a successful historical Pages run do not prove that the current preview loads or that the current branch is published.
- The current `index.html` is a Vite entry shell. The Pages workflow builds `dist/`; do not publish the repository root directly.

## Legacy EGID-V3 assets
- The EGID-V3 branch contains a previous standalone HTML shell, PWA icons, a service worker and a hosting headers template.
- The standalone HTML is not the active Vite entry.
- The old service worker caches the legacy shell and is not safe to register against Vite's hashed build assets without redesign and offline tests.
- The old `_headers` file contains a placeholder API domain and restrictive permissions; keep it as a reference only, not an active deployment header.
- Preserve and selectively integrate icons/manifest assets; do not copy the legacy service worker or headers into the active deployment.

## Release rule
No manual Pages dispatch, merge, production deployment, or domain change until the owner explicitly approves the release candidate and the browser acceptance checklist is complete.
