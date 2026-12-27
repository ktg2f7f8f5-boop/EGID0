"""Scheduled in-app reminders: expiring licences, late project steps, and consultations about to start."""
import frappe
from frappe import _
from frappe.utils import add_days, add_to_date, date_diff, getdate, now_datetime

from egid_core.notices import _send, _staff

LICENCE_DAYS = (30, 7, 0)


def _remind(doc, users, message, *values):
    """Send each person the same reminder once, however often or late the scheduler runs."""
    titles = [_(message, lang=language).format(*values) for language in ("ar", "en")]
    told = frappe.get_all("Notification Log", {"document_type": doc.doctype, "document_name": doc.name, "title": ["in", titles]},
                          pluck="for_user")
    _send(doc, set(filter(None, users)) - set(told), message, *values, include_actor=True)


def licence_expiry(today=None):
    today = getdate(today)
    rows = frappe.get_all("EGID License Compliance Record", filters={
        "status": "Approved", "expiry_date": ["between", [today, add_days(today, LICENCE_DAYS[0])]]},
        fields=["name", "expiry_date", "responsible_user"], limit=0)
    for row in rows:
        row.doctype = "EGID License Compliance Record"
        # The nearest limit already reached: 30 days, one week, or the last day.
        limit = min(day for day in LICENCE_DAYS if date_diff(row.expiry_date, today) <= day)
        users = [row.responsible_user, *_staff("EGID Project Manager", "EGID Verification Officer")]
        if limit:
            _remind(row, users, "Licence {0} expires within {1} days, on {2}.", row.name, str(limit), str(row.expiry_date))
        else:
            _remind(row, users, "Licence {0} expires today.", row.name)


def consultation_start(now=None):
    now = now or now_datetime()
    rows = frappe.get_all("EGID Service Request", filters={
        "consultation_appointment_status": "Confirmed", "status": ["not in", ["Cancelled", "Closed", "Rejected"]],
        "requested_consultation_datetime": ["between", [now, add_to_date(now, minutes=15)]]},
        fields=["name", "requested_by", "assigned_to", "requested_consultation_datetime"], limit=0)
    for row in rows:
        row.doctype = "EGID Service Request"
        _remind(row, [row.requested_by, row.assigned_to], "Your consultation {0} starts at {1}.", row.name,
                row.requested_consultation_datetime.strftime("%Y-%m-%d %H:%M"))


def late_steps(today=None):
    """Tell the project manager once about each step that passed its date and is still open."""
    today = getdate(today)
    projects = {row.name: row for row in frappe.get_all(
        "EGID Project", filters={"project_status": ["in", ["Active", "Under Review", "On Hold"]]}, fields=["name", "project_manager"], limit=0)}
    rows = frappe.get_all("EGID Project Milestone", filters={
        "parenttype": "EGID Project", "parent": ["in", list(projects) or [""]], "target_date": ["<", today],
        "status": ["in", ["Not Started", "In Progress", "Blocked"]]}, fields=["parent", "step_code", "target_date"], limit=0)
    staff = _staff("EGID Project Manager") if rows else []
    for row in rows:
        project = projects[row.parent]
        project.doctype = "EGID Project"
        _remind(project, [project.project_manager] if project.project_manager else staff,
                "Step {0} in project {1} passed its date {2}.", row.step_code, project.name, str(row.target_date))
