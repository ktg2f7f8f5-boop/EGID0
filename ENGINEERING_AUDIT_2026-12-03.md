# EGID0 Engineering Audit — 2026-12-03

## Scope and baseline

- Repository: `ktg2f7f8f5-boop/EGID0`
- Reviewed branch: `main`
- Reviewed baseline commit: `62360ef0c44dd9f40ab7fb2ac0dd95798a71c334`
- EGID1 is explicitly out of scope and must remain unchanged.
- This is a repository and configuration audit, not a penetration-test certificate.

## Verified repository state

- React 19, TypeScript 5.9, Vite 7, and Supabase JS 2 are the current application stack.
- `npm test` and `npm run build` are the CI validation commands.
- Main CI run 123 for the baseline commit completed successfully.
- GitHub Pages deployment run 123 completed successfully.
- The current main branch contains the request messaging UI integration, including inbound text messages and a separate official-reply workflow.
- The official-reply migration is present in GitHub but was not yet applied to the live Supabase project according to the latest read-only database inventory recorded in the open engineering review.
- The separate regression-test PR for official-reply RPC authorization has a successful latest CI run; it remains a separate review item until merged.

## Confirmed remaining blockers

### 1. Supabase owner-controlled PostGIS findings — production blocker

The latest Security Advisor inventory reports:

- RLS disabled on `public.spatial_ref_sys`.
- Three `public.ST_EstimatedExtent` SECURITY DEFINER overloads executable by `anon` and `authenticated`.
- PostGIS installed in the exposed `public` schema.

The connected database role does not own these extension objects. Do not attempt ownership bypass, destructive extension changes, or improvised relocation. Supabase Support / the extension owner must remediate, then provide fresh ACL, RLS, and Security Advisor evidence.

### 2. Database migration deployment

- The official-reply approval-gate migration exists in the repository.
- It must not be described as live until the migration history and catalog are rechecked after an authorized deployment.
- Keep the release blocked until the deployed schema, grants, RLS policies, and RPC behavior are verified against the migration.

### 3. Owner bootstrap and real-account testing

- No verified platform-owner account is recorded in the latest readiness inventory.
- Do not seed a privileged account or add a browser-side bootstrap secret.
- Complete owner registration and a controlled role-grant process.
- Create two isolated test accounts and verify positive and negative RLS behavior before real data is enabled.

### 4. Voice and restricted media

- The voice evidence bucket is private and limited to approved audio MIME types.
- General customer image, video, and file uploads remain disabled.
- Speech-to-text is not yet an automated, approved integration.
- Retention/deletion automation and access audit verification remain release gates.
- Do not enable a third-party transcription provider until the privacy notice, provider, and server-side secret handling are approved.

### 5. End-to-end and operational verification

Still required:

- Two-account cross-user and cross-request authorization tests.
- Official reply draft/review/approval/send tests against the deployed database.
- Booking/payment verification, including duplicate active-transfer protection.
- Audio upload/read/delete and retention tests.
- Arabic RTL / English LTR and bilingual print/export QA on iPhone and desktop.
- Backup restoration, dependency/security scans, and independent penetration testing.

## Repository hygiene and configuration notes

- Keep real credentials out of Git. The Supabase publishable key and project URL are public client configuration; service-role keys and other privileged secrets must never be placed in `VITE_*` variables or committed files.
- Keep `.env` ignored and maintain only non-secret placeholders in `.env.example`.
- Keep synthetic demo records separate from production data.
- Keep GitHub Pages as a preview/development surface only; production hosting, domain, secrets, backups, and monitoring remain independently managed.
- Do not treat a green TypeScript/build pipeline as evidence that database authorization or authenticated end-to-end workflows are correct.

## Release decision

**EGID0 remains test-stage / not production-ready.** The green CI and Pages checks validate the frontend build and current automated contract suite only. They do not clear the PostGIS owner-level findings, apply pending database migrations, establish a platform owner, or replace authenticated end-to-end and independent security testing.

## Next execution order

1. Close the PostGIS owner-level findings with Supabase Support and verify the resulting catalog and Advisor state.
2. Review and deploy the pending official-reply migration through the authorized database workflow.
3. Complete owner bootstrap and two-account RLS tests.
4. Complete voice retention, audit, and transcription approval controls.
5. Run the full bilingual, booking/payment, and iPhone QA matrix.
6. Perform backup-restore and independent penetration testing before a production decision.
