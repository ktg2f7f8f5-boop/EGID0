# EGID Owner Role Decision — 2026-12-14

## Approved owner identity
The designated EGID owner account is to hold **both** Frappe roles:
- `System Manager` — platform-level technical administration.
- `EGID Owner` — explicit EGID business-owner authority and final approval.

These roles are complementary, not interchangeable. The owner account must be assigned both roles; other staff must not receive either role merely by association with finance or project duties. Do not infer or silently change the owner account identity during migrations.

## Financial disclosure and approval policy
1. Payment and collection remain outside EGID. EGID records payment evidence/reference and the resulting financial ledger state only.
2. Finance Officer reviews the submitted payment evidence and reconciles amounts/documents.
3. EGID Owner performs the final approval after finance review.
4. Customer-facing amounts paid, amounts due, remaining balance, and account statement become visible only after both the Finance Officer review and EGID Owner approval are recorded for the relevant financial entry/statement.
5. Before both approvals, the customer sees only a neutral review status; internal references, review notes, and financial evidence remain restricted to authorized staff.
6. Every review/approval must be attributable, timestamped, auditable, and protected against unauthorized state transitions.

## Implementation guardrails
- Keep `EGID Owner` as a distinct provisioned role; do not replace it with `System Manager`.
- Grant the designated owner account both roles, while keeping the business approval checks explicitly tied to `EGID Owner`.
- Do not expose financial fields merely because the customer portal is owner-scoped. Add a server-side approved-state projection and tests for pre-approval denial, finance-review-only denial, owner-approval success, and cross-customer isolation.
- The current customer portal projection in `api/v1/projects.py` excludes consultation financial fields. Treat this as a temporary safe state, not the final customer disclosure behavior. Restore approved-only disclosure only together with the complete two-stage approval gate and regression tests.
- Do not claim production account assignment or deployment until the designated account is verified in the target Frappe site and the change is applied there.

## Scope
Repository: `ktg2f7f8f5-boop/EGID0`  
Reference branch: `EGID-UNIFIED-FRAPPE-CORE`  
EGID1 remains out of scope.
