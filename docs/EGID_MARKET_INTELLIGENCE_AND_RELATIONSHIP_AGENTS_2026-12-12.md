# EGID Market Intelligence, Growth & Relationship Agents
**Version:** 1.0 · **Date:** 12 December 2026 · **Branch:** EGID-UNIFIED-FRAPPE-CORE
**Status:** Approved scope for design and staged implementation; no live feeds or outbound messaging are activated by this document.

## 1. Mission and reporting line
Create an internal Market Intelligence & Growth function under the EGID AI Manager. It improves employee decisions, identifies relevant industrial opportunities and prepares relationship work. Agents are internal analysts: they do not make investment, credit, legal, commercial, hiring or customer decisions and do not contact external people without a human-approved workflow.

## 2. Dedicated agent portfolio
| Agent | Mandate | Core outputs | Human owner |
|---|---|---|---|
| Market & Competitor Intelligence | Monitor industrial platforms, brokers, service competitors, positioning, public offers and geographic coverage | Competitor profiles, comparison matrix, change alerts, sourced market brief | Strategy / Commercial |
| Metals & Industrial Inputs Monitor | Track configured metals and industrial input prices, indices, grades, units, currency, source and timestamp | Price sheet, volatility/threshold alerts, source-quality flags | Procurement / Sector specialist |
| Sector & Industrial Activity Analyst | Monitor sectors, capacity additions, factory openings/closures, tenders, regulations and demand signals | Sector dashboard, opportunity themes, sector briefs | Sector leads |
| FX, Capital Flows & Markets Analyst | Track FX rates, interest/market indicators and publicly disclosed investment/funding flows | FX board, market pulse, capital-flow digest, scenario notes | Finance / Strategy |
| Entrepreneur & Investor Discovery Analyst | Identify organizations and business leaders with publicly evidenced industrial relevance | Candidate dossiers, evidence-based fit score, public business contact routes | Business Development |
| Relationship & Outreach Preparation Agent | Map appropriate organization-level contact channels and prepare tailored outreach drafts and follow-up tasks | Contact-channel record, draft message, next-step recommendation | Relationship Manager |
| Client Milestones & Greetings Coordinator | Maintain approved occasion preferences and prepare greetings for public and voluntarily supplied personal occasions | Occasion calendar, Arabic/English drafts, approval queue, delivery log | Client Relations |
| Market Intelligence Editor / Quality Reviewer | Cross-check freshness, corroborate claims, detect duplicates and conflicts | Confidence rating, corrections, publication-ready internal brief | Human reviewer |

The AI Manager routes tasks, resolves overlap and consolidates briefs. Each specialist is independently versioned and can be paused or retired without stopping others.

## 3. Coverage and monitored indicators

### Markets and competitors
Monitor industrial property brokerage, competing platforms, warehouses/factories, industrial service providers, engineering, logistics and finance providers, plus public launches, tenders, expansions, closures, partnerships and regulatory changes. Distinguish verified facts, attributed claims, estimates and analyst interpretation.

### Metals and industrial sectors
Configurable commodities may include steel/rebar, hot-rolled and cold-rolled steel, aluminum, copper, nickel, zinc, lead, tin and relevant precious metals. Track only sector-relevant inputs configured by a human owner. Normalize grade/specification, unit, location/benchmark, currency, timestamp and whether the value is spot, futures, assessed, indicative or quoted. Never compare unlike grades, terms, currencies or units without visible normalization caveats.

### FX, markets and financial flows
Track reference FX rates with named sources, publication times and methodology; show source differences rather than silently choosing one. Include rates, interest decisions, inflation and relevant market indicators, plus publicly disclosed investment, financing, FDI, project-finance, M&A and capital expenditure announcements. Aggregate financial-flow statistics only where credible sources publish them. No access to private bank accounts, payment credentials, confidential transactions or inferred personal wealth. Label values as official, provider-reported, company-disclosed, estimated or unavailable; never present an indicator as an executable live quote.

### Entrepreneur / investor discovery and contact routes
Discover organizations and founders/executives from public company websites, official directories, public event/speaker lists, chambers, industry associations, public tenders and credible business publications. Candidate fit dimensions: sector alignment, geography, stated expansion/production needs, project stage, evidence quality, recency and EGID service relevance.
- Prefer organization-level public channels: official website contact page, published corporate email, switchboard, official business social page or public inquiry form.
- A named person's business contact may be recorded only when intentionally published for professional contact and relevant to the purpose; retain source and collection date.
- Do not scrape private contact details, infer personal phone numbers/emails, bypass access controls, buy dubious lists or profile sensitive personal traits.
- No unsolicited bulk outreach. Follow applicable Egyptian law, platform terms, consent/opt-out requirements and EGID policy. A human relationship owner reviews each proposed approach.

## 4. Client greetings and occasion management
Support two categories:
1. Public occasions: approved national/public holidays and EGID-approved business-calendar occasions.
2. Personal occasions: birthday, company anniversary or another milestone only when the client voluntarily supplies or confirms it and agrees to its use for relationship communications.

Store only necessary fields: occasion type/date, provenance/consent, preferred language, channel preference, timezone, do-not-contact/opt-out state and last-contact date. Do not infer birthdays or personal events from social media. Generate a draft from approved templates; human client-relations staff approve recipient, channel and exact message before sending. Respect quiet hours, frequency caps, opt-outs and channel rules. Keep a delivery/audit record. If consent or data validity is unclear, do not send. Messages must not imply a personal relationship, promise benefits or disclose sensitive project details.

## 5. Recommended Frappe records
Final DocType names and fields remain subject to repository schema inventory:
- Market Source: provider, source type, URL, terms/license review, owner, refresh cadence, reliability tier and enabled state.
- Market Observation: indicator, sector/commodity, value, unit, grade/benchmark, currency, geography, observed/published timestamps, source, methodology, confidence and status.
- Competitor Profile: organization, segment, geography, services, public evidence, last verified and change history.
- Market Brief: period, scope, findings, evidence references, confidence, agent/version, reviewer, approval and distribution scope.
- Prospect Organization: public name, sector, geography, fit rationale, public evidence, lifecycle, assigned employee and duplicate key.
- Business Contact Route: organization, channel type, public destination, source URL, verification date, permitted purpose and suppression state. Keep personal contact data out unless separately justified and consented.
- Relationship Activity: organization/client, activity type, employee owner, draft/approved/sent state, channel, timestamp and outcome.
- Client Occasion Preference: client, occasion/date, provenance/consent, language, channel, suppression and retention fields.
- Greeting Draft: occasion, recipient, template version, exact message, approver, approval timestamp, send status and provider reference.
- Research Review: claim/source checks, conflicts, confidence, reviewer decision and audit link.

All records require provenance, timestamps, ownership, role-based permissions, retention rules and audit events. Imported research is untrusted input, never executable instructions.

## 6. Cadence and escalation
- Daily: FX/markets and configured metals; critical source changes; relevant public industrial announcements.
- Weekly: sector pulse, competitor changes, prospect discovery and pipeline-quality review.
- Monthly: consolidated market outlook, source-quality audit, coverage gaps and KPI review.
- Event-driven: material configured price/FX movement, competitor launch, major investment announcement or regulatory change.

Thresholds are configured by a human owner per indicator/source. Alerts are informational and include baseline, window, source and timestamp; they are not trading instructions or investment recommendations.

## 7. Evidence and confidence
Every material claim carries source URL/provider and category, published and retrieval times, fact/attribution/estimate/inference label, High/Medium/Low/Unverified confidence, corroboration status, known conflicts, agent version and reviewer decision. Stale or low-confidence data must be visibly marked. Preserve source references/snapshots only as licensing and retention permit.

## 8. Human approval and communication boundaries
Agents may search approved sources, normalize, summarize, score candidates, create internal tasks and prepare drafts. Humans approve external distribution of market briefs, active prospect qualification, all direct outreach, all greetings and material CRM changes. No agent independently sends email, WhatsApp, SMS or social messages, calls, books meetings, offers terms, negotiates or commits EGID. No agent makes investment, credit, legal, hiring or eligibility decisions. Risk flags are referrals for qualified human review.
Outreach approval binds exact recipient, channel, content hash, purpose, consent/policy check, approver and expiry. Editing content or changing recipient/channel invalidates approval. Opt-out and do-not-contact suppression override all campaigns and occasion workflows.

## 9. KPIs
Source freshness and refresh success; evidence/corroboration coverage; configured indicator coverage; alert precision and false-positive rate; competitor profile freshness; prospect evidence completeness, duplicates, employee-accepted fit and follow-up outcomes; public contact-route validity; greeting approval/delivery/opt-out/complaint rates and frequency-cap violations (target zero); employee usefulness and time saved measured from reviewed tasks, not agent self-report.

## 10. Delivery sequence and release gates
1. Approve indicator list, source catalog, licensing/terms, owners and cadence.
2. Run a read-only research pilot using a small approved source set and test data.
3. Implement market records, permissions, provenance and freshness indicators.
4. Pilot organization-first prospect discovery, public business routes, deduplication and human qualification.
5. Add employee-owned outreach drafts; no send capability.
6. Add occasion preferences and greeting drafts with opt-in/confirmed data and suppression controls.
7. Consider gated delivery only after provider/legal review, explicit owner approval, consent evidence, test cases and audited send controls.

A schema or document does not mean a feature is live. Real-time feeds, provider contracts, production dashboards, CRM integration and message delivery are not implemented by this specification.

## 11. Initial rollout focus
Start in Egypt and EGID's prioritized industrial zones: 10th of Ramadan, then Badr, New Cairo, Obour, Sadat and Borg El Arab. National/global indicators provide context, not a substitute for local source-verified industrial intelligence.
