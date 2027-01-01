# The one owner of the site, and the way back

> The role `EGID Owner` does not make anybody the owner. The server names one account, and only the server changes that.

**State:** TESTED by its own authors, on synthetic data. Not VERIFIED by anyone independent, not ACCEPTED_BY_OWNER.

## Who is the owner

Somebody counts as the owner when all of this is true at the moment of asking (`egid_core/owner_identity.py`):

1. The account stands in the file `sites/<site>/egid_identity.json` on the server. There is room for one name.
2. Its [`EGID Money Seat`](MONEY_SEATS.md) is confirmed. The seat carries a signature over the account, its roles, its password and keys, who decided and when, made with the key of the site.
3. The seat has the current **generation**. The file keeps the number that counts. It goes up when a seat is confirmed, closed or broken by a link from an e-mail, when the owner changes, and with each recovery. It never goes down.
4. The session was opened with the password. A key, a link, another sign-in service or an impersonation does not count.

A row that somebody writes, copies or puts back in the database therefore gives nothing: the file is not in the database. If the file is missing or damaged, nobody is the owner, and nobody can touch an account with the role either.

Whoever holds the role without being the owner has the name `EGID Owner Unconfirmed` inside the application. It has no rights. It still counts as a role of the staff, so that it is not a way around the separation of roles. This happens in `frappe.get_roles`, where Frappe, ERPNext and the CRM ask what somebody may do, and in the searches for "all people with this role", which decide who gets a notice.

## What the site refuses

Nobody does this to the owner's account, not even `Administrator`: from the Desk, over the API, in bulk, in a job, in an import or by an indirect setting.

- take the role, give it to somebody else, or add a role that excludes it
- stop, delete, rename or merge the account, or turn it into another kind of user
- set its password, address, telephone, recovery link, second step, keys or accounts at other sign-in services
- act as the owner
- weaken the sign-in of the site: second step, password rules, sign-in by e-mail link, another sign-in service, an LDAP server, another mail server or SMS gateway. For a planned change, whoever holds the server sets `egid_allow_site_code` for that time

Each attempt is in the governance log.

**The owner alone** changes the own password, telephone, second step and recovery codes, after typing the password again (it holds for five minutes). All open sessions end, and the change is on record without the values. **The address is the name of the account in Frappe.** Another address is another account, so that goes through `restore` below, for the owner too.

**A forgotten password:** the link from the e-mail works. The confirmation ends with it, because somebody else may have read that e-mail. Then `restore`.

## The emergency step

It needs a shell on the server. No page, key or job can start it. Passwords are asked for on the screen. Never write them into the command. In front of each line: `bench --site <site> egid-owner-recovery`

| What | Command |
|---|---|
| Look, change nothing | `check` |
| The owner is locked out, or the site gets its first or another owner | `restore --account <owner> --operator <you> --second <another person> --reason "<what happened>"` |
| … and the password is forgotten or known to others | add `--set-password`. The owner types it |
| … and the phone with the codes is lost | add `--reset-two-step`. The next sign-in sets it up again |
| The account was stolen, and there is no other owner yet | `revoke --account <owner> --operator <you> --second <another person> --reason "…"` |

**Call the owner back first,** on a number that you knew before.

| Rule | How it is held |
|---|---|
| The operator is a known person | password of an own, enabled administrator account of the site. The user of the server is written down too |
| A second person | the owner who stands now, or another administrator, with their password. Never the account that is being helped |
| The only owner is never locked out for good | `restore` goes with one signature and `--alone "<why>"`. It is for an emergency. The sealed record says how many others could have signed, how many did and how many did not, and the owner, the administrators and the auditors are told that it was one person alone. The backup, the password of the operator, the file and the key of the site are asked for as always, so `--alone` does not go together with `--without-backup` |
| One person alone confirms nobody while somebody else could sign | `confirm --alone` is refused then. It goes only on a site where nobody else could sign, that is, no owner and no other enabled administrator |
| Nobody slips in between | who could sign, the signatures, the decision, the backup and the change happen under one lock. Who could sign is counted once more when the backup is done, and the rows it depends on are held until the change is stored |
| There is never a second owner | `restore` on another account ends the one before in the same step |
| A backup first | a new copy is taken, read to its end, and its SHA-256 is recorded. Without one only `restore` goes on, with `--without-backup "<why>"` and a second person. **Use it only when the copy cannot be made** (no space, a damaged table) **and the site cannot wait**: from that step there is no way back. Copy the database by hand first if that is possible at all |
| All or nothing | the change and its record are stored together. The file on the server is written last. If the server stops between the two, nobody is the owner, and the same command is run again |

`restore` also takes away keys, limits to single records, limits of sign-in, and roles that exclude the owner. All sessions end. Administrators, auditors and both owners get a notice.

**If the command is broken off**, by a restart, a full disk or a lost connection: run the same command again. Until then there is one owner or none, never two, and nobody loses a way to sign in. `STAGE-20.md` lists each point.

## After an update from a version without this rule

`bench migrate` confirms nobody. It prints who waits.

1. `candidates` lists each confirmation from before: account, roles, who decided, whether the governance log knows it, and whether the account changed since.
2. Look at each one. Ask the person if in doubt.
3. `confirm --account <account> --seat <name from the list> --operator <you> --second <another person> --reason "…"`, one at a time, the owner first.

The command refuses a confirmation that the governance log does not know, one whose account changed afterwards, and a second owner. Until then the owner signs in as always and cannot see or decide anything about money.

## Jobs and reports in the owner's name

- A job that the owner starts gets a signed note: this account, this generation, signed in with the password. Without the note, or after the generation went up, the job has no rights of an owner.
- The owner's own scheduled reports are started by the server without a session. They go out as long as the confirmation holds. When it breaks, they stop, and once a day the owner, the administrators and the auditors are told, with the number of reports.

## The record

Each recovery is written into the governance log at once: who, why, before, after, backup. It carries a seal made with the key of the site over this record **and** the seal of the recovery before it. The security log of the server gets the same seal. `check` lists records that were changed or whose neighbour is missing.

This is **tamper-evident, not unchangeable**. A change without the key shows. Whoever has both the database and the key of the site can write a new chain. A copy outside this server would show that too. It is [still to come](../stages/STAGE-05.md).

## Limits

- **Whoever holds the server or the password of the database is outside this protection.** They can stop the owner. With the database alone they cannot become the owner. With the file and the key of the site they can.
- `bench backup` does not contain `egid_identity.json`. It is saved with the key of the site, encrypted ([how](../OPERATIONS_RUNBOOK.md#backup-and-restore)), apart from the copy of the database. With both, the owner and the confirmations stand after a move. Without them nobody is confirmed, and `restore` names the owner again.
- An older copy of that file brings back what stood at its time, also an owner who was taken away since. So it is saved anew after each recovery, and `check` is run after each restore.
- **The two signatures are two passwords and no second factor.** Whoever knows the passwords of two administrators and has a shell on the server can use this command. A second step on a telephone is not asked for here, on purpose: a lost telephone is one of the reasons for a recovery.
- **What is on the disk after a power cut.** The file is written, stored, given its name, and then its folder is stored too. A file system that cannot store a folder (it answers `EINVAL` or `ENOTSUP`) keeps the name as safely as it can by itself. Any other error fails the step, and the command says what the file names now. A killed process is tested at each point. A real power cut is **not tested**.
- This page is about the owner only.
- The other remaining risks are with the owner and not in this public repository.
