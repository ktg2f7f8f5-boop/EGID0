# Money seats: who is behind the account

> A role says what an account may do. It does not say who is sitting behind it.

**State:** TESTED by its own authors, on synthetic data. Not VERIFIED by anyone independent.

Somebody who administers accounts can set the owner's password or give the owner role to an account of their own. All approvals then come from one person.
So each step of a payment also asks for an `EGID Money Seat`. This holds for owners, finance officers, verification officers and brokers.
The owner needs it for **every** decision, and finance for commissions and consultations too.
A broker needs it to send a mandate, accept an offer and send a deal for [its check](DEAL_CHECK.md), not for the daily work.

## Reading needs it too

Whoever reads, prints or exports money is the owner, or somebody whom the owner confirmed. The roles `EGID Finance Officer`, `EGID Read Only Auditor`, and `Accounts User`, `Accounts Manager` and `Auditor` of ERPNext
give nothing without a seat, however the account got them, and nothing in a session that was not opened with the password. **An API key reads no money**, and finance does its steps signed in.

- One place answers for lists, records, reports, exports, prints, dashboards, files and functions: `egid_core/finance_readers.py`.
- `Administrator`, the account of Frappe itself, passes every rule of Frappe. So nobody comes in with it: not with its password, an older session or a key, as soon as the setup of the site is done or somebody is its owner. It works on the server only, for updates and jobs. If the owner cannot sign in, the server brings the account back, see [the one owner of the site](OWNER_RECOVERY.md).
- When a seat ends, the open sessions of that person, stored reports, exported files and scheduled reports close at the next request.
- A file about money that also stands in another record, for example a contract on an invoice and on a project, opens only for people who read money.
- What each role reads did not grow. An auditor still reads what the [matrix](AUTHORIZATION_MATRIX.md) says, and not the books.
- The confirmed verification officer reads the changes of bank data that wait for a check. A project manager reads those they wrote.

## Getting a seat

1. The holder signs in, opens their own user page and presses **Confirm My Account for Money**. They choose a new password that nobody else knows.
2. They get a code of eight digits. It is shown once.
3. They tell the owner the code **by phone or face to face**.
4. The owner opens the request, types the code and confirms. Five wrong codes end the request.

The owner has to recognise the person. This step is what keeps an administrator out, and no software can do it for the owner.

**The owner** is not confirmed here. The server names the one owner, see [the one owner of the site](OWNER_RECOVERY.md).

**After this version is installed nobody can pay, nobody but the owner reads money, and the owner cannot decide anything, until the seats are confirmed.** The owner comes first, then finance and the auditors. No migration confirms anybody.

## What breaks it

| Event | Seat |
|---|---|
| The password is changed by anybody else, or by a link from an e-mail | broken |
| A key is made or replaced, the account is renamed, its address changes, a money role is added | broken |
| The holder changes the password while signed in, with the old one | stays |
| Name or telephone changes, or the same role is taken and given back | stays |

A session counts only when it was opened with the password: not by acting as somebody else, not by a link, not by another sign-in service. The second step on the telephone works with it.

## What a row in the database is worth

Nothing by itself. Each confirmation is signed and has a generation, and the number that counts lies in a file on the server. A seat that was closed or replaced does not come back when somebody puts its old row back.

## Limits

- **An owner who confirms a code from somebody they do not know** gives the seat away.
- **Whoever holds the server** reads the database without any application, `Administrator` or not. Only the rights and the encryption of the server protect against that. They also can confirm a seat, change the code or read the key of the site. A seat from there says `server recovery`.
- Decisions of the project manager, the system manager, and of verification outside money still depend on roles alone.
