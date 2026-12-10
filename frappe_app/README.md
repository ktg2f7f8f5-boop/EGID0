# EGID Core — standalone Frappe app package

This directory is the source workspace for the EGID Core Frappe app. The repository keeps the Frappe app under `frappe_app/` so the existing EGID0 React/Vite preview remains separate.

## Build the standalone Bench app folder

From the repository root:

```bash
python3 scripts/package_frappe_app.py
```

The command creates `frappe_app_dist/` with the standard Frappe app layout:

```text
frappe_app_dist/
  setup.py
  MANIFEST.in
  egid_core/
    hooks.py
    modules.txt
    api.py
    doctype/
```

## Install on a disposable Frappe Bench site

Do not install this first on production. Copy the generated `frappe_app_dist` directory to the Bench `apps/egid_core` path, then from the Bench directory:

```bash
./env/bin/pip install -e apps/egid_core
bench --site <disposable-site> install-app egid_core
bench --site <disposable-site> migrate
bench --site <disposable-site> run-tests --app egid_core
```

The target Bench must already have a compatible Frappe Framework version and MariaDB configured. Record the exact Frappe version and MariaDB version before installation.

## Current validation boundary

CI validates Python syntax, DocType JSON structure, JavaScript/TypeScript contracts, and the React production build. It does **not** claim that Frappe has been installed or that DocType migrations and API calls have passed against a live Frappe/MariaDB site. Those require the disposable Bench acceptance environment.
