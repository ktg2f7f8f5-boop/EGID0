import frappe
from frappe import _
from frappe.model.document import Document

from egid_core.classification import find
from egid_core.site_content import clear_payload, require_content_editor


class EGIDClassification(Document):
    """One governorate, industrial city or activity used to sort and filter opportunities."""

    def validate(self):
        if not frappe.flags.egid_seed_classification:
            require_content_editor("classification_write")
        if self.kind == "Industrial City":
            if frappe.db.get_value("EGID Classification", self.governorate, "kind") != "Governorate":
                frappe.throw(_("Choose the governorate of this city."))
        else:
            self.governorate = None
        for title in (self.title_ar, self.title_en):
            existing = find(self.kind, title, enabled_only=False)
            if existing and existing.name != self.name:
                frappe.throw(_("This classification already exists: {0}").format(existing.title_ar))

    def on_update(self):
        clear_payload()

    def on_trash(self):
        require_content_editor("classification_delete")
        clear_payload()
