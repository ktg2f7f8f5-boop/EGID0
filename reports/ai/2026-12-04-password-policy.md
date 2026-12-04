# EGID0 — Password Policy Hardening Report

- Agent: GPT-6
- Date: 2026-12-04 (UTC)
- Repository: `ktg2f7f8f5-boop/EGID0`
- Working branch: `audit/initial-baseline`
- Main branch: unchanged
- Implementation base after fast-forward: `7d75e9998aaa6dfd33e3d705eb07f627ce82b639`
- Code state before this report: `afa0b1c1a40e1577e16f77a5bab2c0c7ed57cd6e`

## Verified findings

1. **Medium — signup UI policy was weaker than intended.** `App.tsx` used an HTML minimum of 8 characters and had no client-side checks for the other password requirements.
2. **Free-plan limitation — leaked-password screening is unavailable.** Supabase documents HaveIBeenPwned-based leaked-password protection as Pro and above. This is a missing preventive feature on Free, not proof that any EGID0 password was exposed.
3. **Current Auth inventory — zero users.** A read-only query returned `auth.users` count = 0 at the time of this review.
4. **No Auth password-recovery UI found in `App.tsx`.** This should be addressed before any future account rollout, especially before server policy changes that may reject weak existing passwords.
5. **Security Advisor did not return an Auth leaked-password finding.** Its current security results concern PostGIS objects; this does not substitute for a Git-history secret scan or a direct review of every Auth setting.

## Changes made on the authorized branch

- `App.tsx`
  - Signup now runs a local password-policy preflight before calling Supabase Auth.
  - Signup input uses a 12-character HTML minimum and displays the requirements in Arabic and English.
  - Sign-in is deliberately not subjected to the new signup preflight or the 12-character HTML minimum, avoiding an unnecessary frontend lockout of any future legacy account.
- `password-policy.mjs`
  - Added a small dependency-free policy helper.
  - Requires 12 characters, ASCII uppercase and lowercase letters, an ASCII digit, and one symbol from Supabase's documented allowed-symbol set.
  - Does not log, return, or echo password values.
  - Does not arbitrarily ban Arabic/Unicode characters or whitespace; whitespace alone does not satisfy the symbol requirement.
- `password-policy.d.mts`
  - Added TypeScript declarations for the helper.
- `tests/password-policy.test.mjs`
  - Added 12 focused tests covering valid/invalid cases, each required character class, allowed symbols, Unicode behavior, whitespace behavior, password non-disclosure, and signup-only enforcement.

## Test evidence

- `node --test tests/password-policy.test.mjs`: 12 tests passed in the isolated local Node test harness.
- TypeScript declaration smoke test: `tsc --noEmit --strict --target ES2022 --module NodeNext --moduleResolution NodeNext typecheck.ts`: passed in an isolated harness.
- The complete repository `npm test` and `npm run build` were **not run** in a full checkout. Do not treat the focused harness as a replacement for CI or a full production build.
- Supabase signup, login, password update, and password-reset integration tests were not run; no disposable Auth user was created.

## Supabase Free configuration — prepared, not applied

The project remains on the Free plan. The recommended Auth-side settings to apply through the Supabase Dashboard when the owner authorizes the configuration step are:

- Minimum password length: 12.
- Require uppercase letters, lowercase letters, digits, and symbols.
- Keep the leaked-password protection limitation explicitly documented; do not represent HIBP screening as enabled on Free.

No live Supabase Auth settings, users, roles, database objects, RLS policies, Storage policies, secrets, or project plan were changed.

## Remaining work / release conditions

1. Owner applies and verifies the Auth password settings in the Supabase Dashboard; this branch's client validation is not a server-side security boundary.
2. Add a password-recovery flow to the EGID0 UI and test the full recovery journey using disposable test accounts.
3. Run the checked-in `npm test` and `npm run build` in CI or a complete local checkout.
4. Run integration tests for signup rejection/acceptance, sign-in, password update, and password reset against disposable users only.
5. Continue the separate secret-scanning task across the full repository and Git history. No full-history scan is claimed by this report.
6. Resolve the existing PostGIS Security Advisor findings separately; they remain a production launch blocker.

## Scope confirmation

- EGID1 was not accessed or modified.
- `main` was not modified. The authorized audit branch was fast-forwarded to the current main commit before the scoped code changes.
- No live Supabase configuration or data was mutated.
- No credentials, secrets, or real user data were added.
- No PR was created or merged.
