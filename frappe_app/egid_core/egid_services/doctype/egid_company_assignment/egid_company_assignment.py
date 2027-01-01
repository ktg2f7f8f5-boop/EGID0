import frappe
from frappe import _

from egid_core.contact_filter import refuse_contacts
from egid_core.egid_projects.controlled_record import ControlledRecord


class EGIDCompanyAssignment(ControlledRecord):
    """One request handed to one company. The company sees the title and the brief, never the client."""

    WORKFLOW_FIELDS = ("status", "submitted_by", "decided_by", "decided_on", "decision_note")
    EDITABLE = ("Draft", "Returned")

    def client_words(self):
        """Details of the client that must never reach the company."""
        row = frappe.db.get_value("EGID Service Request", self.service_request, ["contact_name", "company_name", "contact_phone", "contact_email"])
        return [word for word in row or () if word]

    def company_words(self):
        """Details of the company that must never reach the client."""
        row = frappe.db.get_value("EGID Partner Company", self.partner_company, ["company_name", "representative_name", "representative_email"])
        return [word for word in row or () if word]

    def check(self):
        # A company that asks for something is the client of that request, so another company answers it.
        requester = frappe.db.get_value("EGID Service Request", self.service_request, "requested_by")
        if requester and requester == frappe.db.get_value("EGID Partner Company", self.partner_company, "account_user"):
            frappe.throw(_("A company cannot be assigned its own request."))
        refuse_contacts(f"{self.assignment_title}\n{self.brief}", self.client_words())
        if frappe.db.exists("EGID Company Assignment", {"service_request": self.service_request, "partner_company": self.partner_company,
                                                          "status": ["!=", "Closed"], "name": ["!=", self.name]}):
            frappe.throw(_("This request is already assigned to this company."))
