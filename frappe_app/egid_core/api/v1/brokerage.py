"""Controlled server-side actions for the EGID industrial brokerage lifecycle."""
import frappe


def _require_role(*roles):
    if frappe.session.user == "Guest" or not any(role in frappe.get_roles() for role in roles):
        frappe.throw("You are not authorized to perform this EGID brokerage action.", frappe.PermissionError)




def _require_finance_operator():
    """Use the centralized SoD guard for every brokerage finance action."""
    from egid_core.security import require_finance_operator
    return require_finance_operator("brokerage_finance")


def _require_brokerage_operator(action):
    from egid_core.security import require_brokerage_operator
    return require_brokerage_operator(action)


def _require_brokerage_mandate_approver():
    from egid_core.security import require_brokerage_mandate_approver
    return require_brokerage_mandate_approver("brokerage_mandate_approval")


def _save_workflow_action(doc):
    frappe.flags.egid_brokerage_workflow_action = True
    try:
        doc.save()
    finally:
        frappe.flags.egid_brokerage_workflow_action = False
    return {"name": doc.name, "status": doc.status}


@frappe.whitelist(methods=["POST"])
def submit_mandate(name):
    _require_brokerage_operator("brokerage_mandate_submission")
    doc = frappe.get_doc("EGID Brokerage Mandate", name)
    if doc.status != "Draft":
        frappe.throw("Only draft mandates can be submitted for approval.")
    doc.status = "Pending Approval"
    return _save_workflow_action(doc)


@frappe.whitelist(methods=["POST"])
def approve_mandate(name):
    _require_brokerage_mandate_approver()
    doc = frappe.get_doc("EGID Brokerage Mandate", name)
    if doc.status != "Pending Approval":
        frappe.throw("Only mandates pending approval can be activated.")
    doc.status = "Active"
    doc.approved_by = frappe.session.user
    doc.approved_on = frappe.utils.now_datetime()
    return _save_workflow_action(doc)


@frappe.whitelist(methods=["POST"])
def transition_viewing(name, status):
    _require_brokerage_operator("brokerage_viewing_workflow")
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


def _lock_brokerage_offer(offer_name):
    """Lock and return the current offer state before a lifecycle transition."""
    rows = frappe.db.sql(
        """
        SELECT name, status, brokerage_case
        FROM `tabEGID Brokerage Offer`
        WHERE name = %s
        FOR UPDATE
        """,
        offer_name,
        as_dict=True,
    )
    if not rows:
        frappe.throw("The referenced brokerage offer does not exist.")
    return rows[0]


@frappe.whitelist(methods=["POST"])
def transition_offer(name, status):
    _require_brokerage_operator("brokerage_offer_workflow")
    allowed = {
        "Submitted": {"Countered", "Accepted", "Rejected", "Withdrawn"},
        "Countered": {"Accepted", "Rejected", "Withdrawn"},
    }
    doc = frappe.get_doc("EGID Brokerage Offer", name)
    # Parent-then-child locking serializes transitions and refreshes stale ORM state.
    locked_cases = frappe.db.sql(
        "SELECT name FROM `tabEGID Brokerage Case` WHERE name = %s FOR UPDATE",
        doc.brokerage_case,
        as_dict=True,
    )
    if not locked_cases:
        frappe.throw("The referenced brokerage case does not exist.")
    locked_offer = _lock_brokerage_offer(name)
    if locked_offer["brokerage_case"] != doc.brokerage_case:
        frappe.throw("The brokerage offer case link changed; reload and retry.")
    doc.status = locked_offer["status"]
    if status not in allowed.get(doc.status, set()):
        frappe.throw("Invalid offer status transition.")
    if status == "Accepted":
        accepted = frappe.db.sql(
            """
            SELECT name
            FROM `tabEGID Brokerage Offer`
            WHERE brokerage_case = %s
              AND status = 'Accepted'
              AND name != %s
            LIMIT 1
            FOR UPDATE
            """,
            (doc.brokerage_case, doc.name),
            as_dict=True,
        )
        if accepted:
            frappe.throw("Only one offer can be accepted for a brokerage case.")
        doc.accepted_on = frappe.utils.now_datetime()
    doc.status = status
    return _save_workflow_action(doc)


def _lock_brokerage_deal(deal_name):
    """Lock and return the current committed deal state before a workflow transition."""
    rows = frappe.db.sql(
        """
        SELECT name, status, mandate, brokerage_case
        FROM `tabEGID Brokerage Deal`
        WHERE name = %s
        FOR UPDATE
        """,
        deal_name,
        as_dict=True,
    )
    if not rows:
        frappe.throw("The referenced brokerage deal does not exist.")
    return rows[0]


@frappe.whitelist(methods=["POST"])
def complete_deal(name, agreement_reference=None):
    _require_brokerage_operator("brokerage_deal_completion")
    # Serialize completion requests on the deal row. Read the locked current
    # state because the ORM document may otherwise reflect an older snapshot.
    locked_deal = _lock_brokerage_deal(name)
    doc = frappe.get_doc("EGID Brokerage Deal", name)
    for fieldname in ("status", "mandate", "brokerage_case"):
        setattr(doc, fieldname, locked_deal.get(fieldname))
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
    """Fail closed until a validated ERPNext Sales Invoice integration exists."""
    _require_finance_operator()
    frappe.throw(
        "ERPNext invoice integration is not enabled. A free-text reference cannot mark a commission Invoiced."
    )


@frappe.whitelist(methods=["POST"])
def record_commission_receipt(commission, amount, currency, payment_reference=None, evidence_file=None, received_on=None, confirmation_type="Settlement Document", confirmation_note=None):
    """Record evidence of an externally settled amount; EGID does not collect funds."""
    _require_finance_operator()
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
        "owner_approval_status": doc.owner_approval_status,
        "reconciliation_status": doc.reconciliation_status,
    }


def _lock_brokerage_commission(commission_name):
    """Acquire the parent lock and return its current committed ledger fields."""
    rows = frappe.db.sql(
        """
        SELECT name, status, currency, commission_amount, erpnext_sales_invoice
        FROM `tabEGID Brokerage Commission`
        WHERE name = %s
        FOR UPDATE
        """,
        commission_name,
        as_dict=True,
    )
    if not rows:
        frappe.throw("The referenced commission does not exist.")
    return rows[0]


def _lock_brokerage_receipt(receipt_name):
    """Read the current receipt decision state while holding its row lock."""
    rows = frappe.db.sql(
        """
        SELECT name, commission, reconciliation_status, owner_approval_status, reconciled_by
        FROM `tabEGID Brokerage Payment Receipt`
        WHERE name = %s
        FOR UPDATE
        """,
        receipt_name,
        as_dict=True,
    )
    if not rows:
        frappe.throw("The referenced settlement receipt does not exist.")
    return rows[0]


def _apply_owner_approved_commission_receipts(commission_name):
    """Apply only receipts that passed Finance reconciliation and Owner approval."""
    locked_commission = _lock_brokerage_commission(commission_name)
    commission = frappe.get_doc("EGID Brokerage Commission", commission_name)
    # ORM reads may use an earlier REPEATABLE READ snapshot; use the locked current row.
    for fieldname in ("status", "currency", "commission_amount", "erpnext_sales_invoice"):
        setattr(commission, fieldname, locked_commission.get(fieldname))
    reconciled_rows = frappe.db.sql(
        """
        SELECT amount, currency
        FROM `tabEGID Brokerage Payment Receipt`
        WHERE commission = %s
          AND reconciliation_status = 'Reconciled'
          AND owner_approval_status = 'Approved'
        FOR UPDATE
        """,
        commission_name,
        as_dict=True,
    )
    if any(
        (row.get("currency") if isinstance(row, dict) else row.currency) != commission.currency
        for row in reconciled_rows
    ):
        frappe.throw("Reconciled receipt currency must match the commission currency.")
    total = round(sum(
        ((row.get("amount") if isinstance(row, dict) else row.amount) or 0)
        for row in reconciled_rows
    ), 2)
    commission_amount = round(float(commission.commission_amount or 0), 2)
    if total > commission_amount:
        frappe.throw("Owner-approved receipts cannot exceed the commission amount.")
    if total == commission_amount:
        commission.status = "Paid"
        commission.paid_on = frappe.utils.now_datetime()
    elif total > 0:
        commission.status = "Partially Paid"
        commission.paid_on = None
    else:
        commission.status = "Invoiced" if commission.erpnext_sales_invoice else "Pending"
        commission.paid_on = None

    frappe.flags.egid_brokerage_payment_settlement = True
    try:
        commission.save(ignore_permissions=True)
    finally:
        frappe.flags.egid_brokerage_payment_settlement = False
    return {
        "commission": commission.name,
        "commission_status": commission.status,
        "amount_reconciled": total,
        "remaining_balance": round(commission_amount - total, 2),
    }


@frappe.whitelist(methods=["POST"])
def review_commission_receipt_owner_approval(name, decision, approval_note=None):
    """The EGID Owner makes the final decision after Finance has reconciled evidence."""
    from egid_core.security import require_owner_approver
    require_owner_approver("brokerage_receipt_owner_approval")
    decision = (decision or "").strip().title()
    if decision not in ("Approved", "Rejected"):
        frappe.throw("Owner decision must be Approved or Rejected.")
    doc = frappe.get_doc("EGID Brokerage Payment Receipt", name)
    _lock_brokerage_commission(doc.commission)
    locked_receipt = _lock_brokerage_receipt(name)
    if locked_receipt.commission != doc.commission:
        frappe.throw("The settlement receipt commission link changed; reload and retry.")
    # Revalidate from the current row after acquiring locks, not the earlier ORM snapshot.
    doc.reconciliation_status = locked_receipt.reconciliation_status
    doc.owner_approval_status = locked_receipt.owner_approval_status
    doc.reconciled_by = locked_receipt.reconciled_by
    if doc.reconciliation_status != "Reconciled":
        frappe.throw("Finance must reconcile the receipt before owner approval.")
    if doc.reconciled_by == frappe.session.user:
        frappe.throw("The owner approver must be independent from the Finance reviewer.")
    if (doc.owner_approval_status or "Pending Owner Approval") != "Pending Owner Approval":
        frappe.throw("This receipt has already received an owner decision.")
    doc.owner_approval_status = decision
    doc.owner_approved_by = frappe.session.user
    doc.owner_approved_on = frappe.utils.now_datetime()
    doc.owner_approval_note = (approval_note or "").strip() or None
    frappe.flags.egid_brokerage_receipt_owner_approval = True
    try:
        doc.save(ignore_permissions=True)
    finally:
        frappe.flags.egid_brokerage_receipt_owner_approval = False

    result = {
        "name": doc.name,
        "owner_approval_status": doc.owner_approval_status,
        "owner_approved_by": doc.owner_approved_by,
        "owner_approved_on": str(doc.owner_approved_on),
    }
    if decision == "Approved":
        result.update(_apply_owner_approved_commission_receipts(doc.commission))
    return result


@frappe.whitelist(methods=["POST"])
def reconcile_commission_receipt(name, reconciliation_status="Reconciled", reconciliation_note=None):
    """Finance reviews and reconciles evidence first; Owner approval is a separate final gate.

    Settlement happens outside EGID. This action records Finance's review only and
    never updates the commission ledger before the Owner has approved the receipt.
    """
    _require_finance_operator()
    reconciliation_status = (reconciliation_status or "").strip().title()
    if reconciliation_status not in ("Reconciled", "Rejected"):
        frappe.throw("Reconciliation status must be Reconciled or Rejected.")

    doc = frappe.get_doc("EGID Brokerage Payment Receipt", name)
    _lock_brokerage_commission(doc.commission)
    locked_receipt = _lock_brokerage_receipt(name)
    if locked_receipt.commission != doc.commission:
        frappe.throw("The settlement receipt commission link changed; reload and retry.")
    # A competing Finance review may have completed while this request was waiting.
    doc.reconciliation_status = locked_receipt.reconciliation_status
    doc.owner_approval_status = locked_receipt.owner_approval_status
    doc.reconciled_by = locked_receipt.reconciled_by
    if doc.reconciliation_status != "Pending Reconciliation":
        frappe.throw("Only pending receipt evidence may be reconciled.")
    if doc.owner_approval_status != "Pending Owner Approval":
        frappe.throw("Owner decision must remain pending until Finance review is complete.")
    doc.reconciliation_status = reconciliation_status
    doc.reconciled_by = frappe.session.user
    doc.reconciled_on = frappe.utils.now_datetime()
    if reconciliation_note:
        doc.notes = (reconciliation_note or "").strip() or None

    frappe.flags.egid_brokerage_receipt_reconciliation = True
    try:
        doc.save(ignore_permissions=True)
    finally:
        frappe.flags.egid_brokerage_receipt_reconciliation = False

    commission = frappe.get_doc("EGID Brokerage Commission", doc.commission)
    return {
        "receipt": doc.name,
        "reconciliation_status": doc.reconciliation_status,
        "owner_approval_status": doc.owner_approval_status,
        "commission": commission.name,
        "commission_status": commission.status,
        "ledger_updated": False,
        "settlement_location": "External to EGID",
    }


@frappe.whitelist(methods=["POST"])
def qualify_brokerage_case(name, qualification_notes=None):
    """Qualify a new brokerage case after its linked inquiry and asset checks."""
    _require_brokerage_operator("brokerage_case_qualification")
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
    _require_brokerage_operator("brokerage_case_assignment")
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
    _require_brokerage_operator("brokerage_case_workflow")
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
