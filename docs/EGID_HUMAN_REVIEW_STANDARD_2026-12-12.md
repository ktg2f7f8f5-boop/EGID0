# EGID — Human Review & Approval Standard
**Version:** 1.0 · 12 December 2026 · Applies to staff workflows and internal AI agents

## 1. Principle

Automation prepares and checks work; an authorized human owns the decision. AI outputs are recommendations, drafts, classifications, and quality signals—not approvals, commitments, or official EGID communications.

## 2. Mandatory human-review points

| Work item | AI may assist with | Human authority required |
|---|---|---|
| Industrial asset intake | Completeness checks, duplicate hints, inconsistency flags, document checklist | Evidence verification, status decision, publish/pause |
| Brokerage | Lead summary, stage aging, missing mandate fields, draft follow-up | Mandate acceptance, negotiation, commission, deal stage approval |
| Investor/project | Requirement extraction, feasibility checklist, risk scenarios | Advice sign-off, feasibility acceptance, project commitments |
| Experts | Profile completeness, credential expiry reminders, candidate matching | Credential verification, approval/suspension, public status |
| Services | Requirements classification, scope draft, SLA alerts | Scope/price approval, professional assignment, service acceptance |
| Knowledge/SEO | Research synthesis, source checking, draft content and metadata | Fact-check, legal/regulatory claims, publication |
| Finance/payments | Reference parsing, reconciliation exceptions | Receipt verification, refund, settlement, booking confirmation |
| Official communications | Internal draft, translation, tone/consistency checks | Named authorized human approves and sends |
| AI operations | Agent health analysis, evaluation, proposed config diff | Agent activation, pause/resume, model/tool/permission change, retirement |
| Security incidents | Triage signals and evidence summary | Incident classification, containment authorization, external notification |

## 3. Separation of duties

- Request author, reviewer, and final approver must be distinct for high-impact actions where staffing permits.
- No one approves their own asset verification, expert credential, financial reconciliation, or AI-generated high-impact decision.
- If staffing makes separation impossible, require a second-person compensating review and record the exception.
- AI agents never count as the independent reviewer or approver.

## 4. Review record schema

Every reviewed item must retain:
- record and workflow identifiers;
- submitter/author and assigned owner;
- reviewer and approver identities/roles;
- evidence/source references and version;
- AI agent/model/version and prompt-policy version if AI contributed;
- AI output/diff or immutable digest;
- decision: approve, return for correction, reject, defer, or escalate;
- reason, conditions, timestamp, and next owner;
- notification record where applicable.

## 5. Review quality standard

Reviewers must check:
1. identity, authority, and ownership;
2. source evidence and its currency;
3. completeness and internal consistency;
4. policy, legal, safety, and conflict implications;
5. scope, price, commission, and deadlines where applicable;
6. AI uncertainty, unsupported claims, and missing citations;
7. whether the proposed action is within the reviewer's authority.

A reviewer must return work when evidence is insufficient; do not approve merely to clear a queue.

## 6. Escalation

Escalate to the relevant functional owner and Legal/Security where applicable for suspected fraud, forged documents, personal-data incidents, conflicts of interest, payment anomalies, safety concerns, regulatory claims, or an AI policy breach. Preserve evidence and restrict access on a need-to-know basis.

## 7. Culture and performance

- Review quality, not just review speed.
- Do not penalize staff for justified rejection or escalation.
- Track return-for-correction rate, review aging, override reasons, post-approval defects, and repeat issues.
- Hold a weekly sample review and monthly cross-functional calibration.
- Use errors as training and process-improvement evidence; do not hide them to protect vanity KPIs.
- Staff remain accountable for decisions they approve; AI attribution must be visible in the audit trail.

## 8. Release gate

No workflow is marked production-ready until its human roles, separation-of-duties rule, review evidence schema, escalation route, and server-enforced permissions are implemented and tested.
