"""Every bank account of a supplier and whether its approval is on record. An account without one cannot be paid."""
import frappe
from frappe import _

from egid_core.master_data import PAYEE, approval_state


def execute(filters=None):
    rows = frappe.get_all("Bank Account", {"party_type": "Supplier"}, ["name", "party", "disabled", "creation", *PAYEE], order_by="party asc, creation desc", limit=0)
    order = {"Changed After Approval": 0, "Never Approved": 1, "Approved": 2, "Closed": 3}
    data = [{"supplier": row.party, "account": row.name, "bank": row.bank, "created": row.creation, "state": approval_state(row)} for row in rows]
    wanted = (filters or {}).get("state")
    data = sorted((row for row in data if not wanted or row["state"] == wanted), key=lambda row: order[row["state"]])
    for row in data:
        row["state"] = _(row["state"])
    return [
        {"fieldname": "supplier", "label": _("Supplier"), "fieldtype": "Link", "options": "Supplier", "width": 220},
        {"fieldname": "account", "label": _("Bank Account"), "fieldtype": "Link", "options": "Bank Account", "width": 260},
        {"fieldname": "bank", "label": _("Bank"), "fieldtype": "Link", "options": "Bank", "width": 160},
        {"fieldname": "created", "label": _("Created On"), "fieldtype": "Datetime", "width": 160},
        {"fieldname": "state", "label": _("Approval"), "fieldtype": "Data", "width": 180},
    ], data
