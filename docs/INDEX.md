# EGID0 documentation index

Use this page as the entry point for project decisions, architecture, and operational status.

## Current project references

- [README](../README.md) — setup, test workflows, configuration, and security boundaries.
- [Project charter](../PROJECT_CHARTER.md) — purpose, scope, sectors, and operating principles.
- [Implementation baseline](../IMPLEMENTATION-BASELINE.md) — initial operating model, industrial-property lifecycle, roles, and bilingual requirements.
- [Security baseline](../SECURITY_BASELINE.md) — required privacy, security, AI, storage, and release controls.
- [Logical architecture](ARCHITECTURE.md) — platform-wide architecture and integration principles.
- [EGID / EGID3 / EGID0 portal and trust architecture](PORTAL_IDENTITY_RECOVERY_SEPARATION.md) — exclusive platform responsibilities, unified integration, identity boundaries, data ownership, migration sequence, and security gates.
- [EGID0 engineering baseline](EGID0_ENGINEERING_BASELINE.md) — EGID0 stack, data domains, and operating rules.
- [Project structure and release gates](PROJECT_STRUCTURE_AND_RELEASE_GATES.md) — source-file responsibilities, environment configuration, applied migrations, and remaining release gates.
- [Current engineering audit](ENGINEERING_AUDIT_2026-12-03.md) — latest verified repository, Supabase, and readiness state.

## Historical records

- [Initial security review snapshot](archive/SECURITY_REVIEW_HISTORICAL_2026-12-03.md) — retained for audit history; superseded by the current engineering audit.

## Maintenance rules

- Keep one canonical current engineering audit and date historical snapshots.
- Do not duplicate documentation names with case-only differences; this breaks checkouts on case-insensitive filesystems.
- Record database migration versions exactly as they appear in the live migration history.
- Separate verified implementation, pending work, and production release blockers.
