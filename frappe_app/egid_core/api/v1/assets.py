import frappe
from frappe import _
from frappe.utils import cint


def _validate_maps_url(value):
    if not value:
        return
    from egid_core.egid_core.doctype.egid_industrial_asset.egid_industrial_asset import validate_google_maps_url
    validate_google_maps_url(value)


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
            "location_address", "google_maps_url",
            "verification_status", "publication_status", "modified",
        ],
        order_by="modified desc",
        start=start,
        page_length=page_length,
    )
    return {"items": rows, "start": start, "page_length": page_length}


@frappe.whitelist()
def submit_asset(asset_title, asset_type, city, area_sqm=None, transaction_type=None,
                 governorate=None, industrial_zone=None, description=None,
                 location_address=None, google_maps_url=None):
    """Authenticated client submission. New assets are always unpublished and pending review."""
    if frappe.session.user == "Guest":
        frappe.throw(_("Please sign in before submitting an industrial opportunity."), frappe.PermissionError)
    if not asset_title or not asset_type or not city:
        frappe.throw(_("Asset title, asset type and city are required."))

    asset_type_map = {
        "مصنع": "Factory", "مخزن": "Warehouse", "ورشة": "Workshop",
        "أرض": "Industrial Land", "أرض صناعية": "Industrial Land",
        "مشروع كامل": "Full Project", "فرصة متاحة": "Opportunity",
    }
    transaction_type_map = {"بيع": "Sale", "إيجار": "Lease", "شراكة": "Investment"}
    asset_type = asset_type_map.get(asset_type, asset_type)
    transaction_type = transaction_type_map.get(transaction_type, transaction_type)
    if asset_type not in ("Industrial Land", "Factory", "Warehouse", "Workshop", "Full Project", "Opportunity"):
        frappe.throw(_("Unsupported industrial asset type."))

    try:
        area_value = float(area_sqm) if area_sqm not in (None, "") else None
    except (TypeError, ValueError):
        frappe.throw(_("Area must be a valid number."))
    if area_value is not None and area_value <= 0:
        frappe.throw(_("Area must be greater than zero."))

    _validate_maps_url(google_maps_url)
    doc = frappe.get_doc({
        "doctype": "EGID Industrial Asset",
        "asset_title": asset_title.strip(),
        "asset_type": asset_type,
        "city": city.strip(),
        "area_sqm": area_value,
        "transaction_type": transaction_type,
        "governorate": governorate,
        "industrial_zone": industrial_zone,
        "description": description,
        "location_address": location_address,
        "google_maps_url": google_maps_url.strip() if google_maps_url else None,
        "submitted_by": frappe.session.user,
        "verification_status": "Pending Review",
        "publication_status": "Unpublished",
    })
    # The API performs authentication and input validation; no client can set reviewer/publication fields.
    doc.insert(ignore_permissions=True)
    return {"name": doc.name, "verification_status": doc.verification_status,
            "publication_status": doc.publication_status}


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


@frappe.whitelist()
def review_asset(asset, decision, notes=None):
    """Record a verification decision; publication remains a separate privileged action."""
    if not (frappe.has_role("System Manager") or frappe.has_role("EGID Verification Officer")):
        frappe.throw(_("You are not authorized to review industrial assets."), frappe.PermissionError)
    if decision not in ("Verified", "Rejected"):
        frappe.throw(_("Decision must be Verified or Rejected."))

    doc = frappe.get_doc("EGID Industrial Asset", asset)
    if doc.publication_status == "Published":
        frappe.throw(_("Pause publication before changing a published asset review."))
    doc.verification_status = decision
    doc.reviewed_by = frappe.session.user
    doc.reviewed_on = frappe.utils.now_datetime()
    if notes:
        doc.internal_notes = notes
    doc.save(ignore_permissions=True)
    return {"name": doc.name, "verification_status": doc.verification_status}


@frappe.whitelist()
def publish_asset(asset):
    """Publish only a verified asset after a separate reviewer decision."""
    if not (frappe.has_role("System Manager") or frappe.has_role("EGID Verification Officer")):
        frappe.throw(_("You are not authorized to publish industrial assets."), frappe.PermissionError)

    doc = frappe.get_doc("EGID Industrial Asset", asset)
    if doc.verification_status != "Verified" or not doc.reviewed_by:
        frappe.throw(_("Only reviewed and verified assets can be published."))
    doc.publication_status = "Published"
    doc.published_on = frappe.utils.now_datetime()
    doc.save(ignore_permissions=True)
    return {"name": doc.name, "publication_status": doc.publication_status}
