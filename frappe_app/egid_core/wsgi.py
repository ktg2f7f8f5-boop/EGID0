"""The web server of a real site: `gunicorn egid_core.wsgi:application` in place of `frappe.app:application`, see docs/OPERATIONS_RUNBOOK.md

`frappe.app` alone asks the database twice before it loads the code of any app. Started in this way the setting of conflicts.py is there before the first connection.
Somebody who starts `frappe.app` is not less safe: conflicts.install() ends the transaction that has read already, before the work of the first request begins."""
from egid_core import conflicts

conflicts.own_connections()

from frappe.app import application  # noqa: E402, F401
