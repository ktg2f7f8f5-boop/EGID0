# Operations runbook

**State:** written and tried on a local bench only. No server exists yet. Nothing here allows a deployment: the owner approves each one.

## Environments

| | Staging | Production |
|---|---|---|
| Data | synthetic only | real, after the owner's approval |
| Site, database, Redis, secrets | its own | its own, shared with nothing |
| Address | closed to the public by a password or an address list | public |
| Mail | to a catcher, never to real people | the approved mail service |

## What the server needs

1. Frappe, ERPNext, CRM and MariaDB in the versions of [`frappe-runtime-lock.md`](frappe-runtime-lock.md).
   MariaDB takes [`deploy/mariadb/90-egid.cnf`](../deploy/mariadb/90-egid.cnf). **`transaction_isolation = REPEATABLE-READ` is a condition for running EGID, not advice.** It is also how MariaDB starts.
   Before each step of money EGID asks its own connection. When the level is another one, payments, deals, receipts, confirmations and the owner's recovery stop with "Steps of money are stopped",
   and the refusal is in the governance log under `database_setting`, `guard_payment` or `guard_payment_cancel`. Everything else goes on. `bench migrate` prints a warning.
   Put the value into the file and not only into the running server: `set global` is lost at the next restart.
   `innodb_snapshot_isolation` may be ON or OFF on the server. EGID needs OFF and sets it for each of its own connections. The steps of money check that too.
   The web server is started with `egid_core.wsgi:application`, not with `frappe.app:application`: then the setting is there before the first question to the database. With the other one the first request ends what it has read and begins again.
2. In front of it, a proxy with TLS. Only ports 80 and 443 are open to the internet. MariaDB, Redis, the application port and the live-updates port are not.
3. Processes under a supervisor: web, the **Node** live-updates server (`bench socketio`), the scheduler, and workers for `short`, `default` and `long`. Never `frappe.realtime.server`.
4. `site_config.json`, owned by the bench user, mode 600: `encryption_key`, `egid_owner_user`, `egid_proxy_hops`. It is never in git, in a ticket or in a chat.
   `egid_identity.json` beside it names [the one owner](security/OWNER_RECOVERY.md). `bench backup` does not contain it. It is [saved with the key](#backup-and-restore), encrypted, apart from the copy of the database.
   `egid_owner_user` only gives the role during a migration. The role alone gives nothing.
5. Two-step sign-in for every staff account, and no daily work as Administrator.

## Release

1. Take the exact commit whose four checks passed. Note its SHA.
2. Back up with files, and keep the backup outside the server.
3. `bench get-app` or `git checkout <SHA>`, then `bench build --app egid_core`, `bench --site <site> migrate`, `bench --site <site> clear-cache`, restart every process.
4. Smoke test: sign in as each role, open one asset, send one request, see it arrive live, sign out.
5. Write down the SHA, the time, who approved and who did it.

## Going back

Check out the SHA from before, `bench clear-cache`, restart. If the migration changed data that the older code cannot read, restore the backup from step 2. Everything written since then is lost, so decide within the first hour.

## Backup and restore

- Every day the database with its files, encrypted, to another provider. Keep the binary log as well when less than a day may be lost.
- **The key of the site and the file of the owner are a backup of their own.** `bench backup` leaves `egid_identity.json` out. Without it nobody is the owner after a restore, and without the key no confirmation counts. In the folder of the bench:

  ```
  env/bin/python apps/egid_core/egid_core/owner_secrets.py save sites/<site> /media/keys/<site>-<date>.egid
  ```

  It asks for a passphrase, encrypts the two into one file, and reads the file once more. An older copy is never overwritten, and a place among the sites is refused.
  When: after the owner is named, after **each** recovery (`egid-owner-recovery`), and with each monthly restore. Recoveries and confirmations that ended after the copy count again when an older file is restored, so the newest one is the one to keep.
  Where: on another medium than the copy of the database. The passphrase stands in the owner's password manager, apart from both. Whoever holds the database, this file and the passphrase can become the owner.
- `*-site_config_backup.json` beside each backup holds `encryption_key` and the database password in plain text. Encrypt it and keep it apart from the database file. Keep the key in the owner's password manager as well.
- A restore does not put the two back. After the database stands on the new site, and before anybody signs in:

  ```
  env/bin/python apps/egid_core/egid_core/owner_secrets.py restore sites/<new site> /media/keys/<site>-<date>.egid
  bench --site <new site> clear-cache        # then restart every process
  bench --site <new site> egid-owner-recovery check
  ```

  `check` has to name the owner and say `owner_can_decide: true`. What stood there before is put aside as `….before-<time>`. Take that away once the site works: it holds the old key.
  Without the key, saved passwords and two-step codes are lost and every confirmation is given again. With the key but without the owner file nobody is the owner, and `restore` of [the recovery](security/OWNER_RECOVERY.md) names one again.
- **A restore into a new site leaves the scheduler off**, also when it was on before, and says so in one line only. Then reminders, the log seal, the clearing of ended sessions and the backups stop
  without an error. After every restore: `bench --site <site> enable-scheduler`, then look for a new row in `Scheduled Job Log`.
- Each month restore the newest backup into a new site and compare the counts. A backup that nobody restored is not a backup.
- Proven locally: [`PROJECT_STRUCTURE_AND_RELEASE_GATES.md`](PROJECT_STRUCTURE_AND_RELEASE_GATES.md), "Restore drill record", and [between two separate environments](stages/STAGE-05.md). `owner_restore_acceptance` repeats the restore with the owner on each run of the checks, on one machine. **A second server: NOT TESTED.**

## Watching it

| Watch | How | Call someone when |
|---|---|---|
| The site answers | `GET /api/method/egid_core.api.v1.health.get_health` from outside, each minute | 3 misses |
| Errors | `Error Log` | more than 20 in an hour, or a new title |
| Queue | `RQ Job`, failed and waiting | a job waits longer than 10 minutes |
| Scheduler | `Scheduled Job Log` | nothing for 15 minutes |
| Refused programs and addresses | `logs/egid_shield.log` | a jump |
| Governance seal | "check the seals" on `EGID Governance Log` | any difference, at once |
| Disk, memory, database connections | the host's own tool | 80% |
| TLS certificate | outside check | 14 days before its end |

## When something goes wrong

1. Stop the account first: `User`, clear **Enabled**. Its sessions, live connections, running writes and queued jobs end.
2. If it spreads: `bench --site <site> set-maintenance-mode on`.
3. Keep the logs and a backup before anything is repaired.
4. The owner decides what clients are told. The lawyer decides about the authorities.

## Checklist before the first real client

- [ ] The owner approved the launch in writing
- [ ] Penetration test done, critical and high findings closed
- [ ] Restore tried on another server, with its time written down, and the scheduler on again after it
- [ ] `egid_proxy_hops` checked from two networks
- [ ] Two-step sign-in on for all staff
- [ ] Legal texts and rates approved
- [ ] Deletion periods for personal data approved
- [ ] No synthetic record is left on the production site
- [ ] iPhone trial done
- [ ] Alerts reach a person, tried once
