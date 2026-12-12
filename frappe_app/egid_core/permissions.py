"""Row-level permission rules for EGID customer-owned records."""
import frappe


INQUIRY_STAFF_ROLES = {"System Manager", "EGID Brokerage Officer"}


def _roles(user):
    if not user or user == "Guest":
        return set()
    return set(frappe.get_roles(user))


def asset_inquiry_query(user=None):
    """Restrict customer list queries to the signed-in inquiry owner."""
    user = user or frappe.session.user
    roles = _roles(user)
    if roles.intersection(INQUIRY_STAFF_ROLES):
        return None
    if "EGID Client" not in roles:
        return "1=0"
    return "requested_by = {0}".format(frappe.db.escape(user))


def asset_inquiry_has_permission(doc, user=None, permission_type=None):
    """Enforce owner scope for direct document reads as well as writes."""
    user = user or frappe.session.user
    roles = _roles(user)
    if roles.intersection(INQUIRY_STAFF_ROLES):
        return None
    if "EGID Client" not in roles:
        return False
    if permission_type == "read":
        # At DocType level defer to the EGID Client read grant; the owner
        # check is mandatory once Frappe supplies a concrete document.
        if doc is None:
            return None
        return doc.get("requested_by") == user
    # Customers may submit inquiries through the controlled EGID API, but
    # cannot edit, delete, or otherwise mutate an existing inquiry directly.
    return False
