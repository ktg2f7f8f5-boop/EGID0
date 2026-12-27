"""One screen for top management: what waits for a decision, and how the whole work stands. Counts only, never names or contacts."""
import frappe
from frappe import _
from frappe.utils import add_days, add_to_date, now_datetime, nowdate

VIEWERS = ("EGID Owner", "System Manager", "EGID Project Manager", "EGID Read Only Auditor")

# What each role alone can decide. A list opens with the same filters.
DECISIONS = {
    "EGID Owner": (
        ("Bid awards", "EGID BOQ", {"status": "Awaiting Owner"}),
        ("Handover certificates", "EGID Handover Certificate", {"status": "Awaiting Owner"}),
        ("Company employees", "EGID Company Member", {"status": "Awaiting Owner"}),
        ("Shared access between colleagues", "EGID Shared Access", {"status": "Awaiting Owner"}),
        ("Official replies to clients", "EGID Request Message", {"kind": "Official Reply", "status": "Reviewed"}),
        ("Company assignments", "EGID Company Assignment", {"status": "Awaiting Approval"}),
        ("Consultation fees after finance review", "EGID Service Request", {"finance_review_status": "Approved", "owner_approval_status": "Awaiting Finance Review"}),
        ("Brokerage receipts", "EGID Brokerage Payment Receipt", {"owner_approval_status": "Pending Owner Approval"}),
        ("Opportunities awaiting owner approval", "EGID Industrial Asset", {"approval_status": "Awaiting Owner"}),
        ("Site content", "EGID Site Item", {"review_status": "Under Review"}),
        ("Document templates", "EGID Document Template", {"status": "Draft"}),
    ),
    "EGID Project Manager": (
        ("New requests", "EGID Service Request", {"status": "Received"}),
        ("Client messages", "EGID Request Message", {"kind": "Client Message", "status": "New"}),
        ("Company messages", "EGID Company Message", {"status": "New"}),
        ("Company assignments", "EGID Company Assignment", {"status": "Awaiting Approval"}),
        ("Company employees", "EGID Company Member", {"status": "Draft"}),
        ("Shared access between colleagues", "EGID Shared Access", {"status": "Draft"}),
        ("Opportunities awaiting supervisor review", "EGID Industrial Asset", {"approval_status": "Awaiting Supervisor"}),
        ("Bills open for bids", "EGID BOQ", {"status": "Issued"}),
    ),
    "System Manager": (("Brokerage mandates", "EGID Brokerage Mandate", {"status": "Pending Approval"}),),
}
OPEN_REQUEST = ["in", ["Received", "Under Review", "Contacting", "Qualified", "Assigned", "In Progress"]]


def _numbers():
    today = nowdate()
    running = {"project_status": ["in", ["Active", "Under Review", "On Hold"]]}
    projects = frappe.get_all("EGID Project", filters=running, pluck="name", limit=0)
    late = frappe.db.count("EGID Project Milestone", {
        "parenttype": "EGID Project", "parent": ["in", projects or [""]], "target_date": ["<", today],
        "status": ["in", ["Not Started", "In Progress", "Blocked"]]})
    return (
        ("Clients and Requests", (
            ("Approved client accounts", "EGID Client Onboarding", {"status": "Approved"}, False),
            ("Accounts awaiting review", "EGID Client Onboarding", {"status": ["in", ["Pending Review", "Under Verification"]]}, False),
            ("Open requests", "EGID Service Request", {"status": OPEN_REQUEST}, False),
            ("Requests with no review for two days", "EGID Service Request", {"status": "Received", "creation": ["<", str(add_to_date(now_datetime(), days=-2))]}, True),
            ("Open complaints", "EGID Service Request", {"request_type": "Complaint", "status": OPEN_REQUEST}, True),
        )),
        ("Opportunities and Brokerage", (
            ("Published opportunities", "EGID Industrial Asset", {"publication_status": "Published"}, False),
            ("Opportunities awaiting review", "EGID Industrial Asset", {"verification_status": "Pending Review"}, False),
            ("Open brokerage cases", "EGID Brokerage Case", {"status": ["not in", ["Won", "Lost"]]}, False),
            ("Completed deals", "EGID Brokerage Deal", {"status": "Completed"}, False),
            ("Commissions not fully paid", "EGID Brokerage Commission", {"status": ["in", ["Pending", "Invoiced", "Partially Paid"]]}, False),
        )),
        ("Projects and Execution", (
            ("Running projects", "EGID Project", {"project_status": "Active"}, False),
            ("Projects on hold", "EGID Project", {"project_status": "On Hold"}, True),
            ("Late project steps", None, late, True),
            ("Licences that expire within 30 days", "EGID License Compliance Record", {"expiry_date": ["between", [today, add_days(today, 30)]]}, True),
            ("Qualified contractors", "EGID Contractor", {"status": "Qualified", "qualified_until": [">=", today]}, False),
        )),
        ("Experts and Store", (
            ("Approved experts", "EGID Expert Profile", {"approval_status": "Approved"}, False),
            ("Coming expert sessions", "EGID Expert Session", {"session_status": ["in", ["Confirmed", "Rescheduled"]]}, False),
            ("Session reviews to check", "EGID Session Review", {"status": "Under Review"}, False),
            ("Published store products", "EGID Store Product", {"publication_status": "Published"}, False),
        )),
    )


def _readiness():
    from egid_core.api.v1.account_security import _email_ready, _sms_ready

    return [
        ("Official outgoing email", _email_ready()),
        ("SMS company", _sms_ready()),
        ("Two-step sign-in for staff", bool(frappe.db.get_single_value("System Settings", "enable_two_factor_auth"))),
        ("Company record", bool(frappe.get_all("Company", limit=1))),
    ]


@frappe.whitelist(methods=["GET"])
def get_management_overview():
    from egid_core.control_center import closed_sections
    from egid_core.security import _deny, has_conflicted_egid_roles

    user = frappe.session.user
    roles = set(frappe.get_roles(user))
    if user != "Administrator" and (not roles.intersection(VIEWERS) or has_conflicted_egid_roles(roles)):
        _deny("management_overview", user, roles, "management_role_required")

    def item(label, doctype, filters, alert=False):
        # Everyone here sees the count; the list opens only for a role that may read these records.
        count = frappe.db.count(doctype, filters) if doctype else filters
        opens = bool(doctype) and bool(frappe.has_permission(doctype, "read"))
        return {"label": label, "count": count, "alert": bool(alert and count), "doctype": doctype if opens else None, "filters": filters if opens else None}

    role = next((role for role in ("EGID Owner", "EGID Project Manager", "System Manager") if role in roles), None)
    return {
        "decisions": [item(*row) for row in DECISIONS.get(role, ())],
        "groups": [{"title": title, "items": [item(*row) for row in rows]} for title, rows in _numbers()],
        "readiness": [{"label": label, "ready": ready} for label, ready in _readiness()],
        "closed": closed_sections(),
    }
