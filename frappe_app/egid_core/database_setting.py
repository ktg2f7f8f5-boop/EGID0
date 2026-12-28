"""Money moves only on a database that behaves as it did in the tests.

Two people may decide on one paper in the same moment. The second one has to wait for the first, and then read what the first one stored.
MariaDB does that with `innodb_snapshot_isolation = OFF` and `REPEATABLE-READ`. With ON, which is how 11.8 starts, the second one gets error 1020
instead. Nothing was booked twice in our tests then either, but the request ends in an error of the database, and the log knows only "HTTP 500" and no reason.
Every protection was tested with these values. So a server that is set up otherwise takes no step of money at all, and says why. See docs/OPERATIONS_RUNBOOK.md
"""
import frappe
from frappe import _

NEEDED = {"innodb_snapshot_isolation": "OFF", "transaction_isolation": "REPEATABLE-READ", "tx_isolation": "REPEATABLE-READ"}


def differs():
    """What this connection does, not what a file says. Asked once in a request. A server that does not know the first setting behaves like OFF."""
    known = getattr(frappe.local, "egid_database_differs", None)
    if known is None:
        rows = dict(frappe.db.sql("show session variables where variable_name in ('innodb_snapshot_isolation', 'transaction_isolation', 'tx_isolation')"))
        known = {name: value for name, value in rows.items() if value != NEEDED[name]}
        if not rows.keys() & {"transaction_isolation", "tx_isolation"}:
            known["transaction_isolation"] = "unknown"
        frappe.local.egid_database_differs = known
    return known


def require_safe_database(action=None):
    """Before each step of money, by a person, a job or the server console. Without an action the caller itself keeps the record of its refusals."""
    if wrong := differs():
        if action:
            from egid_core.security import record_refusal

            record_refusal("database_setting", f"{action}: " + ", ".join(f"{name}={value}" for name, value in sorted(wrong.items())))
        frappe.throw(_("Steps of money are stopped: the database server is not set up as EGID needs it. Whoever runs the server finds the setting in the operations runbook."), frappe.PermissionError)
