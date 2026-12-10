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


def _membership_condition(user, organization_field):
    """SQL predicate for records owned by an explicitly linked organization."""
    if not user or user == "Guest":
        return "1=0"
    safe_user = frappe.db.escape(user)
    return (
        f"{organization_field} in ("
        "select organization from `tabOrganization Member` "
        f"where user = {safe_user} and is_active = 1)"
    )


def _has_organization_membership(user, organization):
    if not user or user == "Guest" or not organization:
        return False
    return bool(frappe.db.exists("Organization Member", {
        "user": user,
        "organization": organization,
        "is_active": 1,
    }))


def _is_platform_operator(roles):
    return "System Manager" in roles or "EGID Operations" in roles


def service_request_query(user=None):
    user = user or frappe.session.user
    roles = _roles(user)
    if _is_platform_operator(roles):
        return ""
    if not user or user == "Guest":
        return "1=0"
    if "EGID Customer" in roles:
        owner_clause = f"`tabService Request`.owner = {frappe.db.escape(user)}"
        return f"({owner_clause} or {_membership_condition(user, '`tabService Request`.organization_ref')})"
    if roles & INTERNAL_ROLES:
        return _membership_condition(user, "`tabService Request`.organization_ref")
    return "1=0"


def service_request_has_permission(doc, user=None, permission_type=None, ptype=None):
    permission_type = ptype if ptype is not None else permission_type
    user = user or frappe.session.user
    roles = _roles(user)
    if "System Manager" in roles:
        return True
    if permission_type == "read":
        if "EGID Operations" in roles:
            return True
        if "EGID Customer" in roles and user and user != "Guest" and doc.owner == user:
            return True
        return bool(
            roles & (INTERNAL_ROLES | {"EGID Customer"})
            and _has_organization_membership(user, getattr(doc, "organization_ref", None))
        )
    if permission_type in {"write", "create"}:
        return "EGID Operations" in roles
    return False


def industrial_project_query(user=None):
    user = user or frappe.session.user
    roles = _roles(user)
    if _is_platform_operator(roles):
        return ""
    if not roles & (INTERNAL_ROLES | {"EGID Customer"}):
        return "1=0"
    return _membership_condition(user, "`tabIndustrial Project`.organization")


def industrial_project_has_permission(doc, user=None, permission_type=None, ptype=None):
    permission_type = ptype if ptype is not None else permission_type
    user = user or frappe.session.user
    roles = _roles(user)
    if "System Manager" in roles:
        return True
    if permission_type == "read":
        return bool(
            roles & (INTERNAL_ROLES | {"EGID Customer"})
            and ("EGID Operations" in roles or _has_organization_membership(user, getattr(doc, "organization", None)))
        )
    if permission_type in {"write", "create"}:
        return "EGID Operations" in roles
    return False


def organization_query(user=None):
    user = user or frappe.session.user
    roles = _roles(user)
    if _is_platform_operator(roles):
        return ""
    if not roles & (INTERNAL_ROLES | {"EGID Customer"}):
        return "1=0"
    return _membership_condition(user, "`tabOrganization`.name")


def organization_has_permission(doc, user=None, permission_type=None, ptype=None):
    permission_type = ptype if ptype is not None else permission_type
    user = user or frappe.session.user
    roles = _roles(user)
    if "System Manager" in roles:
        return True
    if permission_type == "read":
        return bool(
            roles & (INTERNAL_ROLES | {"EGID Customer"})
            and ("EGID Operations" in roles or _has_organization_membership(user, doc.name))
        )
    if permission_type in {"write", "create"}:
        return "EGID Operations" in roles
    return False


def organization_member_query(user=None):
    roles = _roles(user)
    return "" if _is_platform_operator(roles) else "1=0"


def organization_member_has_permission(doc, user=None, permission_type=None, ptype=None):
    permission_type = ptype if ptype is not None else permission_type
    roles = _roles(user)
    if "System Manager" in roles:
        return True
    if "EGID Operations" not in roles:
        return False
    return permission_type in {"read", "write", "create"}


def investor_profile_query(user=None):
    user = user or frappe.session.user
    roles = _roles(user)
    if _is_platform_operator(roles):
        return ""
    if not roles & (INTERNAL_ROLES | {"EGID Customer"}):
        return "1=0"
    return _membership_condition(user, "`tabInvestor Profile`.organization")


def investor_profile_has_permission(doc, user=None, permission_type=None, ptype=None):
    permission_type = ptype if ptype is not None else permission_type
    user = user or frappe.session.user
    roles = _roles(user)
    if "System Manager" in roles:
        return True
    if permission_type == "read":
        return bool(
            roles & (INTERNAL_ROLES | {"EGID Customer"})
            and ("EGID Operations" in roles or _has_organization_membership(user, getattr(doc, "organization", None)))
        )
    if permission_type in {"write", "create"}:
        return "EGID Operations" in roles
    return False


def expert_provider_query(user=None):
    roles = _roles(user)
    return "" if (("System Manager" in roles) or ("EGID Operations" in roles or "EGID Expert Manager" in roles)) else "1=0"


def expert_provider_has_permission(doc, user=None, permission_type=None, ptype=None):
    permission_type = ptype if ptype is not None else permission_type
    roles = _roles(user)
    if "System Manager" in roles:
        return True
    if permission_type == "read":
        return bool(roles & {"EGID Operations", "EGID Expert Manager"})
    if permission_type in {"write", "create"}:
        return bool(roles & {"EGID Operations", "EGID Expert Manager"})
    return False


def _project_child_query(user, child_table):
    user = user or frappe.session.user
    roles = _roles(user)
    if _is_platform_operator(roles):
        return ""
    if not roles & (INTERNAL_ROLES | {"EGID Customer"}):
        return "1=0"
    safe_user = frappe.db.escape(user)
    return (
        f"`{child_table}`.project in ("
        "select project.name from `tabIndustrial Project` project "
        "inner join `tabOrganization Member` member "
        "on member.organization = project.organization "
        f"where member.user = {safe_user} and member.is_active = 1)"
    )


def project_phase_query(user=None):
    return _project_child_query(user, "tabProject Phase")


def project_phase_has_permission(doc, user=None, permission_type=None, ptype=None):
    permission_type = ptype if ptype is not None else permission_type
    if permission_type != "read":
        return permission_type in {"write", "create"} and "EGID Operations" in _roles(user)
    project_org = frappe.db.get_value("Industrial Project", doc.project, "organization")
    roles = _roles(user)
    return bool(
        "System Manager" in roles
        or "EGID Operations" in roles
        or (roles & (INTERNAL_ROLES | {"EGID Customer"}) and _has_organization_membership(user, project_org))
    )


def project_task_query(user=None):
    return _project_child_query(user, "tabProject Task")


def project_task_has_permission(doc, user=None, permission_type=None, ptype=None):
    permission_type = ptype if ptype is not None else permission_type
    if permission_type != "read":
        return permission_type in {"write", "create"} and "EGID Operations" in _roles(user)
    project_org = frappe.db.get_value("Industrial Project", doc.project, "organization")
    roles = _roles(user)
    return bool(
        "System Manager" in roles
        or "EGID Operations" in roles
        or (roles & (INTERNAL_ROLES | {"EGID Customer"}) and _has_organization_membership(user, project_org))
    )



def audit_event_query(user=None):
    roles = _roles(user)
    return "" if _is_platform_operator(roles) else "1=0"


def audit_event_has_permission(doc, user=None, permission_type=None, ptype=None):
    permission_type = ptype if ptype is not None else permission_type
    roles = _roles(user)
    if permission_type == "read":
        return _is_platform_operator(roles)
    return False


def assign_egid_customer_role(doc, method=None):
    """Give newly-created portal users the least-privilege customer role."""
    if doc.user_type != "Website User":
        return
    if not frappe.db.exists("Role", "EGID Customer"):
        return
    assigned = {row.role for row in doc.get("roles", [])}
    if "EGID Customer" not in assigned:
        doc.add_roles("EGID Customer")


def consultation_booking_query(user=None):
    user = user or frappe.session.user
    roles = _roles(user)
    if _is_platform_operator(roles) or "EGID Finance" in roles:
        return ""
    if "EGID Customer" in roles and user and user != "Guest":
        return f"`tabConsultation Booking`.client_user = {frappe.db.escape(user)}"
    return "1=0"


def consultation_booking_has_permission(doc, user=None, permission_type=None, ptype=None):
    permission_type = ptype if ptype is not None else permission_type
    user = user or frappe.session.user
    roles = _roles(user)
    if "System Manager" in roles:
        return True
    if permission_type == "read":
        return bool(
            _is_platform_operator(roles)
            or "EGID Finance" in roles
            or ("EGID Customer" in roles and doc.client_user == user)
        )
    if permission_type in {"write", "create"}:
        return "EGID Operations" in roles
    return False


def payment_reference_query(user=None):
    user = user or frappe.session.user
    roles = _roles(user)
    if _is_platform_operator(roles) or "EGID Finance" in roles:
        return ""
    if "EGID Customer" in roles and user and user != "Guest":
        return f"`tabPayment Reference`.payer_user = {frappe.db.escape(user)}"
    return "1=0"


def payment_reference_has_permission(doc, user=None, permission_type=None, ptype=None):
    permission_type = ptype if ptype is not None else permission_type
    user = user or frappe.session.user
    roles = _roles(user)
    if "System Manager" in roles:
        return True
    if permission_type == "read":
        return bool(
            _is_platform_operator(roles)
            or "EGID Finance" in roles
            or ("EGID Customer" in roles and doc.payer_user == user)
        )
    if permission_type in {"write", "create"}:
        return bool(roles & {"EGID Operations", "EGID Finance"})
    return False
