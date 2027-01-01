"""The conversation about a request. An official reply reaches the client only after a review and an approval by others."""
import frappe
from frappe import _
from frappe.utils import now_datetime

from egid_core.contact_filter import blocked_answer, find_contacts, refuse_contacts
from egid_core.workflow_flags import preserve_workflow_flags

DOCTYPE = "EGID Request Message"
MAX_LENGTH = 5000
CLOSED = ("Closed", "Rejected")


def _text(value):
    text = str(value or "").strip()
    if not text or len(text) > MAX_LENGTH:
        frappe.throw(_("Write a message of up to 5000 characters."))
    return text


def _save(doc, **values):
    doc.update(values)
    with preserve_workflow_flags("egid_request_message_action"):
        doc.save(ignore_permissions=True)
    return {"name": doc.name, "status": doc.status}


def _load(name, *statuses, kind="Official Reply"):
    doc = frappe.get_doc(DOCTYPE, name, for_update=True)
    if doc.kind != kind or doc.status not in statuses:
        frappe.throw(_("This action is not available in the current status."))
    return doc


def _reason(reason):
    reason = str(reason or "").strip()
    if not reason:
        frappe.throw(_("A reason is required."))
    return reason


def _require_writer(action):
    from egid_core.security import require_brokerage_operator, require_project_manager

    if "EGID Brokerage Officer" in frappe.get_roles():
        return require_brokerage_operator(action)
    return require_project_manager(action)


def _require_approver(action):
    from egid_core.security import require_owner_approver, require_project_manager

    if "EGID Owner" in frappe.get_roles():
        return require_owner_approver(action)
    return require_project_manager(action)


def _own_request(service_request, action):
    from egid_core.security import require_requester

    user = require_requester(action)
    row = frappe.db.get_value("EGID Service Request", str(service_request or ""), ["requested_by", "status"], as_dict=True)
    if not row or (row.requested_by != user and not _company_reply(user, row.requested_by)):
        frappe.throw(_("This request was not found in your account."), frappe.PermissionError)
    return user, row.status


def _company_reply(user, owner):
    """A colleague of the same company, approved by the manager and the owner to follow its conversations."""
    from egid_core.api.v1.shared_access import colleagues

    return bool(colleagues(user).get(owner, {}).get("reply"))


@frappe.whitelist(methods=["GET"])
def get_messages(service_request):
    """The client's own messages and the replies that were approved and sent. Drafts and staff names stay internal."""
    _own_request(service_request, "request_messages_read")
    rows = frappe.get_all(
        DOCTYPE,
        filters={"service_request": service_request, "status": ["!=", "Blocked"]},
        or_filters=[["kind", "=", "Client Message"], ["status", "=", "Sent"]],
        fields=["kind", "body", "creation", "sent_on"], limit=200,
    )
    messages = [{"from_egid": row.kind != "Client Message", "from_company": row.kind == "Company Reply", "body": row.body, "sent_on": row.sent_on or row.creation} for row in rows]
    return {"messages": sorted(messages, key=lambda row: row["sent_on"])}


@frappe.whitelist(methods=["POST"])
def send_message(service_request, body):
    from egid_core.security import limit_submissions

    user, status = _own_request(service_request, "request_message_send")
    if status in CLOSED:
        frappe.throw(_("This request is closed. Send a new request instead."))
    from egid_core.control_center import require_messages
    require_messages(frappe.db.get_value("EGID Service Request", service_request, "request_type"))
    text = _text(body)
    limit_submissions("request_message")
    earlier = frappe.get_all(DOCTYPE, {"service_request": service_request, "author": user, "kind": "Client Message"}, pluck="body",
                             order_by="creation desc", limit=2)
    found = find_contacts(text, earlier[::-1])
    saved = _save(frappe.new_doc(DOCTYPE), service_request=service_request, kind="Client Message", status="Blocked" if found else "New",
                  body=text, author=user, blocked_for=", ".join(found) or None)
    return {**saved, **(blocked_answer(found) if found else {})}


@frappe.whitelist(methods=["POST"])
def mark_read(name):
    _require_writer("request_message_read")
    return _save(_load(name, "New", kind="Client Message"), status="Read")


def _company_words(service_request):
    """Names and emails of the companies assigned to a request: they stay with EGID."""
    companies = frappe.get_all("EGID Company Assignment", {"service_request": service_request}, pluck="partner_company")
    rows = frappe.get_all("EGID Partner Company", {"name": ["in", companies or [""]]}, ["company_name", "representative_name", "representative_email"])
    return [word for row in rows for word in row.values() if word]


@frappe.whitelist(methods=["POST"])
def write_reply(service_request, body, name=None):
    """Create a draft reply, or let its author correct a draft or a rejected one."""
    user = _require_writer("official_reply_write")
    text = _text(body)
    refuse_contacts(text, _company_words(service_request))
    if name:
        doc = _load(name, "Draft", "Rejected")
        if doc.author != user or doc.service_request != service_request:
            frappe.throw(_("Only the writer can change this reply."), frappe.PermissionError)
        return _save(doc, body=text, status="Draft", reviewed_by=None, reviewed_on=None, decision_reason=None)
    if not frappe.db.exists("EGID Service Request", service_request):
        frappe.throw(_("The service request was not found."))
    return _save(frappe.new_doc(DOCTYPE), service_request=service_request, kind="Official Reply", status="Draft", body=text, author=user)


@frappe.whitelist(methods=["POST"])
def submit_reply(name):
    user = _require_writer("official_reply_submit")
    doc = _load(name, "Draft")
    if doc.author != user:
        frappe.throw(_("Only the writer can change this reply."), frappe.PermissionError)
    return _save(doc, status="Pending Review")


@frappe.whitelist(methods=["POST"])
def review_reply(name, decision, reason=None):
    from egid_core.security import require_verification_officer

    user = require_verification_officer("official_reply_review")
    doc = _load(name, "Pending Review")
    if doc.author == user:
        frappe.throw(_("The writer, the reviewer and the approver must be different people."), frappe.PermissionError)
    if decision == "Rejected":
        return _save(doc, status="Rejected", reviewed_by=user, reviewed_on=now_datetime(), decision_reason=_reason(reason))
    if decision != "Approved":
        frappe.throw(_("Choose approve or reject."))
    return _save(doc, status="Reviewed", reviewed_by=user, reviewed_on=now_datetime())


@frappe.whitelist(methods=["POST"])
def approve_reply(name, decision, reason=None):
    """The final approval sends the reply to the client's account."""
    user = _require_approver("official_reply_approve")
    doc = _load(name, "Reviewed")
    if not doc.reviewed_by or user in (doc.author, doc.reviewed_by):
        frappe.throw(_("The writer, the reviewer and the approver must be different people."), frappe.PermissionError)
    if decision == "Rejected":
        return _save(doc, status="Rejected", decision_reason=_reason(reason))
    if decision != "Approved":
        frappe.throw(_("Choose approve or reject."))
    return _save(doc, status="Sent", approved_by=user, sent_on=now_datetime())


@frappe.whitelist(methods=["POST"])
def withdraw_reply(name, reason):
    user = _require_writer("official_reply_withdraw")
    doc = _load(name, "Draft", "Pending Review", "Reviewed", "Rejected")
    if doc.author != user:
        frappe.throw(_("Only the writer can change this reply."), frappe.PermissionError)
    return _save(doc, status="Withdrawn", decision_reason=_reason(reason))
