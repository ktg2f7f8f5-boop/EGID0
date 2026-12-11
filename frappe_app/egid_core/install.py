import frappe


EGID_ROLES = [
    "EGID Client",
    "EGID Verification Officer",
    "EGID Brokerage Officer",
    "EGID Project Manager",
    "EGID Consultant",
    "EGID Expert",
    "EGID Read Only Auditor",
]


def before_install():
    """Create EGID role records before DocType permission metadata is imported."""
    for role_name in EGID_ROLES:
        if not frappe.db.exists("Role", role_name):
            frappe.get_doc({
                "doctype": "Role",
                "role_name": role_name,
                "desk_access": 0,
            }).insert(ignore_permissions=True)
