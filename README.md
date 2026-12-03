# EGID0 — بوابة الإدارة العليا

المستودع مخصص لبناء بوابة الإدارة العليا لمنظومة بوابة مصر للتنمية الصناعية والتجارية. المنظومة تتكون من ثلاث منصات مستقلة ومترابطة مؤسسياً:

- **EGID:** بوابة العملاء.
- **EGID3:** بوابة المقاولين والمهندسين والخبراء والاستشاريين ومديري الإدارات والمشروعات.
- **EGID0:** بوابة الإدارة العليا والحوكمة والرقابة والإشراف.

هذا المستودع يخص EGID0 حصراً. لا تُضاف إليه رحلات العملاء أو واجهات عمل المهنيين كوظائف تشغيلية نهائية؛ بل تُنقل إلى منصاتها المختصة ضمن خطة الفصل المعماري.

## Stack
- React 19 + TypeScript
- Vite 7
- Supabase JS client (publishable key only in the browser)
- Arabic / English interface with RTL / LTR layout

## Local setup
1. Install Node.js 22 or later.
2. Copy `.env.example` to `.env.local`.
3. Set `VITE_SUPABASE_URL` and `VITE_SUPABASE_PUBLISHABLE_KEY` using the configured EGID0 development project.
4. Run:

```bash
npm install
npm run dev
```

Create a production build with `npm run build`.

## Executive portal security boundaries
- EGID0 is reserved for senior management, governance, approvals, audit oversight, platform policy, and authorized organization-wide indicators.
- No public administrator registration. Privileged identities require verified owner provisioning and step-up authentication.
- EGID customer identities and EGID3 professional identities are separate security classes; neither grants executive access.
- Cross-platform workflows use a controlled server-side integration layer and narrowly scoped API contracts.
- Never put a Supabase service-role key or other server secret in a `VITE_*` variable or browser bundle.
- Database authorization must be enforced by reviewed Row Level Security policies and server-side authorization, not frontend visibility.
- Treat all demo records as test data only. Do not use them as real listings or business records.

## Current codebase status
The initial application was developed as a combined test environment and still contains customer, professional, and administrative workflows. Those inherited workflows are not the final EGID0 scope. The migration plan classifies and moves customer journeys to EGID, professional journeys to EGID3, and retains only executive functions in EGID0.

Do not delete or repurpose existing routes, tables, or migrations until dependencies, data ownership, migration steps, and rollback have been reviewed. The current application must not be described as three fully isolated deployed platforms.

## Inherited test workflows (not the final EGID0 scope)
The existing test code includes customer service requests, consultation booking requests, expert applications, customer project tracking, audio notes, industrial property brokerage, public guest discovery, and an admin review dashboard. These are retained temporarily for inventory and migration analysis. They must be assigned to EGID or EGID3 where appropriate; only executive oversight and governance belong in EGID0.

All workflows remain test-stage. No real customer or professional data is authorized. Security and release checks must be completed before production use.

## Database
The connected Supabase project is the current EGID0 development project. It has an existing migration history; do not replay or duplicate migrations. Audit the live schema, RLS policies, storage policies, extension dependencies, and security findings before applying changes or assigning exclusive executive data ownership.

## CI
A GitHub Actions workflow runs TypeScript checks and a Vite production build for pushes and pull requests targeting `main`, then archives `dist/` as a test artifact. This artifact is for controlled development/testing; it is not a production deployment.

## Architecture and release checklist
- [Three-platform portal and trust architecture](docs/PORTAL_IDENTITY_RECOVERY_SEPARATION.md)
- [Logical architecture](docs/ARCHITECTURE.md)
- [Documentation index](docs/INDEX.md)
- [Project structure and release gates](docs/PROJECT_STRUCTURE_AND_RELEASE_GATES.md)

The release gate requires verified application separation, identity boundaries, API authorization, database policies, monitoring, and independent recovery controls. No production data or public launch until those controls pass review and testing.
