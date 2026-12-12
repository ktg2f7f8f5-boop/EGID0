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

## Live workflow bridge (implemented; server deployment still required)

The browser integration now includes `frontend/egid-frappe-workflows.js`, loaded after the base Frappe client.

When `EGID_API_BASE` is empty:
- The preview retains its local demonstration catalogue and simulated interactions.
- Official inquiry submission displays a preview-only notice and does not claim to create a server record.
- No Frappe request is sent.

When a same-origin Frappe base path is configured:
- The opportunity catalogue is populated from `assets.list_published`; demo assets are not silently mixed into the live catalogue.
- Asset submission uses the authenticated Frappe session and the server's `submit_asset` capability. New records remain Pending Review and Unpublished.
- Asset detail pages provide an official inquiry form. Inquiry creation requires a signed-in Frappe session and `create_inquiry` capability, and the server independently verifies that the linked asset is published.
- A backend operations entry appears only for authenticated sessions with reviewer or brokerage capabilities.
- Reviewer tools load pending and verified/unpublished assets; verification and publication are separate server actions.
- Brokerage tools load inquiries and update their status/assignment. Assignees are validated by the server as enabled EGID brokerage staff.
- The local demo role selector is not treated as a production identity or permission source. If the Frappe session is absent, protected actions redirect to the same-origin Frappe login route.

The integration is covered by `tests/egid-frappe-workflows.test.mjs`; CI syntax-checks both frontend integration scripts. These checks validate the client contract and guarded UI behavior, not a live transaction against a deployed Frappe/MariaDB server.

## Remaining production acceptance tests

A real Frappe/MariaDB deployment is still required to verify login/session persistence, CSRF behavior through the reverse proxy, document creation, reviewer decisions, publication visibility, inquiry routing, and audit history end to end. Do not set `EGID_API_BASE` on the public production frontend until those acceptance tests pass.
