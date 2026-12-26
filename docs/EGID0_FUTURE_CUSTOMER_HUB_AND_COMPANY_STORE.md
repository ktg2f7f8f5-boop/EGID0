# EGID0 — Future Customer Hub & Company Product Store

**Status:** Account active / Company Store active, empty until EGID publishes products  
**Repository:** `ktg2f7f8f5-boop/EGID0`  
**Branch:** `EGID-UNIFIED-FRAPPE-CORE`  
**Platform target:** Frappe v16 + Frappe CRM v16 + ERPNext v16  
**Activation:** Account active; Store catalogue and quotation requests approved by the project owner on 26 December 2026. Checkout and payment remain prohibited

## 1. Decision

Reserve and document two future capabilities inside the existing EGID0 architecture:

1. **Customer Account Hub (حسابي):** a central customer-facing entry point that consolidates the customer's identity, company, projects, requests, opportunities, services, consultations, brokerage interactions, documents, appointments, notifications, and account settings.
2. **EGID Company Product Store (متجر الشركات):** a curated industrial and commercial product catalogue for approved companies and suppliers, with EGID-controlled review, publication, inquiries, quotations, and a future order/delivery lifecycle.

The existing **حسابي** capability is active and vital; preserve its current central navigation and working account functions. The Company Store is enabled only as an illustrative experimental preview under **المزيد**. Real supplier/product records, APIs, inquiries, orders, checkout, payment processing, notifications and publication remain disabled.

## 2. Preserve the existing customer portal

The existing authenticated `/egid-portal` remains intact and operational as currently implemented. It already provides an owner-scoped overview of customer requests, projects, milestones, and verified published industrial locations.

The dormant Account Hub is a future consolidation and navigation experience, not a replacement for the existing portal and not permission to hide, break, or rewrite it.

At activation time, the Hub must compose existing canonical records and APIs. It must not create duplicate customer, project, service-request, consultation, brokerage, document, or payment records merely to populate a dashboard.

## 3. Customer Account Hub — target scope

The central **حسابي / My Account** destination is intended to consolidate:

- Personal and organization profile, contact preferences, and verified identity/company status.
- My projects, milestones, assigned responsibilities, and project status.
- My requests, consultations, appointments, and follow-up actions.
- Saved opportunities and tracked industrial assets.
- Brokerage offers, negotiations, viewing requests, mandates, and deal status where the customer is authorized.
- Requested, active, completed, deferred, and unavailable services.
- Customer-visible documents and evidence.
- Official EGID messages and notifications.
- Customer-visible financial status summaries only: total due, total paid, remaining balance, due date, and a neutral status (unpaid/partially paid/paid/under review) where enabled. Values are recorded or reconciled by authorized EGID staff after an external payment/collection; the platform does not execute the transaction.
- Owner/authorized Finance Officers may record external settlement instalments, attach a private settlement receipt/statement, or write a reasoned manual Paid confirmation. Each entry records actor, date, amount and audit history; multiple entries roll up to the customer summary. Customers cannot submit or edit payment evidence. Do not collect card images, credentials, PINs, OTPs, CVVs, payment tokens, gateway sessions or unrelated sensitive bank documents.
- Favorites, preferences, language, and privacy controls.

### Data ownership and integration

Use the existing Frappe User identity and the approved EGID onboarding/customer linkage as the identity foundation. Resolve organization membership and representative authority explicitly; do not infer ownership from email text or UI state.

Read from the existing canonical EGID records and APIs, including current project, request, asset inquiry, consultation, brokerage, service catalogue, and document capabilities where available. Before activation, map each card and count to its authoritative DocType, owner scope, status vocabulary, and permission rule.

The Hub is a read/composition layer over authorized records. Mutations must call the owning module's validated server action; no browser-only persistence and no client-side authorization.

### Navigation principle

Preserve the founder-defined mobile-first navigation strategy: **حسابي** is the prominent central account destination, with opportunities, projects/services, and discovery/navigation around it. Exact tab order, iconography, responsive desktop behavior, and visual parity must be reconciled against the accepted V16/V29 UI references before activation. This document does not authorize a current navigation-bar change.

## 4. Company Product Store — target scope

The store is a curated B2B industrial and commercial product channel, not an open self-service marketplace.

Initial catalogue domains may include:
- Production lines, machinery, and industrial equipment.
- Spare parts, factory supplies, and industrial materials.
- Raw materials and packaging solutions.
- Energy, operation, maintenance, and industrial technology solutions.
- Products and offers from approved companies and suppliers.

### Governance

- Company/supplier identity and authority must be reviewed.
- Product information, images, specifications, availability, warranties, and claims require EGID review before publication.
- Suppliers cannot directly publish or alter public catalogue content.
- Every public product/offer must have a review trail, publication status, owner, source evidence, and last verification date.
- Unverified prices, stock, lead times, certifications, and warranties must be displayed as unavailable/not verified, never guessed.
- No checkout, payment link, payment gateway, card/bank transfer initiation, escrow, collection, or automated settlement is provided by EGID. All payments and collections take place outside the platform. EGID may display only the resulting non-sensitive accounting status: amount due, amount paid, remaining balance, due date, and reviewed status. Authorized staff update/reconcile these values with an audit trail; no financial credentials, card images, PINs, OTPs, CVVs, payment tokens, gateway data, or unrelated sensitive payment-channel details may enter EGID. Private settlement receipts/statements and reasoned manual confirmation are permitted only for authorized owner/finance staff; customers remain read-only. Initial commercial flow is inquiry / request for quotation, EGID review, controlled negotiation, and documented agreement.
- Any future order, delivery, installation, or commissioning workflow must be mapped to existing project/service/brokerage records before new records are designed.

### Conceptual future entities (not created in this dormant phase)

Potential entities for later schema design include Company/Supplier Profile, Product, Product Specification, Product Offer, Product Review, Product Inquiry, Quotation, and (only if justified) Order/Delivery Milestone.

These are design concepts, not claims that corresponding DocTypes exist. Before implementation, map them against Frappe CRM, ERPNext Item/Supplier/Quotation/Sales Order capabilities and current EGID DocTypes. Reuse or extend the existing canonical model where appropriate; do not duplicate ERPNext masters or introduce parallel order management.

### Implemented flow

- `EGID Store Product` links one ERPNext `Item` and one ERPNext `Supplier` to bilingual store content. It does not copy their master data.
- An EGID Project Manager prepares the product and records the source evidence. An EGID Verification Officer verifies the supplier, verifies each claim separately, approves and publishes. Neither can do both parts.
- Published content cannot be edited. Withdrawing returns it to draft and clears the review.
- Customers and guests see published products only. The supplier name, source evidence and review notes stay internal. Unverified claims are shown as "not verified". No price is shown.
- Disabling the item or supplier in ERPNext removes the product from the store.
- Demo products are allowed by the project owner's decision of 26 December 2026. They always carry a demo label, name no supplier, show every claim as "not verified", and are added only by a staff action. Project Managers can edit or delete them freely, and should remove them before launch.
- A real product can be deleted only as a draft. Frappe refuses to delete a product that a customer request refers to.
- A quotation request is an `EGID Service Request` of type `Product Quotation`, so it uses the existing consent, ownership and staff follow-up rules.

## 5. Experimental preview boundaries (superseded for catalogue and quotation requests)

The rules below applied before activation. The prohibitions on payment, fabricated content and supplier self-publication still apply.

The machine-readable registry is `frappe_app/egid_core/config/egid_future_modules.json`.

While the Company Store is in experimental preview:
- Preserve the existing central **حسابي** destination and all current account functions; do not hide, disable, replace, or demote it.
- Keep the Store preview reachable only from **المزيد** using the existing role-aware navigation gate; do not add it as a primary bottom tab or expose it as a live commerce destination.
- The Store preview may show only illustrative product categories and clearly labelled preview/coming-soon states. It must not show fabricated supplier identities, real-looking offers, unverified prices, stock, or product claims.
- Do not expose public or guest APIs for Store data or enable operational inquiries.
- EGID must never process or collect payments or collections. No payment gateway/SDK, checkout, payment link, bank/card form, payment credential, OTP/CVV/token capture, or payment-channel integration is permitted.
- Financial display is read-only for customers and limited to amount due, amount paid, remaining balance, due date, and reviewed status. Only authorized EGID staff may record/reconcile these values; every change requires actor, timestamp, reason, and audit history.
- Permit only transaction-relevant settlement receipts/statements uploaded privately by authorized owner/finance staff. Manual confirmation requires a reason and audit record. Never collect card images, bank credentials, PINs, OTPs, CVVs, payment tokens, gateway sessions or unrelated sensitive bank documents.
- Do not create DocTypes, seed records, sample products, supplier accounts, or operational workflows for them.
- Do not schedule jobs, notifications, emails, or supplier onboarding for them.
- Do not publish catalogue content or accept product orders.
- Do not change the current `/egid-portal` behavior.
- Keep existing approved customer and project capabilities working normally.

The registry records the activation boundaries; the existing Account destination and the role-gated Store preview are already wired in the current static V16 preview. The Store preview is not wired to live Frappe catalogue APIs. A disabled operational feature flag is not an authorization mechanism; before any live Store implementation, server-side role, owner-scope, supplier verification, and publication checks are mandatory.

## 6. Activation gates

Activation requires a separately recorded EGID decision and all of the following:

1. Confirm the canonical customer/company identity and ownership model.
2. Complete a DocType/API/role mapping against existing EGID0, Frappe CRM, and ERPNext capabilities.
3. Approve bilingual UX and the founder-defined central-account navigation behavior.
4. Implement server-side permissions, audit trail, review gates, and privacy boundaries.
5. Implement Arabic/English, RTL/LTR, responsive mobile/tablet/desktop, dark/light, empty/loading/error states.
6. Test client, supplier, expert, and EGID staff role separation.
7. Test the complete account journey and product inquiry/quotation lifecycle in Frappe v16 + MariaDB.
8. Keep the store unpublished until EGID explicitly approves suppliers, products, and offers.
9. Update this document and the registry only when activation is authorized.

## 7. Current status

| Capability | Status | Customer visibility | Runtime implementation |
|---|---|---|---|
| Existing EGID customer portal | Existing capability; preserve | Current authenticated portal | Existing implementation |
| Existing Account destination | Active and vital | Prominent central bottom-navigation entry | Existing capability; preserve and continue testing |
| Company Product Store | Active, empty until EGID publishes products | Under More: published products and quotation requests | `EGID Store Product`, `api/v1/store.py`; no orders |
| Supplier self-service publication | Not in scope | Hidden | Not implemented |
| Product checkout/payment | Prohibited inside EGID | Hidden | No gateway, checkout, payment links, or payment processing |
| Financial status display | Allowed, controlled | Authorized customer sees summary only | Due/paid/remaining/date/status; staff reconciliation and audit only |

No production deployment or external repository modification is authorized by this design decision.
