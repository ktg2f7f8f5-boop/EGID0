# EGID0 — Legal Review Register & Policy Workplan

**Status:** Draft for Egyptian counsel and Legal Data Hunter verification  
**Prepared:** 2026-12-03  
**Scope:** EGID0 only. This register is not a legal opinion, compliance certificate, or final customer-facing policy.

## 1. Legal research status

Legal Data Hunter's applicable research, citation, and risk-assessment workflows were reviewed. Its research quota is currently exhausted from earlier calls in this workstream. Therefore, no fresh LDH legal search, statute retrieval, citation resolution, or case-law review is claimed in this version. The legal conclusions below remain open pending source-verified research.

## 2. Issues requiring source-verified Egyptian-law review

| ID | Issue | Questions for counsel / LDH | Required output |
|---|---|---|---|
| LEG-01 | Personal data controller / processor roles | For each EGID activity, is EGID a controller, processor, joint controller, or separate controller? | Role map and lawful-basis matrix |
| LEG-02 | Personal data protection | Which registration, licensing, DPO, privacy notice, consent, data-subject rights, and breach duties apply to EGID's exact processing? | Compliance checklist and privacy notice |
| LEG-03 | Voice recordings | What notice, consent, retention, access, disclosure, and deletion requirements apply to client voice notes and retained originals? | Voice recording policy and consent text |
| LEG-04 | Hosting and international transfers | What restrictions, permits, safeguards, or notices apply to hosting data outside Egypt or using overseas transcription/translation providers? | Hosting and transfer assessment |
| LEG-05 | Electronic contracting | What makes client acceptance, expert onboarding, approval, and platform-generated records legally effective? | E-contract and evidence policy |
| LEG-06 | Brokerage / professional intermediation | Does each service line create licensing, agency, brokerage, professional liability, or sector-specific obligations? | Activity-by-activity regulatory map |
| LEG-07 | Payments and settlement | Does collecting, holding, splitting, or remitting customer funds for experts trigger payment-service or CBE licensing obligations? | Funds-flow legal opinion; approved payment architecture |
| LEG-08 | Consumer protection | Which disclosures, pricing, cancellation, refund, complaint, and advertising rules apply to B2C users and mixed B2B/B2C services? | Consumer terms and complaint procedure |
| LEG-09 | Tax and invoicing | Which VAT, e-invoice, withholding, commission, and expert settlement obligations apply? | Tax treatment matrix |
| LEG-10 | Expert and client contracts | Which mandatory clauses and liability allocations are enforceable for each relationship? | Client terms, expert agreement, brokerage agreement, project agreement |
| LEG-11 | Industrial property and licensing data | What legal basis and verification standard apply to storing, displaying, and sharing industrial license/property records? | Data provenance and verification policy |
| LEG-12 | IP, confidentiality, and conflicts | How should EGID handle expert work product, confidential business data, trade secrets, conflicts, and future brand/opportunity listings? | IP/confidentiality/conflict policy |

## 3. Policy register — draft control objectives

These are product and governance controls pending legal validation; they are not representations that a specific statute requires each exact control.

| Policy ID | Policy | Minimum control objective |
|---|---|---|
| EGID-POL-001 | Privacy & Data Protection | Data minimization, purpose limitation, notices, rights workflow, controller/processor mapping |
| EGID-POL-002 | Information Security | Secure development, encryption, vulnerability handling, incident response |
| EGID-POL-003 | Access Control | Least privilege, MFA for privileged accounts, role separation, periodic access review |
| EGID-POL-004 | Data Retention & Deletion | Approved retention schedule, legal holds, deletion evidence, backup expiry |
| EGID-POL-005 | Voice Recording & Transcription | Prior notice/consent as legally required, private storage, reviewed transcript, limited access |
| EGID-POL-006 | Expert Verification | Evidence-based review, status lifecycle, human approval, suspension and renewal |
| EGID-POL-007 | Complaints & Disputes | Ticketing, acknowledgment, escalation, decision record, appeal path |
| EGID-POL-008 | Payments & Reconciliation | No unapproved custody of client funds, verified receipts, reference IDs, separation of expert proceeds and commission |
| EGID-POL-009 | Security Incident Response | Detection, containment, evidence preservation, notification decision, post-incident review |
| EGID-POL-010 | Backup & Recovery | Encrypted backups, separated credentials, restore tests, recovery objectives |
| EGID-POL-011 | Official Platform Communications | Client messages remain inbound records; platform replies are drafted, reviewed, approved, then delivered as text |
| EGID-POL-012 | Translation & Bilingual Documents | Preserve original text, mark machine translation as draft, human review for legally operative documents |
| EGID-POL-013 | Conflicts & Confidentiality | Conflict disclosure, restricted access, confidentiality duties, controlled disclosure |
| EGID-POL-014 | Vendor & Cross-Border Processing | Due diligence, processor terms, subprocessor inventory, transfer review, exit/deletion plan |

## 4. Product decisions that require legal sign-off before production

1. EGID's legal role for each activity: intermediary, agent, service provider, marketplace, or a combination.
2. Whether EGID receives money as principal, as disclosed agent, or through a licensed payment provider.
3. Whether customer funds are ever held or pooled by EGID.
4. Whether expert advice is contracted directly with the expert or through EGID.
5. Which service categories require professional or sector-specific authorization.
6. Whether voice originals are retained, for how long, and under what legal basis.
7. Which data and vendors may be hosted or processed outside Egypt.
8. Which bilingual document version controls if Arabic and English versions differ.

## 5. Required legal-review evidence

For every legal conclusion, the final review must record:
- exact legal instrument and article;
- current version / amendment status;
- official source and verified URL;
- jurisdiction and issuing authority;
- date accessed;
- relevant case law or regulator guidance, where applicable;
- applicability rationale to EGID's actual workflow;
- counsel reviewer and sign-off date;
- resulting product control and test case.

## 6. Release gates

- No production collection of sensitive personal data until privacy roles, lawful basis, notices, retention, and rights handling are approved.
- No production voice retention until recording notice/consent, access controls, retention, and deletion are approved.
- No custody, pooling, splitting, or remittance of third-party funds until payment-regulatory analysis is signed off.
- No public "certified/approved expert" claim until verification standards and evidence requirements are documented.
- No legal-effect document export until e-signature, language precedence, identity, and record-integrity requirements are reviewed.
- No production release until legal review, security review, and independent penetration testing are complete.

## 7. Next LDH research batch

When the Legal Data Hunter quota is available, research in this order:
1. Egypt legislation and official doctrine for personal data protection, including current executive regulations and regulator decisions.
2. Cybercrime and information security obligations relevant to platform operators and electronic records.
3. Electronic signature and electronic contracting/evidence.
4. Consumer protection, e-commerce disclosures, complaints, cancellation, and refunds.
5. Central Bank/payment systems rules and whether EGID's proposed funds flow constitutes regulated activity.
6. Civil/commercial brokerage, agency, professional services, and expert liability.
7. Tax, VAT, e-invoicing, and commission treatment.
8. IP, confidentiality, trade secrets, and industrial-property data.

For each issue: legislation first, then high-court case law where available, then official regulator/ministry doctrine; run contrary/exception searches and temporal checks; resolve every cited reference. Never infer current law from an unverified summary.


## 8. Client agreement and pre-onboarding gate — added 2026-12-12

A working client agreement has been drafted at `docs/EGID_CLIENT_AGREEMENT_DRAFT_AR_EN_2026-12-12.md`. It is an internal draft only and must not be presented as a final contract or used for signature until Egyptian counsel reviews and approves the legal entity identity, service role, brokerage mandate, commission, payment/funds flow, privacy, electronic acceptance, liability, dispute, and tax clauses.

**Mandatory operating rule:** no new live client engagement is activated until the approved agreement version and applicable service/brokerage annex are linked to the client and service record, the authorized EGID approver is recorded, and client acceptance evidence is retained. Any exception requires documented legal and management approval; no UI-only checkbox may bypass the server-side gate.

Related operating controls:
- `docs/EGID_OPERATIONAL_KPI_FRAMEWORK_2026-12-12.md` — 100% agreement and mandate completeness gates.
- `docs/EGID_HUMAN_REVIEW_STANDARD_2026-12-12.md` — human approval and separation of duties.
- `docs/EGID_BACKUP_AND_DISASTER_RECOVERY_PLAN_2026-12-12.md` — backup/restore release gate.
- `docs/EGID_CONTROLLED_EXPANSION_PLAN_2026-12-12.md` — phased go/no-go expansion.

This addition does not close any legal issue in Sections 2–7 above. The legal register remains open until source-verified counsel sign-off is recorded.
