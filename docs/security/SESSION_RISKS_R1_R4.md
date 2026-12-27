# Session risks R1 to R4: before and after

**Date:** 27 December 2026. **State:** TESTED. Not reviewed by an outside specialist, and not accepted by the owner yet.

The same script ran on the old code (`8eb8bf28`) and on the new code, on a disposable site, with synthetic accounts, real HTTP sessions
and real live connections. Old: 23 of 38 cases open. New: 0 of 38. The lasting versions of these cases are S09, S10 and S11 in
`tests/tenant_acceptance.py`, `test_account_sessions.py` and `tests/egid-live-updates.test.mjs`.

## How it works now

A session gets one row in `__egid_session_permit` for each account behind it: its own, and every account it was opened from. The row
points at `(name, enabled)` of the account with a foreign key, `on update set null on delete set null`. When `enabled` changes, in any
way, the database empties the row in that same transaction. Opening the account again does not fill it.

| Risk | What happened | What changed | Tried to get around it |
|---|---|---|---|
| R1 | A write waited for a lock, the account was stopped, and the write was stored with answer 200 | Every write of a signed-in person is checked again inside its own transaction, just before it is stored. The accounts stay locked until then | Stop and start again, all sessions signed out, one role taken, a write as another user, opening a new session while being stopped |
| R2 | A connection opened as another user stayed open. One of a person stopped in the database stayed up to 5 minutes | EGID keeps its own list of connections, closes by session, asks right after a connection opens, and every 2 seconds for all of them | 12 connections opened at the moment of the stop, 12 more while the site's room was dropped again and again |
| R3 | Stopped and opened again in the database: the old session worked | The foreign key | The old session put back in the cache |
| R4 | A opened B, B opened C, A was stopped in the database: C worked | One row for each account of the chain | The second person stopped, and a write before any other request |

What must not change was checked each time: a stop that is rolled back ends nothing, another change of the account ends nothing, the
neighbour and the other people's own sessions stay, a new sign-in works, and people can stop their own account.

## Why a foreign key and not a trigger

Both were tried on MariaDB 11.8 in throw-away databases. Both end the session in the same transaction, and both respect a rollback.
A trigger is stored with the name of its database user, so **a backup that holds one could not be restored under another database user**.
The foreign key could.

## What to know before running it

- **Everyone signs in once more** after the first migration, because sessions from before it have no row.
- Going back to the version before needs `bench clear-cache`, or signing in fails until then.
- If a later Frappe version changes the type of `User.name` or `User.enabled`, its migration stops with a clear error. Run
  `egid_core.session_permits.drop_table`, migrate, and the table comes back by itself.
- `set foreign_key_checks = 0` goes around it. Only someone with the database password can do that. An account that stays stopped is still refused.
- A job that a stopped account left in the queue is refused, and one that is running stores nothing more. A job that tries again is checked again. Repeated work of the scheduler runs as Administrator and belongs to no person, so stopping an account does not stop it. If the account is opened again before the job starts, the job runs.
- What a request sends outside before it stores (a mail server, another system) is not taken back. EGID queues mail in the same transaction.
