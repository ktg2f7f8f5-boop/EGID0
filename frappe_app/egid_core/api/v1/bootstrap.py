import frappe


@frappe.whitelist()
def get_context():
    user = frappe.session.user
    roles = frappe.get_roles(user) if user and user != "Guest" else []
    return {
        "user": user,
        "authenticated": bool(user and user != "Guest"),
        "roles": roles,
        "language": frappe.local.lang or "ar",
        "capabilities": {
            "read_assets": frappe.has_permission("EGID Industrial Asset", "read") if user != "Guest" else False,
            "create_inquiry": user != "Guest",
        },
    }
