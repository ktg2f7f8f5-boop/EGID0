# EGID Frontend ↔ Frappe Integration

## Current state

The static GitHub Pages preview is a presentation/demo environment. It does not host Frappe or MariaDB. The frontend therefore defaults to **Backend not configured** and does not send API requests while `window.EGID_API_BASE` is empty.

The Frappe adapter is loaded by `index.html` from `frontend/egid-frappe-client.js`. The header readiness indicator calls the guest-safe `egid_core.api.v1.health.get_health` endpoint only after an explicit same-origin base path is configured.

## Production routing requirement

Deploy the Frappe site behind the same public origin as the EGID frontend, preferably using a reverse proxy route such as `/frappe/`:

- Browser origin: `https://your-egid-domain.example`
- EGID frontend: `https://your-egid-domain.example/`
- Frappe API: `https://your-egid-domain.example/frappe/api/method/...`

Before the main application script runs, set:

```html
<script>window.EGID_API_BASE = "/frappe";</script>
<script src="frontend/egid-frappe-client.js"></script>
```

Do not configure a cross-origin URL. The adapter rejects cross-origin base paths and uses same-origin session credentials. Reverse-proxy configuration must preserve Frappe session cookies and CSRF behavior.

## Readiness semantics

- **Backend not configured**: no base path supplied; no request is sent.
- **Checking backend**: health request in progress.
- **Backend online**: the health endpoint returned both `status=available` and `database=available`.
- **Backend unavailable**: request failed, timed out, returned a non-success HTTP status, or did not confirm database readiness.

The readiness badge is a transport/readiness signal only. It does not imply that a particular user's permissions or business transaction succeeded.

## Before enabling live business writes

1. Install and migrate the EGID Frappe app on a real Frappe site backed by MariaDB.
2. Verify role fixtures, DocType permissions, RLS-equivalent server authorization, and session/CSRF settings.
3. Test guest catalogue reads and authenticated asset submission/inquiry creation with separate accounts.
4. Test reviewer and brokerage queues with least-privilege roles.
5. Verify that unpublished assets and internal notes never appear in public responses.
6. Run end-to-end tests through the actual reverse proxy and domain.
7. Only then configure `EGID_API_BASE` for the production frontend.

GitHub Pages remains a static preview and must not be treated as the live Frappe host.
