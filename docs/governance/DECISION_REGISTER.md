# EGID0 — Decision Register

**Document ID:** EGID0-GOV-DEC-0001  
**Version:** 1.0  
**Created:** 2026-12-04 22:47 (Africa/Cairo, UTC+02:00)  
**Project:** EGID0 — بوابة مصر للتنمية الصناعية  
**Repository scope:** `ktg2f7f8f5-boop/EGID0` only  
**Status:** Initial controlled baseline

## 1. Purpose

This register is the durable source of truth for decisions explicitly agreed by the project owner. Chat history, model memory, agent summaries, and verbal interpretations are not substitutes for this register.

Every approved decision must have a unique ID, an approval date/time (or an explicit "not recorded" value), scope, rationale, constraints, owner, and status. No agent may silently reinterpret, overwrite, or promote a proposal into an approved decision.

## 2. Decision lifecycle

- **PROPOSED** — under discussion; not binding.
- **APPROVED** — explicitly approved by the owner; binding within its stated scope.
- **SUPERSEDED** — replaced by a later approved decision; retain the old record and link the replacement.
- **REVOKED** — explicitly withdrawn by the owner; retain the audit history.

Changes to an approved decision require a new decision ID and a change record. Never erase historical decisions.

## 3. Approved decisions

### EGID0-ADR-0001 — EGID0 is the only active build and test target

- **Status:** APPROVED
- **Approval date:** 2026-12-04
- **Approval time:** Not separately recorded
- **Approver:** Project owner
- **Scope:** All development, review, tests, CI, and agent workflows in this workstream.
- **Decision:** Work and testing are restricted to EGID0. EGID1 is closed, independent, and out of scope.
- **Constraints:** Do not modify EGID1, run tests against it, or use it as a target for automation.
- **Rationale:** Protect project separation and avoid unintended changes.

### EGID0-ADR-0002 — Exactly three user-facing portals

- **Status:** APPROVED
- **Approval date:** 2026-12-04
- **Approval time:** Not separately recorded
- **Approver:** Project owner
- **Scope:** EGID0 product architecture and navigation.
- **Decision:** EGID0 has exactly three portals:
  1. Clients and visitors.
  2. Service providers, suppliers, supervisors, experts, and operational AI agents.
  3. Senior management, finance, legal, accounting, engineering governance, contracts, oversight, and approvals.
- **Constraints:** Do not introduce a fourth or fifth user-facing portal to represent departments. Departments are role-controlled workspaces within the relevant portal.
- **Rationale:** Minimize fragmentation while preserving role separation.

### EGID0-ADR-0003 — AI agents belong to Portal 2, not senior management

- **Status:** APPROVED
- **Approval date:** 2026-12-04
- **Approval time:** 22:47 (Africa/Cairo, UTC+02:00; recorded at confirmation)
- **Approver:** Project owner
- **Scope:** Agent runtime, orchestration, task assignment, monitoring, and portal access.
- **Decision:** AI agents operate in Portal 2 alongside supervisors. They are operational assistants, not members of senior management and not part of Portal 3.
- **Constraints:**
  - Agents do not approve their own work.
  - Agents do not independently authorize payments, legal commitments, contracts, privileged access, production releases, or changes to verified records.
  - Portal 3 defines policy, reviews evidence, monitors agent activity, and retains human approval authority for sensitive actions.
  - Apply least privilege and explicit human authorization at execution boundaries.
- **Rationale:** Separate operational execution from governance and approval.

### EGID0-ADR-0004 — One integrated system, three portals

- **Status:** APPROVED
- **Approval date:** 2026-12-04
- **Approval time:** Not separately recorded
- **Approver:** Project owner
- **Scope:** Application architecture and data integration.
- **Decision:** The three portals are interfaces over one integrated EGID0 system with shared domain services and governed data access, not three disconnected platforms.
- **Constraints:** Enforce server-side authorization, role separation, tenant/data boundaries where applicable, auditability, and controlled service-to-service access. Shared infrastructure does not imply shared unrestricted permissions.
- **Rationale:** Integrate workflows without multiplying platforms or weakening security.

### EGID0-ADR-0005 — Preserve recoverability and security as architectural requirements

- **Status:** APPROVED
- **Approval date:** 2026-12-04
- **Approval time:** Not separately recorded
- **Approver:** Project owner
- **Scope:** EGID0 infrastructure, application, data, and operations.
- **Decision:** Design for secure operation and reproducible recovery/rebuild.
- **Required controls:** Encryption in transit and at rest; managed secrets and keys; MFA for privileged roles; least privilege; server-side authorization; input validation; rate limiting; security/audit logs; encrypted backups; documented restore and rebuild procedures; and periodic restore testing.
- **Constraint:** Do not claim security or recoverability solely because encryption or backups exist; validate controls through tests and operational evidence.
- **Rationale:** Reduce attack impact and avoid dependence on a single machine, account, or undocumented manual process.

### EGID0-ADR-0006 — EGID1 remains untouched

- **Status:** APPROVED
- **Approval date:** 2026-12-04
- **Approval time:** Not separately recorded
- **Approver:** Project owner
- **Scope:** All EGID0-related engineering and automation.
- **Decision:** EGID1 remains closed and independent. All current work is limited to EGID0.
- **Constraint:** No cross-repository writes, test execution, deployment, or automated synchronization involving EGID1.

## 4. Previously established project baseline (date/time not recorded here)

The following project decisions were established in earlier project discussions. Their exact original approval timestamps are not available in this register and must not be fabricated:

- Public project name: **بوابة مصر للتنمية الصناعية**; short name **EGID / EGID0**.
- Primary business focus for the initial launch: industrial real-estate brokerage; launch scope is industrial-only.
- EGID is an integrated industrial project-cycle management platform, not an open self-service listing marketplace.
- Operating model: EGID-administered brokerage and managed workflows.
- Target stack discussed: Next.js, TypeScript, PostgreSQL/PostGIS, Supabase Auth/RLS/Storage/Realtime, and Vercel/GitHub for the current build workflow.
- Existing project architecture baseline: modular monolith with UI/portals, domain engines, shared engines, AI/orchestration, and PostgreSQL/PostGIS/Supabase.
- EGID0 is a new independent project; do not modify EGID1.

These bullets are a historical baseline, not permission to change implementation details without review. Where an older decision conflicts with a newer explicit owner decision, the newer approved decision governs.

## 5. Required record format for every future decision

Create one record per decision using this template:

- **Decision ID:** EGID0-ADR-NNNN
- **Title:**
- **Status:** PROPOSED / APPROVED / SUPERSEDED / REVOKED
- **Proposed at:** YYYY-MM-DD HH:MM TZ
- **Approved at:** YYYY-MM-DD HH:MM TZ, or "Not approved"
- **Approver:**
- **Scope / affected repositories and paths:**
- **Decision:**
- **Rationale:**
- **Alternatives considered:**
- **Constraints / prohibited changes:**
- **Security and data impact:**
- **Dependencies:**
- **Supersedes / superseded by:**
- **Evidence / implementation commit / test run:**

## 6. Operating rules for humans and AI agents

1. Read this register before planning or changing project architecture.
2. Treat only **APPROVED** records as binding decisions.
3. Agents may draft proposals and implementation plans, but may not approve decisions.
4. Agents must cite decision IDs in task plans, pull requests, reviews, and handoff notes.
5. If instructions conflict, stop and report the conflicting decision IDs; do not guess.
6. Record every owner-approved change as a new append-only decision or revision entry.
7. Record exact local time and timezone when approval is explicit and the timestamp is available. If it is unavailable, state that it was not recorded.
8. Link implementation evidence (commit SHA, CI run, tests, deployment) separately from the approval itself. A passing test does not constitute owner approval.
9. Keep EGID1 outside all EGID0 scopes unless the owner explicitly establishes a separate new decision.
10. Do not store credentials, API keys, private tokens, or sensitive personal data in this register.

## 7. Change log

| Version | Date/time (Africa/Cairo) | Change |
|---|---|---|
| 1.0 | 2026-12-04 22:47 | Initial register and current approved architectural decisions |
