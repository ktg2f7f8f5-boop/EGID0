"""Controlled server-side actions for the EGID industrial brokerage lifecycle."""
import frappe
from frappe import _

from egid_core.workflow_flags import preserve_workflow_flags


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
    with preserve_workflow_flags("egid_brokerage_workflow_action"):
        doc.save()

    return {"name": doc.name, "status": doc.status}


@frappe.whitelist(methods=["POST"])
def submit_mandate(name):
    _require_brokerage_operator("brokerage_mandate_submission")
    doc = frappe.get_doc("EGID Brokerage Mandate", name)
    if doc.status != "Draft":
        frappe.throw(_("Only draft mandates can be submitted for approval."))
    doc.status = "Pending Approval"
    return _save_workflow_action(doc)


@frappe.whitelist(methods=["POST"])
def return_mandate(name, note):
    """Back to draft, so that its terms can change: its broker takes it back, or the approver returns it."""
    if "EGID Brokerage Officer" in frappe.get_roles():
        _require_brokerage_operator("brokerage_mandate_return")
    else:
        _require_brokerage_mandate_approver()
    note = str(note or "").strip()[:500]
    if not note:
        frappe.throw(_("A reason is required."))
    doc = frappe.get_doc("EGID Brokerage Mandate", name, for_update=True)
    if doc.status != "Pending Approval":
        frappe.throw(_("Only mandates pending approval can be returned."))
    doc.status = "Draft"
    result = _save_workflow_action(doc)
    doc.add_comment("Comment", frappe.utils.escape_html(note))
    return result


@frappe.whitelist(methods=["POST"])
def approve_mandate(name, seen=None):
    """`seen` is when the version on the approver's screen was stored. A newer one has to be read first."""
    _require_brokerage_mandate_approver()
    doc = frappe.get_doc("EGID Brokerage Mandate", name, for_update=True)
    if doc.status != "Pending Approval":
        frappe.throw(_("Only mandates pending approval can be activated."))
    if seen and str(seen) != str(doc.modified):
        frappe.throw(_("This mandate changed after you opened it. Load it again and read it before you approve."))
    if doc.document_template:
        template = frappe.db.get_value("EGID Document Template", doc.document_template, ["status", "body"], as_dict=True)
        if template.status != "Approved":
            frappe.throw(_("The contract text must be approved before the mandate."))
        # The agreed wording stays with the mandate even if the template is replaced later.
        doc.contract_text = template.body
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
        frappe.throw(_("Invalid viewing status transition."))
    doc.status = status
    if status == "Completed":
        doc.completed_by = frappe.session.user
        doc.completed_on = frappe.utils.now_datetime()
    return _save_workflow_action(doc)


@frappe.whitelist(methods=["POST"])
def acknowledge_viewing(name):
    """The client confirms having seen the asset through EGID. This is a plain acknowledgement, not an e-signature."""
    from egid_core.security import require_egid_client
    user = require_egid_client("brokerage_viewing_acknowledgement")
    doc = frappe.get_doc("EGID Brokerage Viewing", name) if frappe.db.exists("EGID Brokerage Viewing", name) else None
    if not doc or doc.client != user:
        frappe.throw(_("This viewing is not available for your account."), frappe.PermissionError)
    if doc.status != "Completed":
        frappe.throw(_("A viewing can be acknowledged only after it is completed."))
    if not doc.client_acknowledged_on:
        doc.client_acknowledged_on = frappe.utils.now_datetime()
        doc.flags.egid_client_acknowledgement = True
        with preserve_workflow_flags("egid_brokerage_workflow_action"):
            doc.save(ignore_permissions=True)
    return {"name": doc.name, "client_acknowledged_on": str(doc.client_acknowledged_on)}


@frappe.whitelist(methods=["POST"])
def open_case_from_inquiry(inquiry, request_type):
    """Start the brokerage file from the client's own request, so the asset and client are never retyped."""
    _require_brokerage_operator("brokerage_case_from_inquiry")
    row = frappe.db.get_value("EGID Asset Inquiry", inquiry, ["name", "subject", "asset", "requested_by", "message"],
                              as_dict=True, for_update=True)
    if not row:
        frappe.throw(_("The referenced inquiry does not exist."))
    existing = frappe.db.get_value("EGID Brokerage Case", {"source_inquiry": row.name}, "name")
    if existing:
        return {"name": existing, "created": False}
    case = frappe.get_doc({
        "doctype": "EGID Brokerage Case", "subject": row.subject, "source_inquiry": row.name, "industrial_asset": row.asset,
        "client": row.requested_by, "request_type": request_type, "requirements": row.message, "status": "New",
    }).insert()
    return {"name": case.name, "created": True}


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
        frappe.throw(_("The referenced brokerage offer does not exist."))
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
        frappe.throw(_("The referenced brokerage case does not exist."))
    locked_offer = _lock_brokerage_offer(name)
    if locked_offer["brokerage_case"] != doc.brokerage_case:
        frappe.throw(_("The brokerage offer case link changed; reload and retry."))
    doc.status = locked_offer["status"]
    if status not in allowed.get(doc.status, set()):
        frappe.throw(_("Invalid offer status transition."))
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
            frappe.throw(_("Only one offer can be accepted for a brokerage case."))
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
        frappe.throw(_("The referenced brokerage deal does not exist."))
    return rows[0]


def _lock_asset_of(deal_name):
    """Before the deal itself: two deals of one asset wait for each other here, instead of each holding what the other one needs."""
    asset = frappe.db.get_value("EGID Brokerage Deal", deal_name, "industrial_asset")
    frappe.db.get_value("EGID Industrial Asset", asset, "name", for_update=True)


def _refuse_second_sale(deal):
    """An asset that was sold is offered again only after it was reviewed and published again."""
    kind = lambda mandate: frappe.db.get_value("EGID Brokerage Mandate", mandate, "mandate_type")  # approved by somebody else, and fixed since
    published = frappe.db.get_value("EGID Industrial Asset", deal.industrial_asset, "published_on", for_update=True)
    if kind(deal.mandate) == "Lease":
        return
    done = frappe.db.sql("""select name, mandate, closed_on from `tabEGID Brokerage Deal`
        where industrial_asset = %s and status = 'Completed' and name != %s for update""", (deal.industrial_asset, deal.name), as_dict=True)
    for other in done:
        if kind(other.mandate) != "Lease" and (not published or other.closed_on >= published):
            frappe.throw(_("This asset was already sold in deal {0}.").format(other.name))


@frappe.whitelist(methods=["POST"])
def complete_deal(name, agreement_reference=None, contract_file=None):
    """The broker's part: the deal waits with its signed contract until somebody else has compared the two."""
    from egid_core.deal_check import WAITING, take
    _require_brokerage_operator("brokerage_deal_completion")
    _lock_asset_of(name)
    # Serialize completion requests on the deal row. Read the locked current
    # state because the ORM document may otherwise reflect an older snapshot.
    locked_deal = _lock_brokerage_deal(name)
    doc = frappe.get_doc("EGID Brokerage Deal", name)
    for fieldname in ("status", "mandate", "brokerage_case"):
        setattr(doc, fieldname, locked_deal.get(fieldname))
    if doc.status != "Pending":
        frappe.throw(_("Only pending deals can be completed."))
    if not agreement_reference:
        frappe.throw(_("An agreement reference is required to complete a deal."))
    _refuse_second_sale(doc)
    doc.contract_hash = take(doc, contract_file)
    doc.contract_file = contract_file
    doc.status = WAITING
    doc.agreement_reference = agreement_reference
    doc.requested_by = frappe.session.user
    doc.requested_on = frappe.utils.now_datetime()
    return _save_workflow_action(doc)


def _waiting_deal(name):
    """The deal as it is stored now, held until the end of the step."""
    from egid_core.deal_check import WAITING
    _lock_asset_of(name)
    doc = frappe.get_doc("EGID Brokerage Deal", name, for_update=True)
    if doc.status != WAITING:
        frappe.throw(_("This deal does not wait for a contract check."))
    return doc


@frappe.whitelist(methods=["GET"])
def deal_to_check(name):
    """What has to be compared with the contract, for whoever may confirm this deal."""
    from egid_core.deal_check import WAITING, require_checker
    doc = frappe.get_doc("EGID Brokerage Deal", name)
    if doc.status != WAITING:
        frappe.throw(_("This deal does not wait for a contract check."))
    place, _limit = require_checker(doc)
    mandate = frappe.db.get_value("EGID Brokerage Mandate", doc.mandate, ["mandate_type", "commission_basis", "commission_value", "commission_payer"], as_dict=True)
    return {**{field: doc.get(field) for field in ("name", "client", "industrial_asset", "agreement_reference", "contract_file", "contract_hash", "requested_by", "requested_on")}, **mandate, "confirmed_as": place}


@frappe.whitelist(methods=["POST"])
def confirm_deal(name, contract_hash, agreement_reference, amount, currency):
    """The second person's part. Number, amount and currency are written down from the contract itself, and all have to be those of the deal."""
    from egid_core.deal_check import contract, require_checker
    from egid_core.governance import refuse_old_page
    doc = _waiting_deal(name)
    place, limit = require_checker(doc, held=True)
    refuse_old_page(doc)
    if contract_hash != doc.contract_hash or contract(doc, doc.contract_file) != doc.contract_hash:
        frappe.throw(_("This is not the contract with which the deal was sent. Return the deal and ask for the right file."))
    if (str(agreement_reference or "").strip(), frappe.utils.flt(amount, 2), currency) != ((doc.agreement_reference or "").strip(), frappe.utils.flt(doc.agreed_amount, 2), doc.currency):
        frappe.throw(_("The number, the amount or the currency of the contract is not that of the deal. Return the deal with the reason."))
    _refuse_second_sale(doc)
    doc.status = "Completed"
    doc.closed_on = doc.confirmed_on = frappe.utils.now_datetime()
    doc.confirmed_by, doc.confirmed_as = frappe.session.user, place
    if limit:
        doc.limit_rule, doc.limit_amount, doc.limit_currency, doc.limit_from = limit.name, limit.amount, limit.currency, limit.effective_from
    mandate = frappe.get_doc("EGID Brokerage Mandate", doc.mandate, for_update=True)
    case = frappe.get_doc("EGID Brokerage Case", doc.brokerage_case, for_update=True)
    mandate.status, case.status = "Completed", "Won"
    with preserve_workflow_flags("egid_brokerage_workflow_action", "egid_deal_check", values={"egid_deal_check": doc.name}):
        for record in (doc, mandate, case):
            record.save(ignore_permissions=True)  # each of them asks who confirms
    return {"name": doc.name, "status": doc.status, "confirmed_as": place}


@frappe.whitelist(methods=["POST"])
def return_deal(name, note):
    """The broker takes the deal back, or whoever checks returns it. Then it can be corrected and sent again."""
    from egid_core.deal_check import OWNER, VERIFIER
    from egid_core.security import require_owner_approver, require_verification_officer
    if not (note or "").strip():
        frappe.throw(_("Write the reason."))
    roles = set(frappe.get_roles())
    if OWNER in roles:
        require_owner_approver("brokerage_deal_return")
    elif VERIFIER in roles:
        require_verification_officer("brokerage_deal_return")
    else:
        _require_brokerage_operator("brokerage_deal_return")
    doc = _waiting_deal(name)
    doc.status = "Pending"  # and nothing else: whoever returns a deal has not written it, and may compare it again
    with preserve_workflow_flags("egid_brokerage_workflow_action", "egid_deal_check", values={"egid_deal_check": doc.name}):
        doc.save(ignore_permissions=True)
    doc.add_comment("Comment", frappe.utils.escape_html(note))
    return {"name": doc.name, "status": doc.status}


@frappe.whitelist(methods=["POST"])
def issue_commission_invoice(name, invoice_reference=None):
    """Fail closed until a validated ERPNext Sales Invoice integration exists."""
    _require_finance_operator()
    frappe.throw(
        _("ERPNext invoice integration is not enabled. A free-text reference cannot mark a commission Invoiced.")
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
        frappe.throw(_("The referenced commission does not exist."))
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
        frappe.throw(_("The referenced settlement receipt does not exist."))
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
        frappe.throw(_("Reconciled receipt currency must match the commission currency."))
    total = round(sum(
        ((row.get("amount") if isinstance(row, dict) else row.amount) or 0)
        for row in reconciled_rows
    ), 2)
    commission_amount = round(float(commission.commission_amount or 0), 2)
    if total > commission_amount:
        frappe.throw(_("Owner-approved receipts cannot exceed the commission amount."))
    if total == commission_amount:
        commission.status = "Paid"
        commission.paid_on = frappe.utils.now_datetime()
    elif total > 0:
        commission.status = "Partially Paid"
        commission.paid_on = None
    else:
        commission.status = "Invoiced" if commission.erpnext_sales_invoice else "Pending"
        commission.paid_on = None

    with preserve_workflow_flags("egid_brokerage_payment_settlement"):
        commission.save(ignore_permissions=True)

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
        frappe.throw(_("Owner decision must be Approved or Rejected."))
    doc = frappe.get_doc("EGID Brokerage Payment Receipt", name)
    _lock_brokerage_commission(doc.commission)
    locked_receipt = _lock_brokerage_receipt(name)
    if locked_receipt.commission != doc.commission:
        frappe.throw(_("The settlement receipt commission link changed; reload and retry."))
    # Revalidate from the current row after acquiring locks, not the earlier ORM snapshot.
    doc.reconciliation_status = locked_receipt.reconciliation_status
    doc.owner_approval_status = locked_receipt.owner_approval_status
    doc.reconciled_by = locked_receipt.reconciled_by
    if doc.reconciliation_status != "Reconciled":
        frappe.throw(_("Finance must reconcile the receipt before owner approval."))
    if frappe.session.user in (doc.reconciled_by, doc.recorded_by):
        frappe.throw(_("The owner approver must be independent from the Finance reviewer."))
    if (doc.owner_approval_status or "Pending Owner Approval") != "Pending Owner Approval":
        frappe.throw(_("This receipt has already received an owner decision."))
    doc.owner_approval_status = decision
    doc.owner_approved_by = frappe.session.user
    doc.owner_approved_on = frappe.utils.now_datetime()
    doc.owner_approval_note = (approval_note or "").strip() or None
    with preserve_workflow_flags("egid_brokerage_receipt_owner_approval"):
        doc.save(ignore_permissions=True)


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
        frappe.throw(_("Reconciliation status must be Reconciled or Rejected."))

    doc = frappe.get_doc("EGID Brokerage Payment Receipt", name)
    _lock_brokerage_commission(doc.commission)
    locked_receipt = _lock_brokerage_receipt(name)
    if locked_receipt.commission != doc.commission:
        frappe.throw(_("The settlement receipt commission link changed; reload and retry."))
    # A competing Finance review may have completed while this request was waiting.
    doc.reconciliation_status = locked_receipt.reconciliation_status
    doc.owner_approval_status = locked_receipt.owner_approval_status
    doc.reconciled_by = locked_receipt.reconciled_by
    if doc.reconciliation_status != "Pending Reconciliation":
        frappe.throw(_("Only pending receipt evidence may be reconciled."))
    if doc.owner_approval_status != "Pending Owner Approval":
        frappe.throw(_("Owner decision must remain pending until Finance review is complete."))
    from egid_core.api.v1.contracting import _different
    _different(frappe.session.user, doc.recorded_by)
    doc.reconciliation_status = reconciliation_status
    doc.reconciled_by = frappe.session.user
    doc.reconciled_on = frappe.utils.now_datetime()
    if reconciliation_note:
        doc.notes = (reconciliation_note or "").strip() or None

    with preserve_workflow_flags("egid_brokerage_receipt_reconciliation"):
        doc.save(ignore_permissions=True)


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
        frappe.throw(_("Only new brokerage cases can be qualified."))
    if not (qualification_notes or doc.qualification_notes):
        frappe.throw(_("Qualification notes are required."))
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
        frappe.throw(_("Only qualified or already assigned cases can be reassigned."))
    if not broker or not frappe.db.exists("User", broker):
        frappe.throw(_("A valid broker user is required."))
    if not frappe.db.get_value("User", broker, "enabled"):
        frappe.throw(_("The selected broker account is disabled."))
    from egid_core.security import validate_brokerage_operator_user
    validate_brokerage_operator_user(broker, "brokerage_case_assignee_validation")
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
        frappe.throw(_("Invalid brokerage case status transition."))
    if status == "Assigned" and not doc.assigned_broker:
        frappe.throw(_("A broker must be assigned before the case can return to Assigned."))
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
