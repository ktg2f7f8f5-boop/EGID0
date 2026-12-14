# EGID Financial Approval Gate — Implementation Record

Date: 2026-12-14
Repository: `ktg2f7f8f5-boop/EGID0`
Reference branch: `EGID-UNIFIED-FRAPPE-CORE`

## Implemented in the reference branch
- Added finance-review and owner-final-approval fields to EGID Service Request.
- Moved consultation and service-cost financial fields above customer-readable permission level.
- Added separate POST endpoints: Finance Officer reconciliation, then EGID Owner final approval.
- Finance review and owner approval are distinct; an EGID Owner cannot perform the finance review, and the final approver cannot be the same user who performed the finance review.
- A new finance decision clears any prior owner approval.
- Customer portal API returns the consultation account summary only for the customer's own request when both `finance_review_status=Approved` and `owner_approval_status=Approved`.
- Customer portal displays only fee, paid, remaining, currency and status after both approvals; internal notes, transfer references and evidence are not projected.
- EGID Owner is included in controlled service-request access; the distinct role remains provisioned by `ensure_roles()`.
- Added tests for the two-stage approval gate and customer disclosure projection.

## Owner account assignment
The site must explicitly set `egid_owner_user` in its private Frappe site configuration to the verified owner account identifier (normally the account email). On the next `after_migrate`, EGID assigns both `System Manager` and `EGID Owner` to that account. No account has been guessed or assigned in this repository-only change.

## Validation status
Code and tests have been committed to the reference branch. GitHub Actions did not return a workflow run or status for the latest commit at the time of this record. Therefore this change is **not yet CI-verified**, not migrated to a live Frappe site, and not production-deployed.

## Operational boundary
Payments and collections remain outside EGID. The platform records review evidence and ledger state only. Customer disclosure remains blocked until both approval stages are recorded.
