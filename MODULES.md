# Module Map

| Module | Initial responsibility | Boundary |
|---|---|---|
| Identity & Access | Accounts, sessions, roles, permissions | Owns identity and authorization policy |
| Localization | Arabic/English, RTL/LTR, translation metadata | Does not overwrite source content |
| Industrial Property | Industrial assets, owners, attributes, GIS references | Industrial real estate only at launch |
| Brokerage Operations | Assignments, visits, negotiations, deals | EGID-managed lifecycle |
| Expert Registry | Expert profiles, review and approval | Separate from property ownership records |
| Services & Projects | Client requests, service delivery, unified project file | Links modules through stable IDs/interfaces |
| Finance | Fees, commissions, settlements, review states | No direct payment execution until approved |
| Documents & Exports | Bilingual printable/exportable documents | Permission-checked generation |
| Communications | Notifications and controlled audio transcription | Protected originals; no public media links |
| Administration | Configuration, moderation, approvals, audit review | Restricted server-side permissions |
| AI Orchestration | Assistive extraction, translation, classification | Human review for consequential decisions |

## One meaning for a module's state

| State | Meaning | Where it is set |
|---|---|---|
| Not started | No records and no screens. The site never shows it as working. | the module's `README.md` |
| In review | Built and tested, waiting for a business or legal decision. Marked as a trial wherever it is shown. | `config/egid_future_modules.json` |
| Active | Built, tested and open to its users. | `config/egid_future_modules.json` |
| Closed for maintenance | Active, but the control center has closed it for a time. Staff still work on it. | `EGID Control Center` in the Desk |

A module becomes Active only by an approved change to the file. Closing and reopening an active section needs no programming.
