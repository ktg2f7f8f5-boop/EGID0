# EGID Brokerage Payment Reconciliation — Implementation Note

**Date:** 2026-12-12  
**Architecture:** Frappe v16 + ERPNext v16  
**Scope:** EGID0 / EGID-UNIFIED-FRAPPE-CORE only

## Implemented hardening

The previous Frappe receipt controller automatically changed an EGID commission to Partially Paid or Paid when a receipt evidence row was inserted. This was not acceptable as an accounting settlement rule: a bank reference and uploaded evidence are not proof that an ERPNext receivable has been allocated.

The current implementation now follows these rules:

1. Creating an EGID Brokerage Payment Receipt records append-only evidence only.
2. Every new receipt starts as `Pending Reconciliation`.
3. Receipt evidence does not update the commission status.
4. The commission controller counts only receipts whose reconciliation status is `Reconciled`.
5. Receipt rows now include read-only links/metadata for ERPNext Payment Entry, allocation reference, reconciled-by user, and reconciliation timestamp.
6. Receipt intake remains Finance-only, requires private evidence, validates currency, locks the commission row, and rejects evidence totals above the commission amount.

## Files changed

- `frappe_app/egid_core/egid_brokerage/doctype/egid_brokerage_payment_receipt/egid_brokerage_payment_receipt.json`
- `frappe_app/egid_core/egid_brokerage/doctype/egid_brokerage_payment_receipt/egid_brokerage_payment_receipt.py`
- `frappe_app/egid_core/egid_brokerage/doctype/egid_brokerage_commission/egid_brokerage_commission.py`
- `frappe_app/egid_core/tests/test_egid_foundation.py`

## Current boundary — do not overstate readiness

The fields and settlement guard are in place, but the controlled reconciliation action is not yet implemented. There is currently no EGID API that validates a submitted ERPNext Payment Entry, verifies its allocation against the linked Sales Invoice, and changes a receipt to `Reconciled`.

Until that API and its tests are implemented:
- receipts remain Pending Reconciliation;
- EGID commission status must not be advanced to Partially Paid or Paid from receipt evidence alone;
- no operator should manually edit read-only reconciliation fields;
- ERPNext remains the accounting source of truth.

## Next implementation steps

1. Complete and validate ERPNext Sales Invoice linkage.
2. Add a Finance-only POST reconciliation API that loads a submitted Payment Entry from ERPNext, verifies company, customer, currency, invoice reference, allocated amount, and remaining outstanding balance.
3. Lock the commission, receipt, invoice, and relevant allocation records in a deterministic order.
4. Make reconciliation idempotent and reject duplicate Payment Entry allocations.
5. Recompute the EGID commission display state from ERPNext outstanding/allocated values, not from free-form receipt evidence.
6. Add tests for partial allocation, multiple Payment Entries, duplicate allocation, wrong party/company/currency, cancelled invoice/payment, rollback, and concurrent reconciliation.

## Verification

The following automated checks were added:
- DocType metadata contains reconciliation status and ERPNext allocation audit fields.
- Unreconciled receipts are excluded from the commission's settled-receipt aggregation.

The Frappe v16 runtime workflow must complete successfully on the latest commit before this change is considered validated. No production ERPNext site or live accounting data was modified.
