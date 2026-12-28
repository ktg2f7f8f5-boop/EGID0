"""Money moves only on a database that behaves as it did in the tests.

Two people may decide on one paper in the same moment. Exactly one of them may win, and the other one has to be refused, whole and on record.
With `innodb_snapshot_isolation = OFF` the second one waits, reads what the first one stored, and is refused by EGID. With ON, which is how MariaDB 11.8
starts, the database itself refuses the second one, see conflicts.py. Both were tested on the same code. What both need is `REPEATABLE-READ`: a weaker level
was never tested. So a server with one takes no step of money at all, and says why. See docs/OPERATIONS_RUNBOOK.md
"""
import frappe
from frappe import _

NEEDED = {"innodb_snapshot_isolation": ("ON", "OFF"), "transaction_isolation": ("REPEATABLE-READ",), "tx_isolation": ("REPEATABLE-READ",)}


def differs():
    """What this connection does, not what a file says. Asked once in a request. A server that does not know the first setting behaves like OFF."""
    known = getattr(frappe.local, "egid_database_differs", None)
    if known is None:
        rows = dict(frappe.db.sql("show session variables where variable_name in ('innodb_snapshot_isolation', 'transaction_isolation', 'tx_isolation')"))
        known = {name: value for name, value in rows.items() if value not in NEEDED[name]}
        if not rows.keys() & {"transaction_isolation", "tx_isolation"}:
            known["transaction_isolation"] = "unknown"
        frappe.local.egid_database_differs = known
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
