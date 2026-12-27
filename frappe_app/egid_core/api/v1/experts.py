"""Public expert pages, the client's own sessions, and ratings that appear only after a staff review."""
import frappe
from frappe import _
from frappe.utils import cint, now_datetime

from egid_core.workflow_flags import preserve_workflow_flags

PROFILE, SESSION, REVIEW = "EGID Expert Profile", "EGID Expert Session", "EGID Session Review"
PUBLIC = {"approval_status": "Approved", "public_listing_enabled": 1}
# Phone, email, login account and internal notes are never part of this list.
PUBLIC_FIELDS = [
    "name", "provider_name", "name_en", "provider_type", "service_category", "specialties", "specialties_en",
    "profile_summary", "profile_summary_en", "city", "governorate", "photo", "years_of_experience", "hourly_rate", "rate_currency",
]


@frappe.whitelist(allow_guest=True, methods=["GET"])
def list_experts():
    experts = frappe.get_all(PROFILE, filters=PUBLIC, fields=PUBLIC_FIELDS, order_by="provider_name asc", limit=200)
    by_name = {row.name: row for row in experts}
    for row in experts:
        row.update({"works": [], "reviews": [], "rating": None, "rating_count": 0})
        row["hourly_rate"] = row.hourly_rate or None
    if not experts:
        return {"items": []}
    names = ["in", list(by_name)]
    for work in frappe.get_all("EGID Expert Work", filters={"parenttype": PROFILE, "parent": names},
                               fields=["parent", "work_year", "title_ar", "title_en", "details_ar", "details_en"],
                               order_by="work_year desc, idx asc", limit=0):
        by_name[work.pop("parent")]["works"].append(work)
    totals = {}
    for review in frappe.get_all(REVIEW, filters={"status": "Published", "expert_profile": names},
                                 fields=["expert_profile", "rating", "comment", "creation"], order_by="creation desc", limit=0):
        name = review.pop("expert_profile")
        totals.setdefault(name, []).append(review.rating)
        if review.comment and len(by_name[name]["reviews"]) < 10:
            by_name[name]["reviews"].append({"rating": review.rating, "comment": review.comment, "on": str(review.creation)[:10]})
    for name, ratings in totals.items():
        by_name[name].update({"rating": round(sum(ratings) / len(ratings), 1), "rating_count": len(ratings)})
    return {"items": experts}


def require_public_expert(name):
    if not frappe.db.exists(PROFILE, {"name": str(name), **PUBLIC}):
        frappe.throw(_("This expert is not available for booking."))
    return str(name)


@frappe.whitelist(methods=["GET"])
def get_my_sessions():
    """The client's sessions. Where to meet appears once the session is confirmed and its request is fully paid."""
    from egid_core.security import require_egid_client

    user = require_egid_client("my_expert_sessions")
    rows = frappe.get_all(SESSION, filters={"client_user": user}, order_by="requested_at desc", limit=50, fields=[
        "name", "service_request", "session_type", "session_status", "session_mode", "preferred_start", "scheduled_start",
        "scheduled_end", "expert_profile", "preferred_expert", "location", "meeting_url"])
    if not rows:
        return {"items": []}
    paid = set(frappe.get_all("EGID Service Request", pluck="name", filters={
        "name": ["in", [row.service_request for row in rows]], "consultation_payment_status": "Paid", "finance_review_status": "Approved"}))
    experts = {row.name: row for row in frappe.get_all(PROFILE, fields=["name", "provider_name", "name_en"], filters={
        "name": ["in", [name for row in rows for name in (row.expert_profile, row.preferred_expert) if name] or [""]]})}
    rated = set(frappe.get_all(REVIEW, filters={"client_user": user}, pluck="expert_session", limit=0))
    for row in rows:
        expert, asked = (experts.get(row.pop(field)) or {} for field in ("expert_profile", "preferred_expert"))
        row.update({"expert_ar": expert.get("provider_name"), "expert_en": expert.get("name_en") or expert.get("provider_name"),
                    "asked_ar": asked.get("provider_name"), "asked_en": asked.get("name_en") or asked.get("provider_name"),
                    "can_rate": bool(expert) and row.session_status == "Completed" and row.name not in rated, "rated": row.name in rated})
        if row.session_status not in ("Confirmed", "Rescheduled") or row.service_request not in paid:
            row["location"] = row["meeting_url"] = None
    return {"items": rows}


def _save(doc):
    with preserve_workflow_flags("egid_session_review_action"):
        doc.save(ignore_permissions=True)
    return {"name": doc.name, "status": doc.status}


@frappe.whitelist(methods=["POST"])
def rate_session(session, rating, comment=None):
    from egid_core.security import limit_submissions, require_egid_client

    user = require_egid_client("expert_session_rating")
    row = frappe.db.get_value(SESSION, {"name": str(session or ""), "client_user": user}, ["name", "session_status", "expert_profile"],
                              as_dict=True, for_update=True)
    if not row:
        frappe.throw(_("This session was not found in your account."), frappe.PermissionError)
    if row.session_status != "Completed" or not row.expert_profile:
        frappe.throw(_("You can rate a session after it is completed."))
    if frappe.db.exists(REVIEW, {"expert_session": row.name}):
        frappe.throw(_("You already rated this session."))
    limit_submissions("session_rating")
    return _save(frappe.get_doc({
        "doctype": REVIEW, "expert_session": row.name, "expert_profile": row.expert_profile, "client_user": user,
        "rating": cint(rating), "comment": str(comment or "").strip()[:1000], "status": "Under Review"}))


@frappe.whitelist(methods=["POST"])
def decide_review(name, decision, reason=None):
    """Publish or hide a rating. Hiding needs a reason, so a low rating never disappears silently."""
    from egid_core.security import require_expert_operations_staff

    user = require_expert_operations_staff("session_review_decision")
    if decision not in ("Published", "Hidden"):
        frappe.throw(_("Choose publish or hide."))
    reason = str(reason or "").strip()
    if decision == "Hidden" and not reason:
        frappe.throw(_("A reason is required."))
    doc = frappe.get_doc(REVIEW, name, for_update=True)
    doc.update({"status": decision, "decision_reason": reason, "reviewed_by": user, "reviewed_on": now_datetime()})
    return _save(doc)
