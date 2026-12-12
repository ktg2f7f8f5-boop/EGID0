import frappe


EGID_ROLES = (
    "EGID Operations",
    "EGID Brokerage",
    "EGID Property Reviewer",
    "EGID Finance",
    "EGID Expert Manager",
    "EGID Customer",
)


def ensure_roles():
    """Create the EGID role set idempotently; never grant System Manager."""
    for role_name in EGID_ROLES:
        if not frappe.db.exists("Role", role_name):
            frappe.get_doc({"doctype": "Role", "role_name": role_name}).insert(
                ignore_permissions=True
            )


def _ensure_existing_customer_roles():
    """Backfill the least-privilege customer role for existing portal users."""
    users = frappe.get_all(
        "User",
        filters={"user_type": "Website User", "enabled": 1},
        pluck="name",
    )
    for user in users:
        user_doc = frappe.get_doc("User", user)
        assigned = {row.role for row in user_doc.get("roles", [])}
        if "EGID Customer" not in assigned:
            # Migration hooks may run without an interactive Administrator
            # session. Update the role child table with explicit system-level
            # permission rather than calling add_roles(), which performs a
            # permission-checked save against the current session user.
            user_doc.append("roles", {"role": "EGID Customer"})
            user_doc.save(ignore_permissions=True)


def after_install():
    ensure_roles()
    _ensure_existing_customer_roles()


def after_migrate():
    ensure_roles()
    _ensure_existing_customer_roles()
