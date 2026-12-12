# Frappe upstream review and EGID adoption decisions

**Date:** 12 December 2026  
**Implementation baseline:** Frappe Framework v16 / ERPNext v16 / Frappe CRM v16  
**Branch:** `EGID-UNIFIED-FRAPPE-CORE`  
**Status:** Reviewed for selective adoption; no framework upgrade or new app installation is authorized by this note.

## 1. Version clarification

The official Frappe Framework release stream is on major version 16 (the upstream release page lists v16.60.2). There is no official Frappe Framework major release named v29 in the inspected upstream release stream. Accordingly, this review treats “v29” as a feature/update reference, not as an installable framework target. If it refers to a specific third-party package or release label, that artifact must be identified before depending on it.

The selected baseline remains v16. The Frappe v16.60.0 release notes and the Frappe/ERPNext weekly upstream change digest for 19–25 October 2026 were reviewed for compatible features.

## 2. Adopt in EGID using native capabilities

| Upstream capability | EGID decision | Application |
|---|---|---|
| Web Form visual builder, field picker and page stepper / Page Breaks | Adopt | Split long industrial asset, service, consultation and onboarding forms into short, logically grouped steps. Keep required fields visible, preserve progress, and validate each step server-side. Do not turn forms into unrestricted uploads. |
| Full-page live print preview with print format, letterhead, orientation and column options | Adopt | Use for bilingual A4 project, brokerage, compliance and finance reports. Preserve a single-language print option and RTL/LTR QA. |
| Link and Dynamic Link fields open their linked record | Adopt | Use in staff Desk workflows for CRM, assets, projects, requests and linked evidence, subject to native read permission. |
| Inline fields in Quick Entry / New Record rows | Adopt selectively | Use for staff-only CRM creation where contact name, email and phone need to be captured together. Do not expose Desk Quick Entry as a customer-facing shortcut. |
| CRM availability status respected by assignment rules | Adopt | Use for routing incoming inquiries and tasks to available, authorized EGID staff. It does not replace department ownership, call windows or human review. |
| ERPNext Customer/Supplier Items tab and item filters in trend reports | Adopt when purchasing is implemented | Reuse for procurement and supplier/customer purchasing context; do not create duplicate EGID item ledgers. |
| HRMS Employee Overview (pay, attendance, leave) and simplified employee creation | Adopt when HRMS is installed and authorized | Staff-only HR operations, with strict role permissions and no customer portal exposure. |
| Helpdesk grouping by field with counts and totals | Conditional | Consider only if EGID support volume requires a dedicated Helpdesk queue. CRM activities, tasks and assignments remain the first choice until then. |
| Insights dashboards and charts | Adopt after data governance | Internal dashboards for project pipeline, brokerage, service delivery and operating performance. Apply source DocType permissions and role-specific data scopes. |

## 3. Security and product constraints retained

- No new parallel frontend, React workflow, or duplicate administration application. Frappe Desk and Web Portal remain the target interfaces.
- No new app/dependency installation solely to obtain a feature already available natively.
- No general customer file upload. The existence of upstream Web Form attachment support does not change EGID's restricted document intake policy.
- Audio/voice handling remains gated by explicit consent, private storage, role access, transcription review, retention and deletion controls.
- CRM and Helpdesk records remain staff-governed; AI agents may analyze and draft but may not independently approve, publish, send final replies, or execute sensitive business actions.
- Preserve the controlled industrial-only brokerage model and EGID verification gate.
- Do not migrate or dual-write live customer records. Supabase ownership remains unchanged until a domain passes its cutover gate.
- Do not change `main`, `EGID1`, or production infrastructure under this branch.

## 4. EGID-specific gaps that upstream apps do not replace

Continue building EGID-owned DocTypes and workflows for industrial asset technical/legal evidence, verified publication, brokerage mandates/offers/negotiation/commissions, industrial licensing coordination, project lifecycle and milestones, consultation booking locks, payment-reference review, official-reply approvals, expert vetting, and AI governance.

Reuse Frappe CRM for leads, deals, contacts and tasks; ERPNext for projects, purchasing and accounting; and native Frappe Workflow, Role/User Permissions, Comments, Version history, Communication, assignments, reports and print formats wherever they fit.

## 5. Implementation order

1. Finish the current industrial asset and inquiry vertical slice, including field mapping, server validation, owner isolation and publication gates.
2. Complete CRM organization/contact/inquiry assignment and controlled communication.
3. Complete brokerage case → viewing → offer → negotiation → deal → commission.
4. Complete services, consultations and vetted expert assignment.
5. Complete projects, feasibility, engineering and licensing coordination.
6. Add finance and procurement/HR/logistics integrations as their workflows are implemented.
7. Add internal Insights dashboards and conditional Helpdesk only after permissions and source metrics are stable.
8. Run disposable Frappe v16 + MariaDB install/migrate, Python tests, permission tests and Desk/Portal browser acceptance before any production decision.

## 6. Evidence and limits

This is a selective adoption review, not proof that every upstream feature is installed or enabled in EGID. Upstream release notes and product updates establish feature availability; EGID still requires implementation, role mapping and acceptance tests.

References:
- Frappe Framework releases: https://github.com/frappe/frappe/releases
- Frappe Framework v16 overview: https://frappe.io/framework/version-16
- Frappe v16.60.0 release highlights: https://github.com/frappe/frappe/releases
- Frappe/ERPNext weekly changes, 19–25 October 2026: https://frappemarketplace.com/weekly/2026-w43
- Web Form customization and multi-step forms: https://docs.frappe.io/framework/user/en/web-form/customization
