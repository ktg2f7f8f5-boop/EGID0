# EGID Core — Frappe v16 primary application

EGID Core is the custom Frappe application for the EGID industrial-development platform.

**Active architecture:** Frappe Framework v16 is the application shell and business-logic platform. Frappe Desk is the staff/administration interface; Frappe Web Portal is the customer/expert interface. React and Vite are legacy reference material only. They are not installed, built, or used by the approved Frappe branch checks. Their source files remain preserved for controlled migration reference; no new product feature belongs there.

## Current implementation status

The app currently contains a first vertical slice, not a complete EGID ERP:
- EGID Industrial Asset — industrial property records, verification and publication gates.
- EGID Asset Inquiry — authenticated inquiry linked only to a verified and published asset.
- Restricted review and brokerage queues.
- Public catalogue with a safe field projection.
- Context API for authentication, language and role-derived capabilities.
- EGID AI Operations Desk page for internal supervision and human review.
- Authenticated /egid-portal route with owner-scoped request/project overview and Arabic/English RTL/LTR switching.

The module directories are architectural scaffolding. They do not claim that all module DocTypes, workflows, permissions, screens or end-to-end business journeys are implemented.

## Disposable Frappe runtime validation

The frappe-v16-runtime-checks workflow installs EGID into a disposable Frappe v16 + MariaDB + Redis Bench and runs migrations and app tests.

The frappe-v16-browser-e2e workflow additionally starts the real Frappe web server, provisions a disposable Website User with only the EGID Client role, and runs Chromium checks for guest denial, client login, owner-scoped portal response, and Arabic/English RTL/LTR switching. It uploads screenshots and a machine-readable result report as workflow artifacts.

These are temporary CI environments. They do not create a persistent public preview or production service. A live browser acceptance result is valid only when the browser workflow completes successfully and its artifact is available.

## Data ownership and migration safety

Historical React preview files may still contain Supabase data paths. They are not part of the active Frappe branch toolchain. Do not enable parallel Frappe writes for the same entity. Frappe/MariaDB is the target transactional system of record after per-domain cutover acceptance. Follow docs/ADR-002-FRAPPE-V16-PRIMARY-ARCHITECTURE.md for reconciliation, rollback and release gates.

## Frontend and portal connection

Frappe Desk and Frappe Web Portal are the supported user interfaces. The browser adapter at frontend/egid-frappe-client.js uses same-origin Frappe session cookies and CSRF token for writes. GitHub Pages is a static host and cannot provide authenticated Frappe runtime behavior.

## Roles

The app provisions EGID Client, Verification Officer, Brokerage Officer, Project Manager, Consultant, Expert, Read Only Auditor, AI Operations Manager and AI Agent Supervisor roles idempotently. Do not grant internal Desk roles to customers. Final DocType permissions remain subject to live Frappe permission tests.

## Not production-ready

The repository does not provision a persistent Bench, reverse proxy, backup policy or public live API endpoint. The current browser test covers the implemented portal slice, not the complete EGID business lifecycle. Remaining modules, workflows, document controls, notifications, performance, backup/restore and complete lifecycle acceptance remain release gates.

Secrets belong only in private Frappe site configuration or a secret manager. Never commit credentials, session identifiers, runtime bearer tokens or customer data.
