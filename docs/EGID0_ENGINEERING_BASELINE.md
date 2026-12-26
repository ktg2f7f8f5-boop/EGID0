# EGID0 — Frappe Engineering Baseline

## Product boundary
EGID0 is an independent project. EGID1 and EGID3 are separate protected projects and must not be modified by this repository or its deployment pipeline.

## Accepted runtime architecture
- Frappe Framework v16 is the sole active EGID business application implementation in this branch.
- ERPNext v16 and Frappe CRM v16 are installed on the same Frappe site.
- EGID-specific application: `frappe_app/egid_core`.
- MariaDB 11.8 is the transactional database for the Frappe implementation in this branch. This does not itself cut over any external legacy preview or production data.
- Frappe Desk owns staff/admin workflows; Frappe Web Portal owns customer/expert workflows.
- The optional AI review/supervision service is isolated under `agent-runtime/`; it is not the ERP or transactional system of record and is not required for Frappe installation.
- React, Vite, Supabase client code and Supabase migrations are not part of the active Frappe branch. Historical source is preserved on `archive/react-supabase-original`; any already-deployed legacy preview outside this branch retains its existing owner-approved data writer until a domain-specific cutover.

## Logical platform layers
1. Experience: public discovery, client portal, expert portal and staff Desk, all delivered through Frappe.
2. Domain modules: industrial brokerage, expert network, service requests, project lifecycle, bookings, finance and compliance.
3. Shared engines: identity/roles, bilingual content, dictionary/translation, document generation, notifications and audit.
4. AI assistance: classification, summarization and translation with human review for consequential decisions.
5. Persistence: Frappe DocTypes on MariaDB for newly implemented Frappe business records in this branch; no dual-write and no production cutover without explicit approval.

## Localization
Arabic and English are first-class. UI direction follows the active language (RTL/LTR). Exported business documents must render Arabic and English together. Do not machine-translate legal or contractual text without a human approval step.

## Data domains
- Identity: Frappe User, EGID roles, organizations and company membership.
- Expert services: expert profiles, service catalogue, service requests, bookings, messages and sessions.
- Projects: projects, participants, milestones, investment opportunities, procurement and operational records.
- Industrial real estate: industrial assets, owners, inquiries, brokerage cases, mandates, viewings, offers, deals and commissions.
- Shared: dictionary terms, translations, document templates, system settings and audit logs.
- Finance: ERPNext accounting documents with EGID-specific approval and evidence controls.

## GIS requirements and unresolved storage decision
Industrial maps, industrial-zone boundaries, parcel/block numbers, coordinates, CAD references and Google Maps links remain product requirements. The current accepted transactional database is MariaDB; do not describe PostGIS or Supabase as the active spatial backend. A documented architecture decision is required to select MariaDB spatial functions or a separately isolated spatial service, including sync ownership, failure behavior, backup and access control. Never invent coordinates or replace missing coordinates with zero.

## Operating rules
- Industrial property brokerage is managed by EGID; it is not an open self-service listing marketplace.
- Public visitors may browse approved public records; authenticated access is required to submit requests.
- Admin visibility in the UI is not a security control. Enforce all privileges through Frappe server-side permission checks.
- General client uploads, images and video are disabled unless a separately approved, validated and audited exception exists.
- Payments initially use bank transfer evidence and manual admin verification. Consultation commission is 15%; default consultation is 60 minutes. B2B project fees are separately agreed. Cancellation/refund terms are set by management.
