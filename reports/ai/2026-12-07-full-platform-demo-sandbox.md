# Full platform demo sandbox — synthetic test dataset

Date: 2026-12-07
Repository: `ktg2f7f8f5-boop/EGID0`
Branch: `feature/full-platform-demo-fixtures-20261207`

## Purpose
Provide a populated, interactive, isolated test workspace covering the main EGID0 platform sections and role-based portals without inserting fake records into the live Supabase project.

## Included synthetic datasets
- Industrial properties and verification/licensing states.
- Brokerage cases, clients, mandate drafts, viewings, offers, deals and commissions.
- Project lifecycle files with phases, progress and indicative budgets.
- Service catalog spanning brokerage, licensing, feasibility, engineering, construction, HR, procurement, logistics, accounting/tax, export/marketing, contract manufacturing and legal support.
- Service requests and execution statuses.
- Expert profiles and consultation bookings.
- Illustrative finance/receivables, industrial bilingual glossary, reports and audit events.
- Role workspaces: central administration, investor/client, expert/consultant and service provider.

## Interaction
- Add sample properties, brokerage cases, projects, service requests, viewings, offers and bookings.
- Advance selected workflow statuses and project progress.
- Search the bilingual dictionary.
- Switch between portals and inspect the same synthetic workflow data.
- Reset all demo data to the original seed fixture.

## Isolation and safety
- Delivered as `public/preview/full-platform-demo.html`.
- Data is synthetic and saved only under the browser localStorage key `egid0-full-demo-sandbox-v1`.
- No Supabase client, REST fetch, backend API, SQL insert, migration, authentication, role grant, secret, or production data mutation is used by this page.
- The sandbox is a UI/workflow demonstration and is not a substitute for authenticated multi-role E2E against an isolated staging backend.
- Existing EGID0 production workspace continues to use its current backend behavior; this sandbox is opened separately from a dedicated link in the main app.
- EGID1 remains untouched.

## Validation
- Added an automated contract test that parses the sandbox JavaScript and asserts the required fixture collections, all four portals, local persistence, and absence of backend calls.
- CI, build, CodeQL and Pages deployment results are pending the pull request workflow.
