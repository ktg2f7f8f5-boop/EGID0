import frappe
from frappe.utils import now_datetime


def _require_role(role):
    from egid_core.security import require_finance_operator, require_owner_approver

    if role == "EGID Finance Officer":
        return require_finance_operator("consultation_finance_review")
    if role == "EGID Owner":
        return require_owner_approver("consultation_owner_approval")
    user = frappe.session.user
    roles = set(frappe.get_roles(user))
    if user in {"Guest", "Administrator"} or role not in roles:
        frappe.throw("غير مصرح بتنفيذ هذا الإجراء.", frappe.PermissionError)
    return user


def _locked_request(name):
    rows = frappe.db.sql("SELECT name FROM `tabEGID Service Request` WHERE name = %s FOR UPDATE", (name,), as_dict=True)
    if not rows:
        frappe.throw("طلب الخدمة غير موجود.")
    return frappe.get_doc("EGID Service Request", name)


@frappe.whitelist(methods=["POST"])
def finance_review_consultation_payment(service_request, decision, note=None):
    user = _require_role("EGID Finance Officer")
    if "EGID Owner" in set(frappe.get_roles(user)):
        frappe.throw("يجب أن تكون المراجعة المالية مستقلة عن اعتماد المالك.", frappe.PermissionError)
    if decision not in {"Approved", "Rejected"}:
        frappe.throw("قرار المراجعة المالية غير صالح.")
    if decision == "Rejected" and not (note or "").strip():
        frappe.throw("يلزم تسجيل سبب رفض المراجعة المالية.")
    doc = _locked_request(service_request)
    reviewed_on = now_datetime()
    doc.db_set({"finance_review_status": decision, "finance_reviewed_by": user,
        "finance_reviewed_on": reviewed_on, "finance_review_note": (note or "").strip(),
        "consultation_payment_status": "Approved" if decision == "Approved" else "Rejected",
        "consultation_payment_reviewed_by": user, "consultation_payment_reviewed_on": reviewed_on,
        "consultation_payment_review_note": (note or "").strip(),
        "owner_approval_status": "Awaiting Finance Review", "owner_approved_by": None,
        "owner_approved_on": None, "owner_approval_note": None}, update_modified=True)
    return {"service_request": doc.name, "finance_review_status": decision,
            "owner_approval_status": "Awaiting Finance Review"}


@frappe.whitelist(methods=["POST"])
def owner_approve_consultation_payment(service_request, decision="Approved", note=None):
    user = _require_role("EGID Owner")
    if decision not in {"Approved", "Rejected"}:
        frappe.throw("قرار المالك غير صالح.")
    if decision == "Rejected" and not (note or "").strip():
        frappe.throw("يلزم تسجيل سبب رفض اعتماد المالك.")
    doc = _locked_request(service_request)
    if doc.finance_review_status != "Approved":
        frappe.throw("لا يمكن اعتماد السداد قبل اعتماد المراجعة والمطابقة المالية.")
    if doc.finance_reviewed_by == user:
        frappe.throw("لا يجوز اعتماد المالك لنفس المراجعة المالية التي أجراها.")
    doc.db_set({"owner_approval_status": decision, "owner_approved_by": user,
        "owner_approved_on": now_datetime(), "owner_approval_note": (note or "").strip()},
        update_modified=True)
    return {"service_request": doc.name, "finance_review_status": doc.finance_review_status,
            "owner_approval_status": decision}
