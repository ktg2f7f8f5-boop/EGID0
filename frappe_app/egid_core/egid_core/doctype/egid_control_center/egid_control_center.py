import re

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import cint, get_datetime, now_datetime

from egid_core.control_center import (
    CLOSED, OPEN, PREPARING, TEXTS, WHOLE_SITE, record_change, require_owner_of_the_site, require_owner_to_open, section_names, state_of, works, written_state,
)
from egid_core.site_content import clear_payload, normalize, require_content_editor


def position(row):
    return row.status, cint(row.archived), get_datetime(row.reopens_on) if row.reopens_on else None


class EGIDControlCenter(Document):
    """Every site section with its state: open, in preparation, coming soon, or closed for maintenance until a set time."""

    def validate(self):
        by_server = frappe.flags.egid_control_center_setup
        if not by_server:
            require_content_editor("control_center_write")
        for field, *_default in TEXTS.values():
            for language in ("ar", "en"):
                self.set(f"{field}_{language}", normalize(self.get(f"{field}_{language}")))
        before = self.get_doc_before_save()
        old = {row.section: row for row in before.sections} if before else {}
        for row in self.sections:
            if row.section not in old and row.section not in section_names():
                self._check_added(row)
        names = [row.section for row in self.sections]
        if len(set(names)) != len(names) or {*section_names(), *old} - set(names):
            frappe.throw(_("The list of sections is fixed. Change the state of a section instead of adding or removing it."))
        for row in self.sections:
            self._check_row(row, old.get(row.section), by_server)

    def _check_added(self, row):
        """A section that staff add has no work of its own yet, so it starts in preparation."""
        row.section, row.title_ar = normalize(row.section), normalize(row.title_ar)
        if not re.fullmatch(r"[A-Za-z][A-Za-z0-9 &-]{1,59}", row.section):
            frappe.throw(_("Write a short English name for the new section."))
        if frappe.db.exists("EGID Section Control", {"parent": self.doctype, "section": row.section}):  # the database reads large and small letters as the same
            frappe.throw(_("A section with this name exists: {0}").format(row.section))
        if not row.title_ar:
            frappe.throw(_("Write the Arabic name of the new section."))
        row.status, row.archived, row.reopens_on = PREPARING, 0, None

    def _check_row(self, row, was, by_server):
        row.message_ar, row.message_en = normalize(row.message_ar), normalize(row.message_en)
        if row.status == OPEN:
            row.reopens_on = None
        if not was or by_server:
            return
        if row.section == WHOLE_SITE and position(row) != position(was):
            require_owner_of_the_site()
        worked, now_works = works(was), works(row)
        reason, old_reason = (normalize(text) for text in (row.closing_reason, was.closing_reason))
        if row.archived and row.section == WHOLE_SITE:
            frappe.throw(_("The whole site cannot be archived."))
        if row.status != OPEN and not reason:
            frappe.throw(_("Record why the section is closed: {0}").format(_(row.section)))
        moved = str(was.reopens_on or "") != str(row.reopens_on or "")
        if row.reopens_on and (moved or was.status == OPEN) and get_datetime(row.reopens_on) <= now_datetime():
            frappe.throw(_("The reopening time must be in the future: {0}").format(_(row.section)))
        if worked:
            if row.archived and not reason:
                frappe.throw(_("Record why the section is closed: {0}").format(_(row.section)))
            return
        # A time that brings a closed section back sooner is an opening too. So is the first time for a section that never worked.
        sooner = row.reopens_on and moved and (not was.reopens_on or get_datetime(row.reopens_on) < get_datetime(was.reopens_on))
        if now_works or sooner:
            require_owner_to_open("control_center_open")
        if written_state(was) != written_state(row) and (not reason or reason == old_reason):
            frappe.throw(_("Write a new reason for this change: {0}").format(_(row.section)))

    def on_update(self):
        before = self.get_doc_before_save()
        old = {row.section: row for row in before.sections} if before else {}
        for row in self.sections:
            self._record(row, old.get(row.section))
        clear_payload()

    def _record(self, row, was):
        if not was:
            if not frappe.flags.egid_control_center_setup:
                record_change("Section", row.section, None, state_of(row), row.closing_reason)
            return
        known = written_state(was)
        if known != OPEN and works(was):
            # The section was back before this change. The trail says so, with the time at which it happened.
            record_change("Section", row.section, known, OPEN, _("The registered return time was reached."), by_schedule=True, changed_on=was.reopens_on)
            known = OPEN
        now = state_of(row)
        if now != known or (now == CLOSED and str(was.reopens_on or "") != str(row.reopens_on or "")):
            record_change("Section", row.section, known, now, row.closing_reason, row.reopens_on)
