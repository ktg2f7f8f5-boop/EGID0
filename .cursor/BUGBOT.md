# EGID0 Bugbot Review Rules

Apply these rules to every pull request in this repository.

## Scope and authority
- This repository is EGID0 only. Never access, copy from, or modify EGID1.
- Review the diff against the accepted project requirements; do not treat implementation shortcuts as approved product decisions.
- Do not recommend merging or deploying as a substitute for evidence.
- Do not recommend production database changes, migrations, role changes, storage-policy changes, or PostGIS extension ownership changes as an automated fix.
- Use synthetic data only. Flag secrets, credentials, real personal data, or sensitive customer data immediately.

## Highest-priority security checks
- Verify every privileged action is enforced server-side through Frappe DocType permissions, `has_permission`, `permission_query_conditions` and controller validation; UI hiding is not authorization.
- Check cross-user and cross-organization IDOR/BOLA paths, owner/admin bootstrap, role escalation, and direct API access.
- Verify official replies follow distinct draft -> review -> approval -> send transitions, with server authorization and audit attribution. A client must never send an official platform reply.
- Verify booking/payment ownership, amount/currency integrity, admin verification, explicit booking confirmation, and database-level duplicate active-payment protection.
- Verify voice recording remains disabled until Frappe-compatible private storage, owner-scoped access, short-lived access URLs, audit and retention controls are implemented. When enabled, preserve the original recording as immutable evidence and treat transcription as a derivative.
- Verify no general customer image, video, or arbitrary-file upload path or public bucket has been introduced.
- Check input validation, output encoding/XSS, CSRF where relevant, rate limiting, error handling, and secret exposure.

## Product invariants
- Arabic and English are supported throughout; direction follows active language (RTL/LTR).
- Bilingual Arabic-English print/export is the default, with explicit single-language option where implemented.
- Structured intake controls (ranges, selectors, markers) are primary; free text is supplementary.
- License states include valid, renewed, renewal required, expired, unavailable, and under review where applicable.
- Minimum/maximum area and value ranges reject min > max.
- Admin controls public versus internal visibility.
- Module lifecycle state is enforced at the server/database boundary.
- Human approval is required for consequential legal, financial, contractual, and official-publication decisions.

## Review quality
- Report only actionable findings with severity, exact file and line, evidence, impact, and a concrete remediation.
- Separate verified defects from hypotheses and questions.
- Do not report style-only preferences as bugs.
- Check whether tests cover the changed behavior; flag missing regression tests.
- Do not claim tests or builds passed unless the workflow output proves it.
- Check for regressions in mobile/iPhone-sized layouts and Arabic RTL behavior.
- Prefer minimal, reversible fixes. Do not add dependencies or alter approved business rules without owner approval.

## Required review summary
1. Critical/High findings first.
2. Medium/Low findings next.
3. Missing tests and unverified assumptions.
4. Whether the change respects all EGID0 scope and security invariants.
5. Explicit statement that EGID1, main, production systems, secrets, and deployment were not modified by the review.
