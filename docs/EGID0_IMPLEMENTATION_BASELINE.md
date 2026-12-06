# EGID0 — Controlled Implementation Baseline

**Workspace:** `ktg2f7f8f5-boop/EGID0`  
**Implementation branch:** `codex/egid0-controlled-implementation`  
**Protected reference:** EGID1 is out of scope and must not be modified.

## Verified repository facts

- The application uses Vite, React 19 and TypeScript.
- The production build script runs TypeScript project checks before Vite bundling.
- Supabase JS is installed. The browser client reads only `VITE_SUPABASE_URL` and `VITE_SUPABASE_PUBLISHABLE_KEY`.
- The UI includes guest-preview/demo data and multiple user-facing modules.
- The password preflight helper is a client-side usability mirror; Supabase Auth server settings remain authoritative.
- A GitHub Pages deployment workflow is present. Its presence is not proof that a deployment succeeded.

## Implementation guardrails

1. Never place a Supabase service-role key, owner token, private key or secret in browser code or any `VITE_*` variable.
2. Treat PostgreSQL Row Level Security (RLS) and server-side authorization as the security boundary. Hiding an admin screen in React is not authorization.
3. Keep owner/admin access deny-by-default until a server-verified role and matching RLS policies exist.
4. Keep industrial property records unpublished until ownership/authorization, documents and review state have been verified.
5. Preserve EGID-administered brokerage workflows; do not introduce unrestricted self-service publication.
6. Keep official customer responses subject to human review.
7. Do not claim production readiness until migrations, RLS, storage policies, integration tests, backup/restore and deployment checks have evidence.

## Release acceptance gates

| Workstream | Required evidence |
|---|---|
| Build/runtime | Clean dependency install, TypeScript check, production build and browser smoke test |
| Authentication | Sign-up/sign-in/session refresh/sign-out tests; server-side role verification |
| Authorization | RLS enabled and tested for every exposed table; cross-user access denied |
| Industrial brokerage | Owner verification, asset review, approval, matching, viewing, negotiation, closure and commission audit trail |
| Project lifecycle | Unified project record, responsible party, dependencies, statuses, outputs and timestamps |
| Services/experts | Provider approval, scope, availability, assignment and completion evidence |
| Files/voice | Private buckets, MIME/size limits, short-lived signed URLs, retention and access tests |
| Operations | Error monitoring, audit logs, backup schedule and demonstrated restore test |
| Release | Green CI, preview smoke test, reviewed pull request and rollback plan |

## Current branch status

The branch is reserved for controlled implementation. Existing unit tests are retained; this baseline records verified facts and release gates for subsequent changes.

## Limitation

This document does not establish that the backend, RLS, storage, owner account or production deployment are complete. Those require inspection and execution against the actual Supabase project and deployment environment.
