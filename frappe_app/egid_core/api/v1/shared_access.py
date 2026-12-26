"""Colleagues viewing each other's records: the manager approves first, then the owner. View only."""
import frappe
from frappe import _
from frappe.utils import cint, getdate, now_datetime, nowdate

from egid_core.egid_governance.doctype.egid_shared_access.egid_shared_access import is_client
from egid_core.security import require_owner_approver, require_project_manager
from egid_core.workflow_flags import preserve_workflow_flags

DOCTYPE = "EGID Shared Access"


def _load(name, *statuses):
    doc = frappe.get_doc(DOCTYPE, name, for_update=True)
    if doc.status not in statuses:
        frappe.throw(_("This action is not available in the current status."))
    return doc


def _save(doc, **values):
    doc.update(values)
    with preserve_workflow_flags("egid_shared_access_action"):
        doc.save(ignore_permissions=True)
    return {"name": doc.name, "status": doc.status}


def _reason(reason):
    reason = (reason or "").strip()
    if not reason:
        frappe.throw(_("A reason is required."))
    return reason


@frappe.whitelist(methods=["POST"])
def manager_approve(name, employment_verified=0, records_owner_agreed=0):
    user = require_project_manager("shared_access_manager_approval")
    doc = _load(name, "Draft")
    if not (cint(employment_verified) and cint(records_owner_agreed)):
        frappe.throw(_("Confirm that both work for this company and that the records' owner agreed to share."))
    doc.check_accounts()
    return _save(doc, status="Awaiting Owner", employment_verified=1, records_owner_agreed=1, manager_approved_by=user, manager_approved_on=now_datetime())


@frappe.whitelist(methods=["POST"])
def owner_decide(name, decision, reason=None, conditions_confirmed=0):
    user = require_owner_approver("shared_access_owner_decision")
    doc = _load(name, "Awaiting Owner")
    if decision == "Rejected":
        return _save(doc, status="Rejected", closed_by=user, closed_reason=_reason(reason))
    if decision != "Approved":
        frappe.throw(_("Choose approve or reject."))
    if not (cint(conditions_confirmed) and doc.employment_verified and doc.records_owner_agreed):
        frappe.throw(_("Confirm that you reviewed the reason and the manager's checks."))
    if not doc.manager_approved_by or doc.manager_approved_by == user:
        frappe.throw(_("The manager and the owner must be two different people."), frappe.PermissionError)
    doc.check_accounts()
    return _save(doc, status="Active", conditions_confirmed=1, owner_approved_by=user, owner_approved_on=now_datetime())


@frappe.whitelist(methods=["POST"])
def revoke(name, reason):
    if "EGID Owner" in frappe.get_roles():
        user = require_owner_approver("shared_access_revoke")
    else:
        user = require_project_manager("shared_access_revoke")
    return _save(_load(name, "Awaiting Owner", "Active"), status="Revoked", closed_by=user, closed_reason=_reason(reason))


def shared_with(viewer):
    """Summaries only: no contact details, fees, documents or notes, and no access to the records themselves."""
    grants = frappe.get_all(DOCTYPE, filters={"viewer_account": viewer, "status": "Active"},
                            fields=["records_account", "expires_on"], limit=0)
    accounts = {row.records_account for row in grants
                if (not row.expires_on or getdate(row.expires_on) >= getdate(nowdate())) and is_client(row.records_account)}
    shared = {"requests": [], "projects": []}
    if not accounts:
        return shared
    names = {account: frappe.db.get_value("User", account, "full_name") for account in accounts}
    for key, doctype, owner_field, fields in (
        ("requests", "EGID Service Request", "requested_by", ["name", "subject", "request_type", "status", "creation"]),
        ("projects", "EGID Project", "client_user", ["name", "project_title", "project_stage", "project_status"]),
    ):
        rows = frappe.get_all(doctype, filters={owner_field: ["in", list(accounts)]}, fields=[*fields, owner_field],
                              order_by="modified desc", limit=50)
        for row in rows:
            row["colleague"] = names[row.pop(owner_field)]
        shared[key] = rows
    return shared
