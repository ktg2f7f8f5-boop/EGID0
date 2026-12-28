"""Controlled finance-policy administration for EGID."""
import frappe
from frappe import _


def refuse_second_use(receipt, reference, evidence):
    """One transfer may pay for two things, but nobody should find that out later: the second record names the first one."""
    # One receipt at a time, and read past the start of this transaction: two receipts at the same moment must not both find nothing.
    frappe.db.sql("select name from `tabDocType` where name = 'EGID Brokerage Payment Receipt' for update")
    for doctype, parent, kept in (("EGID Brokerage Payment Receipt", "commission", "payment_reference"), ("EGID Consultation Payment Receipt", "service_request", "settlement_reference")):
        for field, value in ((kept, reference), ("evidence_file", evidence)):
            rows = value and frappe.db.sql(f"select {parent} from `tab{doctype}` where {field} = %s and {parent} != %s {'and owner_approval_status != %s' if parent == 'commission' else ''} limit 1 lock in share mode",
                                           (value, receipt.get(parent) or "", *(["Rejected"] if parent == "commission" else [])))
            if rows and rows[0][0] not in (receipt.confirmation_note or ""):
                frappe.throw(_("This payment is already recorded for {0}. If it pays for both, write that number and the reason in the note.").format(rows[0][0]))


def _save_policy(doc):
    from egid_core.workflow_flags import preserve_workflow_flags
    with preserve_workflow_flags("egid_finance_policy_action"):
        doc.save()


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
    _save_policy(doc)
    return {"name": doc.name, "status": doc.status, "approved_by": doc.approved_by,
            "approved_on": str(doc.approved_on)}


@frappe.whitelist(methods=["POST"])
def retire_finance_policy(name):
    _require_policy_admin()
    doc = frappe.get_doc("EGID Finance Policy", name)
    if doc.status != "Approved":
        frappe.throw(_("يمكن إيقاف سياسة معتمدة فقط."))
    from egid_core.governance import refuse_old_page
    refuse_old_page(doc)
    doc.status = "Retired"
    _save_policy(doc)
    return {"name": doc.name, "status": doc.status}
