"""Owner approval of contract and record texts."""
import frappe
from frappe import _

from egid_core.security import require_owner_approver
from egid_core.workflow_flags import preserve_workflow_flags


def _set_status(name, before, after, message, **values):
    doc = frappe.get_doc("EGID Document Template", name, for_update=True)
    if doc.status != before:
        frappe.throw(message)
    if after == "Approved":
        from egid_core.governance import refuse_self_approval
        from egid_core.site_content import refuse_unfinished
        refuse_self_approval(doc)
        # Blanks written with dots stay for handwriting; square brackets mark a decision that is still open.
        refuse_unfinished(doc.body)
    doc.update({"status": after, **values})
    with preserve_workflow_flags("egid_template_workflow_action"):
        doc.save()
    return {"name": doc.name, "status": doc.status}


@frappe.whitelist(methods=["POST"])
def approve_template(name, reviewed_by_name=None):
    user = require_owner_approver("document_template_approval")
    reviewer = (reviewed_by_name or "").strip()
    if not reviewer:
        frappe.throw(_("Write the name of the lawyer who reviewed this text."))
    return _set_status(name, "Draft", "Approved", _("Only a draft template can be approved."), reviewed_by_name=reviewer,
                       approved_by=user, approved_on=frappe.utils.now_datetime())


@frappe.whitelist(methods=["POST"])
def retire_template(name):
    require_owner_approver("document_template_retirement")
    return _set_status(name, "Approved", "Retired", _("Only an approved template can be retired."))
