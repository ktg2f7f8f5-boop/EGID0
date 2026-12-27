import frappe
from frappe import _
from frappe.model.document import Document


class EGIDDealLink(Document):
    """A brokerage deal and a CRM deal stay two records. This one says that they describe the same sale."""

    def validate(self):
        from egid_core.security import require_brokerage_operator

        require_brokerage_operator("deal_link_write")
        if frappe.db.get_value("EGID Brokerage Deal", self.brokerage_deal, "status") == "Cancelled":
            frappe.throw(_("A cancelled deal cannot be linked."))
        for field in ("brokerage_deal", "crm_deal"):
            if frappe.db.exists("EGID Deal Link", {field: self.get(field), "name": ["!=", self.name or ""]}):
                frappe.throw(_("This deal is already linked."))

    def on_trash(self):
        from egid_core.security import require_brokerage_operator

        require_brokerage_operator("deal_link_delete")
