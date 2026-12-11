import frappe


EGID_ROLES = {
    "EGID Client": False,
    "EGID Verification Officer": True,
    "EGID Brokerage Officer": True,
    "EGID Project Manager": True,
    "EGID Consultant": True,
    "EGID Expert": False,
    "EGID Read Only Auditor": True,
}


def ensure_roles():
    """Provision EGID roles with Desk access limited to internal operational roles."""
    for role_name, desk_access in EGID_ROLES.items():
        if not frappe.db.exists("Role", role_name):
            frappe.get_doc({
                "doctype": "Role",
                "role_name": role_name,
                "desk_access": desk_access,
            }).insert(ignore_permissions=True)
        else:
            # Keep the access model deterministic when the app is installed more than once.
            frappe.db.set_value("Role", role_name, "desk_access", desk_access, update_modified=False)


def before_install():
    ensure_roles()


def after_install():
    ensure_roles()


def after_migrate():
    """Restore EGID role definitions after every site migration."""
    ensure_roles()
