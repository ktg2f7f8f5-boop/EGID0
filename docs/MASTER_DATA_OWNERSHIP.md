# Which system owns each record

**Status:** draft for the owner's decision. It describes what the code does now. It replaces the interim table in `EGID_DATA_OWNERSHIP_AND_INTEGRATION_CONTRACT_2026-12-12.md` once the owner accepts it; that table was written for the earlier React and Supabase preview.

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
| Item and supplier behind that product | ERPNext `Item`, `Supplier` | project manager | purchasing | `EGID Store Product`, `EGID Partner Company` |
| Invoice, payment, ledger | ERPNext | finance officer | finance officer | project reference. **EGID issues no commission invoice yet** |
| Sales lead before it is a client | Frappe CRM `CRM Lead`, `CRM Deal` | sales staff | sales staff | project reference |
| Site texts, sections, examples | `EGID Site *` records | management | management | public pages |
| Assistants and ready answers | `EGID AI Assistant`, `EGID AI Answer` | AI operations manager | the owner | portal |
| Who did what | `EGID Governance Log` | written by the server only | nobody changes it | auditor |

`docs/security/AUTHORIZATION_MATRIX.md` shows the exact rights of each role.

## Decisions that the owner still has to make

1. When a client becomes an ERPNext `Customer`, and who creates it. Today no code does.
2. Whether a brokerage deal and a CRM deal may both describe the same sale. Today they are only linked by hand.
3. Who may change the bank and tax data of a supplier.
