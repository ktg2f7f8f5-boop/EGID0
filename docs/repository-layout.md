# EGID0 Repository Layout and Naming Standard

## Authority
- Canonical branch: `EGID-UNIFIED-FRAPPE-CORE`.
- The cleanup branch of PR #104 is merged. The branch of the current stage is in `docs/stages/RESUME.md`.
- React/Supabase historical source is isolated in the private archive repository; it is not part of the Frappe branch.

## Active ownership map

| Path | Owns | Allowed file types |
|---|---|---|
| `frappe_app/egid_core/` | EGID Frappe app: DocTypes, controllers, APIs, hooks, pages, reports, workflows | `.py`, `.json`, `.js`, `.css`, `.html`, `.md` |
| `frappe_app/egid_core/public/js/` | Frappe-served browser assets registered by hooks/metadata | `.js` |
| `frappe_app/egid_core/public/css/` | Frappe-served styles registered by hooks/metadata | `.css` |
| `frappe_app/egid_core/public/fonts/` | Self-hosted Cairo WOFF2 subsets and their OFL license, packaged with the app | `.woff2`, `.txt` |
| `tests/` | Frappe-focused Python and Node contract/browser tests | `test_*.py`, `*.test.mjs`, `*.mjs` |
| `agent-runtime/` | Optional isolated AI review/supervision service; not the business system of record | Python `.py`, `.toml`, `.yaml`, `.yml`, `.md` |
| `.github/workflows/` | CI and disposable Frappe validation | `.yml` |
| `docs/`, `reports/` | Architecture, decisions, runbooks and evidence | `.md`, approved data formats |

## Naming and extension rules
- Python modules and directories: lowercase `snake_case`; package directories contain `__init__.py`.
- Frappe DocType folders and controller files: lowercase `snake_case`; JSON metadata and Python controller share the same DocType stem.
- JavaScript/CSS assets: lowercase `kebab-case`; use `.js` and `.css` only. Place browser assets inside the relevant Frappe page or `frappe_app/egid_core/public/`; no root frontend, TSX/JSX or Vite app files.
- Node contract tests: `*.test.mjs`; Python tests: `test_*.py`.
- GitHub Actions workflows: lowercase `kebab-case.yml`; active Frappe workflows use the `frappe-v16-` or `egid-unified-` prefix.
- New documentation: lowercase `kebab-case.md`. Existing root reference documents retain their established names until every inbound link is traced; do not bulk-rename documentation.
- No root-level static `fonts/`, `content/` or `robots.txt` preview artifacts; no root-level ZIP bundles, Node package manifests, React entrypoints, Supabase clients, Supabase migrations or password-policy modules from the archived stack. Historical copies remain in the private archive repository.

## Runtime ownership rules
- Frappe hooks, DocType/page metadata and the app package define what is deployed. Only files inside the Frappe app package are eligible for deployment.
- Only explicitly registered files under `frappe_app/egid_core/public/` are Frappe static assets.
- `agent-runtime/` is optional and separately deployed. Frappe must install, migrate and serve its portal without it.
- `ktg2f7f8f5-boop/Frappe-EGID-TEST` is a separate private test repository with a standalone app-root layout. It is not the canonical EGID0 source and must not be merged or copied automatically; EGID0 remains the product repository.
- Do not duplicate the business data model or write path in another backend.

## Safe path-change procedure
1. Search all active workflows, tests, imports, hooks, page metadata and documentation for the exact old path.
2. Move the file while preserving content and extension unless a concrete incompatibility is proven.
3. Update every reference in the same commit.
4. Run focused tests and all affected CI workflows.
5. Inspect the final diff and recursive repository tree for stale references.
6. Keep the archive branch unchanged unless the owner explicitly requests archive maintenance.
