# EGID0 Preview Publishing — Current Contract

**Branch:** `EGID-UNIFIED-FRAPPE-CORE`  
**Preview:** `https://ktg2f7f8f5-boop.github.io/EGID0/`

## Current publishing mechanism

The repository's GitHub Pages site is currently configured for branch-based publishing from the approved preview branch. GitHub's Pages-managed **pages build and deployment** workflow publishes the branch root. The previous custom `.github/workflows/pages.yml` attempted a second Actions-based deployment and failed before its deploy job obtained a runner; it duplicated the Pages-managed publisher and has been removed.

The independent `.github/workflows/egid-unified-core-checks.yml` remains responsible for source tests and the Vite build. A green CI build is not, by itself, proof that the public Pages URL has refreshed or that the UI has passed browser testing.

## Current UI source boundary

- Root `index.html` is the interface currently published by the branch-root Pages configuration.
- `App.tsx` and `main.tsx` are a separate React/Vite application surface. They are not currently the page entrypoint used by the root legacy HTML.
- `frontend/egid-frappe-client.js` is a tested adapter, but it is intentionally not imported by the published HTML. No Frappe server/session route has been configured or browser-tested yet.
- Do not move or replace the root UI with the React surface until the owner approves the selected design and the full route parity is demonstrated.

## PWA asset rule

The manifest and service-worker shell must reference the actual root-level icon files using relative `./` paths. The PWA regression test checks that every manifest icon and every precached local file exists in the repository. Bump the service-worker cache version whenever its shell changes.

## Release boundaries

- This branch is a preview, not production certification.
- Do not merge to `main` or touch EGID1.
- Do not claim Frappe persistence until the server is deployed and the API flow is exercised in a browser.
- Verify the Pages-managed deployment run and the live URL separately after each publish.
