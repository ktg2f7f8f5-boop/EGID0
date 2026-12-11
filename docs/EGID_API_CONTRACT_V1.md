# EGID API Contract — v1 (Initial)

Base namespace: /api/method/egid_core.api.v1

## Session
- Frappe session authentication is authoritative.
- Browser must not store passwords, owner secrets, or privileged role claims.
- Mutations require authenticated session and CSRF token.

## Initial endpoints
- GET bootstrap.get_context: current user, permitted capabilities, locale defaults, feature flags.
- GET assets.list: filtered, paginated assets visible to the caller.
- GET assets.get: one permitted asset.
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
