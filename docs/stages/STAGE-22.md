# Stage 22: who reads money

**Date:** 29 December 2026 (UTC). **State:** IMPLEMENTED, tested by ourselves and read by somebody who did not write it. That is no independent check. Not ready for production.

Money is read, printed and taken out by the owner, and by people of finance and audit whom the owner confirmed. A role alone opens nothing. The rule: [money seats](../security/MONEY_SEATS.md).

| What is asked | Where it is tested |
|---|---|
| Records, lists, reports, cards and charts, exports, the template of an import, print and PDF, functions of the books, both versions of the interface and the old address | `finance_reader_acceptance`, `doors`: each door opens for somebody who is confirmed, and for nobody else |
| `Administrator` with the right password, an older session or a key | `administrator` |
| Whoever writes another person's name into the question | `named` |
| The seat ends while a session is open. A key, a token | `ended` |
| Stored reports, exported files, papers of a record, and a second record for the same file | `ready` |
| A paper of a record about money is private: a new file, the copy of one that is public already, an address in a field, a change of `is_private` in the Desk, over the interface, for many at once or by an import. Its address without a session, without a seat, and after the seat ended | `papers` |
| Scheduled reports | `jobs` |
| A confirmation put back in the database, moved to another account, or a password set by somebody else | `forged` |
| The role given in the account, to many at once, by a profile, or as a row in the database | `given` |
| A payment goes its whole way with confirmed people, and everybody else works on | `lawful` |

**Tests that changed, because the rule is stricter now.** In `payment_acceptance`, `company_bank_acceptance` and `money_attack_acceptance` people of finance used an API key for some steps. With a key they are refused now, that is checked, and the step goes on in a session with the password. In `site_code_acceptance` the settings of the books were saved by an administrator who gave the role to the own account. That is refused now and checked, and a confirmed person saves them. No check was taken out.

**A new site:** Frappe's wizard gives its first person every role. Here that person administers the site and gets no role of EGID and none about money. `Administrator` works until the setup is complete, and not after it. The step has a test in `test_finance_readers`.

**Files that were public before** stay as they are. The server counts and names them and changes nothing: `bench --site <site> execute egid_core.money_files.public_ones`. The names are for the owner. A logo and the pictures of goods and suppliers stay public, so no paper belongs there. When a public file is added to a record, the record gets a private copy and the person is told that the first one is still public. On the page of an order in the shop of ERPNext, a customer sees public attachments only, so new ones do not appear there.

**Update:** nobody signs in as `Administrator` after this version. Whoever administers accounts needs an account of their own with the role System Manager **before** the update. If there is none, the server gives one the role: `bench --site <site> add-system-manager <e-mail>`. No migration confirms anybody. After `bench migrate` the server says how many people of finance and audit wait. The owner confirms them one by one. Until then they read no money.
