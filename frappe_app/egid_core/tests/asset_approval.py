"""Pass the 14 approval steps of a synthetic asset, each with an account of the role that owns it."""
import frappe

from egid_core.asset_steps import AUTOMATIC, DONE, OWNER, STEPS, SUPERVISOR, progress, record_step
from egid_core.tests.owners import approved


def staff(role):
    account = frappe.get_doc({"doctype": "User", "email": f"asset-step-{frappe.generate_hash(length=10)}@egid.test", "first_name": "Synthetic reviewer",
                           "send_welcome_email": 0, "roles": [{"role": role}]}).insert(ignore_permissions=True).name
    approved(account)
    return account


def approve(asset, until=None, owner=None):
    caller = frappe.session.user
    frappe.set_user("Administrator")
    users = {SUPERVISOR: staff("EGID Project Manager"), OWNER: owner or staff("EGID Owner"), None: staff("EGID Verification Officer")}
    try:
        for step in STEPS[1:-1]:
            doc = frappe.get_doc("EGID Industrial Asset", asset)
            if step == until:
                break
            if step in AUTOMATIC and progress(doc, doc.review_steps)[STEPS.index(step)]["result"] in DONE:
                continue
            frappe.set_user(users.get(step, users[None]))
            record_step(asset, step, "Not Applicable" if step in AUTOMATIC else "Passed", "Synthetic fixture")
    finally:
        frappe.set_user(caller)
    return users
