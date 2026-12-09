from frappe.model.document import Document


class AuditEvent(Document):
    """Append-only business audit record; writes should be server initiated."""
    pass
