"""Controlled server-side actions for the EGID industrial brokerage lifecycle."""
import frappe


def _require_role(*roles):
    if frappe.session.user == "Guest" or not any(frappe.has_role(role) for role in roles):
        frappe.throw("You are not authorized to perform this EGID brokerage action.", frappe.PermissionError)


def _save_workflow_action(doc):
    frappe.flags.egid_brokerage_workflow_action = True
    try:
        doc.save()
    finally:
        frappe.flags.egid_brokerage_workflow_action = False
    return {"name": doc.name, "status": doc.status}


@frappe.whitelist()
def submit_mandate(name):
    _require_role("EGID Brokerage Officer", "System Manager")
    doc = frappe.get_doc("EGID Brokerage Mandate", name)
    if doc.status != "Draft":
        frappe.throw("Only draft mandates can be submitted for approval.")
    doc.status = "Pending Approval"
    return _save_workflow_action(doc)


@frappe.whitelist()
def approve_mandate(name):
    _require_role("System Manager")
    doc = frappe.get_doc("EGID Brokerage Mandate", name)
    if doc.status != "Pending Approval":
        frappe.throw("Only mandates pending approval can be activated.")
    doc.status = "Active"
    doc.approved_by = frappe.session.user
    doc.approved_on = frappe.utils.now_datetime()
    return _save_workflow_action(doc)


@frappe.whitelist()
def transition_viewing(name, status):
    _require_role("EGID Brokerage Officer", "System Manager")
    allowed = {
        "Scheduled": {"Confirmed", "Cancelled", "No Show"},
        "Confirmed": {"Completed", "Cancelled", "No Show"},
    }
    doc = frappe.get_doc("EGID Brokerage Viewing", name)
    if status not in allowed.get(doc.status, set()):
        frappe.throw("Invalid viewing status transition.")
    doc.status = status
    if status == "Completed":
        doc.completed_by = frappe.session.user
        doc.completed_on = frappe.utils.now_datetime()
    return _save_workflow_action(doc)


@frappe.whitelist()
def transition_offer(name, status):
    _require_role("EGID Brokerage Officer", "System Manager")
    allowed = {
        "Submitted": {"Countered", "Accepted", "Rejected", "Withdrawn"},
        "Countered": {"Accepted", "Rejected", "Withdrawn"},
    }
    doc = frappe.get_doc("EGID Brokerage Offer", name)
    if status not in allowed.get(doc.status, set()):
        frappe.throw("Invalid offer status transition.")
    doc.status = status
    if status == "Accepted":
        doc.accepted_on = frappe.utils.now_datetime()
    return _save_workflow_action(doc)


@frappe.whitelist()
def complete_deal(name, agreement_reference=None):
    _require_role("EGID Brokerage Officer", "System Manager")
    doc = frappe.get_doc("EGID Brokerage Deal", name)
    if doc.status != "Pending":
        frappe.throw("Only pending deals can be completed.")
    if not agreement_reference:
        frappe.throw("An agreement reference is required to complete a deal.")
    doc.status = "Completed"
    doc.agreement_reference = agreement_reference
    doc.closed_on = frappe.utils.now_datetime()
    result = _save_workflow_action(doc)
    mandate = frappe.get_doc("EGID Brokerage Mandate", doc.mandate)
    mandate.status = "Completed"
    frappe.flags.egid_brokerage_workflow_action = True
    try:
        mandate.save()
        case = frappe.get_doc("EGID Brokerage Case", doc.brokerage_case)
        case.status = "Won"
        case.save()
    finally:
        frappe.flags.egid_brokerage_workflow_action = False
    return result


@frappe.whitelist()
def issue_commission_invoice(name, invoice_reference):
    _require_role("EGID Finance Officer", "System Manager")
    if not invoice_reference:
        frappe.throw("An invoice reference is required.")
    doc = frappe.get_doc("EGID Brokerage Commission", name)
    if doc.status != "Pending":
        frappe.throw("Only pending commissions can be invoiced.")
    doc.status = "Invoiced"
    doc.invoice_reference = invoice_reference
    return _save_workflow_action(doc)


@frappe.whitelist()
def record_commission_receipt(commission, amount, currency, payment_reference, evidence_file, received_on=None):
    _require_role("EGID Finance Officer", "System Manager")
    doc = frappe.get_doc({
        "doctype": "EGID Brokerage Payment Receipt",
        "commission": commission,
        "amount": amount,
        "currency": currency,
        "payment_reference": payment_reference,
        "evidence_file": evidence_file,
        "received_on": received_on or frappe.utils.now_datetime(),
    })
    doc.insert()
    updated = frappe.get_doc("EGID Brokerage Commission", commission)
    return {
        "receipt": doc.name,
        "commission": updated.name,
        "commission_status": updated.status,
        "commission_amount": updated.commission_amount,
    }
