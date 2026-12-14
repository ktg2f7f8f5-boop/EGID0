# EGID Client Registration Lifecycle — Frappe v16

**Date:** 2026-12-14  
**Repository:** `ktg2f7f8f5-boop/EGID0`  
**Implementation branch:** `codex/egid0-frappe-client-registration-complete-20261214`  
**Base:** `EGID-UNIFIED-FRAPPE-CORE`

## Decision

The existing EGID-native onboarding module is the canonical registration workflow. This implementation hardens and completes that module in place. It does not create a parallel registration app, replace the V16 portal, add React, or modify EGID3/EGID1.

## End-to-end lifecycle

1. **Create a Frappe Website User account.** Applicants who do not yet have a login account use Frappe's native signup route. Creating a Website User alone does not grant EGID access.
   **Frappe v16 constraint:** the native User DocType requires an email address. A phone-only application can be reviewed and matched to an existing Website User by its registered mobile number, but phone-only login/OTP authentication is not implemented by this workflow and requires a separate verified OTP/authentication provider.
2. **Submit the EGID application.** The public `/egid-register` page accepts applicant name, optional company name, email and/or phone, preferred contact channel, and explicit privacy consent. The server records the consent wording, timestamp, and policy version.
3. **Receive a tracking credential.** The server returns an application ID and a one-time status token. Only a SHA-256 hash of the token is stored. The applicant can retrieve a minimal status view using the ID and token; internal notes, contact details, and reviewer data are never returned.
4. **Rate-limit and deduplicate.** Guest submissions are limited by request IP and each normalized contact value. Email and phone are checked independently, so submitting both cannot bypass an existing phone match.
5. **Human verification.** An EGID Verification Officer moves the application from Pending Review to Under Verification. The reviewer records the verification method and evidence reference before approval.
6. **Approve or reject.** Approval is allowed only from Under Verification and only when the matched Frappe account is an enabled Website User. All submitted contact channels must match that account. The server grants only the `EGID Client` role; it never grants Desk, finance, brokerage, or system roles. Rejection requires a recorded reason.
7. **Suspend or reinstate.** Authorized reviewers can revoke EGID Client access with a documented reason and later reinstate it after a new human review. Frappe document history and internal comments preserve the decision trail.

## Security boundaries

- Guest submission creates only an `EGID Client Onboarding` record. It does not create a Frappe User, set a password, or grant a role.
- The applicant cannot submit role names, target users, verification results, approval status, or passwords.
- The status token is high entropy, returned once, hashed at rest, and compared in constant time.
- The onboarding DocType is visible only to System Manager and EGID Verification Officer. The read-only auditor role is deliberately excluded because the record contains personal contact data.
- Workflow-controlled fields and submitted identity data are immutable outside the authorized server-side workflow actions.
- Approval rejects disabled users and internal System Users.
- Email and phone supplied together must both match the target Website User.
- The native Desk action buttons call the same server-side methods; button visibility is not an authorization boundary.
- No customer-facing automatic account activation occurs on form submission.

## Native Frappe interfaces

- Public page: `/egid-register`
- Public methods:
  - `egid_core.api.v1.onboarding.submit_client_onboarding`
  - `egid_core.api.v1.onboarding.get_client_onboarding_status`
- Reviewer methods:
  - `egid_core.api.v1.onboarding.review_client_onboarding`
  - `egid_core.api.v1.onboarding.suspend_egid_client`
  - `egid_core.api.v1.onboarding.reinstate_egid_client`
- Desk actions: registered through `doctype_js["EGID Client Onboarding"]`.

## Acceptance tests

The Frappe v16 runtime workflow for the base branch installs the app into a disposable Frappe v16 + MariaDB 11.8 environment, runs migrations, and executes `bench --site egid.local run-tests --app egid_core`.

The registration test suite covers:
- pending-only public submission and absence of account/role creation;
- explicit privacy consent and contact-channel validation;
- independent email and phone duplicate checks;
- reviewer authorization and mandatory verification stage;
- rejection of mismatched contacts and internal System Users;
- least-privilege EGID Client role assignment after successful verification;
- tracking-token validation;
- DocType permissions, private token storage, and native public/Desk UI contracts.

## Release boundary

Merging this feature branch into `EGID-UNIFIED-FRAPPE-CORE` makes the tested source available on the Frappe integration branch. It does not by itself deploy a live Frappe site or change a production database. The current Pages workflow is separate from the Frappe runtime and must not be represented as a live Frappe deployment. A live-site rollout still requires a configured Frappe v16 host, a disposable-site acceptance run, and an authorized deployment/migration operation.
