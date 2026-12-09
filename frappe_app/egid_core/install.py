import frappe


def after_install():
    """Create only the initial EGID role names; do not grant System Manager."""
    roles = (
        "EGID Operations",
        "EGID Brokerage",
        "EGID Property Reviewer",
        "EGID Finance",
        "EGID Expert Manager",
    )
    for role_name in roles:
        if not frappe.db.exists("Role", role_name):
            frappe.get_doc({"doctype": "Role", "role_name": role_name}).insert(
                ignore_permissions=True
            )
