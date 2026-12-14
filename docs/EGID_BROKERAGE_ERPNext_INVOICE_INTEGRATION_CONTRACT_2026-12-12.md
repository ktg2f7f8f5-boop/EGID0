# EGID Brokerage — ERPNext Sales Invoice Integration Contract

**Status:** Approved implementation design; code integration remains pending runtime validation and accounting configuration.
**Target:** Frappe v16 + ERPNext v16 in the existing EGID site. This is an extension of the canonical Frappe-first architecture, not a second accounting ledger.

## 1. Current verified boundary

The EGID brokerage commission is the operational source record for the agreed brokerage fee. It snapshots the completed deal amount, currency, approved mandate basis, rate/fixed value, and calculated commission. The former reference-only `issue_commission_invoice` behavior has been disabled fail-closed: it now rejects the action and cannot move a commission to `Invoiced`. The ERPNext-backed replacement remains pending runtime validation and accounting configuration. A free-text reference is not an ERPNext invoice.

The deal and mandate currently identify the client by a Frappe `User` link. A User is not an ERPNext `Customer`. Do not infer or auto-create an accounting party from a login account.

## 2. Ownership and accounting source of truth

- `EGID Brokerage Commission`: EGID operational fee calculation, approval state, idempotency key, and link to the accounting document.
- ERPNext `Sales Invoice`: accounting document, receivable, tax, income account, cost center, company, posting date, and outstanding balance.
- ERPNext `Payment Entry` / allocation: accounting settlement. EGID payment receipts remain evidence/audit records only until reconciled to actual ERPNext payment allocations.
- Never independently calculate a second receivable balance in EGID. Reconciliation reads ERPNext outstanding and allocated amounts.

## 3. Required schema additions (after compatibility checks against installed ERPNext v16)

Add to `EGID Brokerage Commission`:
- `erpnext_sales_invoice`: Link → Sales Invoice, read-only.
- `invoice_creation_key`: Data, unique, immutable after successful creation; deterministic from commission identity and operation version.
- `invoice_created_on`: Datetime, read-only.
- `invoice_customer`: Link → Customer, selected/verified by Finance; do not derive from User.
- `invoice_company`: Link → Company, required and verified.
- `invoice_item`: Link → Item, required service item configured for brokerage commission.
- `invoice_status_snapshot`: read-only status snapshot for display only; ERPNext remains authoritative.

Do not add guessed default accounts, tax templates, company, customer, item, or currency conversion rules. Those are site configuration and must be explicitly validated.

## 3.1 Schema groundwork committed

The commission DocType now includes the protected ERPNext linkage fields defined above:
`erpnext_sales_invoice`, `invoice_creation_key`, `invoice_created_on`,
`invoice_customer`, `invoice_company`, `invoice_item`, and
`invoice_status_snapshot`. The idempotency key is unique and all linkage/configuration
fields are read-only to ordinary Desk edits. Metadata tests assert the Link targets,
read-only flags, and uniqueness. These fields do not enable invoice creation by
themselves; the public API remains fail-closed until the controlled transaction,
configuration validation, and reconciliation tests are implemented.

## 4. Controlled invoice creation contract

Replace the reference-only action with a finance-only action that:

1. Requires `EGID Finance Officer` only, POST only. `System Manager` without the Finance Officer role is explicitly denied, and an EGID Owner cannot act as Finance even if both roles are assigned.
2. Locks the commission row (`SELECT ... FOR UPDATE`) and reloads it.
3. Requires commission status `Pending`, a completed deal, and an approved/completed mandate snapshot.
4. Requires a verified ERPNext Customer, Company, brokerage service Item, and valid income account/item defaults for that Company.
5. Requires invoice currency to equal the commission currency. No silent FX conversion.
6. Creates a **Draft** ERPNext Sales Invoice with one service line for the exact commission amount, source links in remarks/references, and the validated company/customer/item. Do not submit automatically.
7. Saves the Sales Invoice link and immutable idempotency key to the commission in the same database transaction. On retry, return the existing linked invoice rather than creating a duplicate.
8. Moves the EGID commission to `Invoiced` only after a valid draft invoice link exists.
9. Rolls back both the invoice creation and EGID state change on any exception. Do not swallow exceptions or commit manually inside the request.
10. Does not accept arbitrary invoice totals, tax rates, accounts, or submitted invoice references from the browser.

A separate, explicitly authorized Finance action may submit the Draft invoice after a human accounting review. The creation endpoint must never submit it.

## 5. Payment and reconciliation

- Keep EGID receipt evidence append-only and private.
- Record a receipt only when Finance can associate it with a verified ERPNext Payment Entry/allocation or a documented external payment awaiting reconciliation.
- Add explicit fields for Payment Entry link, allocation reference, reconciliation state, reconciled_by, and reconciled_on; preserve original payment evidence and reference.
- Reconcile the commission against ERPNext invoice paid/outstanding amounts, not merely the sum of EGID receipt rows.
- Prevent duplicate allocation and over-allocation with row locks and unique source references.
- Do not mark an invoice paid solely because an EGID receipt was entered. An unreconciled receipt remains `Pending Reconciliation`.
- Preserve partial payment states and allow reconciliation to be rerun idempotently.

## 6. Required tests before enabling the integration

### Positive path
- Completed deal + completed mandate + valid customer/company/item creates exactly one Draft Sales Invoice.
- Invoice line amount, currency, party, company, item, and source references match the immutable commission snapshot.
- Retry returns the same invoice; no duplicate Sales Invoice.
- Finance can submit the draft only through the separate authorized action.
- ERPNext Payment Entry allocation updates reconciliation and outstanding snapshots correctly, including multiple partial payments.

### Negative and authorization path
- Brokerage Officer, customer, Guest, and Auditor cannot create, submit, or reconcile invoices.
- Missing or disabled Customer/Company/Item/account configuration fails closed.
- Currency mismatch and amount mismatch are rejected.
- Pending/uncompleted deal, invalid mandate, already invoiced commission, and stale idempotency key are rejected or safely return the existing invoice.
- Direct edits to invoice link, invoice status snapshot, and immutable commission snapshot are rejected.
- Cancelled/returned ERPNext invoice is surfaced for Finance review; no silent recreation or status downgrade.

### Concurrency and recovery
- Two independent database sessions attempting invoice creation yield one Sales Invoice only.
- Failure after ERPNext insert but before commission link is recovered without duplicate creation.
- Failure after link but before response is safely retried.
- Concurrent Payment Entry allocations cannot over-reconcile the same commission.
- Tests run against the official disposable Frappe v16 + ERPNext v16 runtime, not mocks alone.

## 7. Release gate

Do not enable production invoice creation until:
- The isolated runtime install/migration/test workflow is green.
- ERPNext v16 is present in the disposable runtime and its Sales Invoice/Payment Entry APIs are exercised.
- Finance confirms the Customer mapping, Company, brokerage service Item, income account, tax treatment, and invoice naming/series.
- End-to-end, permissions, idempotency, rollback, and multi-session concurrency tests pass.
- A finance operator reviews the draft invoice before submission.

## 8. Deliberately excluded

- No automatic customer creation from a User record.
- No assumed Egyptian tax rate or tax treatment.
- No auto-posting or auto-submission.
- No conversion between EGP, USD, and EUR.
- No automatic waiver of commissions.
- No replacement of ERPNext accounting with an EGID-built parallel ledger.
