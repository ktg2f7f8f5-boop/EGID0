# EGID API Contract — v1 (Initial)

Base namespace: /api/method/egid_core.api.v1

## Session
- Frappe session authentication is authoritative.
- Browser must not store passwords, owner secrets, or privileged role claims.
- Mutations require authenticated session and CSRF token.

## Industrial asset location fields
- `location_address`: optional manually entered address / location directions.
- `google_maps_url`: optional HTTPS Google Maps share URL.
- Accept only Google Maps hosts: `google.com/maps`, `www.google.com/maps`, `maps.google.com`, `maps.app.goo.gl`, `goo.gl/maps`.
- No embedded map, coordinate collection, geocoding, GIS or PostGIS requirement in this phase.
- Public asset projections may return these fields only for verified and published records.
- UI provides Open Location and Copy Link actions; missing links display an explicit not-provided state.

## Initial endpoints
- GET bootstrap.get_context: current user, permitted capabilities, locale defaults, feature flags.
- GET assets.list_published: filtered, paginated public assets, including safe location fields.
- POST assets.submit_asset: authenticated industrial opportunity submission; server forces Pending Review + Unpublished.
- POST assets.submit_inquiry: create an inquiry linked to an asset.
- POST verification.submit_review: submit a review decision by an authorized reviewer.
- POST assets.publish: publish only after server-validated approval.
- GET services.list / POST services.create_request.
- GET projects.list / POST projects.create.
- GET deals.list / POST deals.create_room.
- GET notifications.list / POST notifications.mark_read.

## Response shape
Success: { "ok": true, "data": {}, "meta": {} }
Failure: { "ok": false, "code": "VALIDATION_ERROR", "message": "..." }

## Rules
- Server determines user identity, role and document ownership.
- Validate all filters, pagination and submitted fields.
- Apply permission checks on every read and write.
- Return verification status and timestamps explicitly.
- Use idempotency keys for operations that may be retried.
- No API key or privileged credential in frontend code.
- This contract is a baseline; endpoint implementation and schema tests are required before frontend integration.
