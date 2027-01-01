# EGID0 documentation index

Use this index as the entry point for current Frappe architecture, implementation decisions, operating status and release evidence.

## Current authority and layout

- [Project register](PROJECT_REGISTER.md) — what exists, which test proves it, and what is left; every requirement is in [`requirements.json`](requirements.json).
- [Operations runbook](OPERATIONS_RUNBOOK.md) — server needs, release, going back, backup, monitoring and the launch checklist.
- [What needs somebody outside](EXTERNAL_DEPENDENCIES.md) — independent restore, R5, R6, R7 and WhatsApp: what each needs, and whose step is next.
- [Frappe runtime lock](frappe-runtime-lock.md) — pinned framework, ERPNext and CRM references used by all disposable setup workflows.

- [Repository layout and naming standard](repository-layout.md) — authoritative ownership of paths, file types, naming conventions, deployment boundaries and safe path-change procedure.
- [README](../README.md) — active stack, repository layout, setup and security boundaries.
- [Repository agent instructions](../AGENTS.md) — branch, architecture, security and execution rules.
- [Frappe application guide](../frappe_app/README.md) — application scope, implementation status and release gates.
- [Day-one operations, Arabic](EGID_DAY_ONE_OPERATIONS_AR.md) — brokerage steps, editable content and reminders for staff.
- [Frappe testing guide](../frappe_app/TESTING.md) — disposable Frappe v16 + MariaDB validation.
- [Frappe v16 completion master plan and AI review gates](EGID_FRAPPE_COMPLETION_MASTER_PLAN_AND_AI_REVIEW_GATES_2026-12-12.md).
- [Current readiness](CURRENT_READINESS_2026-12-12.md) — dated Frappe readiness snapshot; verify against the current commit before relying on it.
- [Canonical branch and source reconciliation](EGID_CANONICAL_BRANCH_AND_SOURCE_RECONCILIATION_2026-12-14.md) — branch inventory, source dispositions and Frappe-native completion queue.

## Product and domain references

- [Project charter](../PROJECT_CHARTER.md) — purpose, scope, sectors and operating principles.
- [Domain requirements](../DOMAIN_REQUIREMENTS.md) — business domains and lifecycle requirements.
- [Modules](../MODULES.md) — EGID module map.
- [EGID master product and operating specification](EGID0_MASTER_PRODUCT_AND_OPERATING_SPEC_AR.md).
- [Industrial maps and coordinate review](EGID_INDUSTRIAL_MAP_AND_COORDINATE_REVIEW_2026-12-12.md) — coordinate provenance, map behavior and GIS rollout boundary.
- [Central project module](EGID_CENTRAL_PROJECT_MODULE_2026-12-12.md) — lifecycle record, linked domain records, milestones and accountability matrix.
- [Customer guide and navigation](EGID_CUSTOMER_GUIDE_AND_NAVIGATION_2026-12-13.md).
- [Brokerage ERPNext invoice integration contract](EGID_BROKERAGE_ERPNext_INVOICE_INTEGRATION_CONTRACT_2026-12-12.md).
- [Role, platform and agent separation](ROLE_PLATFORM_AGENT_SEPARATION.md) — human roles, machine identities and least-privilege boundaries.

## Architecture, security and operations

- [Frappe v16 reverse engineering and EGID domain design](FRAPPE_V16_REVERSE_ENGINEERING_AND_EGID_DOMAIN_DESIGN_2026-12-12.md).
- [Frappe capability inventory and adoption matrix](FRAPPE_V16_CAPABILITY_INVENTORY_AND_ADOPTION_MATRIX.md).
- [Unified core architecture](EGID_UNIFIED_CORE_ARCHITECTURE.md).
- [AI agent architecture](AI_AGENT_ARCHITECTURE.md).
- [AI agent quality gates](AI_AGENT_EVALUATION_AND_QUALITY_GATES.md).
- [AI operations center MVP](EGID_AI_OPERATIONS_CENTER_MVP_2026-12-12.md).
- [Security baseline](../SECURITY_BASELINE.md) — required privacy, security, AI and release controls.
- [Security evidence map](security/SECURITY_EVIDENCE_MAP.md) — each control with its code and test; draft for the reviewer.
- [The switch of the agents](security/AGENT_RUNTIME.md) — what stops when it is off, and who decides on the work of an agent.
- [Authorization matrix](security/AUTHORIZATION_MATRIX.md) — what each role may do on each record, checked against the code by a test.
- [Master data ownership](MASTER_DATA_OWNERSHIP.md) — which system owns each record; draft for the owner.
- [Acceptance register](EGID_ACCEPTANCE_REGISTER.md) — each part with the highest state that has evidence, what is off, and open risks.
- [Backup and disaster recovery plan](EGID_BACKUP_AND_DISASTER_RECOVERY_PLAN_2026-12-12.md).
- [Runtime backup/restore drill runbook](EGID_RUNTIME_BACKUP_RESTORE_DRILL_RUNBOOK_2026-12-12.md).

## Historical records

The 2026-12-03 React/Vite/Supabase implementation, database/security audits, password-policy report and Supabase/PostGIS remediation notes are preserved in the separate private archive repository. They are not active Frappe documentation, configuration, dependencies or runtime instructions. Do not use those historical records to direct current Frappe operations.

## Maintenance rules

- Keep one canonical current engineering audit and date historical snapshots.
- New documentation uses lowercase `kebab-case.md`; retain established names until inbound links are traced.
- Do not duplicate documentation names with case-only differences; this breaks checkouts on case-insensitive filesystems.
- Record migration versions exactly as used by the active Frappe app.
- Separate verified implementation, pending work and production release blockers.
- Do not treat historical database findings as instructions to mutate the current Frappe/MariaDB system.
