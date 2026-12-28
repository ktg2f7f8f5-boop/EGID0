import frappe
from frappe import _

from egid_core.workflow_flags import preserve_workflow_flags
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
        frappe.throw(_("غير مصرح بتنفيذ هذا الإجراء."), frappe.PermissionError)
    return user


def _locked_request(name):
    rows = frappe.db.sql("SELECT name FROM `tabEGID Service Request` WHERE name = %s FOR UPDATE", (name,), as_dict=True)
    if not rows:
        frappe.throw(_("طلب الخدمة غير موجود."))
    return frappe.get_doc("EGID Service Request", name)


def _save_finance_approval(doc, comment_text):
    """Persist finance/owner approval through controller validation with audit comment.

    Both save() and add_comment() execute in the same Frappe transaction (no commit here).
    """
    with preserve_workflow_flags("egid_finance_approval_action"):
        doc.save(ignore_permissions=True)

    doc.add_comment("Edit", comment_text)


@frappe.whitelist(methods=["POST"])
def finance_review_consultation_payment(service_request, decision, note=None):
    user = _require_role("EGID Finance Officer")
    if "EGID Owner" in set(frappe.get_roles(user)):
        frappe.throw(_("يجب أن تكون المراجعة المالية مستقلة عن اعتماد المالك."), frappe.PermissionError)
    if decision not in {"Approved", "Rejected"}:
        frappe.throw(_("قرار المراجعة المالية غير صالح."))
    if decision == "Rejected" and not (note or "").strip():
        frappe.throw(_("يلزم تسجيل سبب رفض المراجعة المالية."))
    doc = _locked_request(service_request)
    from egid_core.api.v1.requests import refuse_own_money_review
    refuse_own_money_review(doc)
    reviewed_on = now_datetime()
    clean_note = (note or "").strip() or None
    # Keep consultation_payment_status strictly for settlement state (Unpaid/Partially Paid/Paid).
    doc.finance_review_status = decision
    doc.finance_reviewed_by = user
    doc.finance_reviewed_on = reviewed_on
    doc.finance_review_note = clean_note
    doc.consultation_payment_reviewed_by = user
    doc.consultation_payment_reviewed_on = reviewed_on
    doc.consultation_payment_review_note = clean_note
    doc.owner_approval_status = "Awaiting Finance Review"
    doc.owner_approved_by = None
    doc.owner_approved_on = None
    doc.owner_approval_note = None
    _save_finance_approval(
        doc,
        "EGID finance review {0} by {1}. {2}".format(decision, user, clean_note or ""),
    )
    return {"service_request": doc.name, "finance_review_status": decision,
            "owner_approval_status": "Awaiting Finance Review"}


@frappe.whitelist(methods=["POST"])
def owner_approve_consultation_payment(service_request, decision="Approved", note=None):
    user = _require_role("EGID Owner")
    if decision not in {"Approved", "Rejected"}:
        frappe.throw(_("قرار المالك غير صالح."))
    if decision == "Rejected" and not (note or "").strip():
        frappe.throw(_("يلزم تسجيل سبب رفض اعتماد المالك."))
    doc = _locked_request(service_request)
    if doc.finance_review_status != "Approved":
        frappe.throw(_("لا يمكن اعتماد السداد قبل اعتماد المراجعة والمطابقة المالية."))
    if doc.finance_reviewed_by == user:
        frappe.throw(_("لا يجوز اعتماد المالك لنفس المراجعة المالية التي أجراها."))
    clean_note = (note or "").strip() or None
    doc.owner_approval_status = decision
    doc.owner_approved_by = user
    doc.owner_approved_on = now_datetime()
    doc.owner_approval_note = clean_note
    _save_finance_approval(
        doc,
        "EGID owner financial disclosure {0} by {1}. {2}".format(decision, user, clean_note or ""),
    )
    return {"service_request": doc.name, "finance_review_status": doc.finance_review_status,
            "owner_approval_status": decision}