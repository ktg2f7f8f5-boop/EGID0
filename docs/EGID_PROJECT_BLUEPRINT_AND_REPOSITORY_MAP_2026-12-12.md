# EGID — Project Blueprint, Architecture & Repository Map
**Snapshot:** 12 December 2026  
**Repository:** `ktg2f7f8f5-boop/EGID0`  
**Working branch:** `EGID-UNIFIED-FRAPPE-CORE`  
**Status:** Architecture baseline and delivery map; not a production-readiness declaration.

## 1. Executive architecture

EGID is a controlled industrial-project lifecycle platform, not an open self-service listings marketplace. The industrial property and brokerage journey is the first vertical slice; service delivery, projects, experts, consultations, finance controls, and operations extend the same lifecycle.

The system is divided into five logical planes:

1. **Experience plane** — Arabic/English React + TypeScript + Vite UI; responsive, RTL/LTR, dark/light.
2. **Business plane** — domain workflows for assets, verification, brokerage, projects, service requests, experts, consultations, and payments.
3. **Identity and control plane** — authenticated principals, role/resource permissions, direct human assignment, approvals, audit, and operational oversight.
4. **Data plane** — one authoritative writer per business entity; documented APIs/projections across systems.
5. **Intelligence plane** — internal advisory agents and quality/research workflows; proposals only, with human review before any business change.

## 2. Logical system diagram

```mermaid
flowchart TB
  C["Clients / Investors / Owners / Experts"] --> UI["EGID Web Experience"]
  S["EGID Staff / Managers / Owner"] --> DESK["Frappe Desk / Operations"]
  UI --> AUTH["Supabase Auth + RLS (current React path)"]
  UI --> SB["Supabase business data (current React path)"]
  DESK --> FR["Frappe egid_core app"]
  FR --> FRDB["Frappe site database (not provisioned)"]
  FR --> RT["Private Agent Runtime API"]
  RT --> RDB["Runtime SQLite metadata"]
  SB -. "future migration only; no dual-write" .-> FRDB
  RT --> HR["Human review / direct manager / escalation"]
  HR --> DESK
```

**Critical current-state distinction:** React currently uses Supabase for authentication and most business data. The Frappe app is a separate partial vertical slice and is not yet the authoritative store for the React workflows. The Agent Runtime stores agent/task/lease/review metadata, not canonical customer, property, deal, or financial records.

## 3. Current repository map (verified at this snapshot)

```text
EGID0/
├── App.tsx                         # React application shell, navigation, role-aware screens
├── main.tsx                        # React entry point + render error boundary
├── index.html                      # Vite document entry (also inspect published Pages source separately)
├── styles.css                      # Main responsive UI styles
├── ui-foundation.css               # UI foundation styles
├── UiFoundation.tsx                # Shared UI primitives/foundation
├── data.ts                          # Bilingual labels and demo/catalogue data
├── supabase.ts                      # Browser Supabase client (publishable key only)
├── RequestMessages.tsx              # Request-scoped text messaging / official reply flow
├── VoiceNoteRecorder.tsx            # Optional voice-note capture
├── AdminVoiceInbox.tsx              # Restricted voice review surface
├── frontend/
│   ├── egid-frappe-client.js        # Frappe session/CSRF browser adapter
│   ├── egid-frappe-workflows.js     # Frappe workflow bridge
│   └── egid-gpt-assistant.js        # Assistant UI adapter
├── frappe_app/
│   ├── egid_core/
│   │   ├── api/v1/                 # assets, health, bootstrap, assistant, AI operations
│   │   ├── egid_core/doctype/      # EGID Industrial Asset, EGID Asset Inquiry
│   │   ├── egid_core/page/         # EGID AI Operations Desk page
│   │   ├── hooks.py
│   │   └── install.py
│   └── README.md
├── agent-runtime/
│   ├── src/egid_agents/            # API, registry, worker, supervisor, audit, backup, delegation
│   ├── policies/                   # capability, permission and reporting policies
│   └── tests/                      # runtime unit/security tests
├── supabase/
│   └── migrations/                 # ordered SQL changes; application state must be verified separately
├── tests/
│   ├── *.test.mjs                  # UI, security, route, domain and migration contracts
│   └── integration/                # isolated PostgreSQL/PGlite and Supabase transport tests
├── docs/                           # product, architecture, security, audit, migration and release records
├── public/                         # static assets and standalone preview materials
├── .github/workflows/              # CI, checks, preview/deployment workflows
├── package.json                    # Vite build and Node test scripts
├── vite.config.ts
└── tsconfig.json
```

This is the verified repository organization, not a claim that every target module already exists as an implemented page or backend service.

## 4. Domain module map and intended ownership

| Domain module | Main records / lifecycle | Current implementation boundary |
|---|---|---|
| Identity & organizations | user, profile, organization, membership, role | Supabase Auth + profile/role tables in current React path; Frappe staff identity remains separate |
| Industrial assets | land, factory, warehouse, location, technical/legal evidence | React uses Supabase; Frappe has a limited Industrial Asset DocType/API in parallel prototype |
| Verification & publication | submission, review, evidence, verification, publish/pause | EGID-controlled; public projection must exclude private/internal fields |
| Brokerage | client case, mandate, broker/supervisor assignment, viewing, offer, negotiation, deal, commission | Supabase tables and migrations; new role-assignment migration is branch-only pending staging |
| Projects | project, stages, dependencies, tasks, milestones | React/Supabase slice; detailed lifecycle expansion remains |
| Services & experts | service catalogue, expert profile, vetting, assignment, service request | React/Supabase catalogue and request workflows; broader operational controls remain |
| Consultation & payments | booking, transfer reference, manual review, confirmation | Manual confirmation gate; no payment gateway assumed |
| Documents & voice evidence | metadata, private files, voice note, transcript, retention | voice workflow exists; full document governance and production storage tests remain |
| Communications | request messages, official reply, notifications | approval-gated official reply; human-managed customer communication |
| AI operations | agent registry, task, lease, execution result, human review | separate advisory runtime; no autonomous business writes or client contact |
| Reporting & audit | events, KPIs, exports, review evidence | partial audit/reporting; production tamper-resistance and operational monitoring remain |

## 5. System-of-record and integration rules

- **Supabase (current React path):** customer authentication, profiles/roles, React industrial properties, requests, projects, bookings, payments, expert/service catalogues, brokerage records, dictionaries and related audit records.
- **Frappe (partial independent application):** staff Desk, Frappe roles, current asset/inquiry DocTypes and APIs, plus AI Operations Desk integration. It is not yet the canonical replacement for the React/Supabase domain.
- **Agent Runtime:** agent registry, supervision metadata, tasks, leases, execution evidence and human-review metadata only.
- **Static preview:** synthetic/demo data only; never a source of authoritative business records.

No entity may have two active authoritative writers. Any future Supabase-to-Frappe migration must use an explicit freeze/reconcile/migrate/checksum/switch/rollback plan. No casual dual-write.

## 6. Human and AI governance

- Every active AI agent must have a named direct human manager.
- If no direct manager is assigned, the owner/senior management is the escalation authority; this does not replace direct supervision.
- A backup manager may be assigned; reassignment requires an authorized human and a recorded reason.
- Agents are internal and advisory. They do not contact clients, approve business decisions, publish assets, negotiate or execute financial actions.
- Agent outputs are proposals/evidence and enter a human review queue.
- Agent lifecycle status is not proof of a running worker. Runtime enablement, health, heartbeat, credentials, persistent storage and monitoring are separate gates.

## 7. Delivery sequence

### Phase A — Stabilize the first vertical slice
1. Complete property and brokerage field-by-field inventory.
2. Finalize broker/supervisor assignment and least-privilege resource scope.
3. Test the full lifecycle with synthetic identities: client request → assignment → viewing → offer → negotiation → deal → commission review.
4. Reconcile migrations with the live schema in a separate staging project; do not apply branch-only migrations to the live project.

### Phase B — Frontend and preview correctness
1. Keep the approved visual identity and existing published preview stable.
2. Make the React/Vite build the preview entry only after route and interaction parity is proven.
3. Test every visible action, loading/error/empty state, Arabic/English, dark/light, phone/tablet/desktop and iOS safe areas.
4. Ensure no simulated action reports success as if a server write occurred.

### Phase C — Frappe completion and integration
1. Provision a disposable Frappe bench + MariaDB staging site.
2. Install the custom app and run DocType, role, workflow and API tests.
3. Decide explicitly which system owns each business entity.
4. Connect one vertical slice at a time through versioned APIs; remove parallel write paths before cutover.

### Phase D — AI operations and resilience
1. Complete direct-manager assignments and manager-scoped review.
2. Keep workers disabled until credentials, policies, persistent storage, backup/restore and monitoring pass.
3. Test retries, leases, circuit breakers, dead-letter handling and recovery.
4. Maintain human approval for every material business action.

### Phase E — Release gates
- reproducible dependency lockfile and CI;
- clean Frappe install and end-to-end tests;
- cross-account authorization/RLS tests;
- browser, accessibility, bilingual and responsive QA;
- security review and data-retention review;
- backup restore drill and incident runbook;
- staging acceptance and owner sign-off;
- only then consider production cutover.

## 8. Verified status and open blockers at snapshot

**Verified from branch source / recorded test evidence**
- React 19 + TypeScript + Vite 7 app and strict TypeScript configuration.
- Supabase public client uses URL + publishable key; database RLS is the authorization boundary.
- Frappe custom app source, two primary asset/inquiry DocTypes, APIs and AI Operations Desk page exist.
- Agent Runtime source, policy files and automated tests exist.
- Brokerage assignment migration and isolated PostgreSQL integration tests are committed to this branch.
- The last recorded automated check suite passed 147 tests and the Vite build. Re-run against the current branch head before release.

**Not established / still blocking production**
- No verified live Frappe/MariaDB staging deployment.
- Branch-only brokerage role-assignment migration is not applied to the live Supabase project.
- A real Supabase staging account matrix and complete end-to-end brokerage lifecycle run are still required.
- Current Pages deployment configuration must be checked independently; a successful Jekyll Pages deployment does not prove that the React/Vite build is the published preview.
- Supabase PostGIS Security Advisor findings remain deferred and must be resolved through a supported owner/admin path before GIS/PostGIS production use.
- Production backup/restore, persistent runtime storage, monitoring, rate limiting, full file governance and independent security acceptance remain open.

## 9. Repository protection and release policy

- Work only on `EGID-UNIFIED-FRAPPE-CORE` until Phase A–E gates are satisfied.
- Do not merge to `main` based only on unit tests or a static preview deployment.
- Do not modify `EGID1`.
- Do not apply unverified migrations to the live Supabase project.
- Keep secrets in approved server-side secret stores; never commit them or expose them in `VITE_*` variables.
