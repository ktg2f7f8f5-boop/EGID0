"""Scheduled in-app reminders: expiring licences, late project steps, and consultations about to start."""
import frappe
from frappe import _
from frappe.utils import add_days, add_to_date, date_diff, getdate, now_datetime

from egid_core.notices import _send, _staff

LICENCE_DAYS = (30, 7, 0)


def _remind(doc, users, message, *values):
    """Send each person the same reminder once, however often or late the scheduler runs."""
    # One at a time, and read past the start of this transaction: two runs at the same moment must not both find nothing.
    frappe.db.sql("select name from `tabDocType` where name = 'Notification Log' for update")
    titles = [_(message, lang=language).format(*[_(value, lang=language) for value in values]) for language in ("ar", "en")]
    told = frappe.db.sql_list("""select for_user from `tabNotification Log`
        where document_name = %s and document_type = %s and title in %s lock in share mode""", (doc.name, doc.doctype, titles))
    _send(doc, set(filter(None, users)) - set(told), message, *values, include_actor=True, at_once=True)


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
    from egid_core.control_center import under_maintenance
    if under_maintenance("Consulting and Experts"):
        return  # the appointments wait, and the clients were told
    now = now or now_datetime()
    rows = frappe.get_all("EGID Service Request", filters={
        "consultation_appointment_status": "Confirmed", "status": ["not in", ["Cancelled", "Closed", "Rejected", "Excluded"]],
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
    from egid_core.control_center import late_milestones
    rows = late_milestones(today)
    staff = _staff("EGID Project Manager") if rows else []
    for row in rows:
        project = projects[row.parent]
        project.doctype = "EGID Project"
        _remind(project, [project.project_manager] if project.project_manager else staff,
                "Step {0} in project {1} passed its date {2}.", row.step_code, project.name, str(row.target_date))


def recovery_codes():
    """Staff with two-step sign-in and no recovery codes could lose their account together with their phone."""
    from frappe.twofactor import get_default

    if not frappe.db.get_single_value("System Settings", "enable_two_factor_auth"):
        return
    for user in frappe.get_all("User", {"enabled": 1, "user_type": "System User", "name": ["not in", ["Administrator", "Guest"]]}, pluck="name"):
        if get_default(user + "_otpsecret") and not frappe.parse_json(get_default(user + "_recovery") or "[]"):
            _remind(frappe._dict(doctype="User", name=user), [user], "Create your two-step recovery codes from your user page, and keep them away from your phone.")


def weekly_summary(today=None):
    """Counts only: what waits for a decision and what is late. The full picture stays on the management page."""
    from egid_core.api.v1.management import DECISIONS, _numbers

    late = {label: frappe.db.count(doctype, filters) if doctype else filters for _title, rows in _numbers() for label, doctype, filters, alert in rows if alert}
    page = frappe._dict(doctype="Page", name="egid-management")
    for role, decisions in DECISIONS.items():
        waiting = sum(frappe.db.count(doctype, filters) for _label, doctype, filters in decisions)
        _remind(page, _staff(role), "Week of {0}: {1} decisions wait for you, and {2} items are late or need attention.",
                str(getdate(today)), str(waiting), str(sum(late.values())))
