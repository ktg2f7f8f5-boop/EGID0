"""Controlled finance-policy administration for EGID."""
import frappe


def _require_policy_admin():
    if frappe.session.user == "Guest" or "System Manager" not in set(frappe.get_roles()):
        frappe.throw("اعتماد السياسات المالية متاح لمدير النظام المخول فقط.", frappe.PermissionError)


@frappe.whitelist(methods=["POST"])
def approve_finance_policy(name):
    _require_policy_admin()
    doc = frappe.get_doc("EGID Finance Policy", name)
    if doc.status != "Draft":
        frappe.throw("لا يمكن اعتماد إلا سياسة في حالة مسودة.")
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
        frappe.throw("يمكن إيقاف سياسة معتمدة فقط.")
    doc.status = "Retired"
    doc.save()
    return {"name": doc.name, "status": doc.status}
