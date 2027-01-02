# Which system owns each record

**Status:** the three decisions at the end are the owner's. The table describes what the code does now. It replaces the interim table in `EGID_DATA_OWNERSHIP_AND_INTEGRATION_CONTRACT_2026-12-12.md` once the owner accepts it; that table was written for the earlier React and Supabase preview.

One rule: each fact is written in one place. The others only link to it.

| Subject | Owner of the record | Prepared by | Decided by | Others only link or read |
|---|---|---|---|---|
| Account, password, role, session | Frappe `User` | system manager | verification officer for the client role, project staff for a company | every EGID record |
| Client registration and its consent | `EGID Client Onboarding` | the client | verification officer | `User` |
| Client's company and its members | `EGID Client Company`, `EGID Company Member` | project manager | project manager | `EGID Shared Access` |
| Industrial asset and its location | `EGID Industrial Asset` | client or verification officer | verification, then owner approval before publication | brokerage, project |
| Request from a client | `EGID Service Request`, `EGID Asset Inquiry` | the client | project or brokerage staff | project, brokerage case |
| Brokerage case, mandate, offer, viewing, deal | the EGID record of that name | brokerage officer | system manager approves a mandate | project, commission |
| Project, stages, licences | `EGID Project`, `EGID License Compliance Record` | project manager | the step's own approver | client portal |
| Commission and receipts | `EGID Brokerage Commission` and the two receipt records | finance officer | the owner | project |
| Partner company and its work | `EGID Partner Company`, `EGID Company Assignment` | project manager | verification officer for the company | request |
| Product in the store | text and publication: `EGID Store Product` | project manager | verification | client portal |
| Item and supplier behind that product | ERPNext `Item`, `Supplier` | project manager | purchasing; bank and tax data: the owner | `EGID Store Product`, `EGID Partner Company` |
| Customer in the accounts | ERPNext `Customer` | project manager, `EGID Customer Request` | finance officer | commission record |
| Payment to a supplier | `EGID Supplier Payment`; the server writes the ERPNext `Payment Entry` | finance officer | a second finance officer, then the owner | ledger |
| Payment to anybody but a supplier | the ERPNext draft; `EGID Payment Release` approves exactly that draft | an accountant writes the draft, a finance officer asks | another finance officer, then the owner | ledger |
| Our own bank account | `EGID Company Bank Change`; the server writes the ERPNext `Bank Account` and its ledger | finance officer | verification officer, then the owner | supplier payment, ledger |
| Invoice, other entries, ledger | ERPNext | finance officer | finance officer; a second person when money leaves | project reference. **EGID issues no commission invoice yet** |
| Sales lead before it is a client | Frappe CRM `CRM Lead`, `CRM Deal` | sales staff | sales staff | project reference |
| Site texts, sections, examples | `EGID Site *` records | management | management | public pages |
| State of a section or a service | `EGID Control Center`, `EGID Service Catalog Item`, `EGID Site Item`; each change in `EGID Availability Change` | owner, project manager, system manager stop; the whole site only the owner | the owner opens; the registered return time only reminds them | public pages, requests |
| Switch of the agents and decisions on their work | `EGID Agent Runtime Switch`, `EGID Agent Decision` | AI operations staff | the owner | Desk |
| Assistants and ready answers | `EGID AI Assistant`, `EGID AI Answer` | AI operations manager | the owner | portal |
| Who did what | `EGID Governance Log` | written by the server only | nobody changes it | auditor |

`docs/security/AUTHORIZATION_MATRIX.md` shows the exact rights of each role.

## Decided by the owner on 27 December 2026

1. **ERPNext customer.** Only for a real dealing with an accounting need, never for an account alone. A project manager writes an `EGID Customer Request`, a finance officer decides, and the server creates or links the customer, once for each client. No other way creates one.
2. **Two deals.** A brokerage deal and a CRM deal stay two records. `EGID Deal Link` says that they describe the same sale, and changes neither.
3. **Bank and tax data of a supplier.** A finance officer writes an `EGID Supplier Change`. A verification officer calls a number that nobody touched for at least 30 days before the request (`egid_trusted_contact_days`), never the one in the request. The owner decides. If no old number answers, a reason, other evidence and a project manager's agreement come first. The record keeps the old and the new data, the reason, and who did what and when.

4. **Our own bank accounts.** The same three people: a finance officer writes an `EGID Company Bank Change`, a verification officer checks the bank's letter, the owner decides. An account that the owner did not approve moves no money.

ERPNext forms, imports and the API refuse these changes outside the approved record. Someone with the database password can still go around it.
