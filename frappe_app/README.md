# EGID Core — Frappe application scaffold

This directory contains the first isolated Frappe app implementation track for EGID Core. It is additive: the existing React/Vite + Supabase EGID0 application remains unchanged.

## Technology decisions
- Frappe Framework; custom app package: `egid_core`.
- MariaDB is the transactional database through Frappe DocTypes.
- GIS/PostGIS is excluded from this phase.
- React/PWA remains a separate frontend track; do not couple it to Frappe Desk.
- EGID approval is required before publishing property offers or activating external providers.

## Local development (requires a separate Frappe bench)
1. Install a supported Frappe Bench environment and MariaDB version using the official Frappe installation guide.
2. From the bench's `apps` directory, clone this repository and install the app from `frappe_app` using the packaging instructions in this folder.
3. Create a disposable development site and install `egid_core`.
4. Run migrations and tests only against the disposable site.
5. Do not connect this scaffold to the live EGID0 Supabase project.

This repository branch is source code only. No Frappe server, MariaDB instance, secrets, or deployment target is provisioned by a GitHub commit. A successful Python syntax check is not a substitute for DocType installation and integration tests.
