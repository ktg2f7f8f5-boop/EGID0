"""Create a disposable EGID Client account for browser acceptance tests only."""

import os

import frappe


def create_browser_test_user():
    """Provision an isolated website user; never use this helper on production."""
    email = "egid-browser-client@example.test"
    password = os.environ.get("EGID_E2E_PASSWORD")
    if not password or len(password) < 24:
        raise RuntimeError("EGID_E2E_PASSWORD must be a generated CI-only password")

    if frappe.db.exists("User", email):
        frappe.delete_doc("User", email, ignore_permissions=True, force=True)

    user = frappe.get_doc({
        "doctype": "User",
        "email": email,
        "first_name": "EGID Browser Test Client",
        "enabled": 1,
        "user_type": "Website User",
        "language": "ar",
        "send_welcome_email": 0,
    })
    user.insert(ignore_permissions=True)
    user.new_password = password
    user.save(ignore_permissions=True)
    user.add_roles("EGID Client")
    frappe.db.commit()
    return {"email": email, "role": "EGID Client", "user_type": "Website User"}
