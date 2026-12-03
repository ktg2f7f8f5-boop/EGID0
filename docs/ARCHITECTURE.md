# المرجعية المعمارية | Architecture Baseline

## المنصات الثلاث

- **EGID:** منصة العملاء والاستكشاف والخدمات والطلبات والحجوزات ومتابعة التعاملات.
- **EGID3:** منصة المقاولين والمهندسين والخبراء والاستشاريين ومديري الإدارات والمشروعات.
- **EGID0:** منصة الإدارة العليا والحوكمة والرقابة والاعتمادات والمؤشرات والقرارات التنفيذية.

تعمل المنصات الثلاث كتطبيقات مستقلة بواجهات دخول واختصاصات وحدود صلاحيات منفصلة، وترتبط عبر طبقة تكامل موحدة وواجهات API خادمية محددة النطاق. الربط المؤسسي لا يمنح جلسة موحدة غير مقيدة أو وصولاً مباشراً لقواعد بيانات المنصات الأخرى.

## Logical architecture

```text
EGID Customer Portal       EGID3 Professional Portal
          \                       /
           \                     /
          Identity Federation + API Gateway
                       |
          Scoped service identities / policies
                       |
             EGID0 Executive Portal
                       |
       Governance / approvals / audit / oversight
                       |
       Platform-owned APIs and isolated data stores
```

## Architectural decisions
- Modular domain boundaries with separately deployable customer, professional, and executive applications.
- Each platform owns its records and exposes only approved API contracts to the others.
- Identity federation supports controlled linking; credentials are audience-restricted, short-lived, and scoped.
- EGID, EGID3, and EGID0 identities remain distinct security classes. Executive access requires a dedicated privileged identity boundary and step-up authentication.
- Authorization is evaluated server-side on every request using RBAC plus resource-scoped ABAC. UI visibility is never authorization.
- No service-role key, database password, signing secret, or privileged token may be shipped to a browser.
- All cross-platform operations carry correlation IDs, explicit purpose/scope, and audit events.
- Integrations are behind adapters; AI outputs remain recommendations or drafts until an authorized human approves them.
- Data migration between platform boundaries must be reviewed, reversible, and auditable.

## Domain ownership
- EGID: customer relationship, public catalogue, inquiries, service requests, bookings, brokerage, customer-visible project tracking.
- EGID3: professional onboarding, credential review, assignments, case work, deliverables, professional communications.
- EGID0: executive governance, privileged access, policy, approvals, security oversight, audit, strategic and aggregate indicators.

## Deployment and recovery
Production hosting, domains, identity boundaries, secrets, monitoring, and backups are independently managed per approved trust boundary. Git hosting is a code collaboration mechanism only. Recovery storage uses separate credentials and encryption-key custody; backups are not considered verified until a restore drill succeeds.

## Bilingual UX and documents
- Store canonical content independently of presentation locale.
- Use locale-aware labels and glossary terms.
- Support RTL for Arabic and LTR for English at component and document level.
- Exports default to paired Arabic/English sections or columns, with clear language labels and stable field ordering.
- Preserve source text alongside translations; record translation status and reviewer when applicable.

## Detailed portal and trust model
See [EGID / EGID3 / EGID0 Portal and Trust Architecture](PORTAL_IDENTITY_RECOVERY_SEPARATION.md) for exclusive platform responsibilities, identity federation, data ownership, migration sequence, security tests, and release gates.

## Human authority and AI operating model

- **EGID0:** senior management only; complete top-level human control over strategy, policies, delegation, approval limits, exceptions, and oversight. AI supplies analysis and recommendations only; it cannot exercise executive authority.
- **EGID3:** the operational layer for managers, executors, department/project leads, and assistants to senior management. Humans review, verify, audit, and govern. Workflow stages may advance automatically under EGID0-approved rules, with mandatory human gates preserved. AI agents assist orchestration, evidence checks, alerts, and governance.
- **EGID:** the visitor/customer portal. Customer-facing operations are automation-first and supported by AI agents, with human supervisors and department heads providing oversight and approvals at designated gates.
- Automation is not approval. No AI agent may self-authorize, change its permissions, bypass a human gate, or override an EGID0 policy. Uncertain, exceptional, high-risk, or out-of-scope cases pause and escalate to an authorized human.
- Every consequential agent action, automatic stage transition, human review, approval, override, and escalation is auditable. A formal decision-rights matrix and tested workflow state machines are release requirements.

