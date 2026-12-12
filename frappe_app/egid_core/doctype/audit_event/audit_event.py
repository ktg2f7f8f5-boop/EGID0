import frappe
from frappe import _
from frappe.model.document import Document


class AuditEvent(Document):
    """Append-only business audit record; writes should be server initiated."""

    def before_insert(self):
        if not getattr(frappe.flags, "egid_audit_write_context", False):
            frappe.throw(_("Audit events can only be created by trusted server-side code."))

    def before_save(self):
        # Frappe also invokes before_save during insert; allow first persistence
        # and reject only subsequent updates.
        if not self.is_new():
            frappe.throw(_("Audit events are append-only and cannot be modified."))

    def on_trash(self):
        frappe.throw(_("Audit events are append-only and cannot be deleted."))


def record_audit_event(**values):
    """Create an audit event from trusted server-side application code only."""
    previous = getattr(frappe.flags, "egid_audit_write_context", False)
    frappe.flags.egid_audit_write_context = True
    try:
        doc = frappe.get_doc({"doctype": "Audit Event", **values})
        doc.insert(ignore_permissions=True)
        return doc
    finally:
        frappe.flags.egid_audit_write_context = previous
