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
