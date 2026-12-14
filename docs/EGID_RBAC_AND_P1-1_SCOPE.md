# EGID RBAC and P1-1 scope note

Status: branch documentation only. This note does not apply migrations or change the live Supabase project.

## Roles verified on the current live Supabase schema

The live `public.user_roles_role_check` constraint currently permits exactly these six roles:

| Role | Current meaning |
|---|---|
| `client` | Client account |
| `expert` | Approved/registered expert account |
| `finance` | Finance operations |
| `operations` | Operational request handling |
| `platform_admin` | Platform administration |
| `platform_owner` | Platform ownership |

`brokerage_agent` and `brokerage_supervisor` are **pending Staging activation**. They appear in the branch-only migration `20261212150000_brokerage_role_assignment_scope_v1.sql`, but must not be treated as live roles until that migration is reviewed, applied to Staging, and its authorization tests pass.

The same branch-only migration also contains `verification_officer` and `project_manager`; these are not part of the six-role live baseline and are not activated by this note.

## P1-1 scope boundary

- Booking concurrency and service-request/project linkage are branch-only migrations until Staging validation.
- Brokerage payment collection must use `record_brokerage_commission_payment`; the UI must not directly set a commission to `paid`.
- The brokerage payment RPC and the two new workflow migrations are not assumed to exist in the live database merely because their SQL files exist in GitHub.
- `public.spatial_ref_sys` remains a separate deferred security task. Do not enable RLS on it in isolation; any later change must account for PostGIS extension ownership and the required read policy.
- Do not begin P1-2 (App.tsx decomposition / SSG / SEO) until P1-1 acceptance is complete.
- EGID1 is out of scope and must remain untouched.

## Acceptance evidence required before Staging promotion

1. PGlite integration tests pass for atomic booking, overlapping intervals, cancellation/rejection exclusions, service request linkage, document RLS, and brokerage payment evidence.
2. `npm test` and `npm run build` pass on the exact branch head.
3. Staging migration order and schema prerequisites are reviewed against the current migration ledger.
4. Staging tests cover real concurrent transactions on PostgreSQL (not only a single-connection PGlite simulation).
5. The deployed preview is checked in a browser after the exact accepted commit.
