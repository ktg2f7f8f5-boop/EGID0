"""Companies that answer assigned requests. EGID stands between the company and the client in both directions."""
import frappe
from frappe import _
from frappe.utils import now_datetime

from egid_core.account_sessions import end_sessions_after_commit
from egid_core.api.v1.contracting import _decision, _different, _load, _reason, _save
from egid_core.api.v1.messages import CLOSED, DOCTYPE as REQUEST_MESSAGE, _require_approver, _require_writer, _text
from egid_core.api.v1.messages import _load as _load_client_message, _save as _save_client_message
from egid_core.contact_filter import blocked_answer, find_contacts, refuse_contacts
from egid_core.security import limit_submissions, require_egid_company, require_project_manager, require_verification_officer
from egid_core.workflow_flags import preserve_workflow_flags

COMPANY, ASSIGNMENT, MESSAGE = "EGID Partner Company", "EGID Company Assignment", "EGID Company Message"
ROLE = "EGID Company"
FOLLOWERS = {"EGID Project Manager", "EGID Brokerage Officer", "EGID Verification Officer", "EGID Owner", "EGID Read Only Auditor"}


def _save_message(doc, **values):
    doc.update(values)
    with preserve_workflow_flags("egid_company_message_action"):
        doc.save(ignore_permissions=True)
    return {"name": doc.name, "status": doc.status}


def _request_open(service_request):
    return frappe.db.get_value("EGID Service Request", service_request, "status") not in (*CLOSED, "Cancelled", "Completed")


def _open_assignment(name):
    doc = _load(ASSIGNMENT, name, "Open")
    if not _request_open(doc.service_request):
        frappe.throw(_("This request is closed. Send a new request instead."))
    return doc


# The company account


@frappe.whitelist(methods=["POST"])
def submit_company(name):
    user = require_project_manager("partner_company_submit")
    doc = _load(COMPANY, name, "Draft", "Rejected", "Suspended")
    doc.check()
    if not (doc.evidence_reference or "").strip():
        frappe.throw(_("Write where the checked papers are kept first."))
    return _save(doc, status="Awaiting Review", submitted_by=user, decided_by=None, decided_on=None, decision_note=None)


def _open_account(doc):
    """Give the representative a sign-in account that can do nothing but answer its own assignments."""
    from egid_core.api.v1.account_security import _email_ready
    from egid_core.security import has_conflicted_egid_roles

    name = frappe.db.get_value("User", {"email": doc.representative_email})
    if name:
        user = frappe.get_doc("User", name)
        if user.user_type != "Website User" or not user.enabled or has_conflicted_egid_roles({*frappe.get_roles(name), ROLE}):
            frappe.throw(_("This email already belongs to an account of another kind. Use a separate email for the company."))
        user.flags.ignore_permissions = True
        user.add_roles(ROLE)
        return user.name, False
    welcome = _email_ready()
    user = frappe.get_doc({"doctype": "User", "email": doc.representative_email, "first_name": doc.representative_name, "enabled": 1,
                           "user_type": "Website User", "language": "ar", "send_welcome_email": int(welcome), "roles": [{"role": ROLE}]})
    user.insert(ignore_permissions=True)
    return user.name, welcome


def _close_account(doc):
    """Remove the access and end every open session at once."""
    if doc.account_user and frappe.db.exists("User", doc.account_user):
        user = frappe.get_doc("User", doc.account_user)
        user.flags.ignore_permissions = True
        user.remove_roles(ROLE)
        end_sessions_after_commit(user.name)


@frappe.whitelist(methods=["POST"])
def review_company(name, decision, note):
    user = require_verification_officer("partner_company_review")
    doc = _load(COMPANY, name, "Awaiting Review")
    _different(user, doc.owner, doc.submitted_by)
    account, welcome = (None, False)
    if _decision(decision, "Active", "Rejected") == "Active":
        account, welcome = _open_account(doc)
    saved = _save(doc, status=decision, account_user=account, decided_by=user, decided_on=now_datetime(), decision_note=_reason(note))
    if decision == "Active" and not welcome:
        frappe.msgprint(_("The account is ready. No email was sent; the representative sets a password from “Forgot password” once email works."))
    return {**saved, "email_sent": welcome}


@frappe.whitelist(methods=["POST"])
def suspend_company(name, note):
    user = require_project_manager("partner_company_suspend")
    doc = _load(COMPANY, name, "Active")
    _close_account(doc)
    return _save(doc, status="Suspended", decided_by=user, decided_on=now_datetime(), decision_note=_reason(note))


# The assignment


@frappe.whitelist(methods=["POST"])
def assign_request(service_request, title, brief, partner_company=None):
    """Prepare the assignment from any request: store, supply or service. A store request goes to the supplier of the product."""
    user = require_project_manager("company_assignment_prepare")
    if not frappe.db.exists("EGID Service Request", service_request) or not _request_open(service_request):
        frappe.throw(_("This request is closed. Send a new request instead."))
    if not partner_company:
        product = frappe.db.get_value("EGID Service Request", service_request, "store_product")
        supplier = frappe.db.get_value("EGID Store Product", product, "supplier") if product else None
        partner_company = frappe.db.get_value(COMPANY, {"supplier": supplier, "status": "Active"}) if supplier else None
    if not partner_company:
        frappe.throw(_("Choose the company. No active company is linked to the supplier of this product."))
    if frappe.db.get_value(COMPANY, partner_company, "status") != "Active":
        frappe.throw(_("The company account is not active."))
    doc = frappe.get_doc({"doctype": ASSIGNMENT, "service_request": service_request, "partner_company": partner_company,
                          "assignment_title": title, "brief": brief}).insert()
    return _save(doc, status="Awaiting Approval", submitted_by=user)


@frappe.whitelist(methods=["GET"])
def get_conversation(service_request):
    """Both sides of one request in one window for EGID staff: what came in, what was passed on and what was blocked."""
    from egid_core.security import _deny, has_conflicted_egid_roles

    user, roles = frappe.session.user, set(frappe.get_roles())
    if not roles.intersection(FOLLOWERS) or has_conflicted_egid_roles(roles):
        _deny("company_conversation_read", user, roles, "staff_role_required")
    assignments = {row.name: row for row in frappe.get_all(ASSIGNMENT, {"service_request": service_request},
                                                           ["name", "assignment_title", "partner_company", "status"], limit=100)}
    companies = dict(frappe.get_all(COMPANY, {"name": ["in", [row.partner_company for row in assignments.values()] or [""]]}, ["name", "company_name"], as_list=True))
    fields = ["name", "kind", "status", "body", "blocked_for", "creation", "author"]
    client = frappe.get_all(REQUEST_MESSAGE, {"service_request": service_request}, fields, order_by="creation desc", limit=200)
    # A message that was only passed on is shown once, with the side that wrote it.
    company = frappe.get_all(MESSAGE, {"assignment": ["in", list(assignments) or [""]]}, [*fields, "assignment", "request_message"], order_by="creation desc", limit=200)
    rows = [{**row, "side": "Client" if row.kind == "Client Message" else "EGID", "doctype": REQUEST_MESSAGE} for row in client if row.kind != "Company Reply"]
    rows += [{**row, "side": companies[assignments[row.assignment].partner_company] if row.kind == "From Company" else "EGID", "doctype": MESSAGE}
             for row in company if row.kind == "From Company" or not row.request_message]
    return {"messages": sorted(rows, key=lambda row: row["creation"]), "can_pass": bool(roles.intersection({"EGID Project Manager", "EGID Brokerage Officer"})),
            "assignments": [{"name": row.name, "title": row.assignment_title, "company": companies.get(row.partner_company), "status": row.status} for row in assignments.values()]}


@frappe.whitelist(methods=["POST"])
def submit_assignment(name):
    user = require_project_manager("company_assignment_submit")
    doc = _load(ASSIGNMENT, name, "Draft", "Returned")
    doc.check()
    if frappe.db.get_value(COMPANY, doc.partner_company, "status") != "Active":
        frappe.throw(_("The company account is not active."))
    return _save(doc, status="Awaiting Approval", submitted_by=user, decided_by=None, decided_on=None, decision_note=None)


@frappe.whitelist(methods=["POST"])
def decide_assignment(name, decision, note=None):
    """The company sees the assignment only after a second person agrees to what it shows."""
    user = _require_approver("company_assignment_decide")
    doc = _load(ASSIGNMENT, name, "Awaiting Approval")
    _different(user, doc.owner, doc.submitted_by)
    approved = _decision(decision, "Approved", "Returned") == "Approved"
    return _save(doc, status="Open" if approved else "Returned", decided_by=user, decided_on=now_datetime(),
                 decision_note=note if approved else _reason(note))


@frappe.whitelist(methods=["POST"])
def close_assignment(name, note):
    user = require_project_manager("company_assignment_close")
    return _save(_load(ASSIGNMENT, name, "Open"), status="Closed", decided_by=user, decided_on=now_datetime(), decision_note=_reason(note))


# The company's side


def requesting_company():
    """The reviewed name of the signed-in company, or None for any other account."""
    if ROLE not in frappe.get_roles():
        return None
    return frappe.db.get_value(COMPANY, _my_company("company_request")[1], "company_name")


def _my_company(action):
    user = require_egid_company(action)
    company = frappe.db.get_value(COMPANY, {"account_user": user, "status": "Active"})
    if not company:
        frappe.throw(_("The company account is not active."), frappe.PermissionError)
    return user, company


def _my_assignment(name, action):
    user, company = _my_company(action)
    row = frappe.db.get_value(ASSIGNMENT, {"name": str(name or ""), "partner_company": company, "status": ["in", ["Open", "Closed"]]},
                              ["name", "assignment_title", "brief", "status", "service_request"], as_dict=True)
    if not row:
        frappe.throw(_("This assignment was not found in your account."), frappe.PermissionError)
    return user, row


@frappe.whitelist(methods=["GET"])
def get_my_assignments():
    """The company's own assignments, without the client or the request number, and the requests that it made for itself."""
    user, company = _my_company("company_assignments_read")
    return {"company": frappe.db.get_value(COMPANY, company, "company_name"), "items": frappe.get_all(
        ASSIGNMENT, {"partner_company": company, "status": ["in", ["Open", "Closed"]]},
        ["name", "assignment_title", "brief", "status", "decided_on"], order_by="modified desc", limit=100),
        "requests": frappe.get_all("EGID Service Request", {"requested_by": user}, ["name", "subject", "request_type", "status", "creation"],
                                   order_by="creation desc", limit=100)}


@frappe.whitelist(methods=["GET"])
def get_company_messages(assignment):
    _user, row = _my_assignment(assignment, "company_messages_read")
    rows = frappe.get_all(MESSAGE, {"assignment": row.name, "status": ["!=", "Blocked"]},
                          ["kind", "status", "body", "decision_reason", "creation"], order_by="creation asc", limit=200)
    return {"open": row.status == "Open" and _request_open(row.service_request), "title": row.assignment_title, "brief": row.brief, "messages": [
        {"from_egid": item.kind == "To Company", "status": item.status, "body": item.body, "sent_on": item.creation,
         "reason": item.decision_reason if item.status == "Returned" else None} for item in rows]}


@frappe.whitelist(methods=["POST"])
def send_company_message(assignment, body):
    user, row = _my_assignment(assignment, "company_message_send")
    if row.status != "Open" or not _request_open(row.service_request):
        frappe.throw(_("This assignment is closed."))
    from egid_core.control_center import require_messages
    require_messages(frappe.db.get_value("EGID Service Request", row.service_request, "request_type"))
    text = _text(body)
    limit_submissions("company_message")
    earlier = frappe.get_all(MESSAGE, {"assignment": row.name, "author": user}, pluck="body", order_by="creation desc", limit=2)
    found = find_contacts(text, earlier[::-1])
    saved = _save_message(frappe.new_doc(MESSAGE), assignment=row.name, kind="From Company", status="Blocked" if found else "New", body=text,
                          author=user, blocked_for=", ".join(found) or None)
    return {**saved, **(blocked_answer(found) if found else {})}


# The member of staff in the middle


def _load_message(name):
    doc = frappe.get_doc(MESSAGE, str(name or ""), for_update=True)
    if doc.kind != "From Company" or doc.status != "New":
        frappe.throw(_("This action is not available in the current status."))
    return doc


@frappe.whitelist(methods=["POST"])
def pass_to_client(name, body=None):
    """Staff read the company's message, correct it when needed, and send it to the client without naming the company."""
    user = _require_writer("company_message_pass")
    doc = _load_message(name)
    assignment = _open_assignment(doc.assignment)
    text = _text(body or doc.body)
    refuse_contacts(text, assignment.company_words())
    sent = _save_client_message(frappe.new_doc(REQUEST_MESSAGE), service_request=assignment.service_request, kind="Company Reply", status="Sent",
                                body=text, author=doc.author, reviewed_by=user, reviewed_on=now_datetime(), sent_on=now_datetime())
    return _save_message(doc, status="Passed On", reviewed_by=user, reviewed_on=now_datetime(), request_message=sent["name"])


@frappe.whitelist(methods=["POST"])
def return_to_company(name, reason):
    user = _require_writer("company_message_return")
    doc = _load_message(name)
    refuse_contacts(_reason(reason), _open_assignment(doc.assignment).client_words())
    return _save_message(doc, status="Returned", reviewed_by=user, reviewed_on=now_datetime(), decision_reason=_reason(reason))


@frappe.whitelist(methods=["POST"])
def pass_to_company(name, assignment, body=None):
    """The client's message reaches the company the same way: read by staff first, and without the client's details."""
    user = _require_writer("client_message_pass")
    doc = _load_client_message(name, "New", "Read", kind="Client Message")
    target = _open_assignment(assignment)
    if target.service_request != doc.service_request:
        frappe.throw(_("Choose an assignment of the same request."))
    text = _text(body or doc.body)
    refuse_contacts(text, target.client_words())
    _save_message(frappe.new_doc(MESSAGE), assignment=target.name, kind="To Company", status="Sent", body=text, author=doc.author,
                  reviewed_by=user, reviewed_on=now_datetime(), request_message=doc.name)
    return _save_client_message(doc, status="Passed On", reviewed_by=user, reviewed_on=now_datetime())


@frappe.whitelist(methods=["POST"])
def write_to_company(name, body):
    """A question or an answer from EGID itself."""
    user = _require_writer("company_message_write")
    target = _open_assignment(name)
    text = _text(body)
    refuse_contacts(text, target.client_words())
    return _save_message(frappe.new_doc(MESSAGE), assignment=target.name, kind="To Company", status="Sent", body=text, author=user)
