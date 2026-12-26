import hashlib

import frappe
from frappe import _
from frappe.model.document import Document

from egid_core.site_content import clear_payload, normalize, require_content_editor


class EGIDSiteText(Document):
    def validate(self):
        require_content_editor("site_text_write")
        self.original_text = normalize(self.original_text)
        if not self.original_text:
            frappe.throw(_("The original text is required."))
        self.custom_text = (self.custom_text or "").strip()
        self.text_key = text_key(self.language, self.original_text)

    def on_update(self):
        clear_payload()

    def on_trash(self):
        require_content_editor("site_text_delete")
        clear_payload()


def text_key(language, original):
    return hashlib.sha256(f"{language}\n{normalize(original)}".encode()).hexdigest()
