"""Closing a site section for maintenance, from one record, with an optional time when it opens by itself."""
from zoneinfo import ZoneInfo

import frappe
from frappe import _
from frappe.utils import get_datetime, get_system_timezone, now_datetime

DOCTYPE = "EGID Control Center"
CLOSED = "Under Maintenance"


def section_names():
    return frappe.get_meta("EGID Section Control").get_field("section").options.split("\n")


def ensure_sections():
    """Give every section its row. Existing rows keep their state."""
    doc = frappe.get_doc(DOCTYPE)
    known = {row.section for row in doc.sections}
    missing = [name for name in section_names() if name not in known]
    if missing:
        for name in missing:
            doc.append("sections", {"section": name, "status": "Open"})
        frappe.flags.egid_control_center_setup = True
        try:
            doc.save(ignore_permissions=True)
        finally:
            frappe.flags.egid_control_center_setup = False


def closed_sections():
    """What visitors need to know. The internal reason stays with the staff."""
    rows = frappe.get_all(
        "EGID Section Control", filters={"parent": DOCTYPE, "status": CLOSED},
        fields=["section", "reopens_on", "message_ar", "message_en"], order_by="idx asc", limit=0)
    for row in rows:
        # An exact moment, so a visitor in another time zone sees the right hour.
        row["reopens_at"] = int(_moment(row.reopens_on).timestamp() * 1000) if row.reopens_on else None
        row["reopens_on"] = str(row.reopens_on)[:16] if row.reopens_on else None
    return rows


def _moment(value):
    return get_datetime(value).replace(tzinfo=ZoneInfo(get_system_timezone()))


def is_closed(*sections):
    rows = frappe.get_all(
        "EGID Section Control", filters={"parent": DOCTYPE, "status": CLOSED, "section": ["in", ["Whole Site", *sections]]},
        fields=["reopens_on"], limit=0)
    return any(not row.reopens_on or get_datetime(row.reopens_on) > now_datetime() for row in rows)


def require_open(*sections):
    if is_closed(*sections):
        frappe.throw(_("This section is closed for maintenance. Try again later."), frappe.ValidationError)
