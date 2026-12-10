# EGID0 ↔ EGID Core integration boundary

## Current implementation

The React portal supports an explicitly selected, read-only Frappe public catalogue.
It is disabled by default. Existing Supabase-backed authentication and customer
workflows remain unchanged unless the deployment operator opts into the public
catalogue switch.

Set these Vite build-time variables only in the isolated preview environment:

```dotenv
VITE_FRAPPE_BASE_URL=https://frappe-preview.example.invalid
VITE_EGID_CATALOGUE_BACKEND=frappe
```

The Frappe site must have EGID Core installed and expose
`egid_core.api.get_public_catalogue`. The endpoint returns only published,
owner-verified industrial properties and approved expert providers. The client
maps those public fields into the existing React catalogue view.

If the switch is absent, the portal keeps using its existing Supabase public
catalogue. If the Frappe catalogue request fails, the UI shows the existing
demo fallback only in guest preview mode; it does not silently treat demo data
as live Frappe records.

## Explicitly not migrated

Customer authentication, service-request submission and request history remain
on Supabase. The current Supabase session is not a Frappe session, and sending
a Supabase user ID as a Frappe owner would be an unsafe identity assertion.
The portal therefore does not call the Frappe customer write endpoints from
the Supabase-authenticated UI.

Before migrating customer workflows, implement and acceptance-test a trusted
identity federation/session exchange between the identity provider and Frappe.
The Frappe server must derive the user from its own authenticated session,
enforce record-level permissions, and reject caller-supplied owner identifiers.
Do not place Frappe API secrets or service-account credentials in Vite
environment variables: all `VITE_*` values are public browser configuration.

## Acceptance checklist

- [ ] Provision a disposable Frappe Bench + MariaDB site.
- [ ] Install EGID Core and run its migration/installation hooks.
- [ ] Run Frappe permission and service-request integration tests on that site.
- [ ] Configure the preview build with the two variables above.
- [ ] Verify public catalogue filtering for published/owner-verified properties
      and approved experts.
- [ ] Verify unauthenticated users cannot call customer write/read endpoints.
- [ ] Design and test identity federation before switching service requests.
- [ ] Run `npm test` and `npm run build` in CI before requesting review.

No production deployment or main-branch change is part of this integration.
