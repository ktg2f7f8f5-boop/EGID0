# EGID0 — Release readiness review

**Review date:** 2026-12-06  
**Reviewed ref:** `main` at `4d9052ab4968239fad667d002a069f86b5a8e847`  
**Target:** controlled preview only  
**Decision:** continue development; do not enable production traffic or real customer data.

## Verified repository facts

| Area | Observed state | Release interpretation |
|---|---|---|
| Frontend | React 19, TypeScript, Vite 7 | Buildable frontend foundation |
| CI | Primary CI runs `npm test` and `npm run build` | Required checks; not a full acceptance suite |
| Preview | GitHub Pages deploys Vite `dist/` output | Preview availability does not imply production readiness |
| Backend | Supabase client initializes only when URL and publishable key exist | Target environment configuration must be verified |
| Authorization | Browser client relies on database RLS; owner/admin lookup also gates the UI | UI gating is not authorization; database policies and server-side controls remain decisive |
| Brand | `public/` contains `.nojekyll` only; no approved logo image is present | Logo integration is blocked on receipt of the final asset |
| Database | Migrations cover licensing, payment hardening, official reply approval, realtime publication, and message policy consolidation | Apply and verify in non-production, then run regression tests |
| Spatial security | `POSTGIS_OWNER_REMEDIATION.md` is explicitly OPEN | Owner-level PostGIS findings remain a release blocker |

## CI and deployment observations

The latest observed main-branch runs used commit `4d9052ab`:
- `EGID0 CI`: successful.
- `Deploy EGID0 preview to GitHub Pages`: successful.
- `CodeQL Advanced`: successful.
- `Run Datadog Synthetic tests`: successful.
- Separate IBM, Alibaba Cloud, and Conda workflow definitions failed on the same commit. Those failures do not indicate that the Vite Pages build failed. Confirm whether these integrations are intentionally maintained before repairing or removing them.

## Blocking work before real users or production

1. **Approved brand asset:** obtain the final user-approved SVG or high-resolution PNG. Verify transparency, padding, contrast, bilingual lockups, and favicon variants. Do not substitute an approximation.
2. **Supabase owner-level PostGIS remediation:** follow `POSTGIS_OWNER_REMEDIATION.md`; do not run owner-only SQL through the application migration role.
3. **RLS regression:** prove anonymous denial and cross-user isolation for every customer-owned table, including requests, projects, bookings, payments, brokerage cases, expert profiles, and media metadata.
4. **Privileged access:** verify owner bootstrap, MFA, session revocation, audit logging, and database/server enforcement. Hiding the admin tab is not a security boundary.
5. **Workflow integrity:** test official reply approval, payment review, brokerage-case qualification, property verification, licensing expiry, and module availability/pause states.
6. **Storage and voice evidence:** verify private buckets, short-lived signed access, case-scoped authorization, upload restrictions, malware review, retention, and audit events.
7. **Operations:** test backup/restore, monitoring, rate limits, abuse controls, incident response, and dependency/container scanning.
8. **Device/accessibility QA:** verify RTL/LTR, keyboard navigation, labels, contrast, reduced motion, iOS Safari safe areas, rotation, tablet, and desktop.
9. **Independent security review:** complete threat-model review and penetration testing before production.

## Status classification

- **Confirmed:** repository exists; main-branch frontend CI and Pages deployment have successful runs.
- **Not confirmed by those runs:** live Supabase connectivity, production RLS correctness, PostGIS remediation, end-to-end workflow correctness, logo integration, or production security.
- **Not authorized:** production launch, real customer uploads, or changes to EGID1 / EGID3.

## Review rule

Implement on a work branch, test, and submit a pull request. Do not merge to `main` until the owner has reviewed the diff and required checks pass.


## Additional static database review (work-branch source inspection)

The following are source-level findings, not claims about the live Supabase catalog:

- `001_initial_schema.sql` is explicitly a starter baseline. It enables RLS on `inquiries`, `official_responses`, `restricted_media_records`, and `audit_events`, but does not enable RLS on `organizations`, `user_profiles`, or `platform_modules`. It also states that policies are intentionally not created. Before treating this file as deployable schema, confirm whether these tables are created/secured elsewhere; otherwise add table-specific RLS and least-privilege grants before any real data is inserted.
- The official-reply migrations evolve message insertion from client-only to a consolidated `messages_scoped_create` policy. The final policy permits the requester for their own service request or a platform admin. Regression tests must exercise both allowed paths and reject a different customer, a mismatched `sender_user_id`, and a missing/foreign request.
- The RPC hardening migration changes the official-reply functions to `SECURITY INVOKER` and narrows grants. Verify the final effective grants and policies after applying the complete migration sequence; do not validate one migration in isolation.
- The payment guard adds a partial unique index for one active submitted/under-review transfer per booking. Test concurrent submissions and confirm the application handles the unique-violation response without exposing database details.

### Required non-production test matrix

| Test | Expected result |
|---|---|
| Anonymous access to customer-owned rows | Denied |
| Customer A reads/updates Customer B request or media metadata | Denied |
| Customer inserts a message for own request with own sender ID | Allowed |
| Customer inserts for another request or spoofed sender ID | Denied |
| Platform admin inserts a reply only for an existing request | Allowed |
| Official reply becomes customer-visible before `sent` | Denied |
| Non-author performs review; reviewer cannot approve own review | Enforced by workflow transitions |
| Second active transfer for same booking | Rejected by unique index |
| Rejected/refunded transfer followed by new submission | Allowed, subject to current status model |

These tests require a disposable/non-production Supabase project and at least two ordinary user identities plus a platform-admin identity. No owner-only PostGIS remediation SQL was executed as part of this review.


## Critical workflow-integrity finding from migration review

**Finding: direct table writes may bypass the official-reply state machine.** The RPC hardening migration grants `INSERT, UPDATE` on `public.official_replies` to the entire `authenticated` role and creates an UPDATE policy whose `USING` and `WITH CHECK` predicates only require `private.is_platform_admin()`. That policy does not constrain status transitions, reviewer/approver separation, or timestamp consistency beyond table CHECK constraints. Consequently, an authenticated platform admin may be able to update workflow columns directly rather than using the intended create/submit/review/approve/send RPC sequence. This is a source-level authorization concern; it has not been exercised against the live database.

**Required remediation before production:** choose and implement one coherent authorization model, then test it in a disposable Supabase project:

1. Prefer a narrowly scoped server-side command boundary for state transitions, with direct client UPDATE revoked. If using `SECURITY DEFINER`, each function must retain explicit actor authorization, fixed safe `search_path`, fully schema-qualified object references, minimal EXECUTE grants, row locking, and immutable transition checks; obtain security review before adopting it.
2. If retaining `SECURITY INVOKER`, do not grant broad UPDATE to `authenticated`. Design column privileges and database constraints/triggers so direct writes cannot bypass the state machine; verify each RPC has only the privileges it requires. A broad admin UPDATE RLS policy is not a state machine.
3. Ensure event rows cannot be forged or altered by ordinary clients; preserve append-only audit semantics.
4. Add regression tests that attempt direct updates from author, reviewer, approver, and unrelated admins, including direct transition from `draft` to `sent`, spoofed actor IDs, and timestamp manipulation. All bypass attempts must fail.

**Additional migration preflight:** the active-transfer unique index can fail to create if duplicate active rows already exist. Before applying it, run a read-only duplicate grouping query on a non-production clone, resolve duplicate records with an auditable business decision, then apply the index and test concurrent submissions.

This finding is now a release blocker. Do not claim the official-reply workflow is secure solely because the RPC functions were changed to `SECURITY INVOKER`.
