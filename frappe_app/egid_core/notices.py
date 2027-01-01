"""In-app notices about requests, replies and projects: a title and the record number, never its content or contacts."""
import frappe
from frappe import _

LINKED = ("EGID Service Request", "EGID Request Message", "EGID Project", "EGID Asset Inquiry", "EGID Brokerage Viewing", "EGID Industrial Asset",
          "EGID Company Assignment", "EGID Company Message")
CONTRACTING = ("EGID Contractor", "EGID BOQ", "EGID Project Drawing", "EGID Handover Certificate")
MASTER_DATA = ("EGID Customer Request", "EGID Supplier Change", "EGID Supplier Payment", "EGID Company Bank Change", "EGID Payment Release")
REQUEST_STAFF = ("EGID Project Manager", "EGID Brokerage Officer")


def _staff(*roles):
    from egid_core.security import as_they_are, has_conflicted_egid_roles

    with as_they_are():  # and not what the one who is signed in may do
        return _staff_now(roles, has_conflicted_egid_roles)


def _staff_now(roles, has_conflicted_egid_roles):
    users = frappe.get_all("Has Role", {"role": ["in", roles], "parenttype": "User"}, pluck="parent", distinct=True)
    active = frappe.get_all("User", {"name": ["in", users or [""]], "enabled": 1, "user_type": "System User"}, pluck="name")
    told = [user for user in active if user != "Administrator" and not has_conflicted_egid_roles(set(frappe.get_roles(user)))]
    return [user for user in told if _may_be_told(user, roles)]


def _may_be_told(user, roles):
    """The role of the owner alone brings no notice. The owner whose confirmation is broken is still told what happens to the site."""
    from egid_core.owner_identity import OWNER, owner

    return user == owner() or bool(set(roles).difference({OWNER}).intersection(frappe.get_roles(user)))


def _send(doc, users, message, *values, include_actor=False, at_once=False):
    """A notice is a courtesy: a failure is logged and never cancels the work it describes.

    So it is written after that work is stored. Inside the same transaction, two people who worked at the same moment could each wait for the other's row,
    and the database then undid the whole work of one of them. A scheduled job may need its notices `at_once`: it is repeated by itself.
    """
    told = sorted({user for user in users if user and user != "Guest" and (include_actor or user != frappe.session.user)}), (doc.doctype, doc.name), message, values
    if at_once or frappe.in_test:
        _deliver(*told)
    elif told[0]:
        frappe.db.after_commit.add(lambda: _deliver_and_store(*told))


def _deliver(users, aim, message, values):
    for user in users:
        frappe.db.savepoint("egid_notice")
        try:
            language = frappe.db.get_value("User", user, "language") or "ar"
            title = _(message, lang=language).format(*[_(value, lang=language) for value in values])
            frappe.get_doc({"doctype": "Notification Log", "type": "Alert", "for_user": user, "title": title,
                            "document_type": aim[0], "document_name": aim[1]}).insert(ignore_permissions=True)
        except frappe.QueryDeadlockError:
            raise  # the database has already undone everything, so there is no savepoint to go back to
        except Exception:
            frappe.db.rollback(save_point="egid_notice")
            frappe.log_error(title="EGID notice was not delivered")


def _deliver_and_store(*told):
    for _turn in range(3):
        try:
            _deliver(*told)
            return frappe.db.commit()
        except frappe.QueryDeadlockError:
            frappe.db.rollback()
    frappe.log_error(title="EGID notice was not delivered")
    frappe.db.commit()


def _changed(doc, field):
    before = doc.get_doc_before_save()
    return before is not None and before.get(field) != doc.get(field)


def on_service_request(doc, method=None):
    if doc.get_doc_before_save() is None:
        _send(doc, _staff(*REQUEST_STAFF), "New request: {0}", doc.name)
        _send(doc, [doc.requested_by], "We received your request {0}.", doc.name, include_actor=True)
        return
    if _changed(doc, "status"):
        _send(doc, [doc.requested_by], "Request {0}: {1}", doc.name, doc.status)
        if doc.status == "Cancelled":
            _send(doc, _staff(*REQUEST_STAFF), "The client cancelled request {0}.", doc.name)
    if frappe.flags.egid_service_request_client_edit_action:
        _send(doc, _staff(*REQUEST_STAFF), "The client edited request {0}.", doc.name)
    if _changed(doc, "assigned_to"):
        _send(doc, [doc.assigned_to], "Request {0} was assigned to you.", doc.name)
    if _changed(doc, "requested_consultation_datetime"):
        _send(doc, _staff("EGID Project Manager"), "The client asked for a time for the consultation of request {0}.", doc.name)


def on_request_message(doc, method=None):
    if doc.get_doc_before_save() is not None and not _changed(doc, "status"):
        return
    request = doc.service_request
    if doc.status == "Blocked":
        _warn_about_contacts(doc, request)
    elif doc.kind == "Company Reply":
        _send(doc, [frappe.db.get_value("EGID Service Request", request, "requested_by")], "A company replied to your request {0} through EGID.", request)
    elif doc.kind == "Client Message":
        if doc.status == "New":
            _send(doc, _staff(*REQUEST_STAFF), "New client message on request {0}", request)
    elif doc.status == "Pending Review":
        _send(doc, _staff("EGID Verification Officer"), "An official reply on request {0} awaits your review", request)
    elif doc.status == "Reviewed":
        approvers = set(_staff("EGID Owner", "EGID Project Manager")) - {doc.author, doc.reviewed_by}
        _send(doc, approvers, "An official reply on request {0} awaits your approval", request)
    elif doc.status == "Rejected":
        _send(doc, [doc.author], "Your reply on request {0} was returned with a reason", request)
    elif doc.status == "Sent":
        owner = frappe.db.get_value("EGID Service Request", request, "requested_by")
        _send(doc, [owner], "EGID replied to your request {0}.", request)


def _warn_about_contacts(doc, request):
    """Staff learn of every blocked message. From the third one in a day by the same person, the owner does too."""
    _send(doc, _staff(*REQUEST_STAFF), "A message on request {0} was blocked: it carried contact details", request)
    since = frappe.utils.add_to_date(frappe.utils.now_datetime(), days=-1)
    if frappe.db.count(doc.doctype, {"author": doc.author, "status": "Blocked", "creation": [">", since]}) >= 3:
        _send(doc, _staff("EGID Owner"), "Repeated attempts to exchange contact details on request {0}", request)


def on_deal(doc, method=None):
    from egid_core.deal_check import WAITING

    if not _changed(doc, "status"):
        return
    if doc.status == WAITING:
        _send(doc, set(_staff("EGID Owner", "EGID Verification Officer")) - {doc.owner, doc.requested_by}, "{0} {1} awaits your decision", doc.doctype, doc.name)
    elif doc.requested_by:
        _send(doc, {doc.owner, doc.requested_by}, "{0} {1}: {2}", doc.doctype, doc.name, doc.status)


def on_report_recipient(doc, method=None):
    if doc.get_doc_before_save() is None:
        _send(doc, _staff("EGID Owner"), "{0} {1} awaits your decision", doc.doctype, doc.name)
    elif _changed(doc, "status"):
        _send(doc, {doc.requested_by}, "{0} {1}: {2}", doc.doctype, doc.name, doc.status)


def report_not_sent(schedule, people):
    """A scheduled job: whoever was left out is named to the owner and to whoever prepares the report."""
    _send(schedule, {*_staff("EGID Owner"), schedule.user}, "The scheduled report {0} was not sent to: {1}", schedule.name, ", ".join(people), include_actor=True, at_once=True)


def on_partner_company(doc, method=None):
    if not _changed(doc, "status"):
        return
    if doc.status == "Awaiting Review":
        _send(doc, _staff("EGID Verification Officer"), "{0} {1} awaits your decision", doc.doctype, doc.name)
    elif doc.decided_by:
        _send(doc, {doc.owner, doc.submitted_by}, "{0} {1}: {2}", doc.doctype, doc.name, doc.status)


def _company_account(company):
    return frappe.db.get_value("EGID Partner Company", {"name": company, "status": "Active"}, "account_user")


def on_company_assignment(doc, method=None):
    if not _changed(doc, "status"):
        return
    if doc.status == "Awaiting Approval":
        _send(doc, set(_staff("EGID Owner", "EGID Project Manager")) - {doc.owner, doc.submitted_by}, "{0} {1} awaits your decision", doc.doctype, doc.name)
        return
    _send(doc, {doc.owner, doc.submitted_by}, "{0} {1}: {2}", doc.doctype, doc.name, doc.status)
    if doc.status in ("Open", "Closed"):
        _send(doc, [_company_account(doc.partner_company)], "EGID assigned you a request: {0}." if doc.status == "Open" else "Assignment {0} was closed.", doc.name)


def on_company_message(doc, method=None):
    if doc.get_doc_before_save() is not None and not _changed(doc, "status"):
        return
    request, company = frappe.db.get_value("EGID Company Assignment", doc.assignment, ["service_request", "partner_company"])
    if doc.status == "Blocked":
        _warn_about_contacts(doc, request)
    elif doc.status == "New":
        _send(doc, _staff(*REQUEST_STAFF), "A company message on request {0} awaits your review", request)
    elif doc.status == "Returned":
        _send(doc, [doc.author], "Your message on assignment {0} was returned with a reason", doc.assignment)
    elif doc.kind == "To Company":
        _send(doc, [_company_account(company)], "EGID sent you a message on assignment {0}.", doc.assignment)


def on_project(doc, method=None):
    before = doc.get_doc_before_save()
    if before is None or not doc.client_user:
        return
    old = {row.name: row.status for row in before.milestones}
    if _changed(doc, "project_status"):
        _send(doc, [doc.client_user], "Project {0}: {1}", doc.name, doc.project_status)
    elif any(row.name in old and old[row.name] != row.status for row in doc.milestones):
        _send(doc, [doc.client_user], "A step in project {0} was updated.", doc.name)


def on_asset_inquiry(doc, method=None):
    if doc.get_doc_before_save() is None:
        title = {"Viewing": "New viewing request: {0}", "Deal": "New deal request: {0}"}.get(doc.inquiry_kind, "New asset inquiry: {0}")
        _send(doc, _staff("EGID Brokerage Officer"), title, doc.name)
        _send(doc, [doc.requested_by], "EGID was notified of your request {0}.", doc.name, include_actor=True)
        return
    if _changed(doc, "status"):
        _send(doc, [doc.requested_by], "Request {0}: {1}", doc.name, doc.status)
    if _changed(doc, "assigned_to"):
        _send(doc, [doc.assigned_to], "Request {0} was assigned to you.", doc.name)


def on_viewing(doc, method=None):
    if doc.get_doc_before_save() is None or _changed(doc, "status") or _changed(doc, "scheduled_at"):
        _send(doc, [doc.client], "Your viewing {0}: {1}", doc.name, doc.status)


def on_contracting(doc, method=None):
    if not _changed(doc, "status"):
        return
    if doc.status in ("Awaiting Review", "Awaiting Owner"):
        _send(doc, _staff("EGID Verification Officer" if doc.status == "Awaiting Review" else "EGID Owner"), "{0} {1} awaits your decision", doc.doctype, doc.name)
    elif doc.get("decided_by"):
        _send(doc, {doc.owner, doc.get("submitted_by"), doc.get("proposed_by")}, "{0} {1}: {2}", doc.doctype, doc.name, doc.status)


def on_master_data(doc, method=None):
    if not _changed(doc, "status"):
        return
    waiting = {"Awaiting Review": "EGID Verification Officer" if doc.doctype in ("EGID Supplier Change", "EGID Company Bank Change") else "EGID Finance Officer",
               "Awaiting Second Review": "EGID Project Manager", "Awaiting Owner": "EGID Owner",
               **({"Approved": "EGID Finance Officer"} if doc.doctype in ("EGID Supplier Payment", "EGID Payment Release") else {})}.get(doc.status)
    if waiting:
        _send(doc, _staff(waiting), "{0} {1} awaits your decision", doc.doctype, doc.name)
    else:
        checked_by = doc.reviewed_by if doc.doctype == "EGID Company Bank Change" else None
        _send(doc, {doc.owner, doc.submitted_by, checked_by}, "{0} {1}: {2}", doc.doctype, doc.name, doc.status)


def on_money_seat(doc, method=None):
    if doc.status == "Awaiting Owner" and (doc.get_doc_before_save() is None or _changed(doc, "status")):
        _send(doc, set(_staff("EGID Owner")) - {doc.account}, "{0} {1} awaits your decision", doc.doctype, doc.name)
    elif _changed(doc, "status") and doc.status != "Closed":
        _send(doc, {doc.account}, "{0} {1}: {2}", doc.doctype, doc.name, doc.status)


def on_role_grant(doc, method=None):
    if doc.status == "Awaiting Owner" and doc.get_doc_before_save() is None:
        _send(doc, set(_staff("EGID Owner")) - {doc.account}, "{0} {1} awaits your decision", doc.doctype, doc.name)
    elif _changed(doc, "status") and doc.closing_note != "Replaced by a newer one":
        _send(doc, {doc.account, doc.asked_by} & set(frappe.get_all("User", {"name": ["in", [doc.account, doc.asked_by]], "enabled": 1}, pluck="name")), "{0} {1}: {2}", doc.doctype, doc.name, doc.status)


def on_asset(doc, method=None):
    role = {"Awaiting Supervisor": "EGID Project Manager", "Awaiting Owner": "EGID Owner"}.get(doc.approval_status)
    if role and _changed(doc, "approval_status"):
        _send(doc, _staff(role), "Asset {0} awaits your approval.", doc.name)
