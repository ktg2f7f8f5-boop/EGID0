# EGID0 — Structure Reorganization v2

**Status:** staged architecture and migration plan  
**Scope:** EGID0 only. EGID1 is excluded.  
**Baseline:** current `main` branch, React 19 + TypeScript + Vite 7 + Supabase  
**Migration rule:** preserve behavior and database history; no bulk moves or schema changes in this phase.

## 1. Executive decision

EGID0 remains a **modular monolith**. The current Vite application is not to be replaced with Next.js or split into microservices as a cosmetic exercise. The existing application shell and Supabase integration are the operational baseline. Reorganization will be incremental, test-gated, and reversible.

The current root-level React files and the large `App.tsx` are a transitional layout. The target structure below is a destination, not a claim that the folders or modules have already been implemented.

## 2. Current implementation boundary

| Concern | Current state | Structural decision |
|---|---|---|
| Web client | React 19 + TypeScript + Vite 7 | Keep for the current pilot |
| Authentication/data | Supabase JS client in browser | Keep public/publishable key only in browser |
| Authorization | Supabase RLS and database grants | Database remains the enforcement boundary |
| Application shell | Root-level `App.tsx` | Extract gradually after baseline tests |
| Feature UI | Several root-level components | Move by business capability, preserving imports/contracts |
| Styling | Root-level stylesheet | Split only when component boundaries stabilize |
| Database | Existing Supabase migrations | Never replay or rename applied migrations |
| AI orchestration | Architecture documented; not deployed | Separate control plane; mock-first; no customer-facing authority |
| Hosting | GitHub Pages preview workflow exists | Preview only; not production certification |

## 3. Target repository layout

```text
EGID0/
├── src/
│   ├── app/
│   │   ├── App.tsx                 # composition root, not business logic
│   │   ├── navigation/             # route/section registry and history
│   │   └── providers/              # locale, auth/session, notifications
│   ├── features/
│   │   ├── industrial-properties/  # inventory, qualification, matching
│   │   ├── brokerage/              # client cases, negotiation, deal stages
│   │   ├── service-requests/       # requests, messages, official replies
│   │   ├── projects/               # unified project lifecycle
│   │   ├── services/               # service catalogue and responsibility
│   │   ├── experts/                # applications, review, publication
│   │   ├── consultations/          # bookings and payment verification
│   │   ├── dictionary/             # bilingual terminology
│   │   └── administration/         # owner/admin work queues and controls
│   ├── domain/
│   │   ├── entities/               # stable business types
│   │   ├── policies/               # pure, testable business rules
│   │   └── workflows/              # lifecycle/state transition definitions
│   ├── shared/
│   │   ├── ui/                     # reusable accessible components
│   │   ├── forms/
│   │   ├── tables/
│   │   └── feedback/
│   ├── infrastructure/
│   │   ├── supabase/               # browser client and typed adapters
│   │   ├── repositories/           # feature-facing data access
│   │   └── observability/          # safe diagnostics; no secrets
│   ├── i18n/
│   │   ├── dictionaries/
│   │   └── direction/
│   ├── styles/
│   └── main.tsx
├── supabase/
│   ├── migrations/                 # immutable ordered migration history
│   ├── tests/                      # database policy/contract tests
│   └── config.toml
├── tests/
│   ├── unit/
│   ├── integration/
│   ├── security/
│   └── fixtures/                   # synthetic data only
├── scripts/                        # deterministic local/CI checks
├── docs/
│   ├── architecture/
│   ├── security/
│   ├── operations/
│   └── decisions/
├── .github/workflows/
└── public/
```

## 4. Dependency direction

Allowed dependency flow:

```text
app -> features -> domain
features -> shared
features -> infrastructure adapters
infrastructure -> Supabase SDK / external SDKs
domain -> no UI, network, database, or provider SDK
```

Rules:
- Domain policies are pure TypeScript wherever practical.
- Feature modules own their screens, hooks, validation, and use cases.
- Cross-feature calls go through explicit contracts; do not import another feature's internal component or query implementation.
- Supabase query details stay behind feature-owned repositories/adapters rather than spreading through UI components.
- The app shell composes features and owns navigation/session providers; it does not own industrial business rules.
- No browser component receives service-role keys, database passwords, provider API keys, or privileged credentials.

## 5. Business capability boundaries

| Capability | Owns | Must not own |
|---|---|---|
| Industrial properties | Asset attributes, verification evidence, publication gate | Client negotiations and payment settlement |
| Brokerage | Buyer/seller requirements, matching, qualification, deal stages | Direct mutation of property verification evidence |
| Service requests | Request intake, client thread, approved official response | Arbitrary admin privilege decisions |
| Projects | Unified project identity, phases, dependencies, deliverables | Reimplementing each service's internal workflow |
| Services | Catalog, availability, responsibility assignment | Client-specific project records |
| Experts | Applications, review status, public profile visibility | Owner bootstrap |
| Consultations | Booking lifecycle and payment verification | Marking bank transfers verified without review |
| Administration | Work queues and controlled management actions | Bypassing database RLS |
| AI audit office | Read-only analysis, evidence and recommendations | Customer replies, code writes, merge, deploy, production DB access |

## 6. Safe extraction sequence

### Phase 0 — establish a reproducible baseline
- Run the existing `npm test` and `npm run build` on a clean checkout.
- Record the exact commit SHA, test output, and known failures.
- Generate and review a lockfile before switching CI from `npm install` to `npm ci`.
- Inventory all root-level source files, tests, migrations, and environment variable names.
- Do not use real customer, payment, voice, or property-owner data in fixtures.

### Phase 1 — extract shared foundations
- Create `src/shared`, `src/i18n`, `src/infrastructure/supabase`, and `src/domain`.
- Move only small, stable utilities first; retain temporary re-export shims at old paths.
- Add import-boundary checks and tests before moving feature screens.
- Preserve Arabic/English behavior, RTL/LTR direction, browser back navigation, and mobile layout.

### Phase 2 — extract one feature at a time
Recommended order:
1. Dictionary and static catalogs.
2. Expert profile and approval workflow.
3. Consultation booking and payment-reference review.
4. Service requests and official-reply approval.
5. Industrial property inventory and verification.
6. Brokerage qualification and matching.
7. Projects and owner administration.

For each feature: move, update imports, run unit/contract tests, run typecheck/build, manually inspect Arabic and English, then merge only after owner review.

### Phase 3 — isolate data access
- Move Supabase calls out of presentation components into typed, feature-owned repositories.
- Keep all user-scoped filters as defense in depth; RLS remains authoritative.
- Use explicit result/error types and prevent silent empty-state behavior from masking authorization failures.
- Add integration tests with distinct synthetic client, author, reviewer, approver, and unrelated-user identities in an isolated Supabase project.

### Phase 4 — operational hardening
- Add dependency lockfile and deterministic CI.
- Add database policy tests, secret scanning, dependency review, and accessibility checks.
- Validate private voice storage, signed URL expiry, retention and orphan cleanup.
- Recheck PostGIS/Supabase Security Advisor findings through the authorized database owner path.
- Treat successful frontend CI as a build result only, not proof of production security.

## 7. Non-negotiable controls

1. EGID1 is out of scope; no branch, token, workflow, or migration may target it.
2. Do not change the default branch or merge this reorganization automatically.
3. Do not rename, delete, reorder, or replay migrations already recorded in Supabase.
4. Do not move secrets into source, frontend environment variables, artifacts, or logs.
5. No AI agent may approve its own output or perform customer-facing actions.
6. No automated write, merge, deployment, or production database action is enabled by this plan.
7. Every structural move must preserve a rollback path and pass the existing tests.
8. Keep the project private and use synthetic test fixtures.

## 8. Completion criteria

This reorganization is complete only when:
- the source tree matches the target layout or has a documented, justified exception;
- all feature imports follow the dependency direction;
- unit, integration, security-contract, typecheck, and build checks pass;
- database migration history is unchanged;
- RLS and Storage policies are tested using distinct synthetic identities;
- Arabic/English, RTL/LTR, mobile and desktop flows are regression-tested;
- a reviewer can trace every business capability to its owner module;
- the owner has reviewed the final diff and explicitly approved any merge or deployment.

## 9. Current status

This commit adds the approved target layout and safe migration sequence. It does **not** claim that source files have been physically moved, that the CI has passed, or that database security findings are resolved. Physical extraction begins only after a clean baseline test and complete source inventory.
