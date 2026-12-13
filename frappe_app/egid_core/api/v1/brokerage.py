"""Controlled server-side actions for the EGID industrial brokerage lifecycle."""
import frappe


def _require_role(*roles):
    if frappe.session.user == "Guest" or not any(role in frappe.get_roles() for role in roles):
        frappe.throw("You are not authorized to perform this EGID brokerage action.", frappe.PermissionError)


def _save_workflow_action(doc):
    frappe.flags.egid_brokerage_workflow_action = True
    try:
        doc.save()
    finally:
        frappe.flags.egid_brokerage_workflow_action = False
    return {"name": doc.name, "status": doc.status}


@frappe.whitelist(methods=["POST"])
def submit_mandate(name):
    _require_role("EGID Brokerage Officer", "System Manager")
    doc = frappe.get_doc("EGID Brokerage Mandate", name)
    if doc.status != "Draft":
        frappe.throw("Only draft mandates can be submitted for approval.")
    doc.status = "Pending Approval"
    return _save_workflow_action(doc)


@frappe.whitelist(methods=["POST"])
def approve_mandate(name):
    _require_role("System Manager")
    doc = frappe.get_doc("EGID Brokerage Mandate", name)
    if doc.status != "Pending Approval":
        frappe.throw("Only mandates pending approval can be activated.")
    doc.status = "Active"
    doc.approved_by = frappe.session.user
    doc.approved_on = frappe.utils.now_datetime()
    return _save_workflow_action(doc)


@frappe.whitelist(methods=["POST"])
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


@frappe.whitelist(methods=["POST"])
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


@frappe.whitelist(methods=["POST"])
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


@frappe.whitelist(methods=["POST"])
def issue_commission_invoice(name, invoice_reference=None):
    """Fail closed until the ERPNext Sales Invoice integration is implemented.

    A free-text reference is not an accounting invoice and must never move an
    EGID commission into Invoiced. The replacement action will create and link
    a Draft ERPNext Sales Invoice with idempotency and Finance validation.
    """
    _require_role("EGID Finance Officer", "System Manager")
    frappe.throw(
        "ERPNext invoice integration is not enabled. Do not mark this commission "
        "Invoiced using a reference only; use the verified ERPNext invoice workflow "
        "when it becomes available."
    )


@frappe.whitelist(methods=["POST"])
def record_commission_receipt(commission, amount, currency, payment_reference=None, evidence_file=None, received_on=None, confirmation_type="Settlement Document", confirmation_note=None):
    _require_role("EGID Finance Officer", "System Manager")
    doc = frappe.get_doc({
        "doctype": "EGID Brokerage Payment Receipt",
        "commission": commission,
        "amount": amount,
        "currency": currency,
        "payment_reference": (payment_reference or "").strip() or None,
        "evidence_file": evidence_file,
        "confirmation_type": confirmation_type,
        "confirmation_note": (confirmation_note or "").strip() or None,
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


@frappe.whitelist(methods=["POST"])
def reconcile_commission_receipt(name, reconciliation_status="Reconciled", reconciliation_note=None):
    """Owner/Finance confirms an externally settled instalment; no payment is initiated."""
    _require_role("EGID Finance Officer", "System Manager")
    if reconciliation_status not in ("Reconciled", "Rejected"):
        frappe.throw("Choose Reconciled or Rejected.")
    receipt = frappe.get_doc("EGID Brokerage Payment Receipt", name)
    if receipt.reconciliation_status != "Pending Reconciliation":
        frappe.throw("Only pending settlement records can be reconciled.")
    receipt.reconciliation_status = reconciliation_status
    receipt.reconciled_by = frappe.session.user
    receipt.reconciled_on = frappe.utils.now_datetime()
    if reconciliation_note:
        prior_note = (receipt.confirmation_note or "").strip()
        receipt.confirmation_note = (prior_note + "\\n" + reconciliation_note.strip()).strip()
    frappe.flags.egid_brokerage_receipt_reconciliation = True
    try:
        receipt.save(ignore_permissions=True)
    finally:
        frappe.flags.egid_brokerage_receipt_reconciliation = False
    commission = frappe.get_doc("EGID Brokerage Commission", receipt.commission)
    if reconciliation_status == "Reconciled":
        rows = frappe.get_all("EGID Brokerage Payment Receipt", filters={"commission": commission.name, "reconciliation_status": "Reconciled"}, fields=["amount", "currency"])
        total = round(sum((row.amount or 0) for row in rows), 2)
        if any(row.currency != commission.currency for row in rows):
            frappe.throw("Receipt currency must match the commission currency.")
        if total > commission.commission_amount:
            frappe.throw("Reconciled receipts exceed the commission amount.")
        next_status = "Paid" if total == commission.commission_amount else ("Partially Paid" if total > 0 else commission.status)
        if next_status != commission.status:
            commission.status = next_status
            if next_status == "Paid":
                commission.paid_on = frappe.utils.now_datetime()
            frappe.flags.egid_brokerage_payment_settlement = True
            try:
                commission.save(ignore_permissions=True)
            finally:
                frappe.flags.egid_brokerage_payment_settlement = False
    return {"receipt": receipt.name, "reconciliation_status": receipt.reconciliation_status, "commission": commission.name, "commission_status": commission.status}

@frappe.whitelist(methods=["POST"])
def qualify_brokerage_case(name, qualification_notes=None):
    """Qualify a new brokerage case after its linked inquiry and asset checks."""
    _require_role("EGID Brokerage Officer", "System Manager")
    doc = frappe.get_doc("EGID Brokerage Case", name)
    if doc.status != "New":
        frappe.throw("Only new brokerage cases can be qualified.")
    if not (qualification_notes or doc.qualification_notes):
        frappe.throw("Qualification notes are required.")
    if qualification_notes:
        doc.qualification_notes = qualification_notes
    doc.status = "Qualified"
    return _save_workflow_action(doc)


@frappe.whitelist(methods=["POST"])
def assign_brokerage_case(name, broker):
    """Assign a qualified case to an enabled EGID brokerage officer."""
    _require_role("EGID Brokerage Officer", "System Manager")
    doc = frappe.get_doc("EGID Brokerage Case", name)
    if doc.status not in ("Qualified", "Assigned"):
        frappe.throw("Only qualified or already assigned cases can be reassigned.")
    if not broker or not frappe.db.exists("User", broker):
        frappe.throw("A valid broker user is required.")
    if not frappe.db.get_value("User", broker, "enabled"):
        frappe.throw("The selected broker account is disabled.")
    if "EGID Brokerage Officer" not in frappe.get_roles(broker) and "System Manager" not in frappe.get_roles(broker):
        frappe.throw("The selected user does not have an EGID brokerage role.")
    doc.assigned_broker = broker
    doc.status = "Assigned"
    return _save_workflow_action(doc)


@frappe.whitelist(methods=["POST"])
def transition_brokerage_case(name, status, transition_notes=None):
    """Apply an explicitly allowed brokerage case lifecycle transition."""
    _require_role("EGID Brokerage Officer", "System Manager")
    allowed = {
        "Qualified": {"On Hold", "Lost"},
        "Assigned": {"Viewing", "Offer", "Negotiation", "On Hold", "Lost"},
        "Viewing": {"Offer", "Negotiation", "On Hold", "Lost"},
        "Offer": {"Negotiation", "Won", "On Hold", "Lost"},
        "Negotiation": {"Won", "On Hold", "Lost"},
        "On Hold": {"Qualified", "Assigned", "Lost"},
    }
    doc = frappe.get_doc("EGID Brokerage Case", name)
    if status not in allowed.get(doc.status, set()):
        frappe.throw("Invalid brokerage case status transition.")
    if status == "Assigned" and not doc.assigned_broker:
        frappe.throw("A broker must be assigned before the case can return to Assigned.")
    doc.status = status
    result = _save_workflow_action(doc)
    if transition_notes:
        frappe.get_doc({
            "doctype": "Comment",
            "comment_type": "Comment",
            "reference_doctype": "EGID Brokerage Case",
            "reference_name": doc.name,
            "content": frappe.utils.escape_html(transition_notes),
        }).insert(ignore_permissions=True)
    return result
