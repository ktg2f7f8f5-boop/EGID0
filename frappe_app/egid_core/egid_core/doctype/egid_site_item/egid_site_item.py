import re

import frappe
from frappe import _
from frappe.model.document import Document

from egid_core.site_content import clear_payload, refuse_unfinished, require_content_editor

CONTENT = ("kind", "item_key", "title_ar", "title_en", "details_ar", "details_en", "points_ar", "points_en", "link_url", "availability")


class EGIDSiteItem(Document):
    """One service, expert specialty, glossary term or information page, official body, developer or news item shown on the public site."""

    def validate(self):
        previous = self.get_doc_before_save()
        if not frappe.flags.egid_seed_site_items:
            require_content_editor("site_item_write")
            if not frappe.flags.egid_site_item_approval and self.review_status != (previous.review_status if previous else "Under Review"):
                frappe.throw(_("Only the owner approves site content."), frappe.PermissionError)
        if previous and previous.review_status == "Approved" and any(previous.get(field) != self.get(field) for field in CONTENT):
            # Changed text has not been reviewed yet, whoever changed it.
            self.review_status = "Under Review"
        if self.link_url and not re.fullmatch(r"https://[^\s\"'<>]+", self.link_url):
            frappe.throw(_("Write a full link that starts with https://"))
        if self.kind != "Service":
            self.availability = None
        if self.kind != "Information Page":
            self.item_key = None
            return
        self.item_key = (self.item_key or "").strip().lower()
        if not re.fullmatch(r"[a-z][a-z0-9_-]{1,39}", self.item_key):
            frappe.throw(_("Write a short English page key, for example privacy."))
        if self.published:
            refuse_unfinished(self.details_ar, self.details_en)
            if frappe.db.exists("EGID Site Item", {"kind": self.kind, "item_key": self.item_key, "published": 1, "name": ["!=", self.name]}):
                frappe.throw(_("Another published page uses the key {0}. Unpublish it first.").format(self.item_key))

    def on_update(self):
        clear_payload()

    def on_trash(self):
        require_content_editor("site_item_delete")
        clear_payload()
