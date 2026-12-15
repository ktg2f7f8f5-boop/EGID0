# EGID0 — Live Readiness Audit
**Audit date:** 2026-12-07 (UTC+02:00)  
**Scope:** EGID0 GitHub repository and Supabase project `pijmlbzwbwldsqdsgrsx` only. EGID1 is explicitly out of scope and must remain unchanged.

## Executive status
EGID0's latest observed GitHub commit is `88bc33ce84e0bcc1660c6574cae156399f7a8c2c` (2026-12-06 17:21:46 UTC). The repository is accessible with administrative permissions. The Supabase EGID0 project is `ACTIVE_HEALTHY`. This audit is read-only against the database; no production schema, data, auth, or storage changes were made.

## Verified CI and preview
The latest commit has successful completed GitHub Actions runs:
- EGID0 CI — run 281, success.
- GitHub Pages preview deployment — run 33, success.
- CodeQL Advanced — run 38, success.
- Datadog Synthetic tests — run 37, success.

Repository preview URL: https://ktg2f7f8f5-boop.github.io/EGID0/

These results verify the listed workflow runs only. They do not prove full authenticated browser workflows, owner onboarding, or production readiness.

## Supabase live inventory
- Project: EGID0; region: eu-central-1; status: ACTIVE_HEALTHY.
- PostgreSQL: 17.12.
- Applied migrations: 20; latest recorded migration: `20261203214209_egid0_official_reply_rpc_invoker_hardening_v1`.
- PostGIS: 3.3.7, currently installed in `public`.
- Public application tables: 34; RLS enabled on 33; RLS disabled on `public.spatial_ref_sys`.
- Auth users: 0.
- `public.platform_ownership` records: 0.
- Privileged owner/admin role records: 0.
- Edge Functions: none deployed.
- Voice evidence bucket `egid-voice-evidence`: private; 25 MiB maximum object size; audio MIME types only.

## Current Security Advisor findings — production blockers
The live Supabase Security Advisor reports:
1. ERROR — RLS disabled on `public.spatial_ref_sys`.
2. WARNING — PostGIS extension `postgis` is installed in the exposed `public` schema.
3. WARNING — Three overloads of `public.st_estimatedextent` are SECURITY DEFINER and callable by `anon` and `authenticated`.

Catalog inspection confirms the PostGIS extension and these functions are owned by `supabase_admin`. The connected SQL role is `postgres`, but the extension-owned objects require owner-level handling. Do not attempt unsafe ownership changes, extension drop/recreate, or speculative relocation through ordinary application migrations. Escalate to Supabase Support / the extension owner, then rerun Security Advisor and verify RLS, schema placement, and function ACLs.

Security Advisor remediation references:
- https://supabase.com/docs/guides/database/database-linter?lint=0013_rls_disabled_in_public
- https://supabase.com/docs/guides/database/database-linter?lint=0014_extension_in_public
- https://supabase.com/docs/guides/database/database-linter?lint=0028_anon_security_definer_function_executable
- https://supabase.com/docs/guides/database/database-linter?lint=0029_authenticated_security_definer_function_executable

## Performance and health
- Four foreign keys in `official_replies` / `official_reply_events` have no covering indexes.
- The Advisor lists 46 unused indexes. Since the application currently has no real workload, do not remove these indexes solely on this snapshot; review after representative traffic and query plans.
- Health Advisor returned no findings.

## Required sequence before production
1. Resolve the three PostGIS-related Security Advisor findings with Supabase Support / extension-owner assistance; verify the findings are cleared.
2. Complete owner registration through the intended Auth flow, verify the identity, and grant owner capability through a controlled audited process. Do not seed an assumed identity or put privileged bootstrap credentials in the browser.
3. Deploy and test the official-reply UI/workflow against the existing server-authorized database path.
4. Verify the active-payment uniqueness guard and run booking/payment workflows with test accounts.
5. Implement and approve voice retention/deletion automation before accepting real voice evidence; keep the bucket private.
6. Run two-account positive and negative RLS tests, including storage isolation, plus bilingual exports and iPhone Safari/PWA checks.
7. Review the four missing FK indexes with query plans and production-like workload.
8. Only after all gates pass, make a documented production-readiness decision.

## Scope and change control
- This audit branch contains documentation only; no code or production database changes were made.
- Do not merge this document as a claim of production readiness.
- EGID1 must remain preserved and untouched.
