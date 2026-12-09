"""Server-side permission rules for EGID business records.

These hooks are defense in depth alongside DocType role permissions.
"""
import frappe


INTERNAL_ROLES = {
    "EGID Operations",
    "EGID Brokerage",
    "EGID Property Reviewer",
    "EGID Finance",
    "EGID Expert Manager",
}


def _roles(user=None):
    user = user or frappe.session.user
    return set(frappe.get_roles(user))


def industrial_property_query(user=None):
    user = user or frappe.session.user
    roles = _roles(user)
    if "System Manager" in roles or roles & {"EGID Operations", "EGID Property Reviewer"}:
        return ""
    if "EGID Brokerage" in roles:
        return "(`tabIndustrial Property`.publication_status = 'Published')"
    return "1=0"


def industrial_property_has_permission(doc, user=None, permission_type=None, ptype=None):
    # Frappe invokes permission hooks with the keyword `ptype`; retain
    # positional compatibility for the unit-level policy tests.
    permission_type = ptype if ptype is not None else permission_type
    user = user or frappe.session.user
    roles = _roles(user)
    if "System Manager" in roles:
        return True
    if permission_type == "read":
        if roles & {"EGID Operations", "EGID Property Reviewer"}:
            return True
        if "EGID Brokerage" in roles:
            return doc.publication_status == "Published"
        return False
    if permission_type in {"write", "create"}:
        return bool(roles & {"EGID Operations", "EGID Property Reviewer"})
    if permission_type == "delete":
        return False
    return False


def service_request_query(user=None):
    user = user or frappe.session.user
    roles = _roles(user)
    # Only explicitly trusted platform operations may enumerate every
    # customer's requests. Other internal roles need an organization/assignment
    # relation before they can be granted record-level access.
    if "System Manager" in roles or "EGID Operations" in roles:
        return ""
    # Customers may list only their own requests. Escape the session identity
    # before embedding it in the permission query condition.
    if not user or user == "Guest" or "EGID Customer" not in roles:
        return "1=0"
    return f"`tabService Request`.owner = {frappe.db.escape(user)}"


def service_request_has_permission(doc, user=None, permission_type=None, ptype=None):
    # Frappe invokes permission hooks with the keyword `ptype`; retain
    # positional compatibility for the unit-level policy tests.
    permission_type = ptype if ptype is not None else permission_type
    user = user or frappe.session.user
    roles = _roles(user)
    if "System Manager" in roles:
        return True
    if permission_type == "read":
        return ("EGID Operations" in roles) or (
            "EGID Customer" in roles
            and bool(user)
            and user != "Guest"
            and doc.owner == user
        )
    if permission_type in {"write", "create"}:
        return "EGID Operations" in roles
    return False


def audit_event_query(user=None):
    roles = _roles(user)
    if "System Manager" in roles or "EGID Operations" in roles:
        return ""
    return "1=0"


def audit_event_has_permission(doc, user=None, permission_type=None, ptype=None):
    # Frappe invokes permission hooks with the keyword `ptype`; retain
    # positional compatibility for the unit-level policy tests.
    permission_type = ptype if ptype is not None else permission_type
    roles = _roles(user)
    if permission_type == "read":
        return bool(roles & {"System Manager", "EGID Operations"})
    return False


def industrial_project_query(user=None):
    roles = _roles(user)
    if "System Manager" in roles or roles & INTERNAL_ROLES:
        return ""
    return "1=0"


def industrial_project_has_permission(doc, user=None, permission_type=None, ptype=None):
    # Frappe invokes permission hooks with the keyword `ptype`; retain
    # positional compatibility for the unit-level policy tests.
    permission_type = ptype if ptype is not None else permission_type
    roles = _roles(user)
    if "System Manager" in roles:
        return True
    if permission_type == "read":
        return bool(roles & INTERNAL_ROLES)
    if permission_type in {"write", "create"}:
        return "EGID Operations" in roles
    return False


def organization_query(user=None):
    roles = _roles(user)
    return "" if ("System Manager" in roles or roles & INTERNAL_ROLES) else "1=0"


def organization_has_permission(doc, user=None, permission_type=None, ptype=None):
    # Frappe invokes permission hooks with the keyword `ptype`; retain
    # positional compatibility for the unit-level policy tests.
    permission_type = ptype if ptype is not None else permission_type
    roles = _roles(user)
    if "System Manager" in roles:
        return True
    if permission_type == "read":
        return bool(roles & INTERNAL_ROLES)
    if permission_type in {"write", "create"}:
        return "EGID Operations" in roles
    return False


def investor_profile_query(user=None):
    roles = _roles(user)
    return "" if ("System Manager" in roles or roles & {"EGID Operations", "EGID Finance"}) else "1=0"


def investor_profile_has_permission(doc, user=None, permission_type=None, ptype=None):
    # Frappe invokes permission hooks with the keyword `ptype`; retain
    # positional compatibility for the unit-level policy tests.
    permission_type = ptype if ptype is not None else permission_type
    roles = _roles(user)
    if "System Manager" in roles:
        return True
    if permission_type == "read":
        return bool(roles & {"EGID Operations", "EGID Finance"})
    if permission_type in {"write", "create"}:
        return "EGID Operations" in roles
    return False


def expert_provider_query(user=None):
    roles = _roles(user)
    return "" if ("System Manager" in roles or roles & {"EGID Operations", "EGID Expert Manager"}) else "1=0"


def expert_provider_has_permission(doc, user=None, permission_type=None, ptype=None):
    # Frappe invokes permission hooks with the keyword `ptype`; retain
    # positional compatibility for the unit-level policy tests.
    permission_type = ptype if ptype is not None else permission_type
    roles = _roles(user)
    if "System Manager" in roles:
        return True
    if permission_type == "read":
        return bool(roles & {"EGID Operations", "EGID Expert Manager"})
    if permission_type in {"write", "create"}:
        return bool(roles & {"EGID Operations", "EGID Expert Manager"})
    return False


def project_phase_query(user=None):
    return industrial_project_query(user)


def project_phase_has_permission(doc, user=None, permission_type=None, ptype=None):
    permission_type = ptype if ptype is not None else permission_type
    return industrial_project_has_permission(doc, user, permission_type, ptype=ptype)


def project_task_query(user=None):
    return industrial_project_query(user)


def project_task_has_permission(doc, user=None, permission_type=None, ptype=None):
    permission_type = ptype if ptype is not None else permission_type
    return industrial_project_has_permission(doc, user, permission_type, ptype=ptype)



def assign_egid_customer_role(doc, method=None):
    """Give newly-created portal users the scoped EGID customer role."""
    if doc.user_type != "Website User":
        return
    if not frappe.db.exists("Role", "EGID Customer"):
        return
    assigned = {row.role for row in doc.get("roles", [])}
    if "EGID Customer" not in assigned:
        doc.add_roles("EGID Customer")
