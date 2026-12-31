# Stage 20: the one owner

**Goal (P0 only):** the role `EGID Owner` alone makes nobody the owner. Nobody takes the place, the sign-in or the reading rights of the owner over the site. There is one written way back, on the server.
**Date:** 28 December 2026 (UTC). **State:** IMPLEMENTED, and tested by ourselves. The results are with the owner, and [their fingerprints here](EVIDENCE-SHA256.md). Merged with PR #168 as `8e85e3cf348dee21dbd1e5f69864d1bc0012288b`. Not reviewed by anybody independent, not accepted by the owner on a running site. Not ready for production.
**Base:** `90b6450bd17b59d8ea38740d3f0fc90376744287`. **Stage 8:** `OPEN`. **`production_ready`:** `false`.

This is not the release gate that is called Stage 8. That one is open.

The state of the work is in [RESUME.md](RESUME.md).

## A correction first

An earlier report said that all GitHub checks of the pull requests #154 and #167 had passed. **That was wrong.** The workflow runs had passed. The separate check "CodeQL" stood on **failure** for both (check runs `161306902883` and `161653899106`, one new alert each), and both were merged with it. The script that decided about a merge read only the workflow runs. It now reads every check run of the commit.

The alerts themselves are [below](#codeql).

## Design in short

- **One name, outside the database.** `sites/<site>/egid_identity.json` holds the owner's account and, for each account, the lowest generation of confirmations that still counts.
- **A signed confirmation.** The money seat (#155) stays the only seat. It now carries a signature with the key of the site over account, roles, state of the account, who decided, when, and generation.
- **One place that answers "what is this person":** `frappe.get_roles`. In a request or a job it names `EGID Owner` only for the account in the file, with an unbroken confirmation, in a session opened with the password.
- **The guards of stages 18 and 19 stay** and are extended, not copied.

All rules for people are in [the one owner of the site](../security/OWNER_RECOVERY.md).

## What is refused now

Each line is tried over HTTP or in a real job, and what is stored is read from the tables afterwards. The comparison with the base commit is with the owner, not here.

| Protected | Part of `owner_role_acceptance` or `owner_identity_acceptance` |
|---|---|
| The owner's account and role, in every way in: record, second API, `client.*`, bulk edit, import, key, job | `record` `keys` `account` `later` |
| The rows of roles, and roles that exclude each other | `rows` |
| Role profiles, the type of a user, domains, deletion of personal data, groups of a directory service (called directly, there is no such server here) | `indirect` |
| The role is not given to another account | `given` |
| A role or a confirmation that was written, copied or put back into the database gives nothing | `forged` `reads` `replay` `functions` |
| Notices, scheduled reports and jobs work for the confirmed owner only | `told` `scheduled` `queued` |
| How the owner signs in, and what weakens the sign-in of the whole site | `sign_in` `ways` |
| Another spelling of the owner's name is the same name | `spelled` |
| Nobody acts as the owner | `keys`, `takeover_acceptance` |
| Two administrators in the same moment | `same_moment` |
| On the server there is one way only, with signatures and a backup | `recovery` |

Frappe refuses a few of these ways by itself. Those lines are "ok" without our guards too and prove nothing about them.

## Requirements and proof

| Requirement | State | Where | Proof |
|---|---|---|---|
| 1. Owner binding that a database record cannot forge | done | `owner_identity.py`, `owner_identity.py` | `forged`, `test_each_part_of_a_confirmation_is_signed` |
| 1. Role elsewhere gives no identity, approval, reading, notice | done | `owner_identity.py`, `owner_identity.py`, `notices.py` | `forged` `reads` `functions` `told` |
| 1. Nobody gives, takes or replaces the role | done | `owner_identity.py`, `owner_identity.py` | `given` `record` `rows` `indirect` |
| 1. No disable, delete, rename | done | `owner_identity.py` | `record` `account` `later` |
| 1. Missing or invalid binding fails closed, with a way back | done | `owner_identity.py`, `owner_identity.py` | `damaged`, `recovery` |
| 2. Owner's self-service with the password again | done, **except the address** | `owner_identity.py`, `api/v1/money_seats.py` | `own` |
| 2. No change of the owner's sign-in by others | done | `owner_identity.py`, `owner_identity.py`, `owner_identity.py` | `sign_in` |
| 2. What weakens the owner's sign-in is blocked | done | `site_code.py` | `ways` |
| 2. Each change on record, without secrets | done | `owner_identity.py` | `own` |
| 3. Reading money needs binding, confirmed seat and password | done | `owner_identity.py`, `owner_identity.py` | `reads` `functions` `sessions` `kept_apart` |
| 4. Sessions and jobs end with the confirmation | done | `owner_identity.py`, `owner_identity.py` | `sessions` `queued` `replay` |
| 5. Recovery on the server only, two signatures, backup, snapshots, all under one lock | done | `owner_recovery.py` | `recovery` |
| 5. A sole owner is never locked out. One person alone is for an emergency only, and confirms nobody while somebody else could sign | done | `owner_recovery.py`, `--alone` | `test_owner_recovery`, `recovery`: also with a forgotten password, a lost phone, a damaged file and no owner at all |
| 5. Tamper-evident record | done | `owner_recovery.py`, `owner_recovery.py` | `test_a_changed_or_missing_recovery_record_shows` |
| 5. A damaged record of an earlier recovery is named, and stops no later one | done | `owner_recovery.py`, `_read_entry` | `test_a_damaged_recovery_record_is_named_and_stops_no_recovery` |
| 5. A copy outside the server | **deferred** | [stage 5](STAGE-05.md) | the owner arranges the storage |
| Review: old rows stay dead | done | `owner_identity.py`, `owner_identity.py` | `replay` |
| Review: exactly one owner | done | `owner_identity.py`, `owner_recovery.py` | `recovery` (two recoveries at once) |
| Review: an upgrade confirms nobody by itself | done | `owner_identity.py`, `owner_recovery.py` | `owner_upgrade_acceptance` |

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

With the ordinary backup, as somebody would really do it (`broken_off_with_backup`, 12 checks): while the copy is read, after it, before the file, and after the file. The process ends, not the electricity. A power cut is not tested.

At no point there are two. A third run changes nothing either. The owner who is locked out and gets a new password in the same step stays locked out until the step is stored whole, and can sign in with the new password from then on. The records of all recoveries still follow one another.

## Two in the same moment

Two people change the same thing, and the database lets one of them win. The other one gets error 1213 (a deadlock) or, on a connection with `innodb_snapshot_isolation = ON`, error 1020. MariaDB has then already undone everything the loser wrote. Whoever swallowed the error and went on would store the second half of a step without the first. So (`conflicts.py`):

| What has to hold | How | Proof |
|---|---|---|
| The whole step is undone | after the error the connection only reads, until a full rollback. A write, a savepoint or a commit raises the error again | `test_whoever_swallows_it_still_stores_nothing`, `test_everything_of_the_step_is_undone` |
| The person gets a clear answer | 409 "Somebody else changed the same thing in the same moment. Nothing of your step was stored. Look at the record again before you repeat it." Also when a function swallowed the error and answered that all went well | `test_the_answer_of_a_request`, `conflict_acceptance:answer` |
| A lock that nobody let go in time (error 1205) undoes one statement only | a step that has written about money stops for good all the same, whoever swallows the error. Any other one stops when it is about to write about money, and otherwise goes on as its own code says | `test_a_step_about_money_does_not_go_on_after_a_lock_that_was_never_let_go`, `test_money_is_not_written_after_a_lock_that_was_never_let_go` |
| It is on record, with its reason | after the rollback, by the connection of its own that all refusals use, under `same_moment` | `test_the_refusal_is_on_record_once_and_only_after_the_rollback`, `answer`: 24 of 24 |
| A record that cannot be written changes nothing | the refusal stands. The record waits in the file, or the log of the server says that it is missing | `test_a_record_that_cannot_be_written_changes_nothing`: three ways to break it |
| No blind repetition | a request is never repeated. A job that lost while it wrote about money is not run again by itself. Other jobs are tried again by Frappe, from their beginning | `test_a_job_about_money_is_not_run_again_by_itself` |
| What runs behind a commit is not part of the step | one piece that loses is undone alone. The others still run | `test_what_runs_after_the_commit_does_not_stop_what_waits_behind_it` |
| Sessions end when they have to | they lose their right to go on in the deciding step itself. The tidying behind the commit is repeated when it loses | `test_what_ends_sessions_does_so_in_its_own_step`, `test_sessions_end_although_their_piece_lost_twice` |
| A confirmation ends when it has to | if the file on the server cannot be written, it loses its signature in the database | `test_a_confirmation_ends_although_the_file_cannot_be_written` |
| One payment for a consultation is recorded once | two receipts that surely meet at one locked row: one is stored, the other refused | `review_attack_acceptance:receipts`, 15 of 15 |

## The database setting this depends on

**ON was built and tested first. Money is safe with it. Ordinary work is not possible with it, so EGID sets OFF for each of its own connections.** The server may start with either value.

This is how the code behaves now. Which setting production uses is not decided.

The same code (`e5878dae`, without the last step) on a server with each value, asked by the application's own connection before and after each run, and after a restart of the database:

| | ON | OFF |
|---|---|---|
| Decisions and revocations at once (`owner_role:same_moment`) | 5 of 5 | 5 of 5 |
| Deals at once (`deal_attack:races`) | 18 of 18 | 18 of 18 |
| Payments, all attacks (`money_attack`) | 284 of 284 | 284 of 284 |
| The owner decides one payment in four windows, 8 times | one decision each, 24 refused with 409 | one decision each, 24 refused with 417 (already decided) |
| **Four people save own work at once, 32 pieces** | **8 stored, 24 had to repeat** | 32 stored at once |
| **24 requests of two clients at once** (`review_attack:same_moment`) | **3 stored** | 24 stored |

**Why OFF is still needed.** All new records of one kind take their number from one counter (`tabSeries`). With ON, whoever looked at anything before another person's number was stored loses the whole step, although the two never touched each other's work. Repeating it by the program would be the blind repetition that must not be. With OFF the second one waits for the number and goes on.

**How it is held.** `conflicts.py` sets it for every connection when it is opened, also for one that is opened again, and for one that was open before the code was loaded. Before each step of money `database_setting.py` asks the connection for this value and for `REPEATABLE-READ`. When one differs, payments, deals, receipts, confirmations and the owner's recovery stop with 403, on record. Reading and other work go on.

**Two configurations are accepted separately, both on a server that starts with ON:**

- *ON baseline*: the connections keep ON. The application has no switch for this. The test environment gets a copy of the code with the two lines taken out that set OFF and ask for it, and the difference is kept with the results.
- *OFF connection candidate*: the code as it is. Every connection sets OFF before its first question: `commands.py` for every program of `bench` (workers, scheduler, console, migration), `egid_core/wsgi.py` for gunicorn, and each reopened connection. If a web server is started with Frappe's own `frappe.app`, the first request ends the transaction that has read already and begins again with OFF. If it cannot be set, the steps of money are refused: `test_a_connection_that_cannot_be_set_takes_no_step_of_money`.

Measured in the server's own log, on a server with ON: gunicorn in both ways, `bench serve`, a worker with a job, the scheduler, `bench execute`, and the console before and after a closed connection.

The results for the last commit are with the owner, not in this repository. Neither of them decides which setting is used in the end.

`@@global` belongs to whoever runs the server. A server with another level of isolation stops the steps of money: `database_setting_acceptance`, 6 of 6 with `READ-COMMITTED`, in CI too.

**Before this stage** only `bench migrate` printed a warning. Our own test server had lost the setting at a restart. On `75192abe` with ON, deals at once were 0 of 18 (one winner each time, but the other one got "HTTP 500"), and payments 281 of 284. In none of the three failures did an attack succeed:

| Check | What happened with ON | Did the attack succeed? |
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
| The jobs that a suite leaves behind are removed before the next one (`tests/queue_ledger.py`, `tests/suite.sh`), on GitHub too | See below. The result of the suite is written down first. No check looks at jobs of an earlier suite |

**Corrected:** this table said before that the queue is emptied only on the machine of the developer, because GitHub begins with an empty site. That was not enough. No worker runs there either, so the jobs of all suites waited together, and on GitHub the suite of the owner's identity stopped where Frappe refuses new jobs. The local run had passed because it took the suites in another order and began with an empty queue.

Now each suite is run by `suite.sh`. It keeps the numbers of all jobs that are there before the suite. Afterwards it removes only those that are new since then, were made for this site in that time and still wait. While a worker or a scheduler runs in the bench it removes nothing. That nobody else uses the web server of the test site in that time is up to whoever runs the suites. All others stay and are counted. The numbers and the kinds, before and after, are printed for each suite. The limit of Frappe is unchanged, and there is no standing worker.

**Which commit GitHub tests:** for a pull request it is GitHub's own merge of the head into the base, and not the head itself. The run writes `egid-tested-commit.json`: the head, the base, the tested commit, the trees of head and tested commit, and the suites that finished. It is in the artifact of the run together with the lines of all suites. When both trees are equal, the files were the same.

### Changed after a separate reading of the code

| Test | Change | Weaker? |
|---|---|---|
| `owner_upgrade_acceptance`: a confirmation from before is confirmed | a second person signs, because one person alone is refused now while somebody else could sign | stricter. That one person is refused is a check of its own |
| `owner_role_acceptance`: the operator who is stopped in the meantime | has an account of their own, because a stopped account loses its session and later checks need the administrator's | no check changed |
| `rights_acceptance` | the request is sent again after the limit is gone | the number is the same. One check is replaced by a stricter one |
| `test_replaced_functions` | the replaced way of sharing is gone from the table together with the function. While a task is made, the question about the owner gets the true answer instead | no. One case is new: whoever is signed in is never meant. That other records are still shared is checked in `owner_identity_acceptance` now |

### Every line taken out of a test that existed before

`git diff 90b6450b -- frappe_app/egid_core/tests tests` shows them. Nothing was taken out of a test in `tests/`, nor out of `company_bank_`, `money_attack_`, `refusal_acceptance` and `test_guards_in_place.py`: there are only new lines.

| File | What was taken out | What stands there now | Is a check weaker? |
|---|---|---|---|
| `deal_attack_`, `payment_`, `tenant_acceptance` | the confirmation of a synthetic person, written with `money_seats.store` (3 places, no check) | `owners.seated`, which also names the owner in the file | no check changed |
| `deal_attack_acceptance` | the scene sets the owner's password with a request, `assert answer.ok` | the scene writes it into the table. The request itself must be refused with 403: `owner_role_acceptance`, `takeover_acceptance` | no. What had to succeed before must fail now |
| `export_`, `template_acceptance` | a key for the owner, made in the normal way (no check) | the same key, made behind the guard | no check changed |
| `messenger_acceptance` | another service for sign-in is opened, and the owner is told | opening it is refused with 403 and nothing is stored. A service that is only prepared is still told to the owner | stricter |
| `rights_acceptance` | "without the limit the role comes back", expected yes | the administrator is asked again after the limit is gone, as before, and gets 403. The check of the limit before it is unchanged | the expectation is turned round, because the specification of this stage says so |
| `site_code_acceptance` | two-step sign-in switched off in three ways: it happens, is on record, and the owner is told | two of the ways are refused with 403, the setting is still on, the attempt is on record. The third one, for a role of others, has the old check, word for word | stricter |
| `takeover_acceptance` | three scenes gave the role through the interface (no check) | that is refused now and is an attack of its own. The scenes write the role into the table | no. Six attacks more, and each names the text that stops it |
| `test_money_seats.py` | three lines about `confirm_from_server`: no right, no reason, and what it stores | the function is gone. In its place the role alone is refused. The command that replaced it is tested for all three: not from the application, not without a reason, and what it records (`recovery`) | no |
| `owner_role_acceptance`, "nobody signs in with a password any more". The file is new in this stage, the check was changed after its first commit | the rule that has to answer: `site_code` | `sign_in_kept`. The attack, the refusal with 403, the record and the unchanged owner are asked for as before | no. Since `sign_in_kept` was added it answers first, so the check named the wrong guard. The older rule in `site_code.py` still protects a site without an owner, and has a test of its own: `test_the_password_stays_the_way_in_also_before_there_is_an_owner`. Each of the two was taken out alone, and its own test noticed |
| `test_asset_steps` (2), `test_contracting`, `test_partners`, `test_request_messages` | the scene made an owner by the role alone | the scene also names the owner on the server (`owners.one_owner`). Every check stands word for word | stricter. Each of the five now also asks that somebody with the role alone is told nothing |
| `test_governance`, the list of direct writes | nothing taken out | four writes of this stage, each looked at. The signature of a confirmation follows a step that has its line in the log. The two deletions of the recovery are in its sealed record, before and after. For the fourth, which ends confirmations when the file cannot be written, the line in the log was missing and is written now | no. A write that is not in the list still fails |
| `rights_`, `tenant_acceptance` | nothing | the test program ends its own transaction before it writes on a row that a request has just changed. With the option ON the database refused the program itself, and the suite ended there | no check changed |

**Mistakes of our own, found on the way:** the first attempt of the base run stopped at a full queue. The recovery could not set a new password for the owner who stands, could not name another owner, and a link from an e-mail was refused by our own guard. All three were found by these tests and repaired before the first commit. The guards compared the owner's name letter by letter, and the database does not: found when the finished code was read once more, shown with an attack, then repaired. The same reading showed that one administrator could have signed a recovery twice, as two spellings of one name. An attack on the user type was aimed at a former owner. All raw output is kept.

## CodeQL

Read only. The list of alerts answers 403 for this account, so the same version (2.27.7) with the same default queries was run on the base commit and on this one, and the check runs were read.

| Alert | Place | Flow | Judgement |
|---|---|---|---|
| #18 `py/clear-text-logging-sensitive-data` | `tests/payment_acceptance.py:433` | a made-up IBAN from `refusal_acceptance.py:19` through `money_attack_acceptance.py:787` into the printed line of a check | test data, no secret |
| #19 `py/clear-text-logging-sensitive-data` | `tests/export_acceptance.py:34` | a made-up marker from `rights_acceptance.py:67` through `_raw()` into the printed line of a check | test data, no secret. Since PR #170 the line shows no answer any more |
| `actions/missing-workflow-permissions` | `.github/workflows/datadog-synthetics.yml:14` | the file names no permissions | real, small. Closed in [stage 24](STAGE-24.md) |

Seven older alerts (#11 to #17) are not found any more in the base commit. Nothing was dismissed. **On this version:** the same three alerts and no new one. Two of them moved down or up by a line or two, because lines above them changed. The check "CodeQL" of the pull request itself is named there.

## What stays open

This repository is public. What is still open, and the remaining risks, go to the owner as a file with its SHA-256 and are not listed here.

- Whoever holds the server is outside prevention, see [the page on the recovery](../security/OWNER_RECOVERY.md).
- `egid_identity.json` is not in `bench backup`. It is saved with the key of the site, encrypted ([how](../OPERATIONS_RUNBOOK.md#backup-and-restore)). With both, the owner and the confirmations stand after a move. Without them nobody is confirmed and the owner is named again on the server.
- No LDAP server, no real e-mail and no SMS gateway here: those settings are refused, and the services themselves were NOT RUN.
- No outside reviewer has seen any of this.
