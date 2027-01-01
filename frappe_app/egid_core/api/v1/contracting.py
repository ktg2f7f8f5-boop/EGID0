"""Contractors, bids, drawings and handover: the manager prepares, a different person decides, and every step is logged."""
import frappe
from frappe import _
from frappe.utils import cint, flt, getdate, now_datetime, nowdate

from egid_core.egid_projects.doctype.egid_boq.egid_boq import WEIGHTS
from egid_core.governance import refuse_old_page
from egid_core.security import record_refusal, require_owner_approver, require_project_manager, require_verification_officer
from egid_core.workflow_flags import preserve_workflow_flags

CONTRACTOR, BOQ, BID = "EGID Contractor", "EGID BOQ", "EGID Contractor Bid"
DRAWING, HANDOVER = "EGID Project Drawing", "EGID Handover Certificate"


def _load(doctype, name, *statuses):
    doc = frappe.get_doc(doctype, str(name or ""), for_update=True)
    frappe.local.egid_loaded = doc
    doc.check_permission("read")
    if doc.status not in statuses:
        frappe.throw(_("This action is not available in the current status."))
    refuse_old_page(doc)
    return doc


def _save(doc, **values):
    doc.update(values)
    with preserve_workflow_flags("egid_contracting_action"):
        doc.save(ignore_permissions=True)
    return {"name": doc.name, "status": doc.status}


def _reason(text):
    text = (text or "").strip()
    if not text:
        frappe.throw(_("A reason is required."))
    return text


def _different(user, *others):
    if user in others:
        record_refusal("decide_on_own_record", "own record", getattr(frappe.local, "egid_loaded", None))
        frappe.throw(_("The person who prepared this record cannot also decide on it."), frappe.PermissionError)


def _decision(value, *allowed):
    if value not in allowed:
        frappe.throw(_("Choose one of the listed decisions."))
    return value


@frappe.whitelist(methods=["POST"])
def submit_for_review(doctype, name):
    """Contractor and drawing go to the verification officer; the handover certificate goes to the owner."""
    user = require_project_manager("contracting_submit")
    if doctype not in (CONTRACTOR, DRAWING, HANDOVER):
        frappe.throw(_("This action is not available in the current status."), frappe.PermissionError)
    doc = _load(doctype, name, *(("Draft", "Rejected", "Suspended", "Qualified") if doctype == CONTRACTOR else ("Draft", "Returned")))
    doc.check()
    if doctype == HANDOVER:
        doc.check_ready()
    if doctype == CONTRACTOR and not (doc.evidence_reference or "").strip():
        frappe.throw(_("Write where the checked papers are kept first."))
    return _save(doc, status="Awaiting Owner" if doctype == HANDOVER else "Awaiting Review", submitted_by=user,
                 decided_by=None, decided_on=None, decision_note=None)


@frappe.whitelist(methods=["POST"])
def review_contractor(name, decision, note, qualified_until=None):
    user = require_verification_officer("contractor_review")
    doc = _load(CONTRACTOR, name, "Awaiting Review")
    _different(user, doc.owner, doc.submitted_by)
    if _decision(decision, "Qualified", "Rejected") == "Qualified" and (not qualified_until or getdate(qualified_until) < getdate(nowdate())):
        frappe.throw(_("Choose the last day of the qualification."))
    return _save(doc, status=decision, qualified_until=qualified_until if decision == "Qualified" else None,
                 decided_by=user, decided_on=now_datetime(), decision_note=_reason(note))


@frappe.whitelist(methods=["POST"])
def suspend_contractor(name, note):
    user = require_project_manager("contractor_suspend")
    doc = _load(CONTRACTOR, name, "Qualified")
    return _save(doc, status="Suspended", qualified_until=None, decided_by=user, decided_on=now_datetime(), decision_note=_reason(note))


@frappe.whitelist(methods=["POST"])
def issue_boq(name):
    require_project_manager("boq_issue")
    doc = _load(BOQ, name, "Draft")
    doc.check()
    return _save(doc, status="Issued")


@frappe.whitelist(methods=["POST"])
def cancel_boq(name, note):
    user = require_project_manager("boq_cancel")
    return _save(_load(BOQ, name, "Draft", "Issued"), status="Cancelled", decided_by=user, decided_on=now_datetime(), decision_note=_reason(note))


def _ranked(boq, deciding=False):
    """Bids that price every item, best first. Price and duration score against the lowest, warranty against the longest.
    Whoever decides reads what is stored now, not what was there when the request began. The caller holds the bill."""
    bid = frappe.qb.DocType(BID)
    rows = frappe.qb.from_(bid).where(bid.boq == boq.name).orderby(bid.creation).select(
        bid.name, bid.contractor, bid.total, bid.unpriced_items, bid.duration_days, bid.warranty_months, bid.technical_score, bid.valid_until)
    rows = (rows.for_update() if deciding else rows).run(as_dict=True)
    names = dict(frappe.get_all(CONTRACTOR, {"name": ["in", [row.contractor for row in rows] or [""]]}, ["name", "contractor_name"], as_list=True))
    for row in rows:
        row.contractor_name = names.get(row.contractor)
        row.qualified = frappe.get_doc(CONTRACTOR, row.contractor, for_update=deciding).is_qualified
        row.expired = bool(row.valid_until and getdate(row.valid_until) < getdate(nowdate()))
        row.comparable = bool(row.total) and not row.unpriced_items and row.qualified and not row.expired
        row.score = None
    ready = [row for row in rows if row.comparable]
    if ready:
        price, days, warranty = min(row.total for row in ready), min(row.duration_days for row in ready), max(row.warranty_months for row in ready)
        for row in ready:
            parts = {"price_weight": price / row.total, "technical_weight": cint(row.technical_score) / 100,
                     "duration_weight": days / row.duration_days, "warranty_weight": row.warranty_months / warranty if warranty else 0}
            row.score = flt(sum(cint(boq.get(weight)) * parts[weight] for weight in WEIGHTS), 1)
    return sorted(rows, key=lambda row: (row.score is None, -(row.score or 0), row.total))


@frappe.whitelist(methods=["GET"])
def compare_bids(name):
    boq = frappe.get_doc(BOQ, str(name or ""))
    boq.check_permission("read")
    bids = _ranked(boq)
    # One person writes down the offers and proposes the winner, so the owner sees which offers were written again.
    for entry in frappe.get_all("EGID Governance Log", {"record_type": BID, "record_name": ["in", [bid.name for bid in bids] or [""]], "action": ["in", ["Edited", "State changed"]]}, ["record_name", "user", "logged_at"], order_by="logged_at asc", limit=0):
        bid = next(bid for bid in bids if bid.name == entry.record_name)
        bid.update({"changes": cint(bid.changes) + 1, "changed_on": str(entry.logged_at)[:16], "changed_by": entry.user})
    prices = {}
    for row in frappe.get_all("EGID Bid Price", {"parent": ["in", [bid.name for bid in bids] or [""]], "parenttype": BID},
                              ["parent", "item_code", "unit_price"], limit=0):
        prices.setdefault(row.item_code, {})[row.parent] = row.unit_price
    return {"currency": boq.currency, "bids": bids, "weights": {weight: cint(boq.get(weight)) for weight in WEIGHTS},
            "items": [{"item_code": row.item_code, "description": row.description, "unit": row.unit, "quantity": row.quantity,
                       "prices": prices.get(row.item_code, {})} for row in boq.items]}


@frappe.whitelist(methods=["POST"])
def propose_award(name, bid, reason):
    """The score advises only. The manager names the bid and the reason, and the owner decides."""
    user = require_project_manager("boq_award_proposal")
    doc = _load(BOQ, name, "Issued")
    chosen = next((row for row in _ranked(doc, deciding=True) if row.name == bid), None)
    if not chosen or not chosen.comparable:
        frappe.throw(_("Choose a complete and valid bid from a qualified contractor."))
    return _save(doc, status="Awaiting Owner", proposed_bid=bid, proposed_total=chosen.total, award_reason=_reason(reason), proposed_by=user)


@frappe.whitelist(methods=["POST"])
def decide_award(name, decision, note=None):
    user = require_owner_approver("boq_award_decision")
    doc = _load(BOQ, name, "Awaiting Owner")
    _different(user, doc.owner, doc.proposed_by)
    if _decision(decision, "Approved", "Returned") == "Returned":
        return _save(doc, status="Issued", proposed_bid=None, proposed_total=None, award_reason=None, proposed_by=None,
                     decided_by=user, decided_on=now_datetime(), decision_note=_reason(note))
    chosen = next((row for row in _ranked(doc, deciding=True) if row.name == doc.proposed_bid), None)
    if not chosen or not chosen.comparable:
        frappe.throw(_("Choose a complete and valid bid from a qualified contractor."))
    if flt(chosen.total, 2) != flt(doc.proposed_total, 2):
        said = _("The price of this bid is not the price that was proposed. Return the award, so that it is proposed again.")
        record_refusal("boq_award_decision", said, doc)
        frappe.throw(said)
    return _save(doc, status="Awarded", decided_by=user, decided_on=now_datetime(), decision_note=(note or "").strip() or None)


@frappe.whitelist(methods=["POST"])
def review_drawing(name, decision, note=None):
    user = require_verification_officer("drawing_review")
    doc = _load(DRAWING, name, "Awaiting Review")
    _different(user, doc.owner, doc.submitted_by)
    if _decision(decision, "Approved", "Returned") == "Returned":
        return _save(doc, status="Returned", decided_by=user, decided_on=now_datetime(), decision_note=_reason(note))
    for old in frappe.get_all(DRAWING, {"project": doc.project, "drawing_number": doc.drawing_number, "status": "Approved"}, pluck="name"):
        _save(frappe.get_doc(DRAWING, old, for_update=True), status="Superseded")
    return _save(doc, status="Approved", decided_by=user, decided_on=now_datetime(), decision_note=(note or "").strip() or None)


@frappe.whitelist(methods=["POST"])
def decide_handover(name, decision, note=None):
    user = require_owner_approver("handover_decision")
    doc = _load(HANDOVER, name, "Awaiting Owner")
    _different(user, doc.owner, doc.submitted_by)
    if _decision(decision, "Approved", "Returned") == "Returned":
        return _save(doc, status="Returned", decided_by=user, decided_on=now_datetime(), decision_note=_reason(note))
    doc.check_ready()
    return _save(doc, status="Approved", decided_by=user, decided_on=now_datetime(), decision_note=(note or "").strip() or None)
