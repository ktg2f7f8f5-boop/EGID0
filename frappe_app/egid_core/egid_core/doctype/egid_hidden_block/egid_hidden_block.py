import frappe
from frappe import _
from frappe.model.document import Document

from egid_core.site_content import clean_page, clear_payload, normalize, require_content_editor


class EGIDHiddenBlock(Document):
    def validate(self):
        require_content_editor("hidden_block_write")
        self.page = clean_page(self.page)
        self.title_ar, self.title_en = normalize(self.title_ar), normalize(self.title_en)
        if not (self.title_ar or self.title_en):
            frappe.throw(_("The hidden block needs a title."))

    def on_update(self):
        clear_payload()

    def on_trash(self):
        require_content_editor("hidden_block_delete")
        clear_payload()
