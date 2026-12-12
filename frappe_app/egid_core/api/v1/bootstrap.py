import frappe


@frappe.whitelist(allow_guest=True, methods=["GET"])
def get_context():
    user = frappe.session.user
    authenticated = bool(user and user != "Guest")
    roles = frappe.get_roles(user) if authenticated else []
    role_set = set(roles)

    return {
        "user": user,
        "authenticated": authenticated,
        "roles": roles,
        "language": frappe.local.lang or "ar",
        "capabilities": {
            # Public catalogue access is intentionally available to guests.
            "read_published_assets": True,
            "submit_asset": authenticated,
            "create_inquiry": authenticated,
            "review_assets": bool(role_set.intersection({"System Manager", "EGID Verification Officer"})),
            "manage_inquiries": bool(role_set.intersection({"System Manager", "EGID Brokerage Officer"})),
        },
    }
