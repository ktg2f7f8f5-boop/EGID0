"""Create a disposable EGID Client account for browser acceptance tests only."""

import json
import os

import frappe
from egid_core.tests.asset_approval import approve
from egid_core.tests.owners import approved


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
        "mobile_no": "+201000000001",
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
    approved(project_manager_email)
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
    product, verifier = _publish_store_product(suffix, project_manager_email)
    frappe.set_user(email)
    from egid_core.api.v1 import assets
    asset = assets.submit_asset(asset_title=f"Browser asset {suffix}", asset_type="Factory", city="Test City", area_sqm=1200)["name"]
    second_verifier = frappe.get_doc({"doctype": "User", "email": f"browser.verifier2.{suffix}@egid.test", "first_name": "Synthetic second verifier",
                                      "enabled": 1, "send_welcome_email": 0, "roles": [{"role": "EGID Verification Officer"}]})
    frappe.set_user("Administrator")
    second_verifier.insert(ignore_permissions=True)
    approved(second_verifier.name)
    frappe.set_user(verifier)
    corners = [(0, 0), (40, 0), (40, 30), (0, 30)]
    assets.calculate_asset_cad_calibration(
        asset_name=asset, source_crs="Synthetic local grid", target_crs="EPSG:32636", source_units="Meters",
        control_points_json=json.dumps([{"source_x": x, "source_y": y, "target_x": 379000 + x, "target_y": 3342000 + y} for x, y in corners]),
        vertices_json=json.dumps([{"x": x, "y": y} for x, y in corners]))
    frappe.set_user(second_verifier.name)
    assets.review_asset_cad_boundary(asset_name=asset, decision="Approved", note="Synthetic CI fixture")
    frappe.set_user(verifier)
    assets.review_asset(asset=asset, decision="Verified", notes="Synthetic CI fixture")
    approve(asset)
    assets.publish_asset(asset=asset)
    expert = frappe.get_doc({
        "doctype": "EGID Expert Profile", "provider_name": f"خبير اختبار المتصفح {suffix}", "name_en": f"Browser test expert {suffix}",
        "service_category": "Licensing", "approval_status": "Approved", "public_listing_enabled": 1, "hourly_rate": 750,
        "works": [{"work_year": 2024, "title_ar": "عمل تجريبي سابق", "title_en": "Synthetic previous work"}],
    }).insert().name
    frappe.set_user(project_manager_email)
    center = frappe.get_doc("EGID Control Center")
    next(row for row in center.sections if row.section == "Feasibility Calculator").update({
        "status": "Under Maintenance", "closing_reason": "Synthetic CI fixture", "message_ar": "قفل تجريبي للاختبار"})
    center.save()
    frappe.set_user("Administrator")
    frappe.db.commit()
    return {
        "email": email,
        "role": "EGID Client",
        "user_type": "Website User",
        "service_request": request_result["name"],
        "project": project_result["name"],
        "store_product": product,
        "asset": asset,
        "expert": expert,
    }


def _publish_store_product(suffix, project_manager):
    """Publish one synthetic product through the real preparation and review roles."""
    from egid_core.api.v1 import store

    frappe.set_user("Administrator")
    unit = frappe.get_doc({"doctype": "UOM", "uom_name": f"Browser Unit {suffix}"}).insert()
    group = frappe.get_doc({"doctype": "Item Group", "item_group_name": f"Browser Group {suffix}"}).insert()
    verifier = frappe.get_doc({
        "doctype": "User", "email": f"egid-browser-verifier-{suffix}@example.test",
        "first_name": "EGID Browser Test Verifier", "user_type": "System User",
        "send_welcome_email": 0, "roles": [{"role": "EGID Verification Officer"}],
    }).insert(ignore_permissions=True)
    approved(verifier.name)

    frappe.set_user(project_manager)
    supplier = frappe.get_doc({"doctype": "Supplier", "supplier_name": f"Synthetic Supplier {suffix}",
                               "supplier_type": "Company"}).insert()
    item = frappe.get_doc({"doctype": "Item", "item_code": f"BROWSER-{suffix}", "stock_uom": unit.name,
                           "item_group": group.name}).insert()
    product = frappe.get_doc({
        "doctype": "EGID Store Product", "title_ar": f"منتج اختبار المتصفح {suffix}",
        "title_en": f"Browser test product {suffix}", "category": "Industrial Machinery",
        "item": item.name, "supplier": supplier.name,
        "description_ar": "منتج تجريبي للاختبار فقط.", "description_en": "Synthetic product for testing only.",
        "stock_status": "Made to Order", "warranty_months": 12, "source_evidence": "Synthetic CI fixture",
    }).insert()
    store.submit_product_for_review(product.name)
    frappe.set_user(verifier.name)
    store.review_product(product.name, "Approved", supplier_identity_verified=1, stock_status_verified=1)
    store.publish_product(product.name)
    return product.name, verifier.name
