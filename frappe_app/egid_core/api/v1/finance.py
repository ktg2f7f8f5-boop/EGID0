"""Controlled finance-policy administration for EGID."""
import frappe
from frappe import _


def _require_policy_admin():
    from egid_core.security import require_system_manager
    return require_system_manager("finance_policy_administration")


@frappe.whitelist(methods=["POST"])
def approve_finance_policy(name):
    _require_policy_admin()
    doc = frappe.get_doc("EGID Finance Policy", name)
    if doc.status != "Draft":
        frappe.throw(_("لا يمكن اعتماد إلا سياسة في حالة مسودة."))
    from egid_core.governance import refuse_self_approval
    refuse_self_approval(doc)
    doc.status = "Approved"
    doc.approved_by = frappe.session.user
    doc.approved_on = frappe.utils.now_datetime()
    doc.save()
    return {"name": doc.name, "status": doc.status, "approved_by": doc.approved_by,
            "approved_on": str(doc.approved_on)}


@frappe.whitelist(methods=["POST"])
def retire_finance_policy(name):
    _require_policy_admin()
    doc = frappe.get_doc("EGID Finance Policy", name)
    if doc.status != "Approved":
        frappe.throw(_("يمكن إيقاف سياسة معتمدة فقط."))
    doc.status = "Retired"
    doc.save()
    return {"name": doc.name, "status": doc.status}
