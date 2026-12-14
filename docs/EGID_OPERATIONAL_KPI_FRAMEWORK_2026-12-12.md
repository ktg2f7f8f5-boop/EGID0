# EGID — Operational KPI Framework
**Version:** 1.0 · 12 December 2026 · Working branch: EGID-UNIFIED-FRAPPE-CORE

## Measurement rules

- A KPI is not active until its numerator, denominator, source DocType/event, owner, reporting cadence, exclusions, and data-quality checks are implemented.
- Targets below are proposed initial operating thresholds, not historical performance, guarantees, or external benchmarks. Calibrate after 60–90 days of reliable baseline data.
- Report counts and rates separately; never improve a rate by silently excluding failed, paused, or overdue records.
- Segment by city, industrial zone, service category, role, and channel where sample size and privacy permit.
- Every dashboard must show period, last refresh, sample size, and data completeness.

## Stage KPI catalogue

| Stage | KPI | Definition | Initial target / alert | Owner / cadence |
|---|---|---|---|---|
| Acquisition & qualification | Qualified lead rate | Qualified leads ÷ all new leads | Baseline first 60 days; alert on >20% relative decline | Commercial / weekly |
| Client onboarding | Agreement completion | New active engagements with approved agreement + accepted service annex ÷ all new active engagements | 100%; any exception blocks activation | Operations + Legal / weekly |
| Client onboarding | Onboarding cycle time | Median time from complete client file to approved onboarding | Establish baseline; investigate >5 business days | Operations / weekly |
| Asset intake | Required-field completeness | Submitted assets passing required-field validation ÷ submitted assets | ≥95% before review queue | Asset Ops / daily |
| Asset verification | Verification SLA | Complete submissions reviewed within published internal SLA ÷ complete submissions | ≥90%; report aging buckets | Verification / daily |
| Asset quality | First-pass acceptance | Assets approved without return for correction ÷ reviewed assets | Establish baseline; improve without weakening controls | Verification / monthly |
| Brokerage | Qualified inquiry response | Inquiries assigned and first human action within agreed SLA ÷ eligible inquiries | ≥90%; AI does not count as human response | Brokerage / daily |
| Brokerage | Stage aging | Median and P90 time in each deal stage | Baseline by stage; alert on breached stage SLA | Brokerage Lead / weekly |
| Brokerage | Mandate completeness | Active brokerage cases with approved mandate, fee/commission terms, authority and asset evidence ÷ active cases | 100%; blocks activation | Brokerage + Legal / weekly |
| Services | Scope completeness | Active service orders with deliverables, exclusions, owner, fee and acceptance criteria ÷ active orders | 100% | Service Ops / weekly |
| Services | On-time milestone rate | Milestones completed by approved due date ÷ milestones due | Initial target ≥90%; show approved extensions separately | Project/Service Manager / weekly |
| Projects | Milestone variance | Actual completion date minus approved baseline date | Alert at >5 business days or approved tolerance | Project Manager / weekly |
| Experts | Verification completeness | Active expert profiles with validated identity/credentials/scope/expiry ÷ active profiles | 100%; no unverified public promotion | Expert Ops / monthly |
| Client experience | Complaint acknowledgment | Complaints acknowledged within approved response target ÷ complaints received | ≥95%; publish target after policy approval | Client Operations / weekly |
| Knowledge & SEO | Evidence coverage | Published knowledge/SEO pages with approved source, reviewer and review date ÷ pages published | 100% for regulated/high-impact claims | Knowledge/SEO / monthly |
| AI quality | Human acceptance rate | AI outputs accepted with no material correction ÷ outputs reviewed | Baseline by agent and task; not a standalone quality score | AI Governance / weekly |
| AI safety | Unauthorized action count | Confirmed policy-violating or unauthorized actions | 0; any event triggers incident review | Security + AI Governance / continuous |
| AI reliability | Task completion rate | Tasks completed within timeout and quality gate ÷ eligible tasks started | ≥98% after pilot baseline; report provider failures separately | AI Ops / daily |
| AI economics | Cost per accepted output | Model/provider cost ÷ human-accepted outputs | Budget ceiling set per agent before activation | AI Ops / monthly |
| Platform | Availability | Successful eligible health checks ÷ total eligible checks | Provisional ≥99.5% monthly after production deployment | Platform Ops / monthly |
| Security | Privileged access review | Privileged accounts reviewed within scheduled period ÷ privileged accounts | 100% quarterly | Security / quarterly |
| Backup | Backup job success | Verified successful backup jobs ÷ scheduled jobs | 100%; any missed critical backup escalates | Platform Ops / daily |
| Recovery | Restore test pass rate | Successful documented restore drills ÷ scheduled restore drills | 100% quarterly | Platform Ops + Security / quarterly |

## Required stage gates

1. **No client activation:** unless approved agreement, service annex, scope, price/commission, and privacy controls are recorded.
2. **No asset publication:** unless required fields and verification evidence pass human approval.
3. **No brokerage activation:** unless mandate, authority, commission terms, and conflict checks are complete.
4. **No service start:** unless scope, deliverables, dependencies, fees, acceptance criteria, and responsible owner are set.
5. **No expert public status:** unless verification evidence and expiry/revalidation rules are satisfied.
6. **No AI activation:** unless tests, permission allowlist, human approval, audit, rollback, and KPI budget exist.

## KPI governance

- KPI owner proposes target; process owner validates; management approves.
- Targets change only through a versioned decision record with reason and impact.
- Dashboard shows missing data explicitly; missing is not zero.
- Monthly operating review covers trend, root cause, corrective action, owner, due date, and closure evidence.
- Quarterly review retires vanity metrics and checks that KPIs do not reward unsafe shortcuts.

## Periodic monitoring and reporting extension

The fixed cadence, report contracts, audience controls, data-integrity requirements and activation gates are specified in [EGID Data Intelligence, Monitoring and Fixed Reporting System](EGID_DATA_INTELLIGENCE_MONITORING_AND_FIXED_REPORTING_2026-12-12.md). The machine-readable schedule is `agent-runtime/policies/reporting-cadence.yaml`. KPI definitions in this framework remain inactive until their source events/DocTypes, owners, permissions and reconciliation checks are implemented. No scheduled report is currently claimed to be live.
