import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import get_datetime, now_datetime

from egid_core.control_center import CLOSED, section_names
from egid_core.site_content import clear_payload, normalize, require_content_editor


class EGIDControlCenter(Document):
    """Every site section with its state: open, or closed for maintenance until a set time."""

    def validate(self):
        if not frappe.flags.egid_control_center_setup:
            require_content_editor("control_center_write")
        if sorted(row.section for row in self.sections) != sorted(section_names()):
            frappe.throw(_("The list of sections is fixed. Change the state of a section instead of adding or removing it."))
        before = self.get_doc_before_save()
        old = {row.section: row for row in before.sections} if before else {}
        for row in self.sections:
            row.message_ar, row.message_en = normalize(row.message_ar), normalize(row.message_en)
            if row.status != CLOSED:
                row.reopens_on = None
                continue
            if not (row.closing_reason or "").strip():
                frappe.throw(_("Record why the section is closed: {0}").format(_(row.section)))
            was = old.get(row.section)
            unchanged = was and was.status == CLOSED and str(was.reopens_on or "") == str(row.reopens_on or "")
            if row.reopens_on and not unchanged and get_datetime(row.reopens_on) <= now_datetime():
                frappe.throw(_("The reopening time must be in the future: {0}").format(_(row.section)))

    def on_update(self):
        clear_payload()
