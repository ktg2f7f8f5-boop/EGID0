# EGID Security and Segregation of Duties

**State on 31 December 2026:** enforced in the APIs and the controllers. TESTED by its own authors on synthetic data, on Frappe v16 with MariaDB and in a browser. Not VERIFIED by anyone independent. What is still open stands under [Frappe Administrator limitation](#frappe-administrator-limitation).

## Role separation matrix

| Capability | Required role | Conflicting roles |
|---|---|---|
| Record/reconcile commission and consultation settlements (a commission receipt is reconciled by another officer than the one who recorded it) | EGID Finance Officer | EGID Owner, System Manager, Project Manager, Verification Officer, Brokerage Officer, Read Only Auditor |
| Final owner approval of financial disclosure/settlement | EGID Owner | Finance Officer, System Manager, Project Manager, Verification Officer, Brokerage Officer, Read Only Auditor |
| Project execution and ordinary project workflow | EGID Project Manager | System Manager, Owner, Finance Officer, Verification Officer, Brokerage Officer, Read Only Auditor |
| Brokerage case, offer, viewing, and deal execution | EGID Brokerage Officer | System Manager, Owner, Finance Officer, Project Manager, Verification Officer, Read Only Auditor |
| Confirmation of a deal against its signed contract, see [two people complete a deal](security/DEAL_CHECK.md). Whoever wrote or sent the deal never confirms it | Verification Officer below the limit, Owner for the rest, a substitute named by the owner when the owner touched the deal | Whoever wrote the deal or its offer, or sent it, and every role in the row above |
| Brokerage mandate activation. The broker who sent it needs an [account that the owner confirmed](security/MONEY_SEATS.md) | System Manager (separate approver) | Brokerage Officer, Owner, Finance Officer, Project Manager, Verification Officer, Read Only Auditor |
| Independent verification and approval | EGID Verification Officer | System Manager, Owner, Finance Officer, Project Manager, Brokerage Officer, Read Only Auditor |
| License preparation | Project Manager or Verification Officer | System Manager, Owner, Finance Officer; combined PM + Verifier is denied |
| Expert certification, public listing, login linkage | Verification Officer only | System Manager, Owner, Finance Officer, Project Manager, Brokerage Officer, Read Only Auditor |
| Taking lists of clients, contacts, assets, projects, service requests or brokerage out as a file | The role that is responsible for these records, where its rights say so | System Manager, whatever other roles the account has (`export_rights.py`). Reading them on the screen stays |
| Project delivery / milestone / responsibility completion | Verification Officer only | Same conflicts as independent verification |

Frappe's effective role set (`frappe.get_roles`) is evaluated, so roles inherited through a Role Profile are included. The same role matrix is tested across API guards and permission hooks.

## Financial visibility

- EGID Service Request fee, payment, reconciliation, and owner-approval fields remain at protected field permission levels.
- EGID Project investment and EGID Project Responsibility cost fields are restricted to Owner read-only and Finance at the protected field-permission level. Project-level Finance access remains assignment-scoped and read-only; no direct Desk write path is enabled.
- EGID License Compliance Record cost values and cost evidence are restricted to Owner read-only and Finance at the protected field-permission level. Direct Desk writes remain disabled; a dedicated finance mutation API is still required before cost maintenance is considered complete.
- Brokerage commission and receipt records are Owner read-only / Finance operational.
- A supplier is paid through an `EGID Supplier Payment`: a finance officer writes, a second one reviews, the owner decides, the server books. The Payment Entry itself is read-only for Finance, and no role gets rights on the chart of accounts for it.
- Money for anybody but a supplier leaves only through an `EGID Payment Release`: an accountant writes the draft, a finance officer asks, another finance officer reviews, the owner decides, the server submits exactly that draft. Nobody submits it by hand.
- Our own bank accounts change only through an `EGID Company Bank Change`: a finance officer writes, a verification officer reviews, the owner decides, the server writes. No role edits the ERPNext Bank Account itself.
- ERPNext Sales/Purchase Invoices, Payment Entries, Journal Entries, GL Entries, bank transactions, payment requests, expense claims, orders, and quotations use the same Owner-read-only / Finance-only access boundary. GL and payment ledger entries are read-only even for Finance.
- Conflicting role combinations are denied by query and document permission hooks on service requests, projects, licensing records, and financial records.
- Commercial offer/deal amounts remain available to the brokerage workflow because they are required to negotiate and complete industrial deals; they are not the internal commission/payment ledger.

## Denial audit

A denied privileged action emits a structured event to the `egid_security` application log before raising the permission error. A searchable Frappe Error Log copy is also attempted. Events contain the actor, effective roles, action identifier, denial reason, and timestamp; they intentionally exclude amounts, bank references, settlement evidence, and other financial payloads.

The denial response is generic and does not disclose internal role-policy details.

ERPNext Report records with a financial `ref_doctype` are filtered and permission-checked. Query Reports and Script Reports are also restricted to Owner/Finance even when their `ref_doctype` is blank or non-financial, because they may execute raw SQL. Any custom endpoint or report type that runs SQL outside the Report DocType still requires a separate inventory and manual review before production.

Automatic account lockout is not enabled. Locking an account solely because of denied requests can be abused to deny service to legitimate finance/owner accounts. Security-log monitoring, alert thresholds, retention, and incident response must be configured operationally before production.

## Frappe Administrator limitation

Frappe v16's `frappe.permissions.has_permission` returns `True` immediately when the user is `Administrator`, before DocType permission hooks are evaluated. Consequently, ordinary DocType permissions and `has_permission` hooks cannot prevent the built-in Administrator superuser from directly reading records in Desk.

**For money this boundary is closed:** approving or paying needs an [`EGID Money Seat`](security/MONEY_SEATS.md), which the owner confirms for each account. The owner needs a seat for every decision. For the other roles the boundary remains: a Frappe System Manager can administer Users and Role Profiles and could provision a separate account with a privileged EGID role. EGID detects conflicting roles on the same effective account (including roles expanded from a Role Profile), but privileged role assignment across different accounts is not yet restricted by an EGID-owned approval workflow. Before production, restrict assignment of EGID Owner, Finance Officer, Verification Officer, Brokerage Officer, and Project Manager roles to a designated trusted role-provisioning process and audit every change.

EGID's sensitive APIs and DocType write controllers explicitly reject `Administrator` for finance operations and owner approvals. Since [stage 22](stages/STAGE-22.md) nobody signs in as `Administrator` once the site is set up: no password, session, key or token of it is accepted over the web. It works on the server only. **What remains open for production:** whoever holds the server reads the database directly. Limit those people, keep the credentials in a vault, record the access and encrypt the server. This needs its own independent test.

## Test evidence required before closing this gate

- Static checks and DocType schema validation.
- Frappe v16 + MariaDB runtime tests for role combinations, controller bypass attempts, denial logging, and field-level visibility.
- Browser acceptance of RC7 customer guide, reference stages, operating workflows, published service/opportunity catalog states, guide search/navigation, and Arabic RTL / English LTR behavior.
- No production-readiness claim until the above are green and the access to the server has an approved operational/security treatment.
