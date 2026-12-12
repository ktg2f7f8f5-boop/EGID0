# EGID Brokerage — Role Scope and Human Assignment V1
**Date:** 12 December 2026  
**Branch:** `EGID-UNIFIED-FRAPPE-CORE`  
**Status:** Development migration and access-contract proposal; not applied to the live database.

## 1. Live schema evidence

A read-only inspection of Supabase project `EGID0` confirmed:
- `user_roles.role` currently permits only `platform_owner`, `platform_admin`, `operations`, `finance`, `expert`, and `client`.
- The brokerage case has nullable `assigned_to` referencing `auth.users`.
- Existing case, viewing, offer and deal reads are client-owned or platform-admin scoped.
- Mandates and property-owner records are platform-admin only.
- Commission records are platform-admin only.
- The React admin assignment currently validates the target as platform owner/admin, not as a dedicated brokerage agent.
- The current brokerage workflow has no dedicated direct-supervisor relationship for the assigned broker.

This means the current model is platform-admin-centric, not a least-privilege brokerage team model.

## 2. Role boundaries proposed

| Role | Scope | Explicit exclusions |
|---|---|---|
| Platform owner/admin | Global governance, exceptional assignment and oversight | No silent changes; audited actions |
| Brokerage supervisor | Directly supervised brokerage cases and current team assignment history | No platform-wide customer access, no commission settlement |
| Brokerage agent | Cases assigned to that agent, plus related viewing/offer/deal read data | No reassignment, no commission data, no unrelated client records |
| Finance | Commission records for finance review | No brokerage assignment or client case management |
| Verification officer | Property verification and publication review (separate workflow) | No client financial settlement |
| Project manager | Assigned projects only (future scope) | No brokerage records unless separately assigned |
| Client | Own cases and associated permitted records | No staff notes, internal assignments or other clients' data |

Roles are additive and do not imply that a user is automatically staffed, assigned, or authorized for every record.

## 3. Assignment rules

1. Every active brokerage case assigned to an agent must have a named direct human supervisor.
2. A brokerage supervisor may assign an approved brokerage agent only under their own supervision.
3. Platform owner/admin may make an exceptional assignment but must still name a direct brokerage supervisor.
4. The agent and direct supervisor must be different human accounts. The supervisor may hold `brokerage_supervisor`; the platform owner/admin may serve directly as the human escalation supervisor when no separate supervisor is assigned.
5. Assignment requires a reason and is recorded as a new append-only event.
6. Reassignment changes the case's current `assigned_to` and appends a new event; historical events are retained.
7. A closed case (`won`, `lost`, `cancelled`) cannot be reassigned.
8. A supervisor's access follows only the latest assignment event; a former supervisor does not retain current case access.
9. Brokerage staff are read-only in this first permission increment. State changes, viewings, offers, deal progression and financial actions remain unavailable until dedicated server-side workflow actions and tests exist.

## 4. Database implementation in this branch

Migration `20261212150000_brokerage_role_assignment_scope_v1.sql`:
- Extends the verified role constraint with `brokerage_supervisor`, `brokerage_agent`, `verification_officer`, and `project_manager`.
- Adds a SECURITY DEFINER role lookup helper that checks only the current authenticated user's role, preventing arbitrary-user role enumeration; target-user role checks stay inside the protected assignment RPC.
- Adds append-only assignment events and blocks UPDATE/DELETE through application SQL.
- Adds a human-authorized assignment RPC with role, supervisor, reason, case-state and concurrency checks.
- Adds scoped SELECT access for the assigned broker and current direct supervisor to cases, viewings, offers and deals.
- Adds finance-only SELECT access to commission rows while preserving admin write control.
- Does not grant brokerage staff write access to case, viewing, offer, deal or commission tables.
- Does not expose property-owner records or restricted legal evidence to brokerage staff through this migration.

Append-only here means application-level UPDATE/DELETE rejection; it is not tamper-proof against database owners or superusers.

## 5. Remaining acceptance gates

- Add role-specific UI and remove the current platform-admin-only assignment assumption.
- Verify the RPC against real authenticated test identities: platform admin, supervisor, agent, finance, client and unrelated staff.
- Test reassignment and ensure former agents/supervisors lose current record access while historical assignment evidence remains appropriately scoped.
- Test direct ID reads as well as list queries for cases, viewings, offers and deals.
- Confirm finance can read commissions but cannot change them.
- Add server-side, field-limited actions for viewing scheduling, offer submission/review, case progression and deal operations.
- Complete independent authorization review before any live migration.
- Do not apply this migration to the connected Supabase project as part of this branch change.

## 6. Explicit non-goals

This increment does not activate production accounts, create users, assign real staff, deploy workers, migrate customer records, alter `main`, or modify EGID1.


## PostgreSQL integration test coverage

The branch now includes an isolated PostgreSQL integration harness at
`tests/integration/brokerage-role-assignment.integration.test.mjs`, powered by
PGlite. It executes the actual migration against an ephemeral PostgreSQL engine
and creates synthetic users, profiles, roles, cases, viewings, offers, deals,
and commissions. No EGID production records or credentials are used.

The integration suite exercises:
- successful owner assignment and supervisor-led reassignment;
- active-profile and role eligibility;
- mandatory distinct human supervisor and reason;
- closed-case rejection and compare-and-set stale-assignment rejection;
- supervisor reassignment restricted to their currently supervised cases;
- row-level visibility for brokers and current supervisors across cases,
  viewings, offers, deals, and assignment history;
- finance read-only commission access;
- rejection of direct broker workflow writes and anonymous RPC execution;
- append-only assignment history.

The current-supervisor predicate is implemented as a narrowly scoped
SECURITY DEFINER boolean helper in the private schema to avoid recursive RLS
policy evaluation. It only evaluates the current authenticated user and a
single case identifier; it does not expose arbitrary users' role membership.
Assignment history has a monotonic identity sequence so the latest supervisor
is deterministic even when timestamps collide.

Run with `npm test`. The suite also includes a Supabase JS client transport test
that verifies the RPC URL, HTTP method, payload contract, response parsing, and
server-side authorization error propagation using a local HTTP stub. These
checks validate PostgreSQL behavior in an isolated compatibility harness and
the client-to-PostgREST request contract, not a live staging deployment. A
separate staging Supabase test remains required before applying the migration live.
