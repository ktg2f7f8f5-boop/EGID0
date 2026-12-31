"""Who receives a scheduled report: its maker asks for one person with a reason and a time, the owner decides, and either of them ends it. Whoever sends a report never approves it."""
import frappe
from frappe import _
from frappe.utils import add_days, cint, now_datetime

from egid_core.owner_identity import owner
from egid_core.report_mail import APPROVAL, LINK, REPORT, account_of, digest, may_receive, measured
from egid_core.workflow_flags import preserve_workflow_flags

LONGEST = 366


def _owner(action):
    from egid_core.security import require_owner_approver

    return require_owner_approver(action)


def _refuse(doc, why):
    from egid_core.security import record_refusal

    record_refusal("report_recipient", why, doc)
    frappe.throw(why, frappe.PermissionError)


def _save(doc, **values):
    doc.update(values)
    with preserve_workflow_flags("egid_report_mail_action"):
        doc.save(ignore_permissions=True)
    return {"name": doc.name, "status": doc.get("status")}


def _required(text):
    if not (text or "").strip():
        frappe.throw(_("Write the reason."))
    return text.strip()


def _may_get(person, level, report):
    if not may_receive(person, level, report):
        frappe.throw(_("{0} cannot receive this report. A recipient is an open account of this site's staff that may read the report itself.").format(frappe.bold(frappe.utils.escape_html(person or ""))), frappe.PermissionError)


@frappe.whitelist(methods=["POST"])
def ask_for_recipient(auto_report, recipient, reason, days):
    schedule = frappe.get_doc(REPORT, auto_report)
    if frappe.session.user != schedule.user:
        _refuse(schedule, _("Only the person who prepares the report asks for its recipients."))
    if frappe.session.user == owner():
        _refuse(schedule, _("The owner approves the recipients, and nobody approves an own report. Somebody else has to prepare it."))
    person = account_of(recipient) or (recipient if frappe.db.exists("User", recipient) else None)
    if not person or frappe.db.get_value("User", person, "email") not in (schedule.email_to or "").split():
        frappe.throw(_("First write this person into the report as a recipient."))
    if not 1 <= cint(days) <= LONGEST:
        frappe.throw(_("Write how many days, at most {0}.").format(LONGEST))
    level = measured(schedule)
    _may_get(person, level, schedule.report)
    # one request at a time for one person and one report
    frappe.db.get_value(REPORT, schedule.name, "name", for_update=True)
    if frappe.db.get_value(APPROVAL, {"auto_report": schedule.name, "recipient": person, "status": "Awaiting Owner"}, for_update=True):
        frappe.throw(_("This request already waits for the owner."))
    with preserve_workflow_flags("egid_report_mail_action"):
        doc = frappe.get_doc({"doctype": APPROVAL, "auto_report": schedule.name, "report": schedule.report, "recipient": person, "status": "Awaiting Owner", "level": level, "reason": _required(reason),
                              "days": cint(days), "digest": digest(schedule, person), "requested_by": frappe.session.user}).insert(ignore_permissions=True)
    return {"name": doc.name, "status": doc.status, "level": level}


@frappe.whitelist(methods=["POST"])
def decide_recipient(name, decision, note=None):
    from egid_core.governance import refuse_old_page

    user = _owner("report_recipient_decision")
    doc = frappe.get_doc(APPROVAL, name, for_update=True)
    refuse_old_page(doc)
    if doc.status != "Awaiting Owner" or decision not in ("Approved", "Rejected"):
        frappe.throw(_("This request does not wait for a decision."))
    now = now_datetime()
    if decision == "Rejected":
        return _save(doc, status=decision, decided_by=user, decided_on=now, decision_note=_required(note))
    schedule = frappe.get_doc(REPORT, doc.auto_report)
    if user in (doc.requested_by, schedule.user, schedule.owner):
        _refuse(doc, _("Nobody approves an own report. Somebody else has to prepare it."))
    level = measured(schedule)
    if digest(schedule, doc.recipient) != doc.digest or level != doc.level:
        frappe.throw(_("The report changed after this request. Ask again."))
    _may_get(doc.recipient, level, schedule.report)
    return _save(doc, status=decision, decided_by=user, decided_on=now, decision_note=note, valid_until=add_days(now, doc.days))


@frappe.whitelist(methods=["POST"])
def end_recipient(name, reason):
    """Every link that rests on it closes at the same moment."""
    doc = frappe.get_doc(APPROVAL, name, for_update=True)
    if frappe.session.user != doc.requested_by:
        _owner("report_recipient_end")
    if doc.status not in ("Awaiting Owner", "Approved"):
        frappe.throw(_("This has ended already."))
    return _save(doc, status="Ended", ended_by=frappe.session.user, ended_on=now_datetime(), end_reason=_required(reason))


@frappe.whitelist(methods=["POST"])
def cancel_link(name):
    doc = frappe.get_doc(LINK, name, for_update=True)
    if frappe.session.user != doc.recipient:
        _owner("report_link_cancel")
    if doc.cancelled_on:
        frappe.throw(_("This has ended already."))
    return _save(doc, cancelled_by=frappe.session.user, cancelled_on=now_datetime())
