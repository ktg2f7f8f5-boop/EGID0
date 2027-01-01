"""One screen for top management: what waits for a decision, and how the whole work stands. Counts only, never names or contacts."""
import frappe
from frappe import _
from frappe.utils import add_days, add_to_date, date_diff, flt, getdate, now_datetime, nowdate

from egid_core.master_data import PAYEE, approval_state, our_state

VIEWERS = ("EGID Owner", "System Manager", "EGID Project Manager", "EGID Read Only Auditor")

# What each role alone can decide. A list opens with the same filters.
DECISIONS = {
    "EGID Owner": (
        ("Bid awards", "EGID BOQ", {"status": "Awaiting Owner"}),
        ("Supplier data changes", "EGID Supplier Change", {"status": "Awaiting Owner"}),
        ("Accounts to confirm for money", "EGID Money Seat", {"status": "Awaiting Owner"}),
        ("Roles to approve", "EGID Role Grant", {"status": "Awaiting Owner"}),
        ("Payments that wait for a release", "EGID Payment Release", {"status": "Awaiting Owner"}),
        ("Changes to our bank accounts", "EGID Company Bank Change", {"status": "Awaiting Owner"}),
        ("Supplier payments", "EGID Supplier Payment", {"status": "Awaiting Owner"}),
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
        ("Supplier data changes", "EGID Supplier Change", {"status": "Awaiting Second Review"}),
    ),
    "System Manager": (("Brokerage mandates", "EGID Brokerage Mandate", {"status": "Pending Approval"}),),
}
OPEN_REQUEST = ["in", ["Received", "Under Review", "Contacting", "Qualified", "Assigned", "In Progress"]]


def _sold_and_published():
    """An opportunity that visitors still see although a deal on it was completed after its publication."""
    return frappe.db.sql("""select count(distinct a.name) from `tabEGID Industrial Asset` a join `tabEGID Brokerage Deal` d on d.industrial_asset = a.name and d.status = 'Completed'
        where a.publication_status = 'Published' and d.closed_on >= a.published_on""")[0][0]


def _numbers():
    today = nowdate()
    sold = frappe.get_all("EGID Brokerage Deal", {"status": "Completed"}, pluck="name", limit=0)
    running = {"project_status": ["in", ["Active", "Under Review", "On Hold"]]}
    projects = frappe.get_all("EGID Project", filters=running, pluck="name", limit=0)
    late = frappe.db.count("EGID Project Milestone", {
        "parenttype": "EGID Project", "parent": ["in", projects or [""]], "target_date": ["<", today],
        "status": ["in", ["Not Started", "In Progress", "Blocked"]]})
    accounts = frappe.get_all("Bank Account", {"party_type": "Supplier", "disabled": 0}, ["name", "party", "disabled", *PAYEE], limit=0)
    ours = frappe.get_all("Bank Account", {"is_company_account": 1, "disabled": 0}, ["name", "company", "account", "is_company_account", "disabled", *PAYEE], limit=0)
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
            ("Supplier bank accounts with no valid approval", None, sum(approval_state(row) != "Approved" for row in accounts), True),
            ("Our bank accounts with no valid approval", None, sum(our_state(row) != "Approved" for row in ours), True),
            ("Completed deals without a commission record", None, len(set(sold) - set(frappe.get_all("EGID Brokerage Commission", pluck="deal", limit=0))), True),
            ("Published opportunities that are already sold", None, _sold_and_published(), True),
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


def _flow(start, end):
    """What happened between two dates. Each line counts by the date on which the thing really happened."""
    between = ["between", [start, end]]
    return (
        ("New requests", "EGID Service Request", {"creation": between}),
        ("Complaints received", "EGID Service Request", {"request_type": "Complaint", "creation": between}),
        ("Client accounts approved", "EGID Client Onboarding", {"approved_on": between}),
        ("Opportunities published", "EGID Industrial Asset", {"published_on": between}),
        ("Deals completed", "EGID Brokerage Deal", {"status": "Completed", "closed_on": between}),
        ("Projects started", "EGID Project", {"actual_start_date": between}),
        ("Projects completed", "EGID Project", {"project_status": "Completed", "actual_completion_date": between}),
        ("Handover certificates approved", "EGID Handover Certificate", {"status": "Approved", "decided_on": between}),
        ("Expert sessions held", "EGID Expert Session", {"session_status": "Completed", "scheduled_start": between}),
        ("Messages blocked for contact details", "EGID Request Message", {"status": "Blocked", "creation": between}),
    )


def _money(start, end):
    """Recorded money by currency. Different currencies are never added together."""
    between = ["between", [start, end]]
    lines = (
        ("Commissions paid by clients", "EGID Brokerage Payment Receipt", "amount", {"owner_approval_status": "Approved", "received_on": between}),
        ("Consultation fees paid by clients", "EGID Consultation Payment Receipt", "amount", {"paid_on": between}),
    )
    out = []
    for label, doctype, field, filters in lines:
        totals = {}
        for row in frappe.get_all(doctype, filters, ["currency", field], limit=0):
            totals[row.currency] = totals.get(row.currency, 0) + flt(row[field])
        out.append({"label": label, "totals": [{"currency": key, "amount": flt(value, 2)} for key, value in sorted(totals.items())]})
    return out


@frappe.whitelist(methods=["GET"])
def get_management_report(from_date, to_date):
    """A period report for top management to print: counts beside the period before it, and recorded money for the owner and the auditor."""
    roles = _require_viewer("management_report")
    start, end = getdate(from_date), getdate(to_date)
    if start > end or date_diff(end, start) > 366:
        frappe.throw(_("Choose a period of one year or less."))
    days = date_diff(end, start) + 1
    before = add_days(start, -days), add_days(start, -1)

    def counts(first, last):
        return [frappe.db.count(doctype, filters) for _label, doctype, filters in _flow(f"{first} 00:00:00", f"{last} 23:59:59")]

    labels = [row[0] for row in _flow(start, end)]
    return {
        "from_date": str(start), "to_date": str(end), "previous_from": str(before[0]), "previous_to": str(before[1]),
        "activity": [{"label": label, "count": now, "previous": old} for label, now, old in zip(labels, counts(start, end), counts(*before), strict=True)],
        "groups": [{"title": title, "items": [{"label": label, "count": frappe.db.count(doctype, filters) if doctype else filters}
                                              for label, doctype, filters, _alert in rows]} for title, rows in _numbers()],
        # A project manager sees the work, not the money.
        "money": _money(f"{start} 00:00:00", f"{end} 23:59:59") if roles.intersection({"EGID Owner", "EGID Read Only Auditor"}) else None,
        "made_on": str(now_datetime())[:16],
    }


def _readiness():
    from egid_core.api.v1.account_security import _email_ready, _sms_ready
    from egid_core.papers import opened
    from egid_core.site_code import limited, written_on_the_site

    return [
        ("Official outgoing email", _email_ready()),
        ("SMS company", _sms_ready()),
        ("Two-step sign-in for staff", bool(frappe.db.get_single_value("System Settings", "enable_two_factor_auth"))),
        ("No code written on the running site", not written_on_the_site()),
        ("No record opened to single people", not opened()),
        ("No staff account limited to single records", not limited()),
        ("Company record", bool(frappe.get_all("Company", limit=1))),
    ]


def _require_viewer(action):
    from egid_core.security import _deny, has_conflicted_egid_roles

    user = frappe.session.user
    roles = set(frappe.get_roles(user))
    if user != "Administrator" and (not roles.intersection(VIEWERS) or has_conflicted_egid_roles(roles)):
        _deny(action, user, roles, "management_role_required")
    return roles


@frappe.whitelist(methods=["GET"])
def get_management_overview():
    from egid_core.control_center import closed_sections

    roles = _require_viewer("management_overview")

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
