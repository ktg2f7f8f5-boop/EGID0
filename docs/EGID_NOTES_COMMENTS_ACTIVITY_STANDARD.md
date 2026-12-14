# EGID Notes, Comments and Activity Standard

**Status:** Adopted for the Frappe v16 target application  
**Scope:** EGID0 / `EGID-UNIFIED-FRAPPE-CORE`

## Purpose

Use Frappe's native document timeline and field permissions. Do not build a parallel notes database, chat product or activity feed when the framework already provides the required capability.

## 1. Notes — internal working context

- Keep record-specific working notes in existing EGID fields: `internal_notes`, `qualification_notes` or the relevant finance `notes` field.
- These fields use field-level permission level 1 and are available only to responsible EGID roles.
- Customer, guest and public catalogue projections must never include internal-note fields.
- A note is not an approval, customer instruction or substitute for a signed agreement.
- Do not add a separate Note DocType unless a later evidenced requirement needs reusable knowledge notes independent of a business record.

## 2. Comments — discussion attached to a record

- Use Frappe's native `Comment` records for staff-only discussion on Desk documents.
- Frappe's native Comment permission normally follows read access to the referenced document. EGID adds a deny-only `Comment.has_permission` hook for `EGID Client` and `EGID Expert` accounts on customer-readable `EGID Asset Inquiry` and `EGID Service Request` records, preventing staff timeline entries from leaking through native timeline/comment APIs.
- For other records, Frappe's native Comment controller continues to enforce read access to the referenced document; the EGID hook never grants permission.
- Customer-visible messages remain in the explicitly designed EGID request communication flow; do not mix them with internal Desk comments.
- Do not expose a generic comment-insert endpoint to portal users. Any future portal message action must validate identity, document ownership, audience and allowed state on the server.

## 3. Activity — chronological operational history

- Use Frappe's native document timeline, including `Version` history for DocTypes with `track_changes=1`, plus applicable comments, communications, assignments/ToDo records, workflow actions and attachments.
- Keep change tracking enabled on core assets, inquiries, service requests, brokerage records, commissions and payment receipts.
- Do not create a duplicate EGID Activity DocType or custom timeline UI while the native timeline meets the requirement.
- Standard Version history is operational history, not an immutable financial/legal evidence ledger. Submitted financial documents, receipts, commission snapshots and sensitive approvals still require controlled state, actor, timestamp and evidence fields; add append-only audit evidence only where a proven gap remains.

## 4. Visibility and design rules

| Audience | Notes | Comments | Activity |
|---|---|---|---|
| Guest/public | Never | Never | Only explicitly public catalogue status |
| Customer | Never internal notes | No staff-only comments | Only customer-safe request milestones/messages |
| Expert/provider | Only records explicitly assigned and approved; no internal notes | No staff-only comments | Only assigned-work milestones |
| EGID staff | According to role and field permission | According to document access | Native timeline for authorized records |
| Read-only auditor | No restricted note fields | Read-only where authorized | Read-only evidence/history |

- Preserve the approved EGID visual hierarchy, navy/gold identity, typography, spacing, responsive layout and Arabic/English RTL/LTR behavior.
- Prefer the native Desk timeline in its standard location. Do not add always-open panels or duplicate activity cards that crowd the form.
- In the Portal, show only concise customer-safe status history and the approved request communication channel.
- Never rely on hidden UI controls as security; enforce every visibility and write rule server-side.

## 5. Field-level access register

| Record / field | Permission level | Authorized roles |
|---|---:|---|
| Industrial Asset.internal_notes | 1 | System Manager, Verification Officer |
| Service Request.internal_notes | 1 | System Manager, Project Manager |
| Service Request.consultation_payment_review_note | 2 | System Manager, Project Manager, Finance Officer |
| Brokerage Case.qualification_notes | 1 | System Manager, Brokerage Officer |
| Brokerage Mandate.internal_notes | 1 | System Manager, Brokerage Officer |
| Brokerage Deal.notes | 1 | System Manager, Brokerage Officer |
| Brokerage Viewing.notes / location_notes | 1 | System Manager, Brokerage Officer |
| Brokerage Commission.internal_notes | 1 | System Manager, Finance Officer |
| Brokerage Payment Receipt.notes | 1 | System Manager, Finance Officer |
| Service Catalog Item.review_notes | 1 | System Manager, Project Manager |
| Project.internal_notes | 1 | System Manager, Project Manager |
| License Compliance Record.internal_notes | 1 | System Manager, Project Manager, Verification Officer |

The consultation payment review note is deliberately at level 2 so Finance can read/write that review evidence without inheriting level-1 general internal notes on the same request. Finance receives base read-only access to service requests and level-2 read access to the consultation payment review note. It has no generic document write/create/delete rights; cost confirmation, fee setup and payment review are performed only through role-checked server APIs. Project Managers retain level-1 internal-note access and level-2 payment-review access.

## 5. Acceptance tests

- Every internal-note field has the intended permission level and responsible-role access.
- Customers and read-only auditors cannot read internal-note fields.
- Core business DocTypes retain change tracking for the native timeline.
- Internal comments on customer-readable records are denied to customer accounts by the Comment permission hook; staff access remains subject to native referenced-document permissions.
- Customer-facing Portal tests prove internal notes, staff comments, private attachments and internal workflow details are not serialized or rendered.
