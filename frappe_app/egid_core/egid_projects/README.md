# EGID Projects

Canonical lifecycle record for industrial and industrial-commercial development projects.

## Implemented foundation

- `EGID Project`: central project identity, client contact snapshot, project type, lifecycle stage/status, assigned project manager, scoped brokerage/finance owners, dates, geography, activity and investment estimate.
- `EGID Project Reference`: typed, allowlisted links to Service Requests, industrial assets, asset inquiries, compliance records, brokerage cases/mandates/deals, Frappe CRM records, ERPNext financial documents, tasks and events.
- `EGID Project Milestone`: accountable milestones with stage, owner, target/completion dates and status.
- POST-only APIs for project creation, conversion from service requests and completed brokerage deals, reference linking, controlled status/stage transitions, domain-owner assignment, project-manager assignment and native internal timeline comments.
- Brokerage and finance officers can link only to projects explicitly assigned to them; project managers and system managers retain central oversight.
- Service Request and License Compliance Record legacy text references are synchronized during the staged migration.

## Integration rule

The project is the lifecycle anchor, not a duplicate of CRM, Assets, Brokerage, Services, Compliance, Finance or Operations records. Each domain retains ownership of its own records; the project stores typed references and milestones. ERPNext remains the accounting/financial engine.

## Release status

Implemented on `EGID-UNIFIED-FRAPPE-CORE`. The initial central project module passed a Frappe v16/MariaDB install, migration and test run. Booking-lock validation exposed one test assertion mismatch, now corrected. The newest integrated project, conversion and domain-owner changes are awaiting their latest CI run. Customer Portal access, Desk workspace polish, full end-to-end integration, concurrent multi-session booking tests, performance and security acceptance remain open. GIS/PostGIS is deferred.
