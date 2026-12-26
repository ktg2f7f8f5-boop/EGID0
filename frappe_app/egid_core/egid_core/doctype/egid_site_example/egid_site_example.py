import frappe
from frappe import _
from frappe.model.document import Document

from egid_core.site_content import clear_payload, require_content_editor

STAGES = {"Opportunity": 14, "Deal": 10, "Request": 14}


class EGIDSiteExample(Document):
    """An illustration on the public site. It is always labelled as an example and is never a real record."""

    def validate(self):
        if not frappe.flags.egid_seed_examples:
            require_content_editor("site_example_write")
        if self.kind in STAGES and not 1 <= (self.stage or 0) <= STAGES[self.kind]:
            frappe.throw(_("The stage must be between 1 and {0}.").format(STAGES[self.kind]))

    def on_update(self):
        clear_payload()

    def on_trash(self):
        require_content_editor("site_example_delete")
        clear_payload()
