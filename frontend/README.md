# Frappe browser integration sources

This directory contains plain JavaScript/CSS integration sources and contract-test fixtures for the Frappe web experience. It is **not** a React, Vite, Node application, or standalone preview.

## File ownership

- `egid-frappe-client.js` — same-origin Frappe session/CSRF API adapter.
- `egid-frappe-workflows.js` — browser workflow helpers that call the Frappe API.
- `egid-assistant-hub.js`, `egid-gpt-assistant.js` — assistant interface adapters; provider secrets remain server-side.
- `egid-customer-guide.js` — customer guidance UI.
- `egid-map-polish.js`, `egid-map-polish.css`, `egid-mobile-polish.css`, `egid-navigation-polish.js` — presentation and navigation enhancements.

## Deployment rule

The deployable app assets are the files under `frappe_app/egid_core/public/` that are explicitly registered in Frappe hooks or DocType/page metadata. Files in this directory are source/integration material and must not be assumed to be served by Frappe unless a corresponding hook, template, or page reference exists.

The Frappe-first CI workflow syntax-checks the supported browser sources and contract tests. Keep browser code vanilla JavaScript/CSS and same-origin; do not add React/Vite/Supabase dependencies or a parallel build system.
