# EGID0 project structure and release gates

EGID0 is a Frappe v16 application with ERPNext v16, Frappe CRM v16 and MariaDB 11.8. The earlier React and Supabase preview is not part of it. The previous text of this document stays in the git history.

## Where things are

| Path | Responsibility |
|---|---|
| `frappe_app/egid_core/` | The application: records, server rules, API, portal page and Desk scripts |
| `frappe_app/egid_core/www/index.html` | The public interface |
| `frappe_app/egid_core/public/portal/frontend/` | Browser code that talks to the server |
| `frappe_app/egid_core/egid_core/site_items.json` | First contents of the editable public lists |
| `tests/` | Node contract tests and the browser acceptance test |
| `.github/workflows/` | Static, Frappe runtime and browser checks |

## Boundaries

- What the page shows or hides is not authorization. Every action is checked on the server.
- Clients cannot upload files in the first launch.
- Commission invoices stay disabled until a lawyer and an accountant approve them.
- Synthetic data only. EGID1 is never touched.

## Before production

1. Lawyer and accountant approval of rates, contracts and legal pages.
2. Private repository, protected `main`, two-factor sign-in for staff.
3. Hosting, domain, encrypted off-site backups, monitoring and a restore drill on that host.
4. iPhone and desktop trial by real users.
5. Qualified security review and an independent penetration test.

## Restore drill record

On 26 December 2026 a disposable local test site was backed up with its files and restored into a new site, then migrated. All 886 compared tables had the same row counts (37,866 rows). Backup took 4 seconds and restore 53. Session, error and job logs were left out of the comparison. This is a row-count check on synthetic data, not evidence of production recovery.

On 27 December 2026 the same drill was repeated under a different database user: 983 record types, 1,338 accounts and 46 files came back with the same counts, and the 1,917 HTTP checks of that day passed on the restored site. The database file does not hold `encryption_key`. Frappe saves it, with the database password, in `*-site_config_backup.json` beside the backup, and a restore does not put it back. So encrypt that file and keep it apart, and copy the key by hand into the restored site's `site_config.json`, or saved passwords and two-step codes cannot be read.

## Going back to an earlier version

Check out the earlier commit, then run `bench clear-cache` and restart. Without it, sign-in keeps calling code that is no longer there. Everyone signs in once more after the first migration that brings `session_permits.py`.
