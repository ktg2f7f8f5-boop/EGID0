"""Money moves only on a connection that behaves as it did in the tests.

Two people may decide on one paper in the same moment. Exactly one of them may win, and the other one has to be refused, whole and on record. That holds with both values of
`innodb_snapshot_isolation`, see conflicts.py. With ON, which is how MariaDB 11.8 starts, it also hits people who do not touch each other's work: all new records of one kind take
their number from one counter, and whoever looked before the other one stored loses everything. Of 24 clients who asked at once, 3 were heard. With OFF they wait for each other, and all are.
So EGID sets OFF for each of its own connections, whatever the server starts with. Here it asks whether that holds, together with `REPEATABLE-READ`, before each step of money.
When it does not, the step stops and says why. See docs/OPERATIONS_RUNBOOK.md
"""
import frappe
from frappe import _

NEEDED = {"innodb_snapshot_isolation": "OFF", "transaction_isolation": "REPEATABLE-READ", "tx_isolation": "REPEATABLE-READ"}


def differs():
    """What this connection does, not what a file says. Asked once for each connection, so again after one was lost. A server that does not know the first setting behaves like OFF."""
    known = getattr(frappe.db, "egid_differs", None)
    if known is None:
        rows = dict(frappe.db.sql("show session variables where variable_name in ('innodb_snapshot_isolation', 'transaction_isolation', 'tx_isolation')"))
        known = {name: value for name, value in rows.items() if value != NEEDED[name]}
        if not rows.keys() & {"transaction_isolation", "tx_isolation"}:
            known["transaction_isolation"] = "unknown"
        frappe.db.egid_differs = known
    return known


def require_safe_database(action=None):
    """Before each step of money, by a person, a job or the server console. Without an action the caller itself keeps the record of its refusals."""
    from egid_core import conflicts

    conflicts.install()  # requests and jobs have it from their beginning, the server console from here
    if wrong := differs():
        if action:
            from egid_core.security import record_refusal

            record_refusal("database_setting", f"{action}: " + ", ".join(f"{name}={value}" for name, value in sorted(wrong.items())))
        frappe.throw(_("Steps of money are stopped: the database server is not set up as EGID needs it. Whoever runs the server finds the setting in the operations runbook."), frappe.PermissionError)
