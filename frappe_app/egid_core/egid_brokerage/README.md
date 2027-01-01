# EGID Industrial Brokerage

**Implementation status:** Core brokerage DocTypes, validation controllers, server-side workflow APIs, and payment-receipt ledger are implemented in the EGID Frappe v16 app. This module is not an open self-service marketplace: EGID staff verify, qualify, assign, and control publication and transaction progression.

## Canonical lifecycle

1. Industrial asset and client inquiry are registered and reviewed.
2. A brokerage case is qualified and assigned to an enabled EGID brokerage officer.
3. A brokerage mandate is submitted for approval and activated by an authorized approver.
4. Viewings are scheduled and transitioned through the controlled workflow.
5. Offers are submitted, countered, accepted, rejected, or withdrawn through the controlled workflow.
6. A deal is opened only against the accepted offer, active mandate, matching case, client, and industrial asset.
7. A deal can be completed only with an agreement reference. The deal, mandate, and case are updated in the same request transaction.
8. A commission snapshot is calculated from the completed deal and the mandate's approved fixed/percentage basis.
9. Finance records an invoice reference and append-only private payment receipts. Receipts must match currency, cannot exceed the commission, and settle the commission to Partially Paid or Paid.

## Implemented server-side actions

API module: `egid_core.api.v1.brokerage`

- `qualify_brokerage_case`
- `assign_brokerage_case`
- `transition_brokerage_case`
- `submit_mandate`
- `approve_mandate`
- `transition_viewing`
- `transition_offer`
- `complete_deal`: the broker sends the deal with the signed contract. It then waits.
- `confirm_deal`, `return_deal`: somebody who did not touch the deal compares the contract with it, and confirms or returns it.
- `issue_commission_invoice`
- `record_commission_receipt`

All listed workflow actions are POST-only and enforce EGID role checks. Do not bypass these actions by directly editing workflow status fields.

## Financial and evidence controls

- Commission basis, value, base amount, currency, and calculated amount are snapshotted from the completed deal and approved mandate.
- Commission amount is revalidated against the immutable snapshot.
- Commission receipts are append-only; edits and deletion are rejected.
- Receipt evidence must be a private File.
- A row lock on the commission serializes concurrent receipt recording and protects the outstanding balance from concurrent overpayment.
- Receipts require an invoiced or partially paid commission and matching currency.
- Waiver is present as a DocType status value but has no approved waiver workflow/API. Do not use it until an authorized policy and dual-control approval path are implemented.
- Invoice creation is currently represented by a required invoice reference in the EGID commission record. ERPNext Sales Invoice linkage and reconciliation remain an integration task; do not treat the reference as proof that an ERPNext invoice was created.

## Permissions and operational boundaries

- Brokerage staff and finance staff have separate duties.
- Commission and receipt internal notes use restricted permission levels.
- The read-only auditor is not a workflow mutation role.
- Client portal access to brokerage cases, viewings, offers, deals, commission data, and project activity must be designed and tested separately before being exposed.
- External brokers/providers must not be granted direct record access merely because they are assigned in a workflow.

## Remaining validation before production

1. Add and run fixture-backed end-to-end Frappe tests for case → mandate → viewing → offer → deal → commission → invoice reference → multiple receipts.
2. Exercise concurrent receipt inserts in separate database sessions and prove that the commission cannot be overpaid.
3. Verify the full permission matrix with real Frappe users and document-level access, including auditor and dual-role accounts.
4. Implement ERPNext Sales Invoice linkage/reconciliation with idempotency and accounting controls.
5. Define and implement an approved commission waiver workflow, or remove the unused Waived status.
6. Complete customer-facing portal scope only after explicit ownership and visibility tests.

## Compatibility

Target runtime: Frappe v16 with the pinned Frappe CRM v16 app. This module is part of the EGID Frappe-first architecture; it does not introduce a parallel React application or a second source of truth.
