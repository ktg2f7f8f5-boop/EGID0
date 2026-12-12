# EGID v29 / RC6 — Feature-to-Platform Mapping

**Purpose:** preserve the business capabilities of the frozen v29/RC6 HTML/ZIP reference while implementing them in the accepted Frappe v16 architecture. The HTML/ZIP is not the production template and must not be edited or published.

## Reference workflows

| Reference workflow | Intended domain implementation | Current status |
|---|---|---|
| WF-1 — Industrial asset verification (14 stages) | EGID Industrial Asset DocType + server Workflow + reviewer/audit gates | Partial: property technical/legal fields restored in React preview; full Frappe 14-stage workflow pending |
| WF-2 — Brokerage and closing (10 stages) | Brokerage Case, Mandate, Assignment, Viewing, Offer, Deal, Commission Ledger | Partial: React brokerage journey and scoped assignment/payment RPCs restored; Frappe mandates/negotiations/deals/commission DocTypes pending |
| WF-3 — Government licensing and approvals | Compliance Case + authority/status/expiry evidence + reviewer workflow | Domain module scaffold only; workflow pending |
| WF-4 — Utilities and environmental review | Project-linked Engineering/Utilities/EIA cases | Pending |
| WF-5 — Commission, tax and invoicing | Server-side configurable commission policy, payment ledger, ERPNext handoff | Supabase migration/RPC source and React payment workflow restored; Frappe/ERPNext integration pending |
| WF-6 — Asset inspection booking | Separate property inspection/viewing booking with availability and approval | Brokerage viewing exists in preview; dedicated Frappe inspection booking pending. Consultation booking is a separate service |
| WF-7 — Owner governance and CMS | Governance, module state, approvals, audit and controlled publishing | Partial: admin/audit foundations exist; full governance/CMS workflow pending |

## Cross-cutting capabilities

| Capability | Required model | Current status / rule |
|---|---|---|
| Five-option responsibility matrix | Project Service Responsibility child records with owner, status, due date, cost, documents and notes | React request-level fields restored; full project-level Frappe matrix pending. Values: EGID, Client Internal Team, External Provider, Not Required, Deferred |
| Thirteen service categories | Versioned Service Catalog with required/optional and owner defaults | Existing preview catalog is partial; full catalog mapping pending |
| Economic comparison | Server-side feasibility scenarios: Buy & Build, Turnkey Lease, Contract Manufacturing | Pending. Assumptions must be admin-configurable, versioned, and labeled estimates |
| Commission calculator | Server-side policy by transaction type, basis, rate, currency, VAT and effective date | Payment ledger/status RPC source restored; calculator policy and Frappe implementation pending |
| Project rooms/collaboration | Project-scoped room, membership, messages/files, audit and external-party restrictions | Pending; no public open marketplace |
| Supply catalogue | Controlled machinery/materials/packaging/utilities catalogue linked to projects | Pending |
| Notifications | Server-side notification/outbox with delivery status, consent, provider adapter and audit | Pending; UI links alone do not mean a message was sent |
| Analytics and exports | Privacy-limited journey events, admin-only aggregates, CSV/A4 bilingual export | Partial; no personal or sensitive telemetry without approved purpose/consent |
| AI assistance | Internal advisory tools with scoped identities, audit and human approval | Agent Runtime foundations restored; no autonomous customer reply, payment approval, publishing or sensitive action |
| GIS / CAD | Official-source geometry, reviewed coordinate mapping, CAD/GeoJSON import | Deferred; must not block core release |
| Document vault | Server-side private storage, record-level authorization, retention and audit | Browser-local encryption is not a production vault; secure server storage remains pending |

## Commercial assumptions
The prototype rates shown in v29/RC6 (including sale, lease, consultation and VAT examples) are reference values only. Do not hardcode them as legal or commercial truth. Store rates as admin-managed, effective-dated policies with currency, basis, approval, and audit history. No calculation becomes operational until the owner approves the policy and Finance validates it.

## Implementation order
1. Complete Frappe v16 core, identity, canonical asset model and role boundaries.
2. Implement service catalog and project-level responsibility matrix.
3. Implement brokerage lifecycle and commission ledger/workflows.
4. Implement licensing/compliance and engineering/utilities cases.
5. Implement feasibility comparison, inspection booking, project rooms and notifications.
6. Complete bilingual exports, browser acceptance, audit and security gates.
7. Revisit GIS/CAD after the core is accepted.
