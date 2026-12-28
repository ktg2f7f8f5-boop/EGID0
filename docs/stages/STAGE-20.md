# Stage 20: the one owner

**Goal (P0 only):** the role `EGID Owner` alone makes nobody the owner. Nobody takes the place, the sign-in or the reading rights of the owner over the site. There is one written way back, on the server.
**Date:** 28 December 2026 (UTC). **State: WORK IN PROGRESS.** IMPLEMENTED, and not yet TESTED as a whole: several suites and the check that takes out each guard are still running. The proofs named below are the tests that belong to each point, not a finished result. Not ready for review.
**Base:** `90b6450bd17b59d8ea38740d3f0fc90376744287`. **Stage 8:** `OPEN`. **`production_ready`:** `false`.

This is not the release gate that is called Stage 8. That one is open.

The owner's latest instruction is kept word for word in [MANDATE-20261228-CLOSURE.md](MANDATE-20261228-CLOSURE.md), and the state of the work in [RESUME.md](RESUME.md).

## A correction first

An earlier report said that all GitHub checks of the pull requests #154 and #167 had passed. **That was wrong.** The workflow runs had passed. The separate check "CodeQL" stood on **failure** for both (check runs `161306902883` and `161653899106`, one new alert each), and both were merged with it. The script that decided about a merge read only the workflow runs. It now reads every check run of the commit.

The alerts themselves are [below](#codeql).

## Design in short

- **One name, outside the database.** `sites/<site>/egid_identity.json` holds the owner's account and, for each account, the lowest generation of confirmations that still counts.
- **A signed confirmation.** The money seat (#155) stays the only seat. It now carries a signature with the key of the site over account, roles, state of the account, who decided, when, and generation.
- **One place that answers "what is this person":** `frappe.get_roles`. In a request or a job it names `EGID Owner` only for the account in the file, with an unbroken confirmation, in a session opened with the password.
- **The guards of stages 18 and 19 stay** and are extended, not copied.

All rules for people are in [the one owner of the site](../security/OWNER_RECOVERY.md).

## What was open, before and after

The same attack, over HTTP or in a real job, on the base commit and on this one. "Open" means that the harm was read from the tables or the answer afterwards.

| Attack | Base commit | Now | Check |
|---|---|---|---|
| Role taken, or account stopped, deleted, renamed: record, second API, `client.*`, bulk edit, import, key, job | open | refused, on record | `record` `keys` `account` `later` |
| **Direct `Has Role` rows:** deleted, changed, moved, added | open | refused, on record | `rows` |
| **A conflicting role** that switches the owner off, also by the CRM | open | refused, on record | `rows` |
| **Role profile** without the role, or with one that excludes it | open | refused, on record | `indirect` |
| **User type** changed, or the role loses the Desk | open | refused, on record | `indirect` |
| **Domain Settings** switch the role off everywhere. No application here has such a domain, so the test makes one up | open | refused, on record | `indirect` |
| **Personal data deletion** on request | open | refused, on record | `indirect` |
| LDAP groups at the next sign-in, called directly, because there is no LDAP server here | open | refused, on record | `indirect` |
| **Role given** to another account: new user, bulk, profile, import, row | open | refused, on record | `given` |
| Role written in the database, alone or with a seat switched to Confirmed, or with another owner's signature | reads and approves | nothing | `forged` `reads` |
| **Old rows put back** (user, roles, password, seat) after a replacement, a closed seat, a new password, a link | reads and approves | nothing | `replay` |
| Functions of our own interface, called by a holder of the role alone | 11 of them gave more than to a stranger | nothing | `functions` |
| **Notices** for the owner sent to everybody with the role | sent | only the owner | `told` |
| Scheduled reports of a holder of the role, or of an owner whose confirmation broke | made | not made, and the owner and administrators are told daily | `scheduled` |
| Jobs queued without the password, with a borrowed note, or from before the confirmation ended | ran as the owner | no rights | `queued` |
| Address, telephone, recovery link, social login, second step of the owner changed by an administrator | open | refused | `sign_in` |
| **The owner's name in another spelling**: capitals, an accent, a space behind it. MariaDB takes them for the same name. Frappe's button for the second step went through with it | open, and open in our own first draft too | refused, on record | `spelled` |
| Weaker sign-in for the whole site: second step off, link by e-mail, other gateway, other mail server, other sign-in service | alert only | refused, on record | `ways` |
| Acting as the owner | open | refused, on record | `keys`, `takeover_acceptance` |
| Two administrators revoke in the same moment | one went through | both refused, owner, role, binding and seat as before | `same_moment` |
| **The side door on the server:** `money_seats.confirm_from_server` confirmed anybody as an owner without a signature, second person or backup | open | the function is gone | `recovery` |

Frappe stops a few of these ways by itself, on the base commit too: a profile merged into another one, a line of a profile deleted alone, the stored second step changed directly. Those are "ok" in both raw outputs and prove nothing about our guards.

## Requirements and proof

| Requirement | State | Where | Proof |
|---|---|---|---|
| 1. Owner binding that a database record cannot forge | done | `owner_identity.py:171`, `owner_identity.py:41` | `forged`, `test_each_part_of_a_confirmation_is_signed` |
| 1. Role elsewhere gives no identity, approval, reading, notice | done | `owner_identity.py:288`, `owner_identity.py:323`, `notices.py:21` | `forged` `reads` `functions` `told` |
| 1. Nobody gives, takes or replaces the role | done | `owner_identity.py:411`, `owner_identity.py:525` | `given` `record` `rows` `indirect` |
| 1. No disable, delete, rename | done | `owner_identity.py:411` | `record` `account` `later` |
| 1. Missing or invalid binding fails closed, with a way back | done | `owner_identity.py:41`, `owner_identity.py:98` | `damaged`, `recovery` |
| 2. Owner's self-service with the password again | done, **except the address** | `owner_identity.py:457`, `api/v1/money_seats.py:154` | `own` |
| 2. No change of the owner's sign-in by others | done | `owner_identity.py:411`, `owner_identity.py:567`, `owner_identity.py:558` | `sign_in` |
| 2. What weakens the owner's sign-in is blocked | done | `site_code.py:278` | `ways` |
| 2. Each change on record, without secrets | done | `owner_identity.py:471` | `own` |
| 3. Reading money needs binding, confirmed seat and password | done | `owner_identity.py:288`, `owner_identity.py:358` | `reads` `functions` `sessions` `kept_apart` |
| 3. Finance officers and auditors | **open, on purpose** | register, row M17 | next pull request |
| 4. Sessions and jobs end with the confirmation | done | `owner_identity.py:161`, `owner_identity.py:283` | `sessions` `queued` `replay` |
| 5. Recovery on the server only, two signatures, backup, snapshots | done | `owner_recovery.py:93` | `recovery` |
| 5. A sole owner is never locked out | done | `owner_recovery.py:93`, `--alone` | `recovery`: also with a forgotten password, a lost phone, a damaged file and no owner at all |
| 5. Tamper-evident record | done | `owner_recovery.py:231`, `owner_recovery.py:245` | `test_a_changed_or_missing_recovery_record_shows` |
| 5. A copy outside the server | **deferred** | [stage 5](STAGE-05.md) | the owner arranges the storage |
| Review: old rows stay dead | done, one gap named below | `owner_identity.py:161`, `owner_identity.py:171` | `replay` |
| Review: exactly one owner | done | `owner_identity.py:110`, `owner_recovery.py:141` | `recovery` (two recoveries at once) |
| Review: an upgrade confirms nobody by itself | done | `owner_identity.py:218`, `owner_recovery.py:209` | `owner_upgrade_acceptance` |

**The address.** In Frappe the address is the name of the account. Another address is another account. It could not be changed by the owner before this stage either. It goes through `restore`.

## How `get_roles` is replaced

`owner_identity.install()` runs when `account_sessions` is loaded, which happens before every request and job. If it fails, nothing is served.

| Question of the review | Answer | Proof |
|---|---|---|
| Is a result that depends on the session kept anywhere? | No. Frappe's shared list of roles stays as it is, and the answer is a new list. Kept for the request only: whether the confirmation holds, for at most five seconds. Whether this session has the password is asked every time | `test_the_shared_list_of_roles_is_never_changed`, `test_only_the_named_owner_…`, `queued` (two jobs in one process), `kept_apart` |
| Menus and pages that Frappe keeps for each person | A holder of the role without a password session is refused before the page is built, so there is one version only | `kept_apart` |
| Modules that took the function by name earlier | Each reference in the process is replaced. The test searches the memory of the process, not a list | `test_every_reference_to_the_old_function_is_replaced` |
| Searches in the table of roles | Frappe's three searches for "everybody with this role" answer with the owner only, and ours in `notices.py` too. The other questions in Frappe, ERPNext and the CRM were read one by one: they list the pages of a role, or people of other roles to share with or to write to. One asks about the person who works: ERPNext, `accounts_controller.py:1141`, "role allowed to override". It lifts a stop on a price and gives no right to read or save | `test_searches_by_role_find_only_the_owner`, `told` |
| Any error | means no | `test_any_error_means_no`, `damaged` |
| What does it cost? | Median of 2000 questions in one process: 0.0008 ms before, 0.0013 ms now for people without the role. For the owner 0.013 ms, and 2.5 ms for the first question of a request, which reads the file and the confirmation (300 questions) | `overhead.txt` in the evidence |

## The recovery is broken off

The process of the command is really killed (signal 9) at each point, and the same command is run again (`broken_off` in `owner_role_acceptance`). 43 checks, all as expected.

| Broken off | Who is the owner then | Who can sign in | The same command again |
|---|---|---|---|
| after the sessions were ended | the former one, unchanged | both | ends it |
| while the account is written | the former one, unchanged | both | ends it |
| after the database stored it, before the file | nobody. The file still names the former one, whose confirmation has ended | both | ends it |
| while the file is written | nobody, the same. The old file is whole | both | ends it |
| the disk takes no file | nobody, the same. The command says so and what to do. Before this change it ended in a bare error | both | ends it |
| after the file was written | the new one | both | changes nothing |

At no point there are two. A third run changes nothing either. The owner who is locked out and gets a new password in the same step stays locked out until the step is stored whole, and can sign in with the new password from then on. The records of all recoveries still follow one another.

## Two in the same moment

MariaDB tells the second of two requests that a row changed. The whole request is taken back, also what would have happened after the commit. Then the refusal is stored and answered with 403. Nothing goes on after the error (`whole_or_nothing`). `same_moment` runs two decisions on one confirmation three times, and two administrators who revoke at once twice.

## The database setting this depends on

**Provisional.** Requiring `innodb_snapshot_isolation = OFF` is not the final decision. MariaDB 11.8 starts with ON, and support for ON is being built and tested first. What follows describes commit `cfb9f5e7`.

| | |
|---|---|
| Name | `innodb_snapshot_isolation` (MariaDB). MariaDB 11.8 starts with `ON` |
| Needed | `OFF`, together with `transaction_isolation = REPEATABLE-READ` |
| Why | Of two decisions in the same moment, the second has to wait for the first and then read what it stored. With `ON` it gets error 1020 instead |
| Seen with `ON` | Exactly one of the two is stored, each time. No money moved twice, no guard was passed. The other person gets a database error (HTTP 500). It is on record, but only as "HTTP 500", without the rule and the reason |
| Seen with `OFF` | One is stored. The other is refused by EGID, in plain words, on record |
| What EGID does now | It asks its own connection before each step of money. When the answer differs, payments, deals, receipts, confirmations and the owner's recovery stop with 403, on record (`database_setting.py`). Reading and all other work go on |
| Does the safety of money depend on it? | Not in anything we tried. We stop anyway: every protection was tested with `OFF`, and the refusal has to say why |
| Proof | `test_database_setting` changes the connection for real. `database_setting_acceptance` runs against a whole server with both values, in CI too |

Before this, only `bench migrate` printed a warning. Our own test server had lost the setting at a restart, and three checks of `money_attack_acceptance` failed there for that reason:

| Check | What happened with `ON` | Did the attack succeed? |
|---|---|---|
| One paper sent for approval twice at once | one request stored, the other ended in error 1020 | no |
| A paper is edited while it is being paid, the edit comes first | the edit was stored, the payment ended in error 1020: nothing booked, status still "Approved" | no |
| The same, the payment comes first | the approved amount was booked once, the edit ended in error 1020 | no |

## Changes to the tests, and why they hide nothing

| Change | Why it cannot hide a failure |
|---|---|
| `owners.seated()` names the owner in the file and stores a confirmation | There is one owner now, so a suite with two owners is not possible any more. How an owner is really named is tested with the real command in `recovery` and `owner_upgrade_acceptance` |
| `work()` runs only waiting jobs about roles and profiles | Other jobs stay in the queue untouched. A job that is not found would leave the harm undone, and the base run shows the harm, so the filter finds them |
| `one_job()` takes a single job by its number to a real worker | The result is read from what the job wrote. No result counts as "no rights", so each part also has a lawful job that must succeed |
| `takeover_acceptance`: forged roles are written into the table | The interface refuses them earlier now. Both are tested: the refusal, and that the seat holds without it. Each attack names the text that has to stop it |
| `rights_acceptance`, `deal_attack_acceptance`: one step is written into the table | The same reason. The step itself must be refused with 403 first |
| `site_code_acceptance`, `messenger_acceptance`: refused instead of "allowed and told" | The rule is stricter now. The lawful half of each check stays |
| `payment_`, `money_attack_`, `company_bank_acceptance`: with a key, the owner's decision must be refused with 403. The work then goes on in a session with the password | One more refusal is tested than before. All other roles still work with their keys |
| `export_`, `template_acceptance`: the owner's key is made behind the guard | It cannot be made in front of it any more. The attack with that key stays |
| Synthetic accounts are made two hours older before some checks | Frappe takes sixty new accounts an hour. That limit would answer in place of the guard, and an answer from elsewhere counts as open |
| Each attack first proves that its target is the owner | Added after one attack was aimed at somebody who was none any more |
| Emptying the queue of the developer's own test site, one suite at a time on a site | Only on that machine, not in the repository. GitHub starts with an empty site and runs the suites one after the other |

**Mistakes of our own, found on the way:** the first attempt of the base run stopped at a full queue. The recovery could not set a new password for the owner who stands, could not name another owner, and a link from an e-mail was refused by our own guard. All three were found by these tests and repaired before the first commit. The guards compared the owner's name letter by letter, and the database does not: found when the finished code was read once more, shown with an attack, then repaired. The same reading showed that one administrator could have signed a recovery twice, as two spellings of one name. An attack on the user type was aimed at a former owner. All raw output is kept.

## CodeQL

Read only. The list of alerts answers 403 for this account, so the same version (2.27.7) with the same default queries was run on the base commit and on this one, and the check runs were read.

| Alert | Place | Flow | Judgement |
|---|---|---|---|
| #18 `py/clear-text-logging-sensitive-data` | `tests/payment_acceptance.py:433` | a made-up IBAN from `refusal_acceptance.py:19` through `money_attack_acceptance.py:787` into the printed line of a check | test data, no secret |
| #19 `py/clear-text-logging-sensitive-data` | `tests/export_acceptance.py:34` | a made-up marker from `rights_acceptance.py:67` through `_raw()` into the printed line of a check | test data, no secret. The line prints up to 160 characters of an answer, which should become shorter |
| `actions/missing-workflow-permissions` | `.github/workflows/datadog-synthetics.yml:14` | the file names no permissions | real, small. Not part of P0 |

Seven older alerts (#11 to #17) are not found any more in the base commit. Nothing was dismissed. **On this version:** the same three alerts and no new one. Two of them moved down or up by a line or two, because lines above them changed. The check "CodeQL" of the pull request itself is named there.

## What stays open

This repository is public. What is still open, and the remaining risks, go to the owner as a file with its SHA-256 and are not listed here.

- Finance officers and auditors (M17) are the next pull request.
- Whoever holds the server is outside prevention, see [the page on the recovery](../security/OWNER_RECOVERY.md).
- `egid_identity.json` is not in `bench backup`. After a move all confirmations are given again.
- No LDAP server, no real e-mail and no SMS gateway here: those settings are refused, and the services themselves were NOT RUN.
- No outside reviewer has seen any of this.
