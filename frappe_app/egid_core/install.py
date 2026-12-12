import frappe


EGID_ROLES = {
    "EGID Client": False,
    "EGID Verification Officer": True,
    "EGID Brokerage Officer": True,
    "EGID Finance Officer": True,
    "EGID Project Manager": True,
    "EGID Consultant": True,
    "EGID Expert": False,
    "EGID Read Only Auditor": True,
    "EGID AI Operations Manager": True,
    "EGID AI Agent Supervisor": True,
}


def ensure_roles():
    """Idempotently provision EGID roles and enforce their intended Desk access."""
    for role_name, desk_access in EGID_ROLES.items():
        if not frappe.db.exists("Role", role_name):
            frappe.get_doc({
                "doctype": "Role",
                "role_name": role_name,
                "desk_access": desk_access,
            }).insert(ignore_permissions=True)
        else:
            frappe.db.set_value("Role", role_name, "desk_access", desk_access, update_modified=False)


def before_install():
    ensure_roles()


def after_install():
    ensure_roles()


def after_migrate():
    """Restore EGID roles and synchronize the native customer portal menu."""
    ensure_roles()
    if frappe.db.exists("DocType", "Portal Settings"):
        frappe.get_single("Portal Settings").sync_menu()
