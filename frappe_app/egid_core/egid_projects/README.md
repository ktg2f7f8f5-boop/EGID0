# EGID Projects

Canonical lifecycle record for industrial and industrial-commercial development projects.

## Implemented foundation

- `EGID Project`: central project identity, client contact snapshot, project type, lifecycle stage/status, assigned project manager, dates, geography, activity and investment estimate.
- `EGID Project Reference`: typed, allowlisted links to service requests, industrial assets, licensing/compliance records and brokerage cases, mandates and deals.
- `EGID Project Milestone`: accountable project milestones with stage, owner, target date, completion date and status.
- POST-only staff APIs in `egid_core.api.v1.projects` for project creation, conversion from a service request, linking records, lifecycle transitions and manager assignment.
- Project state and stage changes are guarded by the lifecycle API; references are validated for existence and uniqueness.

## Integration rule

The project record is the lifecycle anchor, not a duplicate of CRM, asset, brokerage, service, compliance or finance records. Each domain retains ownership of its own record; this module stores typed references. The existing text `project_reference` field on Service Request and License Compliance Record is synchronized temporarily during the staged migration.

## Release status

Implemented on `EGID-UNIFIED-FRAPPE-CORE`. Frappe v16/MariaDB migration and test validation is pending for the newest project and booking-lock changes. Customer portal access, Desk workspace polish, full end-to-end integration, performance and security acceptance remain open. GIS/PostGIS is deferred.
