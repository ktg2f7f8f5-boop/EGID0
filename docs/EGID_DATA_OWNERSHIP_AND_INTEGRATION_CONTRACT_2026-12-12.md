# EGID Data Ownership & Integration Contract
**Status:** Interim architecture decision for EGID0 preview
**Date:** 12 December 2026
**Branch:** `EGID-UNIFIED-FRAPPE-CORE`
**Scope:** EGID0 only. EGID1 is excluded and must not be modified.

## 1. Purpose

Prevent split-brain records and conflicting writes across the React/Vite client, Supabase, Frappe and Agent Runtime. This contract records the current code reality and the safe integration boundary. It is not a claim that all services are deployed or connected in production.

## 2. Current code evidence

The React application in `App.tsx` directly reads and writes the following Supabase tables:

- Identity/profile: `profiles`, `user_roles`, `platform_ownership`
- Industrial property: `industrial_properties`
- Investor/project workflow: `service_requests`, `projects`, `bookings`, `payments`
- Expert/service catalogues: `expert_profiles`, `service_catalog`
- Brokerage: `brokerage_cases`, `brokerage_mandates`, `brokerage_viewings`, `brokerage_offers`, `brokerage_deals`, `brokerage_commissions`
- Governance/content: `audit_logs`, `dictionary_terms`, `translation_entries`

The Frappe app separately defines an `EGID Industrial Asset` DocType and server APIs that create/read records in that DocType. The React application does not currently call `EGIDFrappeClient`; its property catalogue and administration workflows use Supabase directly. Therefore, the Frappe DocType and Supabase `industrial_properties` are currently parallel implementations, not a synchronized single record store.

The Agent Runtime separately owns agent registry, supervision, task, lease, execution-result and human-review metadata in its runtime database. Frappe proxies authenticated staff operations to this runtime.

## 3. Interim system-of-record decision

Until an explicit, tested migration decision supersedes this contract:

| Domain | Authoritative store in the current preview | Boundary |
|---|---|---|
| Customer authentication | Supabase Auth | Customer sessions and customer identity |
| Customer profile and platform roles | Supabase tables protected by RLS | No browser-trusted role claims |
| Industrial property records used by React | Supabase `industrial_properties` | Current preview CRUD and public verified projection |
| Service requests, projects, bookings and payment submission records | Supabase tables | Database constraints/RLS remain authoritative |
| Expert profiles, service catalogue and brokerage records used by React | Supabase tables | No duplicate Frappe writes |
| Staff identity and Frappe Desk authorization | Frappe User/session/roles | Staff identity is asserted to Runtime only through the signed bridge |
| Agent registry, task assignment, leases, execution evidence and review audit | Agent Runtime database | Runtime metadata only; no canonical client/property/financial records |
| Frappe `EGID Industrial Asset` DocType | Isolated parallel prototype | Not a second source of truth; do not enable production writes or dual-publish from it |
| Static guest preview | Synthetic local demo data | Read-only and never merged into live records |

This decision reflects the current code path, not a permanent technology preference. If Frappe is later selected as the canonical ERP record store, the migration must be explicit: freeze writes, reconcile IDs and conflicts, migrate with checksums/counts, switch reads/writes atomically, verify RLS/permissions and rollback, then disable the old write path. Never dual-write the same business entity without a transactional outbox and reconciliation contract.

## 4. Integration rules

1. Each business entity has one authoritative writer at a time.
2. Other services consume a documented API or read-only projection; they do not create competing copies.
3. Stable IDs are preserved across services. Cross-system references store the source system and immutable record ID.
4. Events that cross service boundaries carry event ID, entity ID, schema version, UTC timestamp, actor/service identity, idempotency key and trace/correlation ID.
5. Retryable delivery must be idempotent. Failed deliveries enter a visible retry/dead-letter queue; no silent data loss.
6. Agent Runtime stores only the minimum task context needed for advisory processing. Sensitive source documents remain in their governed source system and are retrieved through scoped, time-limited access.
7. Agent outputs are proposals/evidence. They do not update authoritative business records until a permitted human-controlled workflow accepts them.
8. No secrets, service-role keys or Runtime bearer tokens are shipped to the browser.
9. Customer identity and staff identity are not inferred from matching email addresses. Cross-domain identity links require a verified mapping record.
10. All timestamps crossing services use UTC ISO-8601; presentation uses the configured local timezone.

## 5. Identity and authorization boundaries

- Supabase Auth authenticates customer-facing sessions. RLS and server-side resource checks authorize access to customer-owned rows.
- Frappe authenticates staff sessions and evaluates approved Desk roles and resource scope.
- The Frappe-to-Runtime bridge signs the exact HTTP method, path/query, body digest, timestamp, nonce and human principal. Runtime verifies the signature and replay protection.
- Runtime authorization then checks the asserted human principal against direct/backup manager assignments or explicit owner/oversight configuration.
- A service token alone is not proof of a human reviewer.
- The Runtime database is not a substitute for the customer or staff identity provider.

## 6. Required reconciliation before production

- Produce a complete schema inventory for Supabase and Frappe DocTypes, including fields, constraints, RLS, roles and API writers.
- Identify duplicate business concepts and mark each canonical/derived/legacy.
- Implement explicit mapping and migration scripts for any retained duplicate.
- Add contract tests proving the React property workflows do not accidentally call the parallel Frappe asset writer.
- Add API integration tests proving Frappe reads/writes only through the selected authoritative service.
- Add cross-system idempotency, replay, retry and reconciliation tests.
- Run two-customer and two-staff-account authorization tests, including negative cross-tenant and manager-scope cases.
- Document backup ownership and restore order for every authoritative store.

## 7. Known non-completion

This contract does not implement a live Supabase-to-Frappe synchronization service, transactional outbox, production event bus, unified SSO, or cross-database transaction. It deliberately prevents claiming those capabilities before they exist.

The Supabase/PostGIS owner-controlled Security Advisor findings documented in the historical readiness audit remain a production gate until freshly rechecked and cleared. No production data migration, hosting change, domain connection, or paid infrastructure is authorized by this document.


## 8. Fresh Supabase Security Advisor snapshot — 12 December 2026

A read-only Security Advisor query against the connected EGID0 Supabase project returned:

- **Critical:** `public.spatial_ref_sys` has RLS disabled.
- **Warnings:** three public-schema `public.st_estimatedextent` SECURITY DEFINER overloads are executable by both `anon` and `authenticated`.
- **Warning:** PostGIS is installed in the exposed `public` schema.

These findings remain open and block production activation. They are deliberately not changed in this development pass because PostGIS ownership and extension metadata behavior require a controlled remediation plan; blindly enabling RLS or moving the extension can break required metadata reads. The previously agreed decision to defer GIS/PostGIS work remains in effect, but deferral is not equivalent to security clearance. Re-run Security Advisor after a dedicated migration and role-based regression tests.

## 9. Release rule

No merge to `main`, no change to EGID1, and no production activation as part of this interim decision. The next engineering stage must implement and test the chosen integration boundary before enabling real customer workflows.
