# EGID0 Engineering Audit — 2026-12-03

## Scope and verified baseline

- Repository: `ktg2f7f8f5-boop/EGID0`.
- Main baseline inspected: `93ced4def9440a964c004b941de02506c27625e9`.
- Live Supabase project: EGID0, `pijmlbzwbwldsqdsgrsx`, status `ACTIVE_HEALTHY`.
- EGID0 is independent of EGID1. EGID1 was not modified.
- This is a repository/configuration review, not a penetration-test certificate or production security certification.

## Repository, CI, and preview

- Stack: React 19, TypeScript 5.9, Vite 7, Supabase JS 2.
- PR #6 (official-reply RPC security regression coverage) is merged to main at `65e3779dea53762b1247a1a7b28684edba9f01ff`.
- Main CI run `47211082162` (run 150) completed successfully; contract tests and TypeScript/production build passed.
- GitHub Pages preview run `47211082169` completed successfully, including Vite build, artifact upload, and deployment.
- Review-branch CI run `47214223610` (run 174) passed all 18 Node contract tests, TypeScript checks, Vite production build, and artifact upload. Pages PR-validation run `47214223650` (run 7) also passed its Vite build and Pages-artifact upload; its deploy job was correctly skipped for a pull request.
- The latest CI logs show no Node.js 20 deprecation warning after the Node 24 action upgrades.
- These results validate static contract tests, compilation, and preview artifact creation only. They do not prove browser-level or authenticated cross-account correctness.
- The repository has no `package-lock.json`; CI uses `npm install`, not `npm ci`.
- CI uses Node 24-compatible actions: `actions/checkout@v7.0.1`, `actions/setup-node@v7.2.0`, and `actions/upload-artifact@v7.0.2`. The Pages workflow uses `configure-pages@v6.0.0`, `upload-pages-artifact@v5.0.0`, and `deploy-pages@v5.0.1`.
- PR #10 is the current draft review for migration-source reconciliation and security-contract updates; it is not merged.

## Live Supabase migration history

A fresh read-only call to the live Supabase migration API returned **20 applied migrations**:

| Version | Migration name |
|---|---|
| `20261203104715` | `egid0_core_foundation_v1` |
| `20261203104740` | `egid0_bilingual_catalog_and_demo_seed_v1` |
| `20261203104753` | `egid0_auth_bootstrap_and_function_hardening_v1` |
| `20261203104833` | `egid0_rls_policy_hardening_v1` |
| `20261203105116` | `egid0_foreign_key_performance_indexes_v1` |
| `20261203105217` | `egid0_rls_auth_uid_initplan_optimization_v1` |
| `20261203105233` | `egid0_restrict_postgis_estimatedextent_rpc_v1` |
| `20261203105308` | `egid0_admin_rls_policy_command_split_v1` |
| `20261203105337` | `egid0_break_project_rls_recursion_v1` |
| `20261203105436` | `egid0_bilingual_documents_and_ui_translations_v1` |
| `20261203105643` | `egid0_platform_defaults_dictionary_and_ui_catalog_v1` |
| `20261203105716` | `egid0_authenticated_admin_capability_check_v1` |
| `20261203194222` | `payment_submission_hardening` |
| `20261203202008` | `industrial_property_license_tracking` |
| `20261203203610` | `egid0_official_replies_and_active_payment_guard_v1` |
| `20261203204114` | `egid0_consolidate_message_insert_policy_v1` |
| `20261203210223` | `egid0_revoke_client_postgis_catalog_and_rpc_access_v1` |
| `20261203214102` | `egid0_official_reply_approval_gate_v2` |
| `20261203214208` | `egid0_request_realtime_publication_v1` |
| `20261203214209` | `egid0_official_reply_rpc_invoker_hardening_v1` |

## Live database controls independently checked

Read-only SQL/catalog checks confirmed:

- `public.messages` has a single authenticated INSERT policy named `messages_client_create`; its check requires `sender_user_id = auth.uid()` and the linked request's `requester_user_id = auth.uid()`. There is no admin INSERT alternative in the live policy catalog.
- Official replies are separate in `public.official_replies`; admin insert/update and event insert policies are gated by `private.is_platform_admin()`. Client reads are restricted to replies with `status = 'sent'` on the client's own request.
- The partial unique index `payments_one_active_booking_transfer` exists on non-null `booking_id` for `submitted` and `under_review` payments.
- `egid-voice-evidence` is private, limited to 25 MiB, and accepts only the configured audio MIME types. Storage policies scope upload/read to the user's own UID folder or authorized admins; delete is admin-only.
- Public application tables inspected have RLS enabled except the PostGIS-managed `public.spatial_ref_sys`.
- Counts at inspection: 0 Auth users, 0 platform ownership rows, 0 user-role rows, 0 bookings, 0 payments, 0 voice records, 0 official replies, and 5 audit log rows.
- No Supabase Edge Functions are deployed. Voice transcription remains manual; retention automation is not present.

## Performance and health checks

The full Supabase issue scan completed for security, performance, and health:

- Four unindexed foreign keys were reported on `official_replies.author_user_id`, `official_replies.reviewer_user_id`, `official_replies.approver_user_id`, and `official_reply_events.actor_user_id`.
- A migration is prepared at `20261203234000_egid0_official_reply_fk_indexes_v1.sql`; nullable reviewer/approver references use partial indexes.
- Supabase also reports 46 unused indexes. The project has almost no operational workload (zero Auth users/bookings/payments/voice records), so these are not safe candidates for deletion yet. Do not drop them until query workload and intended future access paths are measured.
- The health category returned no current findings in this scan.

## Migration source reconciliation — repository blocker

The live migration history and repository file names had drifted. The review branch corrects the recent timestamp mismatches:

- `20261203202008_industrial_property_license_tracking.sql`
- `20261203203610_egid0_official_replies_and_active_payment_guard_v1.sql`
- `20261203204114_egid0_consolidate_message_insert_policy_v1.sql`

The incorrectly timestamped repository copies were removed. In particular, the old repository copy of the consolidation migration included an admin alternative for inserting into `public.messages`; that SQL was **not** the live final policy. The live catalog confirms the effective policy is client-owner-only. The later official-reply migration also establishes the owner-only client message policy.

**Important:** the live history includes `20261203210223_egid0_revoke_client_postgis_catalog_and_rpc_access_v1`, but its source SQL is not present in the current repository. The original first 12 migrations also are not represented as individual timestamped SQL files under `supabase/migrations/`. Therefore the current migration folder is not yet a complete, reproducible migration source of truth. Do not run a fresh database deployment or blindly apply all repository migrations. First export and reconcile the authoritative schema and obtain/restore the missing migration sources.

No live database migration was applied during this audit. All Supabase checks were read-only.

## Newly identified official-reply write-path gap

The live database confirms all eight official-reply RPCs are SECURITY INVOKER with `search_path = pg_catalog`. However, the authenticated role also has table-level INSERT, SELECT, and UPDATE on `public.official_replies`, and the RLS UPDATE policy permits any platform admin to update any reply row. There are no triggers on this table in the current live database.

Consequently, an authorized admin could bypass the RPC transition checks by updating status/approver columns directly through the Data API. The insert policy also needs a database-level guarantee that a new reply starts as a draft with no review/approval/send metadata. This is a confirmed control gap; the absence of Auth users currently limits exposure but does not make the design safe.

A guard migration is prepared in the review branch:
- `20261203233000_egid0_official_reply_transition_guard_v1.sql`
- A SECURITY INVOKER trigger validates every insert/update, enforces author/reviewer/approver separation, locks identity fields, and rejects invalid state transitions.
- A deferred event trigger ensures row changes have a matching event; event RLS checks the actor against the resulting state, and a partial unique index prevents duplicate transition events.
- The transition-guard and foreign-key-index migration DDLs were accepted together inside an explicit `BEGIN … ROLLBACK` transaction against the current EGID0 schema; a follow-up catalog query confirmed zero persistent test triggers, functions, or indexes. The migration is **not applied to live Supabase**. This validates DDL compatibility, not authenticated transition behavior; isolated multi-account SQL/RLS tests are still required before application.

Until this migration is tested and applied, do not treat the official-reply workflow as fully protected or enable operational admin use of that workflow.

## Remaining critical and warning findings

### 1. PostGIS owner-controlled findings — production blocker

The current Supabase Security Advisor reports:
- **Critical:** RLS disabled on `public.spatial_ref_sys`.
- **Warning:** three `public.st_estimatedextent` SECURITY DEFINER overloads executable by `anon` and `authenticated`.
- **Warning:** PostGIS remains installed in the exposed `public` schema.

The table/functions are owned by `supabase_admin`; the connected database role cannot safely change owner-controlled extension settings. Do not attempt ownership bypass, destructive extension changes, or improvised relocation. Obtain supported Supabase owner/Support remediation, preserve spatial lookups, then rerun ACL, RLS, dependency, and Security Advisor checks.

Do not run `ALTER TABLE public.spatial_ref_sys ENABLE ROW LEVEL SECURITY` by itself. RLS without a reviewed read policy can break legitimate spatial-reference lookups.

### 2. Owner bootstrap and runtime authorization

- No verified platform-owner account exists.
- Do not seed a privileged account or add a browser-side bootstrap secret.
- Register and verify the intended owner, then grant the role through a controlled owner-level process.
- Test separate client, author, reviewer, approver, unrelated-user, and administrator identities in an isolated EGID0 environment.

### 3. Voice and restricted media

- Audio upload is an explicit-consent, private-storage exception; general customer image/video/file uploads remain out of scope.
- Transcription is manual and requires admin review; no external speech-to-text provider or Edge Function is deployed.
- Retention/deletion automation, access-event auditing, orphan cleanup, and signed URL expiry tests remain release gates.
- Do not enable a third-party transcription provider until the provider, Egyptian privacy/legal notice, retention, and server-side secret handling are approved.

### 4. Reproducibility and end-to-end verification

Still required:
- Restore the missing migration sources and produce a reviewed schema baseline.
- Generate and commit a dependency lockfile, then use `npm ci`.
- Cross-user/cross-request RLS tests with distinct Auth identities.
- Official-reply draft/review/approval/send runtime tests.
- Booking/payment verification and duplicate-active-transfer negative tests.
- Audio upload/read/delete, signed URL expiry, retention, and access-audit tests.
- Arabic RTL / English LTR and bilingual print/export QA on iPhone and desktop.
- Backup restoration, dependency/security scans, and independent penetration testing.

## Configuration and file organization

- `.env.example` contains browser-public Supabase URL/publishable-key configuration only; no service-role key belongs in the browser.
- `.env` and local environment files are ignored by Git.
- Demo records must remain synthetic and separate from production listings/business records.
- GitHub Pages is a preview surface only; production hosting, domain, secrets, backups, and monitoring remain independently managed.
- `docs/ENGINEERING_AUDIT_2026-12-03.md` is the canonical current audit. Root-level readiness/security/database inventory files are retained as historical snapshots or pointers.

## Release decision

**EGID0 remains test-stage and is not production-ready.** The live inbound-message policy and active-payment guard were verified as expected, and main CI/Pages passed. The official-reply RPCs are hardened, but direct table UPDATE remains a bypass until the pending state-machine trigger migration is tested and applied. PostGIS findings, owner bootstrap, authenticated multi-account tests, voice retention, migration-source completeness, lockfile reproducibility, bilingual export QA, backup/restore, and independent security testing remain open.

## Next execution order

1. Complete the migration source ledger and obtain a canonical schema/migration export.
2. Test and apply the official-reply state-machine/event-integrity and FK-index migrations in a controlled EGID0 environment.
3. Resolve PostGIS findings through the supported Supabase owner/Support path.
4. Complete verified owner bootstrap and isolated multi-account authorization tests.
5. Implement/test voice retention, deletion, access auditing, and approved transcription.
6. Add the dependency lockfile and use `npm ci`.
7. Complete booking/payment, bilingual export, iPhone/desktop, and backup-restore QA.
8. Perform an independent penetration test before any production decision.
