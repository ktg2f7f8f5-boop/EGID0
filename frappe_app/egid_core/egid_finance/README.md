# EGID Finance

Payment references, manual review, invoices, financial ledgers and settlements.

## Implemented foundation

- **EGID Finance Policy** stores versioned commercial/tax assumptions with effective dates.
- Policies begin as Draft. Only a System Manager can approve or retire them through POST-only server methods.
- An Approved policy is immutable. Changes require a new version/record.
- Overlapping effective periods for the same policy code are rejected.
- Percentage values are bounded to 0–100; fixed amounts require an explicit currency.
- Finance Officers and Read Only Auditors have read-only access to policy records.

## Important boundaries

- No commission, consultation, VAT or other rate is pre-populated or treated as EGID policy.
- This policy registry is **not yet wired** into brokerage commission calculation, consultation pricing, tax computation, invoices, ledgers or settlements. Existing brokerage commissions continue to use the approved mandate snapshot.
- Payment capture, manual payment review, invoices, financial ledgers and settlements remain separate implementation work.
- Do not duplicate ERPNext accounting DocTypes; integrate through controlled server-side workflows.
