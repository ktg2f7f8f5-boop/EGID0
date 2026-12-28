"""Ties every session to the state of the accounts behind it, inside the database itself.

A session gets one row here for each account it depends on: its own account, and every account it was opened from
("A opened B, B opened C" gives the session of C three rows). The row points at (name, enabled) of the account with a foreign key.
The moment `enabled` changes or the account is deleted, in whatever way, the database empties the row in that same transaction.
Opening the account again does not fill it, so a session that was open before stays ended.

Why not a trigger: a trigger is stored with the name of its database user, and a backup that holds one cannot be restored
under another database user. A foreign key can.
"""
import time

import frappe
from frappe import _
from frappe.utils import add_to_date, now_datetime

TABLE = "__egid_session_permit"  # no "tab" prefix: not a DocType, so no form, report or API reaches it
ACCOUNT_INDEX = "egid_account_state"


def ensure_table():
    """After install and after every migration. Sessions from before the first run have no row, so everyone signs in once more."""
    if frappe.db.db_type != "mariadb":
        frappe.throw(_("EGID needs a MariaDB database."))
    if not frappe.db.sql("show index from `tabUser` where Key_name=%s", ACCOUNT_INDEX):
        frappe.db.sql_ddl(f"alter table `tabUser` add index `{ACCOUNT_INDEX}` (`name`, `enabled`)")
    if frappe.db.sql("show tables like %s", TABLE.replace("_", r"\_")):
        frappe.db.sql_ddl(f"alter table `{TABLE}` add column if not exists since double null")
        return
    kind = {row.Field: row for row in frappe.db.sql("show full columns from `tabUser` where Field in ('name', 'enabled')", as_dict=True)}
    # Both sides of a foreign key need exactly the same column types.
    frappe.db.sql_ddl(f"""create table `{TABLE}` (
        id bigint not null auto_increment primary key,
        sid varchar(255) not null,
        account {kind["name"].Type} collate {kind["name"].Collation} null,
        enabled {kind["enabled"].Type} null,
        since double null,
        key sid (sid),
        constraint `egid_permit_account` foreign key (account, enabled) references `tabUser` (`name`, `enabled`)
            on update set null on delete set null
    ) engine=InnoDB default character set utf8mb4 collate utf8mb4_unicode_ci""")


def drop_table():
    """Before the app is removed, so nothing keeps pointing at the accounts."""
    frappe.db.sql_ddl(f"drop table if exists `{TABLE}`")


def grant(sid_hash, accounts):
    """Reads the accounts under a lock: a stop that is being stored right now is either seen, or it empties these rows."""
    frappe.db.sql(f"""insert into `{TABLE}` (sid, account, enabled)
        select %s, name, enabled from `tabUser` where name in %s and (enabled = 1 or name = 'Administrator') order by name""",
        (sid_hash, tuple(accounts)))


def _account_key(user):
    return "account:" + user  # never a session: those are hashes


def account_permit(user, lock=""):
    """The permit of the account itself, which its queued work depends on. Any stop empties it, as it empties those of sessions."""
    rows = frappe.db.sql(f"select id, account, since from `{TABLE}` where sid = %s order by id desc limit 1 {lock}", _account_key(user), as_dict=True)
    return rows[0] if rows else None


def renew_account_permit(user):
    """The account is open. Work that was queued before an earlier stop is older than this new permit."""
    current = account_permit(user, "for update")
    if current and current.account:
        return current
    frappe.db.sql(f"delete from `{TABLE}` where sid = %s", _account_key(user))
    frappe.db.sql(f"insert into `{TABLE}` (sid, account, enabled, since) select %s, name, enabled, %s from `tabUser` where name = %s and enabled = 1",
                  (_account_key(user), time.time(), user))
    return account_permit(user, "for update")


def read(sid_hash):
    """The stored session with one row for each account behind it. No rows: the session is gone."""
    return frappe.db.sql(f"""select s.user, p.account, u.enabled from `tabSessions` s
        left join `{TABLE}` p on p.sid = s.sid left join `tabUser` u on u.name = p.account
        where s.sid = %s""", sid_hash, as_dict=True)


def usable(rows, user):
    """Every account behind the session is still there and was never stopped since the session opened."""
    return (bool(rows) and all(row.user == user and row.account and (row.enabled or row.account == "Administrator") for row in rows)
            and user in {row.account for row in rows})


def hold_accounts(accounts):
    """Lock the accounts until this transaction ends, so none can be stopped before it, and return those that are open now.

    Accounts always come before permits: a stop locks them in that order too."""
    rows = frappe.db.sql("select name, enabled from `tabUser` where name in %s order by name lock in share mode", (tuple(sorted(accounts)),))
    return {name for name, enabled in rows if enabled or name == "Administrator"}


def hold_permits(sid_hash):
    """The accounts this session may still use, read past the start of this transaction. An emptied row gives None."""
    return {row[0] for row in frappe.db.sql(f"select account from `{TABLE}` where sid = %s lock in share mode", sid_hash)}


def ended(sid_hashes):
    """Which of these sessions may no longer be used."""
    if not sid_hashes:
        return set()
    rows = frappe.db.sql(f"""select s.sid, s.user, p.account, u.enabled from `tabSessions` s
        left join `{TABLE}` p on p.sid = s.sid left join `tabUser` u on u.name = p.account
        where s.sid in %s""", (tuple(sid_hashes),), as_dict=True)
    stored = {}
    for row in rows:
        stored.setdefault(row.sid, []).append(row)
    return {sid for sid in sid_hashes if not usable(stored.get(sid), stored[sid][0].user if sid in stored else None)}


def sessions_to_end(user=None):
    """Stored sessions that depend on this account, and every one whose permit was emptied. A session that is opening right now is left."""
    return frappe.db.sql(f"""select s.sid, s.user from `tabSessions` s left join `{TABLE}` p on p.sid = s.sid
        where s.user = %(user)s or p.account = %(user)s or (p.id is not null and p.account is null)
            or (p.id is null and s.lastupdate < %(opening)s)
        group by s.sid, s.user""", {"user": user or "", "opening": add_to_date(now_datetime(), minutes=-5)}, as_dict=True)


def sessions_of(user):
    """Stored sessions of this account, and those that were opened from it as somebody else."""
    return frappe.db.sql(f"""select s.sid, s.user from `tabSessions` s left join `{TABLE}` p on p.sid = s.sid
        where s.user = %(user)s or p.account = %(user)s group by s.sid, s.user""", {"user": user}, as_dict=True)


def forget(sid_hashes):
    if sid_hashes:
        frappe.db.sql(f"delete from `{TABLE}` where sid in %s", (tuple(sid_hashes),))


def forget_signed_out():
    """Rows of sessions that ended by signing out or by time."""
    frappe.db.sql(f"delete p from `{TABLE}` p left join `tabSessions` s on s.sid = p.sid where s.sid is null and p.sid not like 'account:%'")
