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
| Scheduled reports | `jobs` |
| A confirmation put back in the database, moved to another account, or a password set by somebody else | `forged` |
| The role given in the account, to many at once, by a profile, or as a row in the database | `given` |
| A payment goes its whole way with confirmed people, and everybody else works on | `lawful` |

**Tests that changed, because the rule is stricter now.** In `payment_acceptance`, `company_bank_acceptance` and `money_attack_acceptance` people of finance used an API key for some steps. With a key they are refused now, that is checked, and the step goes on in a session with the password. In `site_code_acceptance` the settings of the books were saved by an administrator who gave the role to the own account. That is refused now and checked, and a confirmed person saves them. No check was taken out.

**Update:** nobody signs in as `Administrator` after this version. Whoever administers accounts needs an account of their own with the role System Manager **before** the update. If there is none, the server gives one the role: `bench --site <site> add-system-manager <e-mail>`. No migration confirms anybody. After `bench migrate` the server says how many people of finance and audit wait. The owner confirms them one by one. Until then they read no money.
