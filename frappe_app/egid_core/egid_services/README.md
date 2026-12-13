# EGID Services

Service catalogue, consultations, experts and external offices.

**Status:** partial implementation.

Implemented:
- `EGID Service Catalog Item` with bilingual content, availability, review/publication controls and search-indexing status.
- `EGID Expert Profile` for external experts/offices, with EGID-controlled vetting, approval audit and a separate public-listing gate.
- `EGID Service Request` with contact details, explicit consent evidence, owner linkage, internal notes, assignment/status lifecycle and external-provider agreement controls.
- Consultation fields for 60-minute sessions, transfer-reference submission, manual payment review and linked private calendar events.
- POST-only APIs for request creation, lifecycle transitions, provider agreements, cost confirmation and consultation booking/payment review.

Still required:
- Expert Profile and vetted-provider lifecycle.
- Service-specific assignment and delivery workflows.
- Desk/Portal screens and browser E2E coverage.
- Full permission tests for internal notes, comments and customer-visible communication.

Do not create a second messaging or activity system. Reuse Frappe's native document timeline and the EGID request communication contract with strict audience separation.
