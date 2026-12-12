"""Row-level permission rules for EGID customer-owned records."""
import frappe


INQUIRY_STAFF_ROLES = {"System Manager", "EGID Brokerage Officer"}
REQUEST_STAFF_ROLES = {
    "System Manager", "EGID Project Manager", "EGID Brokerage Officer",
    "EGID Finance Officer",
}


def _roles(user):
    if not user or user == "Guest":
        return set()
    return set(frappe.get_roles(user))


def _owner_query(user, staff_roles):
    user = user or frappe.session.user
    roles = _roles(user)
    if roles.intersection(staff_roles):
        return None
    if "EGID Client" not in roles:
        return "1=0"
    return "requested_by = {0}".format(frappe.db.escape(user))


def asset_inquiry_query(user=None):
    """Restrict customer list queries to the signed-in inquiry owner."""
    return _owner_query(user, INQUIRY_STAFF_ROLES)


def asset_inquiry_has_permission(doc, user=None, ptype=None):
    """Enforce owner scope for direct document reads as well as writes."""
    user = user or frappe.session.user
    roles = _roles(user)
    if roles.intersection(INQUIRY_STAFF_ROLES):
        return None
    if "EGID Client" not in roles:
        return False
    if ptype == "read":
        if doc is None:
            return None
        return doc.get("requested_by") == user
    return False


def service_request_query(user=None):
    """Customers can list only requests they submitted."""
    return _owner_query(user, REQUEST_STAFF_ROLES)


def service_request_has_permission(doc, user=None, ptype=None):
    """Customers can read their own requests but cannot edit them directly."""
    user = user or frappe.session.user
    roles = _roles(user)
    if roles.intersection(REQUEST_STAFF_ROLES):
        return None
    if "EGID Client" not in roles:
        return False
    if ptype == "read":
        if doc is None:
            return None
        return doc.get("requested_by") == user
    return False
