import frappe
from frappe import _
from frappe.model.document import Document


class EGIDClientCompany(Document):
    """A client company. Suspending it stops all sharing between its employees at once."""

    def validate(self):
        from egid_core.security import require_project_manager

        require_project_manager("client_company_write")
        self.company_name = (self.company_name or "").strip()

    def on_trash(self):
        from egid_core.security import require_project_manager

        require_project_manager("client_company_delete")
        if frappe.db.exists("EGID Company Member", {"company": self.name}):
            frappe.throw(_("This company has employee records. Suspend it instead of deleting it."))
