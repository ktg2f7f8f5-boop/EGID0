"""What the owner decides about the check of deals: from which amount on the owner confirms, and who does it where the owner wrote the deal."""
import frappe
from frappe import _
from frappe.utils import now_datetime

from egid_core.deal_check import RULE
from egid_core.workflow_flags import preserve_workflow_flags


def _decide(**values):
    from egid_core.security import require_owner_approver

    require_owner_approver("deal_rule")
    with preserve_workflow_flags("egid_deal_rule_action"):
        doc = frappe.get_doc({"doctype": RULE, "effective_from": now_datetime(), **{field: value for field, value in values.items() if value}}).insert(ignore_permissions=True)
    return {"name": doc.name, "effective_from": str(doc.effective_from)}


@frappe.whitelist(methods=["POST"])
def set_deal_limit(amount, currency, reason, effective_from=None):
    return _decide(kind="Limit", amount=amount, currency=currency, reason=reason, effective_from=effective_from)


@frappe.whitelist(methods=["POST"])
def name_deal_substitute(person, reason):
    return _decide(kind="Substitute", person=person, reason=reason)


@frappe.whitelist(methods=["POST"])
def end_deal_substitute(name, reason):
    from egid_core.security import require_owner_approver

    require_owner_approver("deal_rule")
    doc = frappe.get_doc(RULE, name, for_update=True)
    if doc.kind != "Substitute" or doc.ended_on:
        frappe.throw(_("This substitute has already ended."))
    if not (reason or "").strip():
        frappe.throw(_("Write the reason."))
    doc.ended_on, doc.end_reason = now_datetime(), reason
    with preserve_workflow_flags("egid_deal_rule_action"):
        doc.save(ignore_permissions=True)
    return {"name": doc.name, "ended_on": str(doc.ended_on)}
