# EGID0 Branch Reuse Audit — 2026-12-14

## Scope and authority

- Repository: `ktg2f7f8f5-boop/EGID0` only.
- Authoritative integration branch: `EGID-UNIFIED-FRAPPE-CORE`.
- Current verified integration commit at audit time: `9357c4078e9750f1394f41c74ffe47ed853ad6f6`.
- This is a read-only comparison of candidate branch content. No candidate branch was merged, rebased, cherry-picked, or deployed by this audit.
- EGID1 is out of scope. EGID3 is reference-only. No React implementation is to be introduced into the active Frappe v16 workstream.

## Confirmed validation evidence

The authoritative branch's merged PR #92 is installed and tested on a disposable Frappe v16 + MariaDB 11.8 Bench. The runtime workflow completed successfully, including app installation, migrations and app tests:
- Workflow: https://github.com/ktg2f7f8f5-boop/EGID0/actions/runs/49183928971
- Merge: https://github.com/ktg2f7f8f5-boop/EGID0/pull/92

Candidate foundation PR #63, head commit `ce2bb8c1decd6963333f828e06d85aded59a21af`, has successful recorded checks:
- Frappe compatibility workflow: https://github.com/ktg2f7f8f5-boop/EGID0/actions/runs/48989614987
  - Frappe 16 / MariaDB 11.8: success; real disposable Bench installation and app tests completed.
  - Frappe 15 / MariaDB 10.11: success; real disposable Bench installation and app tests completed.
- General CI: https://github.com/ktg2f7f8f5-boop/EGID0/actions/runs/48989614973 — success.
- CodeQL Advanced: https://github.com/ktg2f7f8f5-boop/EGID0/actions/runs/48989614968 — success.
- Datadog Synthetic workflow: https://github.com/ktg2f7f8f5-boop/EGID0/actions/runs/48989615027 — success (does not by itself prove authenticated browser acceptance).

These results apply to the exact candidate head above, not to later or modified code.

## Candidate branch comparison

Candidate: `codex/egid-core-frappe-mariadb-main-sync`
- Draft PR #63 targets `main`, not the authoritative Frappe integration branch.
- Comparison against `EGID-UNIFIED-FRAPPE-CORE`: 106 commits ahead and 1,447 behind; histories diverge.
- The candidate contains React/TypeScript/Vite UI changes in addition to Frappe code. It is therefore not eligible for wholesale merge into the active no-React Frappe workstream.
- PR #63 explicitly remains draft and lists important unimplemented lifecycle domains. Its successful CI is evidence for its tested candidate head, not approval to merge or deploy it.

## Reusable functional candidates — subject to porting and fresh tests

1. Consultation Booking DocType and server APIs:
   - Customer-bound booking requests.
   - Idempotency-key protection against duplicate submissions.
   - Future-time and duration validation.
   - Server-set consultation amount.
   - Separate booking confirmation and completion transitions.
   - Audit events for booking actions.

2. Payment Reference DocType and server APIs:
   - Records an external transfer reference; it does not itself process a payment.
   - Amount and currency are copied from the server-controlled booking.
   - Duplicate and concurrent active references are guarded.
   - Finance verification and booking confirmation are separate audited actions.
   - Rejected references cannot be reused.

3. Organization membership scoping and customer request authorization:
   - Resolve organization membership from authenticated server-side records.
   - Reject forged organization IDs.
   - Isolate customer-owned records and test direct-document access as well as list filtering.

## Mandatory policy reconciliation before any port

The candidate implementation is not a drop-in fit for EGID policy:
- Its Payment Reference DocType includes a Bank Transfer method field and allows EGID Operations to read/write payment records. The final EGID policy must keep all payment execution outside the platform and restrict financial details to the authorized owner and finance role only.
- Customer-facing APIs currently expose the customer's own amount and transfer reference. Confirm the final visibility policy for owner, customer, and finance before adapting these fields.
- Review and verification must not imply that EGID receives or processes funds.
- Preserve the rule that a financial review/reconciliation or approval is not final until the owner authorizes it.
- No automatic payment gateway, collection, wallet, or in-platform settlement should be added.
- Booking and payment records need explicit ownership, retention, audit, and negative-access tests before use with real client data.

## Decision

- Keep `EGID-UNIFIED-FRAPPE-CORE` as the sole integration branch.
- Do not merge PR #63 or its source branch wholesale.
- Treat the consultation and external-payment-reference logic as reusable design/code candidates only.
- Port only Frappe-native DocTypes, controllers, API methods, tests and required hooks after adapting them to the policy gates above.
- Run the complete static suite and Frappe v16 + MariaDB 11.8 runtime suite on the final authoritative-branch head after any port.
- No production deployment, live database migration, or data cutover is claimed or authorized by this audit.
