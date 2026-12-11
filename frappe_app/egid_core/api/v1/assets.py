import frappe
from frappe import _
from frappe.utils import cint


@frappe.whitelist(allow_guest=True)
def list_published(start=0, page_length=20, city=None, asset_type=None):
    """Return only the public, verified asset projection; never expose internal notes."""
    start = max(cint(start), 0)
    page_length = min(max(cint(page_length), 1), 50)
    filters = {
        "verification_status": "Verified",
        "publication_status": "Published",
    }
    if city:
        filters["city"] = city
    if asset_type:
        filters["asset_type"] = asset_type

    rows = frappe.get_all(
        "EGID Industrial Asset",
        filters=filters,
        fields=[
            "name", "asset_title", "asset_type", "governorate", "city",
            "industrial_zone", "area_sqm", "transaction_type",
            "verification_status", "publication_status", "modified",
        ],
        order_by="modified desc",
        start=start,
        page_length=page_length,
    )
    return {"items": rows, "start": start, "page_length": page_length}


@frappe.whitelist()
def submit_inquiry(asset, subject, contact_name, contact_phone, contact_email=None, message=None):
    if frappe.session.user == "Guest":
        frappe.throw(_("Please sign in before submitting an inquiry."), frappe.PermissionError)
    if not asset or not subject or not contact_name or not contact_phone:
        frappe.throw(_("Asset, subject, contact name and phone are required."))

    asset_doc = frappe.get_doc("EGID Industrial Asset", asset)
    if asset_doc.verification_status != "Verified" or asset_doc.publication_status != "Published":
        frappe.throw(_("This asset is not available for inquiry."))

    doc = frappe.get_doc({
        "doctype": "EGID Asset Inquiry",
        "asset": asset,
        "subject": subject,
        "contact_name": contact_name,
        "contact_phone": contact_phone,
        "contact_email": contact_email,
        "message": message,
        "requested_by": frappe.session.user,
    })
    doc.insert()
    return {"name": doc.name, "status": doc.status}
