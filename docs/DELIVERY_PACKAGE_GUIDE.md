# EGID0 Delivery Package

This repository's CI creates a complete, verified handoff ZIP after the automated checks pass.

## Package contents

- Current tracked EGID0 application source and UI components.
- SQL schema, Supabase migrations, and synthetic demo seed.
- Engineering, architecture, acceptance, security, and legal-review documents.
- Automated Node contract tests and CI configuration.
- Production Vite UI build in `build/`.
- `DELIVERY-MANIFEST.txt` with commit, build time, scope, and validation commands.
- `SHA256SUMS.txt` for file-integrity verification.

## Exclusions

The package intentionally excludes Git history, `node_modules`, local `.env` files, credentials, secrets, and obsolete nested starter ZIPs. The tracked `.env.example` is configuration guidance only; publishable browser configuration is not a privileged secret. Never place service-role keys or private credentials in browser variables or the repository.

## Reproducible local checks

Requires Node.js 22:

```bash
npm install --no-audit --no-fund
npm test
npm run build
```

## Handling and release status

Treat the ZIP as a source-code handoff, not as a production backup or security certification. Store it in an access-controlled location, retain its SHA-256 manifest, and do not upload real customer records or production secrets. EGID0 remains a test/preview project until the outstanding database owner-level PostGIS findings, owner bootstrap, authenticated cross-account tests, voice retention, bilingual export QA, backup/restore, and independent security review are closed.

EGID1 is separate and is not included or modified.
