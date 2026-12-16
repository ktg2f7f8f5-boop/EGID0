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

    # Seed one real owner-scoped request and project so browser acceptance
    # verifies populated customer data, not merely an empty successful response.
    from egid_core.api.v1 import projects, requests

    suffix = frappe.generate_hash(length=8)
    frappe.set_user(email)
    request_result = requests.create_service_request(
        request_type="Industrial Opportunity",
        subject=f"Browser acceptance opportunity {suffix}",
        contact_name="EGID Browser Test Client",
        contact_phone="01000000001",
        contact_email=email,
        company_name=f"EGID Browser Test Company {suffix}",
        preferred_channel="Email",
        preferred_contact_window="Flexible",
        request_details="Disposable CI fixture for authenticated portal acceptance.",
        contact_data_consent=1,
    )

    # Project creation is intentionally restricted to a dedicated Project Manager.
    # Do not use Administrator here: the EGID separation-of-duties boundary denies it.
    frappe.set_user("Administrator")
    project_manager_email = f"egid-browser-project-manager-{suffix}@example.test"
    project_manager = frappe.get_doc({
        "doctype": "User",
        "email": project_manager_email,
        "first_name": "EGID Browser Test Project Manager",
        "enabled": 1,
        "user_type": "System User",
        "send_welcome_email": 0,
        "roles": [{"role": "EGID Project Manager"}],
    })
    project_manager.insert(ignore_permissions=True)
    frappe.clear_cache(user=project_manager_email)
    if "EGID Project Manager" not in set(frappe.get_roles(project_manager_email)):
        raise RuntimeError("Disposable browser Project Manager role was not assigned.")
    frappe.set_user(project_manager_email)
    project_result = projects.create_project_from_service_request(
        service_request=request_result["name"],
        project_title=f"Browser acceptance project {suffix}",
        project_type="Factory / Facility Development",
        project_summary="Disposable CI fixture; owner-scoped portal visibility check.",
    )
    frappe.set_user("Administrator")
    frappe.db.commit()
    return {
        "email": email,
        "role": "EGID Client",
        "user_type": "Website User",
        "service_request": request_result["name"],
        "project": project_result["name"],
    }
