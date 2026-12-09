# EGID0 — Migration History Reconciliation Gate

- Date: 2026-12-09 (UTC)
- Repository: `ktg2f7f8f5-boop/EGID0`
- Branch: `audit/initial-baseline`
- Supabase project: `pijmlbzwbwldsqdsgrsx` (catalog/history read-only)
- Baseline audit commit: `0fadc208c5c3fdd425baa16688e03df2fa583d5d`

## Result

The live Supabase migration ledger was re-read. It contains 25 applied versions. The active migration directory on the audit branch was previously inventoried as 9 SQL files. This mismatch means the branch is not a verified replayable representation of the live database.

No migration was applied, repaired, deleted, marked as applied, or otherwise changed in Supabase. No production schema, policy, role, storage, secret, or data mutation was performed.

## Live migration ledger (read-only snapshot)

| Version | Name |
|---|---|
| 20261203104715 | egid0_core_foundation_v1 |
| 20261203104740 | egid0_bilingual_catalog_and_demo_seed_v1 |
| 20261203104753 | egid0_auth_bootstrap_and_function_hardening_v1 |
| 20261203104833 | egid0_rls_policy_hardening_v1 |
| 20261203105116 | egid0_foreign_key_performance_indexes_v1 |
| 20261203105217 | egid0_rls_auth_uid_initplan_optimization_v1 |
| 20261203105233 | egid0_restrict_postgis_estimatedextent_rpc_v1 |
| 20261203105308 | egid0_admin_rls_policy_command_split_v1 |
| 20261203105337 | egid0_break_project_rls_recursion_v1 |
| 20261203105436 | egid0_bilingual_documents_and_ui_translations_v1 |
| 20261203105643 | egid0_platform_defaults_dictionary_and_ui_catalog_v1 |
| 20261203105716 | egid0_authenticated_admin_capability_check_v1 |
| 20261203194222 | payment_submission_hardening |
| 20261203202008 | industrial_property_license_tracking |
| 20261203203610 | egid0_official_replies_and_active_payment_guard_v1 |
| 20261203204114 | egid0_consolidate_message_insert_policy_v1 |
| 20261203210223 | egid0_revoke_client_postgis_catalog_and_rpc_access_v1 |
| 20261203214102 | egid0_official_reply_approval_gate_v2 |
| 20261203214208 | egid0_request_realtime_publication_v1 |
| 20261203214209 | egid0_official_reply_rpc_invoker_hardening_v1 |
| 20261206224202 | revoke_public_postgis_estimatedextent_rpc_access_v1 |
| 20261207004035 | egid0_restrict_estimatedextent_rpc_execution_v2 |
| 20261207005042 | index_official_reply_foreign_keys |
| 20261207005554 | egid0_revoke_public_estimatedextent_execution |
| 20261209162046 | add_google_maps_links |

## Safe reconciliation procedure

1. Freeze migration authoring/deployment until the canonical source of truth is agreed.
2. Obtain the complete historical SQL for every ledger entry from the authoritative repository or deployment archive. A migration name/version ledger alone is not enough to reconstruct schema history.
3. Compare each historical SQL file with the active branch files by version, checksum/content, dependencies, and actual schema effect. Record missing, renamed, duplicated, and edited-after-apply migrations.
4. Create a disposable Supabase project or isolated PostgreSQL environment with the required extensions and Supabase roles. Do not use the production project for replay tests.
5. Replay the reconciled historical chain from an empty database; then compare the resulting schema, grants, RLS policies, triggers, indexes, functions, and storage policies against a read-only production catalog snapshot.
6. Apply the two staged security migrations only in that disposable environment. Test positive and negative cases using anon, authenticated client, platform admin, and service role identities:
   - official reply: only workflow RPCs can write; unauthorized caller denied; invalid transitions rejected; events are recorded;
   - booking: confirmation denied without a verified payment; confirmation succeeds with a matching verified payment; a concurrent payment-status change cannot bypass the guard.
7. Capture exact SQL/test commands, outputs, and schema diffs. Obtain explicit owner review before any production rollout.

## Current blockers

- No disposable database/project is provisioned or identified in the current task context.
- The live ledger does not provide the missing historical migration SQL bodies.
- Repository instructions in `AGENTS.md` explicitly require Supabase to remain read-only and prohibit production migration application.
- The booking guard migration and its tests have not yet been verified by CI at the recorded audit head.

## Decision

**Do not attempt production reconciliation by editing migration history or applying the staged migrations.** First supply/provision an isolated database and the authoritative historical migration files. This report records the exact live ledger snapshot and a bounded validation plan; it does not claim that migration replay or role tests have passed.
