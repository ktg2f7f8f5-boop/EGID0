# EGID0 remote database inventory

Inspection date: 2026-12-03
Project: EGID0 (eu-central-1), status ACTIVE_HEALTHY

Remote migration history contains these 12 entries:
- egid0_core_foundation_v1
- egid0_bilingual_catalog_and_demo_seed_v1
- egid0_auth_bootstrap_and_function_hardening_v1
- egid0_rls_policy_hardening_v1
- egid0_foreign_key_performance_indexes_v1
- egid0_rls_auth_uid_initplan_optimization_v1
- egid0_restrict_postgis_estimatedextent_rpc_v1
- egid0_admin_rls_policy_command_split_v1
- egid0_break_project_rls_recursion_v1
- egid0_bilingual_documents_and_ui_translations_v1
- egid0_platform_defaults_dictionary_and_ui_catalog_v1
- egid0_authenticated_admin_capability_check_v1

Do not reapply these migrations from this package. The authoritative schema is currently the remote EGID0 database. The repository should next receive a version-controlled baseline/snapshot after a controlled schema export and review.

## Live re-inventory — 2026-12-06

Read-only verification of the active EGID0 Supabase project found:
- PostgreSQL 17.12, PostGIS 3.3.7, project status ACTIVE_HEALTHY.
- 34 tables in public; 33 have RLS enabled. public.spatial_ref_sys is the sole exception.
- 20 remote migration-history entries are recorded (listed below).
- The repository currently contains only 7 files under supabase/migrations/. The remaining 13 remote migration-history entries are not represented as files in that directory. The root-level 001_initial_schema.sql and demo_seed.sql are not substitutes for those missing migration files.
- Do not run the repository's partial migration directory against the existing remote project as if it were a complete migration history. First perform a controlled schema export, reconcile migration versions and SQL, and review the resulting baseline.

### Current remote migration history (20 entries)
- 20261203104715 — egid0_core_foundation_v1
- 20261203104740 — egid0_bilingual_catalog_and_demo_seed_v1
- 20261203104753 — egid0_auth_bootstrap_and_function_hardening_v1
- 20261203104833 — egid0_rls_policy_hardening_v1
- 20261203105116 — egid0_foreign_key_performance_indexes_v1
- 20261203105217 — egid0_rls_auth_uid_initplan_optimization_v1
- 20261203105233 — egid0_restrict_postgis_estimatedextent_rpc_v1
- 20261203105308 — egid0_admin_rls_policy_command_split_v1
- 20261203105337 — egid0_break_project_rls_recursion_v1
- 20261203105436 — egid0_bilingual_documents_and_ui_translations_v1
- 20261203105643 — egid0_platform_defaults_dictionary_and_ui_catalog_v1
- 20261203105716 — egid0_authenticated_admin_capability_check_v1
- 20261203194222 — payment_submission_hardening
- 20261203202008 — industrial_property_license_tracking
- 20261203203610 — egid0_official_replies_and_active_payment_guard_v1
- 20261203204114 — egid0_consolidate_message_insert_policy_v1
- 20261203210223 — egid0_revoke_client_postgis_catalog_and_rpc_access_v1
- 20261203214102 — egid0_official_reply_approval_gate_v2
- 20261203214208 — egid0_request_realtime_publication_v1
- 20261203214209 — egid0_official_reply_rpc_invoker_hardening_v1

### Current seed/data counts
- 3 industrial properties; 2 projects; 2 investment opportunities.
- 6 service catalog entries; 22 dictionary terms; 42 translation entries.
- 5 audit-log rows.
- 0 Auth users, 0 profiles, 0 user roles, and 0 platform ownership records.

### Operational rule
The live Supabase project is the current runtime database, but its migration history is not yet fully reproducible from the repository. No production schema changes should be applied until the missing migration history and PostGIS security findings are reconciled.
