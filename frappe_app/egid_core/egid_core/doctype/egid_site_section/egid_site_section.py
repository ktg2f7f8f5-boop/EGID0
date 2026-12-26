import re

import frappe
from frappe import _
from frappe.model.document import Document

from egid_core.site_content import clean_page, clear_payload, require_content_editor

SAFE_LINK = re.compile(r"[a-zA-Z0-9_]{1,40}|/(?![/\\])[^\s\\]{0,300}|https://[^\s\\]{4,300}")


class EGIDSiteSection(Document):
    def validate(self):
        require_content_editor("site_section_write")
        self.page = clean_page(self.page)
        if self.image and not self.image.startswith("/files/"):
            frappe.throw(_("The image must be a public file uploaded to EGID."))
        self.button_link = (self.button_link or "").strip()
        if self.button_link and not SAFE_LINK.fullmatch(self.button_link):
            frappe.throw(_("Use a site page, a path that starts with /, or an https address."))
        if bool(self.button_link) != bool(self.button_ar and self.button_en):
            frappe.throw(_("A button needs Arabic text, English text and a link."))

    def on_update(self):
        clear_payload()

    def on_trash(self):
        require_content_editor("site_section_delete")
        clear_payload()
