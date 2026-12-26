"""What a client is looking for: one editable record per client account."""
import frappe
from frappe import _
from frappe.utils import flt

DOCTYPE = "EGID Client Requirement"
CHOICES = ("investor_type", "asset_type", "transaction_type", "industrial_activity", "first_city", "second_city", "funding_status")
NUMBERS = ("minimum_area_sqm", "maximum_budget")
FIELDS = (*CHOICES, *NUMBERS, "details")


@frappe.whitelist(methods=["GET"])
def get_my_requirement():
    from egid_core.security import require_egid_client

    user = require_egid_client("client_requirement_read")
    return frappe.db.get_value(DOCTYPE, {"client_user": user}, FIELDS, as_dict=True) or {}


@frappe.whitelist(methods=["POST"])
def save_my_requirement(requirement):
    from egid_core.security import limit_submissions, require_egid_client

    user = require_egid_client("client_requirement_write")
    values = frappe.parse_json(requirement)
    if not isinstance(values, dict):
        frappe.throw(_("Invalid requirement details."))
    limit_submissions("client_requirement")
    existing = frappe.db.get_value(DOCTYPE, {"client_user": user})
    doc = frappe.get_doc(DOCTYPE, existing) if existing else frappe.new_doc(DOCTYPE)
    doc.client_user = user
    for field in CHOICES:
        doc.set(field, str(values.get(field) or "").strip()[:140])
    for field in NUMBERS:
        doc.set(field, flt(values.get(field)))
    doc.details = str(values.get("details") or "").strip()[:2000]
    doc.save(ignore_permissions=True)
    return {"name": doc.name}
