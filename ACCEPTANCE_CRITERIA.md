# Acceptance Criteria & Test Matrix

## Inquiry validation
- [ ] Sale, lease, and either transaction paths can be created.
- [ ] Area and value ranges reject minimum greater than maximum.
- [ ] Currency, units, and value basis are explicit and persisted.
- [ ] Structure, utilities, license, and civil-defence states support approved options.
- [ ] Location pin and structured location data are validated server-side.

## Language and exports
- [ ] Language switch is persistent and available throughout the authenticated UI.
- [ ] Arabic screens render RTL and English screens render LTR without layout breakage.
- [ ] Default export includes Arabic and English labels/content where translations exist.
- [ ] Single-language export is available as an explicit option.
- [ ] Original text is retained; translation provenance/review status is visible.

## Communication
- [ ] Machine-generated speech-to-text is stored as `machine_generated` and is never presented as reviewed or approved.
- [ ] Voice recording remains disabled until Frappe-compatible private storage, owner-scoped access, audit and retention controls are implemented; when enabled, original audio is immutable and is not overwritten by transcription.
- [ ] An administrator must review and explicitly save the transcript before it is treated as an approved record.
- [ ] External transcription-provider selection, privacy notice, and secret configuration must be approved before automated third-party processing is enabled.
- [ ] Voice transcription is marked as draft pending review.
- [ ] When voice recording is enabled, the original recording is isolated, encrypted, access-logged, and retention-controlled.
- [ ] Official replies cannot be sent before approval.
- [ ] Approval and sending are separately audited.
- [ ] Outside-hours acknowledgement uses configured business hours and timezone.

## Upload restrictions
- [ ] Customer image/video/file upload is denied by default at the server boundary.
- [ ] Exceptional evidence flow is inaccessible to ordinary customers unless explicitly enabled.
- [ ] Quarantine, malware scan, human review, and release are distinct states.

## Authorization and modules
- [ ] Cross-organization read/write attempts fail.
- [ ] Role and assignment scope are checked on every endpoint.
- [ ] Paused/planned modules reject API calls regardless of UI state.
- [ ] Admin module changes require privileged role and generate audit events.

## Release gate
No production release until automated tests, manual security review, restore test, privacy review, and independent penetration test have passed and evidence is attached to the release record.


## Bank transfer and booking confirmation
- [ ] Client cannot submit payment until management sets a positive session amount.
- [ ] Client can submit only a bank-transfer reference (no receipt/image/file upload).
- [ ] Frappe DocType permissions and server-side controller/API checks reject payments not owned by the authenticated payer.
- [ ] Frappe controller/API validation rejects an amount or currency that differs from the management-set booking or invoice.
- [ ] Frappe controller validation rejects client attempts to set verification status, verifier identity, or verification timestamp.
- [ ] Only authorized platform-admin roles can verify or reject submitted payment records through server-side Frappe permission checks.
- [ ] A verified payment does not automatically confirm a booking.
- [ ] Only an authorized admin can explicitly confirm a booking after a verified payment record exists.
- [ ] Rejected transfers can be resubmitted with a new reference; previously submitted references remain visible for audit.


## Industrial property brokerage intake
- [ ] Guest browsing remains available; brokerage case submission requires authentication.
- [ ] A client can submit a case for a listed property or a general property requirement.
- [ ] Request type is restricted to buy, lease, sell, rent, valuation, or other.
- [ ] Optional EGP budget minimum and maximum reject negative values and minimum greater than maximum.
- [ ] Client ownership and initial `new` status are enforced by Frappe controller and `has_permission` checks; client cannot assign a case to a staff member.
- [ ] Client can view only their own brokerage cases; admins can review and qualify new cases.
- [ ] Property images and document uploads are not part of this intake flow.


## Industrial property inventory management
- [ ] Only platform admins can create, edit, or review property records through Frappe DocType Role Permissions and server-side controller/`has_permission` checks.
- [ ] Required Arabic title and property type / transaction type match database constraints.
- [ ] Land area must be greater than zero when supplied; built area and asking price must be non-negative.
- [ ] Currency is explicitly selected and persisted.
- [ ] Verification states support pending, in review, verified, and rejected.
- [ ] Listing states support draft, active, reserved, closed, and archived.
- [ ] An active listing cannot be saved unless its verification status is verified.
- [ ] Public catalogue reads only records where listing status is active and verification status is verified.
- [ ] Admin changes update the admin inventory and public catalogue state without enabling file/image uploads.
