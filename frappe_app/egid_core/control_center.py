"""The state of every site section: who closed it, why, when it returns, and what a closed section refuses."""
from datetime import timedelta
from zoneinfo import ZoneInfo

import frappe
from frappe import _
from frappe.utils import get_datetime, get_system_timezone, getdate, now_datetime

from egid_core.workflow_flags import preserve_workflow_flags

DOCTYPE = "EGID Control Center"
CHANGE = "EGID Availability Change"
OPEN, PREPARING, SOON, CLOSED, ARCHIVED = "Open", "In Preparation", "Coming Soon", "Under Maintenance", "Archived"
WHOLE_SITE = "Whole Site"
# The sections that the application itself knows. Staff may add others; these always have their row.
SECTIONS = (WHOLE_SITE, "Opportunities", "Services", "Consulting and Experts", "Company Store", "Supply", "Licences", "Projects", "Workspace", "Deal Room",
            "Rooms", "Feasibility Calculator", "Messages", "Export and Print", "Directories and News", "Account Registration")
# What visitors read when nobody wrote another text, and the fields of the control center that hold it.
TEXTS = {
    PREPARING: ("preparing", "نجهز هذا القسم حاليًا.", "We are preparing this section."),
    SOON: ("soon", "هذا القسم سيتاح قريبًا.", "This section is coming soon."),
    CLOSED: ("maintenance", "القسم تحت الصيانة، وطلباتك الحالية محفوظة.", "This section is under maintenance. Your current requests are safe."),
}
# The older words of the two service lists, each in one of the four states. No value was taken away.
SERVICE_STATES = {"قيد الإعداد": PREPARING, "متاحة": OPEN, "متاحة بشروط": OPEN, "إحالة إلى مقدم خارجي معتمد": OPEN,
                  "متوقفة مؤقتًا": CLOSED, "غير متاحة حاليًا": SOON}
ITEM_STATES = {"Available": OPEN, "On Special Request": OPEN, "Coming Soon": SOON, "In Preparation": PREPARING, "Under Maintenance": CLOSED}

# What the public page writes before the name of a listed service that cannot be booked.
SPECIAL = ("طلب خاص:", "Special request:")

ALWAYS_OPEN = ("Complaint", "Personal Data Request")
REQUEST_SECTIONS = {"Consultation": "Consulting and Experts", "Product Quotation": "Company Store", "Industrial Opportunity": "Opportunities", "Supply Request": "Supply"}
ENDED_REQUEST = ("Completed", "Closed", "Rejected", "Excluded", "Cancelled")
ROW = ["section", "title_ar", "status", "archived", "reopens_on", "message_ar", "message_en"]


def section_names():
    return list(SECTIONS)


def ensure_sections():
    """Give every section its row. Existing rows keep their state; a section that comes with a later version starts in preparation."""
    doc = frappe.get_doc(DOCTYPE)
    known = {row.section for row in doc.sections}
    missing = [name for name in section_names() if name not in known]
    for name in missing:
        doc.append("sections", {"section": name, "status": PREPARING if known else OPEN})
    texts = {f"{field}_{language}": text for field, *both in TEXTS.values() for language, text in zip(("ar", "en"), both) if doc.get(f"{field}_{language}") is None}
    doc.update(texts)
    if missing or texts:
        with preserve_workflow_flags("egid_control_center_setup"):
            doc.save(ignore_permissions=True)
    # A section that was closed before changes were recorded gets its first line, so its clients are told and its dates wait.
    for row in doc.sections:
        if not works(row) and not last_change("Section", row.section):
            record_change("Section", row.section, None, written_state(row), row.closing_reason, row.reopens_on)


def ensure_service_lines():
    """A service that did not work before changes were recorded gets its first line, once. Its state stays."""
    for row in frappe.get_all("EGID Service Catalog Item", fields=["name", "availability_status", "availability_reason"], limit=0):
        state = SERVICE_STATES.get(row.availability_status)
        if state != OPEN and not last_change("Service", row.name):
            record_change("Service", row.name, None, state, row.availability_reason, values=(None, row.availability_status))


# -- the state of a row --------------------------------------------------------------------------------------------
def works(row, now=None):
    """Open, or closed until a registered time that has passed."""
    return not row.get("archived") and (row.status == OPEN or bool(row.reopens_on and get_datetime(row.reopens_on) <= (now or now_datetime())))


def written_state(row):
    return ARCHIVED if row.get("archived") else row.status


def state_of(row):
    return OPEN if works(row) else written_state(row)


def _rows(**filters):
    return frappe.get_all("EGID Section Control", filters={"parent": DOCTYPE, **filters}, fields=ROW, order_by="idx asc", limit=0)


def texts_of(row):
    """The text of this section, or the general one of its state."""
    field, *default = TEXTS.get(row.status) or TEXTS[CLOSED]
    return {f"message_{language}": row.get(f"message_{language}") or frappe.db.get_single_value(DOCTYPE, f"{field}_{language}") or text
            for language, text in zip(("ar", "en"), default)}


def closed_sections():
    """What visitors need to know. The internal reason stays with the staff."""
    found = []
    for row in _rows():
        if row.status == OPEN and not row.archived:
            continue
        back = None if row.archived else row.reopens_on
        found.append(frappe._dict(section=row.section, title_ar=row.title_ar, state=written_state(row), **texts_of(row),
                                  # An exact moment, so a visitor in another time zone sees the right hour.
                                  reopens_at=int(_moment(back).timestamp() * 1000) if back else None, reopens_on=str(back)[:16] if back else None))
    return found


def _moment(value):
    return get_datetime(value).replace(tzinfo=ZoneInfo(get_system_timezone()))


def _closing(sections):
    return next((row for row in _rows(section=["in", list(sections)]) if not works(row)), None)


def is_closed(*sections):
    return bool(_closing((WHOLE_SITE, *sections)))


def _refuse(row):
    text = texts_of(row)["message_ar" if (frappe.local.lang or "").startswith("ar") else "message_en"]
    if row.status == CLOSED:
        text = _("This section is closed for maintenance. Try again later.") + " " + text
    frappe.throw(text, frappe.ValidationError)


def require_open(*sections):
    row = _closing((WHOLE_SITE, *sections))
    if row:
        _refuse(row)


def require_messages(request_type):
    """Writing about a request that is open goes on while its section is closed. Only the section of messages itself stops it, and never for a complaint."""
    row = None if request_type in ALWAYS_OPEN else _closing(("Messages",))
    if row:
        _refuse(row)


# -- new work of visitors and clients ------------------------------------------------------------------------------
def request_sections(request_type, site_section=None, service=None):
    """Every section that a request belongs to. A complaint or a personal data request is a right of the client, so no closing stops it."""
    if request_type in ALWAYS_OPEN:
        return ()
    of_service = frappe.db.get_value("EGID Service Catalog Item", service, "site_section") if service else None
    return tuple(dict.fromkeys(filter(None, (REQUEST_SECTIONS.get(request_type, "Services"), site_section, of_service))))


def known_section(name):
    name = str(name or "").strip()
    if name and not frappe.db.exists("EGID Section Control", {"parent": DOCTYPE, "section": name}):
        frappe.throw(_("This site section does not exist: {0}").format(name))
    return name or None


NEW_WORK = {
    "EGID Service Request": lambda doc: request_sections(doc.request_type, doc.site_section, doc.service_catalog_item),
    "EGID Asset Inquiry": lambda doc: inquiry_sections(doc.inquiry_kind),
    "EGID Industrial Asset": lambda doc: ("Opportunities",),
    "EGID Client Requirement": lambda doc: ("Opportunities",),
    "EGID Expert Session": lambda doc: ("Consulting and Experts",),
    "EGID Client Onboarding": lambda doc: ("Account Registration",),
}


def item_state(availability):
    """A listed service without a word shows as coming soon on the page, so it counts as that here too."""
    return ITEM_STATES.get(availability, SOON)


def listed_services(*titles, but=None):
    """The listed services that carry one of these titles, each with its state."""
    from egid_core.site_content import normalize

    wanted = {normalize(title).casefold() for title in titles} - {""}
    rows = frappe.get_all("EGID Site Item", {"kind": "Service", "name": ["!=", but or ""]}, ["name", "title_ar", "title_en", "availability"], limit=0) if wanted else []
    return [frappe._dict(row, state=item_state(row.availability)) for row in rows if wanted & {normalize(title).casefold() for title in (row.title_ar, row.title_en)}]


def require_listed_service(doc):
    """A request for a listed service: by its record, or by its title, which is all that the present page sends."""
    if doc.request_type in ALWAYS_OPEN:
        return
    subject = str(doc.subject or "").strip()
    for words in SPECIAL:
        subject = subject.removeprefix(words)
    found = listed_services(subject)
    if doc.site_item:
        row = frappe.db.get_value("EGID Site Item", {"name": doc.site_item, "kind": "Service"}, ["title_ar", "title_en", "availability"], as_dict=True)
        if not row:
            frappe.throw(_("This service is not listed on the site."))
        found = [frappe._dict(row, state=item_state(row.availability))]
    if found and all(row.state != OPEN for row in found):
        title = found[0].title_ar if (frappe.local.lang or "").startswith("ar") else found[0].title_en or found[0].title_ar
        frappe.throw(_("{0} takes no new requests now: {1}.").format(title, _(found[0].state)), frappe.ValidationError)


def inquiry_sections(kind):
    return ("Opportunities", "Deal Room") if kind == "Deal" else ("Opportunities",)


def guard_new(doc, method=None):
    """The same rule for a record that does not come through its own step. Staff keep working in a closed section."""
    sections = NEW_WORK.get(doc.doctype)
    if not sections or (frappe.session.user != "Guest" and frappe.get_cached_value("User", frappe.session.user, "user_type") == "System User"):
        return
    wanted = sections(doc)
    if wanted:
        require_open(*wanted)
    if doc.doctype == "EGID Service Request":
        require_listed_service(doc)


# -- who changed what ----------------------------------------------------------------------------------------------
def record_change(kind, name, before, after, reason=None, reopens_on=None, values=(None, None), by_schedule=False, changed_on=None):
    """One line that nobody changes: who, when, from which state to which, and why."""
    told = not (kind == "Section" and (after == CLOSED or (before == CLOSED and after == OPEN)))
    with preserve_workflow_flags("egid_availability_change_action"):
        frappe.get_doc({
            "doctype": CHANGE, "record_type": kind, "record_name": name, "from_state": before or None, "to_state": after, "from_value": values[0], "to_value": values[1],
            "reason": reason or None, "reopens_on": reopens_on, "changed_by": frappe.session.user, "changed_on": changed_on or now_datetime(),
            "by_schedule": int(by_schedule), "clients_told": int(told),
        }).insert(ignore_permissions=True)


def require_owner_to_open(action):
    """Stopping is quick and anybody who manages the site may do it. Starting again is the word of the owner."""
    if "EGID Owner" not in frappe.get_roles():
        frappe.throw(_("Only the owner opens this again, or the return time that was registered when it was closed."), frappe.PermissionError)
    from egid_core.security import require_owner_approver
    return require_owner_approver(action)


def require_owner_of_the_site():
    """The whole site stops, opens, and gets or loses its return time by the word of the owner alone."""
    if "EGID Owner" in frappe.get_roles():
        from egid_core.security import require_owner_approver
        return require_owner_approver("whole_site_state")
    from egid_core.security import record_refusal
    said = _("Only the owner changes the state or the return time of the whole site.")
    record_refusal("whole_site_state", said, frappe._dict(doctype=DOCTYPE, name=DOCTYPE))
    frappe.throw(said, frappe.PermissionError)


def last_change(kind, name):
    return next(iter(frappe.get_all(CHANGE, {"record_type": kind, "record_name": name}, ["from_state", "to_state", "from_value", "reopens_on"], order_by="creation desc, name desc", limit=1)), None)


# -- dates wait while a section is under maintenance ---------------------------------------------------------------
def pauses(section):
    """When this section, or the whole site, was under maintenance. Periods that touch are one period."""
    now, found = now_datetime(), []
    line = frappe.qb.DocType(CHANGE)
    lines = (frappe.qb.from_(line).select(line.record_name, line.to_state, line.changed_on, line.reopens_on)
             .where((line.record_type == "Section") & line.record_name.isin([WHOLE_SITE, section])).orderby(line.changed_on).orderby(line.name)).run(as_dict=True)
    for name in (WHOLE_SITE, section):
        rows = [row for row in lines if row.record_name == name]
        for row, following in zip(rows, [*rows[1:], None]):
            if row.to_state == CLOSED:
                end = min(filter(None, (following and following.changed_on, row.reopens_on, now)))
                if end > row.changed_on:
                    found.append((row.changed_on, end))
    joined = []
    for start, end in sorted(found):
        if joined and start <= joined[-1][1]:
            joined[-1] = (joined[-1][0], max(end, joined[-1][1]))
        else:
            joined.append((start, end))
    return joined


def waited(date, periods, since=None):
    """The same date, moved by the time that the section was closed before it came."""
    if not date or not periods:
        return date
    end = get_datetime(getdate(date)) + timedelta(days=1, seconds=-1)
    for start, stop in periods:
        if since and stop <= get_datetime(since):
            continue
        if start > end:
            break
        end += stop - max(start, get_datetime(since) if since else start)
    return end.date()


def was_paused(section, moment):
    return any(start <= get_datetime(moment) <= end for start, end in pauses(section))


def under_maintenance(section):
    return any(row.status == CLOSED and not works(row) for row in _rows(section=["in", [WHOLE_SITE, section]]))


def late_milestones(today):
    """Open steps that passed their date, without the days on which the projects were under maintenance."""
    periods = pauses("Projects")
    if under_maintenance("Projects"):
        return []
    projects = frappe.get_all("EGID Project", filters={"project_status": ["in", ["Active", "Under Review", "On Hold"]]}, pluck="name", limit=0)
    rows = frappe.get_all("EGID Project Milestone", filters={
        "parenttype": "EGID Project", "parent": ["in", projects or [""]], "target_date": ["<", today],
        "status": ["in", ["Not Started", "In Progress", "Blocked"]]}, fields=["parent", "step_code", "target_date", "creation"], limit=0)
    return [row for row in rows if row.target_date and waited(row.target_date, periods, row.creation) < getdate(today)]


# -- every five minutes --------------------------------------------------------------------------------------------
def turn():
    _return_on_time()
    _services_return_on_time()
    for name in frappe.get_all(CHANGE, {"clients_told": 0}, pluck="name", order_by="creation asc, name asc", limit=0):
        change = frappe.get_doc(CHANGE, name)
        _tell_clients(change.record_name, change.to_state)
        change.clients_told = 1
        with preserve_workflow_flags("egid_availability_told_action"):
            change.save(ignore_permissions=True)


def _return_on_time():
    doc = frappe.get_doc(DOCTYPE)
    back = [row for row in doc.sections if row.status != OPEN and works(row)]
    for row in back:
        row.status = OPEN
    if back:
        with preserve_workflow_flags("egid_control_center_setup"):
            doc.save(ignore_permissions=True)


def _services_return_on_time():
    for name in frappe.get_all("EGID Service Catalog Item", {"returns_on": ["<=", now_datetime()]}, pluck="name", limit=0):
        doc = frappe.get_doc("EGID Service Catalog Item", name)
        if SERVICE_STATES.get(doc.availability_status) != OPEN:
            # The last word with which it worked. Without one, the more careful of the two.
            words = frappe.get_all(CHANGE, {"record_type": "Service", "record_name": name, "from_state": OPEN}, pluck="from_value", order_by="creation desc, name desc", limit=1)
            doc.availability_status = words[0] if words else "متاحة بشروط"
            with preserve_workflow_flags("egid_service_return_action", "egid_service_catalog_workflow_action"):
                doc.save(ignore_permissions=True)


def open_work(section):
    """Whose open work belongs to this section. Complaints go on and are not named here."""
    every, found = section == WHOLE_SITE, []
    services = dict(frappe.get_all("EGID Service Catalog Item", {"site_section": ["is", "set"]}, ["name", "site_section"], as_list=True, limit=0))
    for row in frappe.get_all("EGID Service Request", {"status": ["not in", ENDED_REQUEST], "request_type": ["not in", ALWAYS_OPEN]},
                              ["name", "requested_by", "request_type", "site_section", "service_catalog_item"], limit=0):
        if every or section in (REQUEST_SECTIONS.get(row.request_type, "Services"), row.site_section, services.get(row.service_catalog_item)):
            found.append(("EGID Service Request", row.name, row.requested_by))
    if every or section in ("Opportunities", "Deal Room"):
        found += [("EGID Asset Inquiry", row.name, row.requested_by) for row in frappe.get_all("EGID Asset Inquiry", {"status": ["!=", "Closed"]}, ["name", "requested_by", "inquiry_kind"], limit=0)
                  if every or section in inquiry_sections(row.inquiry_kind)]
    if every or section == "Consulting and Experts":
        found += [("EGID Expert Session", *row) for row in frappe.get_all("EGID Expert Session", {"session_status": ["not in", ["Cancelled", "Completed"]]}, ["name", "client_user"], as_list=True, limit=0)]
    if every or section == "Projects":
        found += [("EGID Project", *row) for row in frappe.get_all("EGID Project", {"project_status": ["in", ["Active", "Under Review", "On Hold"]]}, ["name", "client_user"], as_list=True, limit=0)]
    return [row for row in found if row[2]]


def _tell_clients(section, state):
    from egid_core.notices import _send

    message = "{0} is under maintenance. Your request {1} is safe, and its appointments and dates wait until the section returns." if state == CLOSED \
        else "{0} works again. Your request {1} goes on, and its dates moved by the time of the maintenance. If its appointment passed, choose a new one."
    title_ar = frappe.db.get_value("EGID Section Control", {"parent": DOCTYPE, "section": section}, "title_ar")
    for doctype, name, user in open_work(section):
        arabic = title_ar and (frappe.db.get_value("User", user, "language") or "ar").startswith("ar")
        _send(frappe._dict(doctype=doctype, name=name), [user], message, title_ar if arabic else section, name, include_actor=True, at_once=True)
