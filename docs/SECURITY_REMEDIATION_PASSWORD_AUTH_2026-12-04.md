# EGID0 Password Policy and Recovery — Remediation Notes

Date: 2026-12-04
Branch: `security/remediation-phase-1`
Scope: application code and documentation only. No Supabase project settings, database objects, real accounts, or production data were changed.

## Implemented in this branch

- Signup and password-recovery password entry use the same client-side policy mirror: at least 12 Unicode code points, ASCII lowercase, ASCII uppercase, ASCII digit, and a symbol from the currently documented Supabase Auth symbol set.
- Existing sign-in is not blocked by the new client-side signup policy.
- Password recovery uses `resetPasswordForEmail`; the application listens for `PASSWORD_RECOVERY` and presents a new-password form.
- The new password is sent through `updateUser` and checked by the same client-side policy before submission.
- Password state is cleared when the auth dialog closes, when the auth mode changes, and after successful auth operations.
- Auth error handling gives bounded messages for rate limiting and weak-password rejection. Raw Auth error objects and password values are not logged or displayed.

## Required Supabase owner action — NOT performed by this branch

In the EGID0 Supabase project, the owner must review Authentication → Sign In / Providers → Email and set:
- Minimum password length: 12
- Password requirements: lowercase + uppercase + digits + symbols

These are server-side enforcement settings. Client validation is only a usability mirror and can be bypassed by direct API requests. This repository change does not activate or prove server enforcement.

HaveIBeenPwned leaked-password protection is a separate Supabase feature and is not available on the Free plan. No plan change is requested or performed.

## Recovery redirect configuration

The reset email redirects to the current application origin and pathname. The project owner must ensure the exact deployed EGID0 URL is present in Supabase Auth's allowed redirect URLs. For the current GitHub Pages preview, verify the deployed URL ending in `/EGID0/` is allow-listed. Re-check this if the app's production domain changes.

## Safe integration test protocol

Use a separate Supabase test project or a deliberately isolated test environment and synthetic email addresses only.

1. Before enabling the server policy, record the current behavior using synthetic accounts; do not use real customer accounts.
2. Enable the server policy only after explicit owner approval.
3. Submit weak passwords directly through the public Auth API and confirm the server rejects them.
4. Submit a policy-compliant synthetic password and confirm the server accepts it.
5. Create a synthetic legacy account before policy activation and confirm sign-in remains possible afterward.
6. Test the email recovery flow end-to-end using a controlled test inbox and the allow-listed redirect URL.
7. Inspect browser and Auth logs for accidental password disclosure. Never export request bodies or secrets into issue reports.

Do not put a service-role or secret key in any `VITE_*` variable, browser bundle, or client-side test.

## Still open

- Supabase server-side password settings and live Auth integration tests.
- Full behavioral component tests (the current repository does not yet include a React component-testing harness).
- Full `npm test` and `npm run build` passed in GitHub Actions run `47260252703`; this confirms CI execution but does not replace live Supabase Auth integration testing.
- A committed npm lockfile and conversion of CI installation to `npm ci`.
- PostGIS owner-level remediation, RLS multi-account runtime tests, voice retention/access audit, MFA, backup/restore, and independent penetration testing.

## Acceptance evidence required

Do not mark password policy as production-ready until the owner setting screenshot/export, direct-API rejection results, valid-password acceptance, legacy sign-in result, recovery-flow result, and CI test/build run are attached to the release record.
