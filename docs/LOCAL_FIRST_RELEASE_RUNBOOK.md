# EGID0 Local-First Build and Release Runbook

## Release policy

- Develop and run routine experiments locally or on an isolated internal host.
- Do not publish every development build to a public host.
- Keep GitHub as source control and CI evidence; GitHub Pages is not a required runtime dependency.
- Promote only a reviewed, tested build to the selected destination: external hosting/domain, internal hosting/domain, or a mixed topology.
- Never point a test build at production data. Never put server credentials in `VITE_*` variables.

## 1. React portal: local development

From the repository root:

```bash
npm install
npm test
npm run build
npm run dev
```

Vite serves the development UI locally. Use a private, non-production `.env.local` when backend configuration is needed. The checked-in `.env.example` documents browser-safe variable names only.

For a local production-build smoke test:

```bash
npm run build
npm run preview
```

The Vite base path is relative (`./`), so the same static build can be hosted under a repository path or a domain root. Do not infer that this static build includes the Frappe server.

## 2. Package EGID Core for Frappe Bench

```bash
python3 scripts/package_frappe_app.py
```

This creates `frappe_app_dist/`. Install it only on a disposable Frappe Bench site first. The Bench must have a compatible Frappe Framework release and MariaDB configured.

From the Bench directory, after copying the package to `apps/egid_core`:

```bash
./env/bin/pip install -e apps/egid_core
bench --site <disposable-site> install-app egid_core
bench --site <disposable-site> migrate
bench --site <disposable-site> run-tests --app egid_core
```

Record the exact Frappe and MariaDB versions, migration output, test output, and site configuration with the acceptance evidence. Do not run this first against production.

## 3. Connect the portal to an isolated Frappe preview

Set these build-time variables in the local/private preview environment:

```dotenv
VITE_FRAPPE_BASE_URL=https://<your-isolated-frappe-host>
VITE_EGID_CATALOGUE_BACKEND=frappe
```

Use `VITE_EGID_CATALOGUE_BACKEND=supabase` or omit the switch to retain the current Supabase catalogue path. The Frappe integration currently covers the public read-only catalogue only. Customer authentication, service-request submission, and request history remain on Supabase until trusted identity federation and its authorization tests are implemented.

All `VITE_*` values are visible to browser users. Never put Frappe API keys, database passwords, service-account credentials, or private tokens in them.

## 4. Required acceptance gates before release

- [ ] `npm test` passes on the release commit.
- [ ] `npm run build` passes on the release commit.
- [ ] EGID Core installs and migrates on a disposable Frappe + MariaDB site.
- [ ] `bench --site <disposable-site> run-tests --app egid_core` passes.
- [ ] Guest catalogue responses contain only published/verified properties and approved experts.
- [ ] Customer A cannot list, fetch, update, or delete Customer B's requests.
- [ ] Guest users cannot create or read customer requests.
- [ ] Internal notes and audit records are not exposed through public APIs.
- [ ] Role/organization boundaries are verified against real records; current role hooks are not a substitute for tenant isolation.
- [ ] Browser tests cover Arabic RTL, English LTR, mobile safe areas, keyboard access, and desktop layouts.
- [ ] Backup and restore are rehearsed; retention, privacy, monitoring, TLS, and incident ownership are documented.
- [ ] The exact release artifact and source commit are recorded.

A passing GitHub CI build is necessary but does not satisfy the live Bench/MariaDB, identity, browser, or backup acceptance gates.

## 5. Select the destination only after acceptance

The release artifact can be promoted to:
- an external host and public domain;
- an internal server and internal DNS/domain;
- a split setup, such as an externally reachable portal with a privately networked Frappe backend.

The application must not depend on GitHub Pages to serve its production UI. Configure TLS, DNS, reverse proxy, trusted origins/CORS, session cookies, firewall rules, monitoring, backups, and restore procedures for the chosen topology. Keep database and Frappe administrative interfaces private.

## Current boundary

This runbook documents the repeatable path; it does not claim a Bench site, MariaDB server, external host, internal host, domain, or production environment has been provisioned. Those are separate infrastructure operations and require target-specific credentials and configuration.
