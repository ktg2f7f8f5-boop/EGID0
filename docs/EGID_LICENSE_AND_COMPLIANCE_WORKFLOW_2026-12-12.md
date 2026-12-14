# EGID License & Compliance Workflow

## Purpose
A controlled Frappe-native register for industrial licenses, permits, authority approvals, compliance requirements, evidence, ownership, target dates and cost tracking. This module is part of the EGID lifecycle workflow; it is not a legal opinion or an automated determination of regulatory applicability.

## Record relationships
- Optional link to an EGID Service Request.
- Optional link to an EGID Industrial Asset.
- Project is stored as a text reference until the EGID Project DocType is delivered. This avoids a broken Link field or a premature duplicate project entity.
- Authority, jurisdiction, facility activity and project stage provide operational context.

## Responsibility and evidence
- Responsibility is explicit: EGID, client internal team, external approved party, or deferred/not required.
- Internal EGID assignment requires a named Frappe user.
- External assignment requires an affirmative signed-agreement flag and a private agreement file. The record retains agreement reference and timestamp.
- Cost confirmation, decision, and supporting files must be private attachments.
- Approval requires a decision document. Submission requires an authority application reference.
- Internal notes are restricted to elevated permission level.

## Workflow
Identified → Preparing → Submitted → Under Review → Approved / Rejected / Additional Information Required. On Hold, Not Required and Expired are controlled alternate states. API transitions are POST-only and validate allowed state transitions.

## Controls and limits
- Staff roles only: System Manager, EGID Project Manager and EGID Verification Officer. Read-only auditor access is defined in DocType permissions.
- No customer self-service authority approval, automatic regulator integration, or automatic legal interpretation.
- Legal/regulatory document types and requirements must be verified against the competent authority and reviewed by qualified Egyptian counsel before production use.
- Project linkage remains a reference string until the canonical EGID Project DocType is implemented.
- Calendar booking concurrency protection remains a separate production blocker and is not implied to be solved by this module.

## Validation
CI must pass Python compilation, DocType JSON validation, Frappe v16 migration/install and app tests on the isolated MariaDB test environment before the module is considered runtime-validated.
