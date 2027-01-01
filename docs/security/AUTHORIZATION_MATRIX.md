# Authorization matrix

Written from the permission rows of every EGID record. `tests/egid-authorization-matrix.test.mjs` fails when they differ.

R read, C create, W change, D delete, `*` only one's own record, `·` nothing. This is the widest a role can reach. Three more layers only narrow it:

- `permissions.py` limits which rows a person sees: a client, an expert or a company sees only its own.
- Each record's controller refuses a direct change of a status, an approval or a protected field, also with W.
- `security.py` refuses a step to an account that holds conflicting duties.

A client and a company have almost no row here on purpose: they work through the portal API, which returns only their own records.

| Record | Owner | System | Projects | Verification | Brokerage | Finance | Auditor | Consultant | Expert | Client | Company | AI manager | AI supervisor |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| EGID Agent Decision | R | R | · | · | · | · | R | · | · | · | · | R | R |
| EGID Agent Runtime Switch | R | R | · | · | · | · | R | · | · | · | · | R | R |
| EGID AI Answer | R | R | · | · | · | · | R | · | · | · | · | RCWD | R |
| EGID AI Assistant | R | R | · | · | · | · | R | · | · | · | · | RCWD | R |
| EGID Asset Inquiry | · | RCW | R | · | RW | · | R | · | · | RC* | · | · | · |
| EGID Availability Change | R | R | R | · | · | · | R | · | · | · | · | · | · |
| EGID BOQ | R | · | RCWD | R | · | · | R | · | · | · | · | · | · |
| EGID Brokerage Case | · | RCW | · | · | RCW | · | R | · | · | · | · | · | · |
| EGID Brokerage Commission | R | · | · | · | · | RCW | · | · | · | · | · | · | · |
| EGID Brokerage Deal | R | R | · | R | RCW | · | R | · | · | · | · | · | · |
| EGID Brokerage Mandate | · | RCW | · | · | RCW | · | R | · | · | · | · | · | · |
| EGID Brokerage Offer | · | RCW | · | · | RCW | · | R | · | · | · | · | · | · |
| EGID Brokerage Payment Receipt | R | · | · | · | · | RCW | · | · | · | · | · | · | · |
| EGID Brokerage Viewing | · | RCW | · | · | RCW | · | R | · | · | · | · | · | · |
| EGID Classification | RCWD | RCWD | RCWD | R | R | · | R | · | · | · | · | · | · |
| EGID Client Company | R | · | RCWD | · | · | · | R | · | · | · | · | · | · |
| EGID Client Onboarding | · | RCW | · | RCW | · | · | · | · | · | · | · | · | · |
| EGID Client Requirement | R | R | R | · | R | · | R | · | · | · | · | · | · |
| EGID Company Assignment | R | R | RCWD | R | R | · | R | · | · | · | · | · | · |
| EGID Company Bank Change | R | · | · | R | · | RCWD | R | · | · | · | · | · | · |
| EGID Company Member | R | · | RCWD | · | · | · | R | · | · | · | · | · | · |
| EGID Company Message | R | R | R | R | R | · | R | · | · | · | · | · | · |
| EGID Consultation Day Lock | · | R | · | · | · | · | · | · | · | · | · | · | · |
| EGID Consultation Payment Receipt | R | · | · | · | · | RCW | · | · | · | · | · | · | · |
| EGID Contractor | R | · | RCWD | R | · | · | R | · | · | · | · | · | · |
| EGID Contractor Bid | R | · | RCWD | R | · | · | R | · | · | · | · | · | · |
| EGID Control Center | RW | RW | RW | · | · | · | R | · | · | · | · | · | · |
| EGID Customer Request | R | · | RCWD | · | · | R | R | · | · | · | · | · | · |
| EGID Deal Link | R | · | R | · | RCWD | · | R | · | · | · | · | · | · |
| EGID Deal Rule | R | · | · | R | · | · | R | · | · | · | · | · | · |
| EGID Document Template | RCWD | RCWD | RCWD | · | R | R | R | · | · | · | · | · | · |
| EGID Expert Availability | RCW | RCW | RCW | · | · | · | · | · | RCW | · | · | · | · |
| EGID Expert Profile | RCW | RCW | RCW | RCW | · | · | · | R | · | · | · | · | · |
| EGID Expert Session | RCW | RCW | RCW | RCW | · | · | · | · | RW | RC | · | · | · |
| EGID Finance Policy | · | RCW | · | · | · | R | R | · | · | · | · | · | · |
| EGID Governance Log | R | R | · | · | · | · | R | · | · | · | · | · | · |
| EGID Handover Certificate | R | · | RCWD | R | · | · | R | · | · | · | · | · | · |
| EGID Hidden Block | RCWD | RCWD | RCWD | · | · | · | R | · | · | · | · | · | · |
| EGID Industrial Asset | R | RCW | R | RCW | R | · | R | · | · | · | · | · | · |
| EGID License Compliance Record | · | · | RCW | RCW | · | · | · | · | · | · | · | · | · |
| EGID Log Seal | R | R | · | · | · | · | R | · | · | · | · | · | · |
| EGID Money Seat | R | · | · | · | · | · | R | · | · | · | · | · | · |
| EGID Operating Workflow Template | · | RCW | RCW | R | · | · | R | · | · | · | · | · | · |
| EGID Partner Company | R | R | RCWD | R | R | · | R | · | · | · | · | · | · |
| EGID Payment Release | R | · | · | · | · | RCWD | · | · | · | · | · | · | · |
| EGID Project | R | RCW | RCW | RCW | · | R | R | · | · | · | · | · | · |
| EGID Project Drawing | R | · | RCWD | R | · | · | R | · | · | · | · | · | · |
| EGID Project Stage Template | · | RCW | RCW | R | · | · | R | · | · | · | · | · | · |
| EGID Report Link | R | · | · | · | · | · | R | · | · | · | · | · | · |
| EGID Report Recipient | R | · | R* | R* | R* | R* | R | · | · | · | · | · | · |
| EGID Request Message | R | R | R | R | R | · | R | · | · | · | · | · | · |
| EGID Role Grant | R | R | · | · | · | · | R | · | · | · | · | · | · |
| EGID Service Catalog Item | RW | RCW | RCW | · | · | · | R | RC | · | · | · | · | · |
| EGID Service Request | R | RCW | RCW | · | · | R | R | · | · | RC | · | · | · |
| EGID Session Review | R | R | R | R | · | · | · | · | · | · | · | · | · |
| EGID Shared Access | R | · | RCWD | · | · | · | R | · | · | · | · | · | · |
| EGID Site Example | RCWD | RCWD | RCWD | · | · | · | R | · | · | · | · | · | · |
| EGID Site Item | RCWD | RCWD | RCWD | · | · | · | · | · | · | · | · | · | · |
| EGID Site Section | RCWD | RCWD | RCWD | · | · | · | R | · | · | · | · | · | · |
| EGID Site Text | RCWD | RCWD | RCWD | · | · | · | R | · | · | · | · | · | · |
| EGID Store Product | R | R | RCWD | R | R | · | R | · | · | · | · | · | · |
| EGID Supplier Change | R | · | R | R | · | RCWD | R | · | · | · | · | · | · |
| EGID Supplier Payment | R | · | · | · | · | RCWD | · | · | · | · | · | · | · |
