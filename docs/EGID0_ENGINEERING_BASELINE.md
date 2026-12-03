# EGID0 — Engineering baseline

## Product boundary
EGID0 is an independent project. EGID1 is a separate project and must not be modified by this repository or its deployment pipeline.

## Architecture
Modular monolith with five logical layers:
1. UI and portals: public visitor, client, expert, operations/admin.
2. Domain engines: industrial real estate brokerage, expert network, service requests, unified project files, bookings, finance.
3. Shared engines: identity/roles, bilingual content, dictionary/translation, document generation, notifications, audit.
4. AI orchestration: assisted classification, summarization and translation with human review for consequential decisions.
5. Data platform: Supabase PostgreSQL, Auth, RLS, PostGIS, private Storage for the approved voice-evidence workflow only.

## Localization
Arabic and English are first-class. UI direction follows the active language (RTL/LTR). Exported business documents must render Arabic and English together. Do not machine-translate legal or contractual text without a human approval step.

## Data domains
- Identity: profiles, user_roles, platform_ownership, companies, company_members.
- Expert services: expert_profiles, service_catalog, service_requests, bookings, messages.
- Projects: projects, project_participants, project_milestones, investment_opportunities, invoices, payments.
- Industrial real estate: industrial_properties, property_owners, brokerage_cases, brokerage_mandates, brokerage_viewings, brokerage_offers, brokerage_deals, brokerage_commissions.
- Shared: dictionary_terms, translation_entries, document_templates, system_settings, audit_logs.
- Voice: voice_records, transcriptions; original recordings belong only in the private `egid-voice-evidence` bucket.

## Operating rules
- Industrial property brokerage is managed by EGID; it is not an open self-service listing marketplace.
- Public visitors may browse approved public records; authenticated access is required to submit requests.
- Admin visibility in the UI is not a security control. Enforce all privileges in PostgreSQL RLS and server-side checks.
- General client uploads, images and video are disabled. Voice is a separately approved exception, subject to explicit consent, purpose limitation, restricted access, audit and retention policy.
- Payments initially use bank transfer and manual admin verification. Consultation commission is 15%; default consultation is 60 minutes. B2B project fees are separately agreed. Cancellation/refund terms are set by management.
