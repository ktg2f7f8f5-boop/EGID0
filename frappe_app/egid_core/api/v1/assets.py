import frappe

from egid_core.workflow_flags import preserve_workflow_flags
import json
import math
from frappe import _
from frappe.utils import cint
from frappe.utils import strip_html


MAX_TITLE_LENGTH = 140
MAX_CITY_LENGTH = 100
MAX_TEXT_LENGTH = 4000
MAX_CONTACT_LENGTH = 160


def _clean_text(value, field_label, max_length=MAX_TEXT_LENGTH, required=False):
    """Normalize user text and enforce server-side bounds before persistence."""
    if value is None:
        value = ""
    if not isinstance(value, str):
        frappe.throw(_("%(field)s must be text.", {"field": field_label}))
    value = strip_html(value).strip()
    if required and not value:
        frappe.throw(_("%(field)s is required.", {"field": field_label}))
    if len(value) > max_length:
        frappe.throw(_("%(field)s must not exceed %(limit)s characters.",
                       {"field": field_label, "limit": max_length}))
    return value or None


def _validate_maps_url(value):
    if not value:
        return
    from egid_core.egid_core.doctype.egid_industrial_asset.egid_industrial_asset import validate_google_maps_url
    validate_google_maps_url(value)


def _save_asset_workflow(doc):
    """Temporarily authorize server-side lifecycle field changes for this request."""
    with preserve_workflow_flags("egid_asset_workflow_action"):
        doc.save(ignore_permissions=True)



def _save_inquiry_workflow(doc):
    """Temporarily authorize server-side inquiry workflow changes for this request."""
    with preserve_workflow_flags("egid_inquiry_workflow_action"):
        doc.save(ignore_permissions=True)



@frappe.whitelist(allow_guest=True, methods=["GET"])
def list_published(start=0, page_length=20, city=None, asset_type=None, governorate=None,
                   industrial_activity=None):
    """Return only the public, verified asset projection; never expose internal notes."""
    start = max(cint(start), 0)
    page_length = min(max(cint(page_length), 1), 50)
    filters = {
        "verification_status": "Verified",
        "publication_status": "Published",
    }
    if city:
        filters["city"] = _clean_text(city, _("City"), MAX_CITY_LENGTH)
    if asset_type:
        filters["asset_type"] = _clean_text(asset_type, _("Asset type"), 64)
    if governorate:
        filters["governorate"] = _clean_text(governorate, _("Governorate"), 100)
    if industrial_activity:
        filters["industrial_activity"] = _clean_text(industrial_activity, _("Industrial activity"), 140)

    rows = frappe.get_all(
        "EGID Industrial Asset",
        filters=filters,
        fields=[
            "name", "asset_title", "asset_type", "governorate", "city",
            "industrial_zone", "industrial_activity", "area_sqm", "transaction_type", "description",
            "location_address", "google_maps_url", "apple_maps_url", "latitude", "longitude", "coordinate_source", "coordinate_status",
            "title_ar", "title_en", "description_ar", "description_en",
            "land_area_sqm", "built_area_sqm", "asking_price", "currency",
            "license_status", "license_expiry_date",
            "payment_method", "down_payment_percent", "installment_months",
            "plot_length_m", "plot_width_m", "neighbour_north", "neighbour_south", "neighbour_east", "neighbour_west", "building_height_m", "clear_height_m", "building_structure_type",
            "electrical_capacity_kva", "water_status", "drainage_status", "natural_gas_status",
            "cad_source_crs", "cad_source_units", "cad_target_crs", "cad_calibration_method", "cad_calibration_status",
            "cad_control_points_count", "cad_rms_error_m", "cad_max_residual_m",
            "cad_measured_area_sqm", "cad_perimeter_m", "cad_boundary_review_status",
            "cad_transformed_vertices_json", "cad_map_vertices_json",
            "verification_status", "publication_status", "modified",
        ],
        order_by="modified desc, name desc",
        start=start,
        page_length=page_length,
    )
    sources = {}
    for source in frappe.get_all("EGID Asset Data Source", filters={"parent": ["in", [row.name for row in rows] or [""]], "parenttype": "EGID Industrial Asset"},
                                 fields=["parent", "datum", "source", "checked_on"], order_by="idx asc", limit=0):
        sources.setdefault(source.pop("parent"), []).append(source)
    from egid_core.asset_steps import for_assets
    steps = for_assets(rows)
    for row in rows:
        row["data_sources"] = sources.get(row.name, [])
        row["review_steps"] = steps[row.name]
    # A submitted expiry date is only a claim until an EGID reviewer verifies it.
    # Keep it out of the public catalogue unless the licence review is complete.
    for row in rows:
        if row.get("license_status") not in ("valid", "renewed"):
            row["license_expiry_date"] = None
        if row.get("coordinate_status") != "Verified":
            row["latitude"] = None
            row["longitude"] = None
            row["coordinate_source"] = None
        # Calibration measurements may be shown with their review state, but
        # transformed parcel vertices are public only after BOTH calibration
        # and boundary review have been approved by EGID.
        if (
            row.get("cad_calibration_status") != "Approved"
            or row.get("cad_boundary_review_status") != "Verified"
        ):
            row["cad_transformed_vertices_json"] = None
            row["cad_map_vertices_json"] = None
    return {"items": rows, "start": start, "page_length": page_length}


@frappe.whitelist(methods=["POST"])
def submit_asset(asset_title, asset_type, city, area_sqm=None, transaction_type=None,
                 governorate=None, industrial_zone=None, description=None,
                 location_address=None, google_maps_url=None, title_ar=None,
                 title_en=None, description_ar=None, description_en=None,
                 land_area_sqm=None, built_area_sqm=None, asking_price=None,
                 currency="EGP", license_expiry_date=None, latitude=None, longitude=None, coordinate_source=None,
                 industrial_activity=None):
    """Authenticated client submission. New assets are always unpublished and pending review."""
    from egid_core.security import limit_submissions, require_egid_client
    from egid_core.control_center import require_open
    require_egid_client("industrial_asset_submission")
    require_open("Opportunities")
    limit_submissions("asset")

    asset_title = _clean_text(asset_title, _("Asset title"), MAX_TITLE_LENGTH, required=True)
    city = _clean_text(city, _("City"), MAX_CITY_LENGTH, required=True)
    asset_type = _clean_text(asset_type, _("Asset type"), 64, required=True)
    governorate = _clean_text(governorate, _("Governorate"), 100)
    industrial_zone = _clean_text(industrial_zone, _("Industrial zone"), 160)
    industrial_activity = _clean_text(industrial_activity, _("Industrial activity"), 140)
    description = _clean_text(description, _("Description"))
    location_address = _clean_text(location_address, _("Manual location"), 1000)
    google_maps_url = _clean_text(google_maps_url, _("Google Maps link"), 2048)
    transaction_type = _clean_text(transaction_type, _("Transaction type"), 32)
    title_ar = _clean_text(title_ar, _("Arabic title"), MAX_TITLE_LENGTH)
    title_en = _clean_text(title_en, _("English title"), MAX_TITLE_LENGTH)
    description_ar = _clean_text(description_ar, _("Arabic description"))
    description_en = _clean_text(description_en, _("English description"))
    currency = _clean_text(currency or "EGP", _("Currency"), 3, required=True).upper()
    if currency not in ("EGP", "USD", "EUR"):
        frappe.throw(_("Unsupported currency."))

    asset_type_map = {
        "مصنع": "Factory", "مخزن": "Warehouse", "ورشة": "Workshop",
        "أرض": "Industrial Land", "أرض صناعية": "Industrial Land",
        "مشروع كامل": "Full Project", "فرصة متاحة": "Opportunity",
    }
    transaction_type_map = {"بيع": "Sale", "إيجار": "Lease", "شراكة": "Investment", "حق انتفاع": "Usufruct"}
    asset_type = asset_type_map.get(asset_type, asset_type)
    transaction_type = transaction_type_map.get(transaction_type, transaction_type)
    if asset_type not in ("Industrial Land", "Factory", "Warehouse", "Workshop", "Full Project", "Opportunity"):
        frappe.throw(_("Unsupported industrial asset type."))
    if transaction_type and transaction_type not in ("Sale", "Lease", "Investment", "Usufruct"):
        frappe.throw(_("Unsupported transaction type."))

    try:
        area_value = float(area_sqm) if area_sqm not in (None, "") else None
    except (TypeError, ValueError):
        frappe.throw(_("Area must be a valid number."))
    if area_value is not None and (area_value <= 0 or area_value > 100000000):
        frappe.throw(_("Area must be greater than zero and within the supported range."))

    def optional_non_negative_number(value, label, maximum=1000000000000):
        if value in (None, ""):
            return None
        try:
            number = float(value)
        except (TypeError, ValueError):
            frappe.throw(_("%(field)s must be a valid number.", {"field": label}))
        if number < 0 or number > maximum:
            frappe.throw(_("%(field)s must be non-negative and within the supported range.", {"field": label}))
        return number

    land_area_value = optional_non_negative_number(land_area_sqm, _("Land area"))
    built_area_value = optional_non_negative_number(built_area_sqm, _("Built area"))
    price_value = optional_non_negative_number(asking_price, _("Asking price"))
    if land_area_value == 0:
        frappe.throw(_("Land area must be greater than zero when supplied."))
    _validate_maps_url(google_maps_url)

    def optional_coordinate(value, label, minimum, maximum):
        if value in (None, ""):
            return None
        try:
            number = float(value)
        except (TypeError, ValueError):
            frappe.throw(_("%(field)s must be a valid number.", {"field": label}))
        if not math.isfinite(number) or number < minimum or number > maximum:
            frappe.throw(_("%(field)s is outside the valid geographic range.", {"field": label}))
        return number

    latitude_value = optional_coordinate(latitude, _("Latitude"), -90, 90)
    longitude_value = optional_coordinate(longitude, _("Longitude"), -180, 180)
    if (latitude_value is None) != (longitude_value is None):
        frappe.throw(_("Latitude and longitude must be supplied together."))
    coordinate_source = _clean_text(coordinate_source, _("Coordinate source"), 80)
    allowed_coordinate_sources = (
        "Owner supplied pin", "Google Maps shared location", "EGID field survey",
        "Official GIS reference", "Supporting document",
    )
    if latitude_value is not None and coordinate_source not in allowed_coordinate_sources:
        frappe.throw(_("Choose a supported coordinate source."))
    if latitude_value is None:
        coordinate_source = None

    doc = frappe.get_doc({
        "doctype": "EGID Industrial Asset",
        "asset_title": asset_title,
        "asset_type": asset_type,
        "city": city,
        "area_sqm": area_value,
        "transaction_type": transaction_type,
        "governorate": governorate,
        "industrial_zone": industrial_zone,
        "industrial_activity": industrial_activity,
        "description": description or description_ar or description_en,
        "title_ar": title_ar,
        "title_en": title_en,
        "description_ar": description_ar,
        "description_en": description_en,
        "land_area_sqm": land_area_value,
        "built_area_sqm": built_area_value,
        "asking_price": price_value,
        "currency": currency,
        # Client-supplied licence evidence is never treated as a verified status.
        "license_status": "under_review",
        "license_expiry_date": license_expiry_date or None,
        "location_address": location_address,
        "google_maps_url": google_maps_url,
        "latitude": latitude_value,
        "longitude": longitude_value,
        "coordinate_source": coordinate_source,
        "coordinate_status": "Submitted" if latitude_value is not None else "Not Provided",
        "submitted_by": frappe.session.user,
        "verification_status": "Pending Review",
        "publication_status": "Unpublished",
    })
    # The API performs authentication and input validation; no client can set reviewer/publication fields.
    doc.insert(ignore_permissions=True)
    return {"name": doc.name, "verification_status": doc.verification_status,
            "publication_status": doc.publication_status}


@frappe.whitelist(methods=["POST"])
def review_asset_coordinates(asset, decision, latitude=None, longitude=None, source=None, note=None):
    """Only EGID reviewers may verify or reject coordinate evidence for a property."""
    from egid_core.security import require_verification_officer
    require_verification_officer("industrial_asset_coordinate_review")

    asset = _clean_text(asset, _("Asset"), 140, required=True)
    decision = _clean_text(decision, _("Coordinate decision"), 16, required=True)
    if decision not in ("Verified", "Rejected"):
        frappe.throw(_("Unsupported coordinate review decision."))

    doc = frappe.get_doc("EGID Industrial Asset", asset)
    note = _clean_text(note, _("Coordinate review note"), MAX_TEXT_LENGTH)
    if decision == "Verified":
        latitude_value = doc.latitude if latitude in (None, "") else latitude
        longitude_value = doc.longitude if longitude in (None, "") else longitude
        source_value = doc.coordinate_source if not source else _clean_text(source, _("Coordinate source"), 80)
        try:
            latitude_value = float(latitude_value)
            longitude_value = float(longitude_value)
        except (TypeError, ValueError):
            frappe.throw(_("Both valid coordinates are required before verification."))
        if not (math.isfinite(latitude_value) and math.isfinite(longitude_value) and -90 <= latitude_value <= 90 and -180 <= longitude_value <= 180):
            frappe.throw(_("Coordinates are outside the valid geographic range."))
        allowed_sources = (
            "Owner supplied pin", "Google Maps shared location", "EGID field survey",
            "Official GIS reference", "Supporting document",
        )
        if source_value not in allowed_sources:
            frappe.throw(_("Choose a supported coordinate source."))
        doc.latitude = latitude_value
        doc.longitude = longitude_value
        doc.coordinate_source = source_value
        doc.coordinate_status = "Verified"
    else:
        doc.coordinate_status = "Rejected"

    doc.coordinate_reviewed_by = frappe.session.user
    doc.coordinate_reviewed_on = frappe.utils.now_datetime()
    doc.coordinate_review_note = note
    _save_asset_workflow(doc)
    return {
        "name": doc.name,
        "coordinate_status": doc.coordinate_status,
        "coordinate_reviewed_by": doc.coordinate_reviewed_by,
        "coordinate_reviewed_on": doc.coordinate_reviewed_on,
    }


@frappe.whitelist(methods=["POST"])
def review_asset_license(asset, decision, expiry_date=None, notes=None):
    """Record a human-reviewed licence evidence state; clients cannot self-verify it."""
    from egid_core.security import require_verification_officer
    require_verification_officer("industrial_asset_license_review")
    asset = _clean_text(asset, _("Asset"), 140, required=True)
    decision = _clean_text(decision, _("Licence decision"), 32, required=True)
    notes = _clean_text(notes, _("Internal licence review notes"), MAX_TEXT_LENGTH)
    allowed = ("valid", "renewed", "renewal_required", "expired", "unavailable")
    if decision not in allowed:
        frappe.throw(_("Unsupported industrial licence decision."))

    parsed_expiry = None
    if expiry_date not in (None, ""):
        try:
            parsed_expiry = frappe.utils.getdate(expiry_date)
        except (TypeError, ValueError):
            frappe.throw(_("Licence expiry date is invalid."))

    doc = frappe.get_doc("EGID Industrial Asset", asset)
    doc.license_status = decision
    doc.license_expiry_date = parsed_expiry
    if notes:
        existing = (doc.internal_notes or "").strip()
        doc.internal_notes = (existing + "\n" if existing else "") + "Licence review: " + notes
    _save_asset_workflow(doc)
    doc.add_comment("Edit", _("EGID licence evidence reviewed as {0} by {1}.").format(
        decision, frappe.session.user))
    return {"name": doc.name, "license_status": doc.license_status,
            "license_expiry_date": doc.license_expiry_date}


@frappe.whitelist(methods=["POST"])
def submit_inquiry(asset, subject, contact_name, contact_phone, contact_email=None, message=None,
                   contact_data_consent=0, inquiry_kind="Inquiry", preferred_date=None,
                   preferred_contact_window="Flexible"):
    from egid_core.security import limit_submissions, require_egid_client
    from egid_core.control_center import inquiry_sections, require_open
    require_egid_client("industrial_asset_inquiry_submission")
    require_open(*inquiry_sections(inquiry_kind))
    limit_submissions("inquiry")
    if str(contact_data_consent).lower() not in ("1", "true", "yes"):
        frappe.throw(_("Consent to store contact details is required before submitting an inquiry."))
    from egid_core.privacy import build_contact_data_consent_snapshot
    consent_snapshot = build_contact_data_consent_snapshot()

    asset = _clean_text(asset, _("Asset"), 140, required=True)
    subject = _clean_text(subject, _("Subject"), 180, required=True)
    contact_name = _clean_text(contact_name, _("Contact name"), MAX_CONTACT_LENGTH, required=True)
    contact_phone = _clean_text(contact_phone, _("Contact phone"), 40, required=True)
    contact_email = _clean_text(contact_email, _("Contact email"), 254)
    message = _clean_text(message, _("Message"), MAX_TEXT_LENGTH)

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
        # The DocType accepts only its own listed kinds and contact windows.
        "inquiry_kind": _clean_text(inquiry_kind, _("Inquiry Kind"), 20, required=True),
        "preferred_date": _clean_text(preferred_date, _("Preferred Date"), 10),
        "preferred_contact_window": _clean_text(preferred_contact_window, _("Preferred Contact Window"), 20) or "Flexible",
        "requested_by": frappe.session.user,
        **consent_snapshot,
    })
    # This authenticated endpoint enforces its own ownership, validation and published-asset checks.
    # Keep the customer web flow independent from Desk role grants.
    doc.insert(ignore_permissions=True)
    return {"name": doc.name, "status": doc.status}


@frappe.whitelist(methods=["POST"])
def review_asset(asset, decision, notes=None):
    """Record a verification decision; publication remains a separate privileged action."""
    from egid_core.security import require_verification_officer
    require_verification_officer("industrial_asset_verification")
    asset = _clean_text(asset, _("Asset"), 140, required=True)
    decision = _clean_text(decision, _("Decision"), 24, required=True)
    notes = _clean_text(notes, _("Internal notes"), MAX_TEXT_LENGTH)
    if decision not in ("Verified", "Rejected"):
        frappe.throw(_("Decision must be Verified or Rejected."))
    if decision == "Rejected" and not notes:
        frappe.throw(_("A reason is required."))

    doc = frappe.get_doc("EGID Industrial Asset", asset)
    if doc.publication_status == "Published":
        frappe.throw(_("Pause publication before changing a published asset review."))
    doc.verification_status = decision
    doc.reviewed_by = frappe.session.user
    doc.reviewed_on = frappe.utils.now_datetime()
    if notes:
        doc.internal_notes = notes
    _save_asset_workflow(doc)
    doc.add_comment("Edit", _("EGID verification decision: {0} by {1}.").format(
        decision, frappe.session.user))
    return {"name": doc.name, "verification_status": doc.verification_status}



def _require_asset_review_access(action):
    from egid_core.security import require_system_manager, require_verification_officer

    roles = set(frappe.get_roles(frappe.session.user))
    if "EGID Verification Officer" in roles:
        return require_verification_officer(action)
    if "System Manager" in roles:
        return require_system_manager(action)
    frappe.throw(_("You are not authorized to perform this EGID review action."), frappe.PermissionError)


def _require_brokerage_access(action):
    from egid_core.security import require_brokerage_operator, require_system_manager

    roles = set(frappe.get_roles(frappe.session.user))
    if "EGID Brokerage Officer" in roles:
        return require_brokerage_operator(action)
    if "System Manager" in roles:
        return require_system_manager(action)
    frappe.throw(_("You are not authorized to perform this EGID brokerage action."), frappe.PermissionError)


@frappe.whitelist(methods=["GET"])
def list_review_queue(start=0, page_length=20, verification_status="Pending Review"):
    """Reviewer-only queue. Internal notes are deliberately excluded from list projection."""
    _require_asset_review_access("asset_review_queue_read")
    start = max(cint(start), 0)
    page_length = min(max(cint(page_length), 1), 50)
    allowed = ("Pending Review", "Verified", "Rejected")
    if verification_status not in allowed:
        frappe.throw(_("Unsupported verification status."))
    rows = frappe.get_all(
        "EGID Industrial Asset",
        filters={"verification_status": verification_status, "publication_status": "Unpublished"},
        fields=["name", "asset_title", "asset_type", "governorate", "city",
                "industrial_zone", "industrial_activity", "industrial_activity.title_ar as activity_ar", "industrial_activity.title_en as activity_en",
                "location_address", "area_sqm", "transaction_type", "submitted_by", "license_status", "license_expiry_date",
                "asset_reference_code", "title_ar", "block_number", "plot_number", "land_area_sqm", "built_area_sqm", "asking_price", "currency", "payment_method",
                "plot_length_m", "plot_width_m", "neighbour_north", "neighbour_south", "neighbour_east", "neighbour_west", "building_structure_type",
                "electrical_capacity_kva", "electrical_connection_status", "water_status", "drainage_status", "natural_gas_status", "telecom_status",
                "fire_safety_status", "ownership_status", "building_permit_status",
                "latitude", "longitude", "coordinate_source", "coordinate_status", "google_maps_url", "apple_maps_url",
                "cad_source_vertices_json", "cad_source_crs", "cad_source_units", "cad_target_crs",
                "cad_control_points_json", "cad_control_residuals_json", "cad_affine_parameters_json",
                "cad_transformed_vertices_json", "cad_map_vertices_json",
                "cad_calibration_status", "cad_calibration_method", "cad_control_points_count",
                "cad_rms_error_m", "cad_max_residual_m", "cad_measured_area_sqm",
                "cad_perimeter_m", "cad_boundary_review_status",
                "verification_status", "publication_status", "creation", "modified"],
        order_by="creation asc",
        start=start,
        page_length=page_length,
    )
    return {"items": rows, "start": start, "page_length": page_length,
            "verification_status": verification_status}


@frappe.whitelist(methods=["GET"])
def list_inquiries(start=0, page_length=20, status=None):
    """Brokerage/manager-only inquiry queue; clients cannot enumerate other customers' inquiries."""
    _require_brokerage_access("asset_inquiry_queue_read")
    start = max(cint(start), 0)
    page_length = min(max(cint(page_length), 1), 50)
    filters = {}
    if status:
        status = _clean_text(status, _("Inquiry status"), 32, required=True)
        if status not in ("New", "Under Review", "Contacted", "Closed"):
            frappe.throw(_("Unsupported inquiry status."))
        filters["status"] = status
    rows = frappe.get_all(
        "EGID Asset Inquiry",
        filters=filters,
        fields=["name", "asset", "subject", "inquiry_kind", "preferred_date", "preferred_contact_window",
                "contact_name", "contact_phone", "contact_email", "status", "requested_by", "assigned_to", "creation", "modified"],
        order_by="creation desc",
        start=start,
        page_length=page_length,
    )
    return {"items": rows, "start": start, "page_length": page_length}


@frappe.whitelist(methods=["POST"])
def update_inquiry(inquiry, status=None, assigned_to=None):
    """Update inquiry workflow only for authorized EGID brokerage staff."""
    _require_brokerage_access("asset_inquiry_update")
    inquiry = _clean_text(inquiry, _("Inquiry"), 140, required=True)
    doc = frappe.get_doc("EGID Asset Inquiry", inquiry)
    changes = []
    if status is not None:
        status = _clean_text(status, _("Inquiry status"), 32, required=True)
        if status not in ("New", "Under Review", "Contacted", "Closed"):
            frappe.throw(_("Unsupported inquiry status."))
        if status != doc.status:
            changes.append("status: %s → %s" % (doc.status, status))
            doc.status = status
    if assigned_to is not None:
        assigned_to = _clean_text(assigned_to, _("Assigned user"), 140)
        if assigned_to and not frappe.db.get_value("User", assigned_to, "enabled"):
            frappe.throw(_("The assigned user does not exist or is disabled."))
        if assigned_to:
            assignee_roles = set(frappe.get_roles(assigned_to))
            if not assignee_roles.intersection({"System Manager", "EGID Brokerage Officer"}):
                frappe.throw(_("Inquiries can only be assigned to enabled EGID brokerage staff."))
        if assigned_to != doc.assigned_to:
            changes.append("assignment changed")
            doc.assigned_to = assigned_to
    if not changes:
        return {"name": doc.name, "status": doc.status, "assigned_to": doc.assigned_to,
                "changed": False}
    _save_inquiry_workflow(doc)
    doc.add_comment("Edit", _("EGID inquiry workflow updated by {0}: {1}").format(
        frappe.session.user, ", ".join(changes)))
    return {"name": doc.name, "status": doc.status, "assigned_to": doc.assigned_to,
            "changed": True}


@frappe.whitelist(methods=["POST"])
def publish_asset(asset):
    """Publish only a verified asset after a separate reviewer decision."""
    from egid_core.security import require_verification_officer
    require_verification_officer("industrial_asset_publication")
    asset = _clean_text(asset, _("Asset"), 140, required=True)

    doc = frappe.get_doc("EGID Industrial Asset", asset)
    if doc.verification_status != "Verified" or not doc.reviewed_by:
        frappe.throw(_("Only reviewed and verified assets can be published."))
    if doc.publication_status == "Published":
        return {"name": doc.name, "publication_status": "Published", "changed": False}
    from egid_core.asset_steps import approval_status
    if approval_status(doc) != "Approved":
        frappe.throw(_("The owner must approve the 14 steps of this asset before it is published."))
    doc.publication_status = "Published"
    doc.published_on = frappe.utils.now_datetime()
    _save_asset_workflow(doc)
    doc.add_comment("Edit", _("EGID asset published by {0}.").format(frappe.session.user))
    return {"name": doc.name, "publication_status": doc.publication_status, "changed": True}


@frappe.whitelist(methods=["POST"])
def pause_asset_publication(asset, reason=None):
    """Pause a published asset without deleting its verification or publication history."""
    from egid_core.security import require_verification_officer
    require_verification_officer("industrial_asset_publication_pause")
    asset = _clean_text(asset, _("Asset"), 140, required=True)
    reason = _clean_text(reason, _("Pause reason"), 1000)
    doc = frappe.get_doc("EGID Industrial Asset", asset)
    if doc.publication_status != "Published":
        return {"name": doc.name, "publication_status": doc.publication_status, "changed": False}
    doc.publication_status = "Unpublished"
    _save_asset_workflow(doc)
    detail = _("EGID publication paused by {0}.").format(frappe.session.user)
    if reason:
        detail = "{0} {1}".format(detail, reason)
    doc.add_comment("Edit", detail)
    return {"name": doc.name, "publication_status": doc.publication_status, "changed": True}



def ensure_plot18_reference_draft():
    """Idempotently create AST-18 as an internal, unpublished and unverified draft."""
    reference_code = "AST-18"
    existing = frappe.db.get_value(
        "EGID Industrial Asset",
        {"asset_reference_code": reference_code},
        "name",
    )
    if existing:
        doc = frappe.get_doc("EGID Industrial Asset", existing)
        # Backfill only empty reference fields. Preserve all reviewer-entered values,
        # verification decisions, publication state and any previously corrected data.
        reference_defaults = {
            "google_maps_url": "https://maps.app.goo.gl/dtAsXnwoXrsTe8m46?g_st=ic",
            "apple_maps_url": "https://maps.apple.com/?ll=30.2045514,31.7491324&q=AST-18%20reference%20pin",
            "latitude": 30.2045514,
            "longitude": 31.7491324,
            "coordinate_source": "Google Maps shared location",
            "coordinate_review_note": (
                "Google reference pin resolved to 30.2045514, 31.7491324. "
                "This is not a surveyed parcel centroid or approved boundary."
            ),
            "cad_source_vertices_json": json.dumps([
                {"id": "P1", "x": 8007.104, "y": 3081.595},
                {"id": "P2", "x": 8041.712, "y": 3033.151},
                {"id": "P3", "x": 8071.001, "y": 3054.801},
                {"id": "P4", "x": 8036.296, "y": 3103.808},
            ]),
            "cad_source_units": "Unknown",
            "cad_calibration_status": "Evidence Required",
            "cad_boundary_review_status": "Not Submitted",
        }
        backfilled = []
        for fieldname, value in reference_defaults.items():
            if not doc.get(fieldname):
                doc.set(fieldname, value)
                backfilled.append(fieldname)
        if (
            doc.latitude is not None
            and doc.longitude is not None
            and doc.coordinate_status in (None, "", "Not Provided")
        ):
            doc.coordinate_status = "Submitted"
            backfilled.append("coordinate_status")
        if backfilled:
            with preserve_workflow_flags("egid_asset_seed_action"):
                _save_asset_workflow(doc)

        return {
            "name": doc.name,
            "created": False,
            "backfilled_fields": backfilled,
            "coordinate_status": doc.coordinate_status,
            "latitude": doc.latitude,
            "longitude": doc.longitude,
            "verification_status": doc.verification_status,
            "publication_status": doc.publication_status,
        }

    doc = frappe.get_doc({
        "doctype": "EGID Industrial Asset",
        "asset_reference_code": reference_code,
        "asset_title": "قطعة أرض صناعية رقم 18 — شرق الروبيكي (مطورين)",
        "title_ar": "قطعة أرض صناعية رقم 18 — شرق الروبيكي (مطورين)",
        "title_en": "Plot 18 — East Al-Robiki (Developers)",
        "asset_type": "Industrial Land",
        "governorate": "Al-Sharqia",
        "city": "10th of Ramadan",
        "industrial_zone": "East Al-Robiki (Developers)",
        "area_sqm": 2180.95,
        "land_area_sqm": 2180.95,
        "currency": "EGP",
        "description": (
            "Internal reference draft for AST-18. Sector recorded in the frozen reference: "
            "Food Industries. Google Maps pin is a location reference only; parcel corners "
            "and cadastral boundary remain unverified."
        ),
        "description_ar": (
            "مسودة داخلية للقطعة 18 بشرق الروبيكي (مطورين). النشاط المسجل في المرجع: "
            "الصناعات الغذائية. دبوس Google لتحديد الموقع التقريبي فقط، ولا يمثل حدوداً "
            "مساحية أو سند ملكية."
        ),
        "description_en": (
            "Internal reference draft for Plot 18, East Al-Robiki (Developers). "
            "The recorded sector is Food Industries. The Google pin is a location reference "
            "only and does not represent a verified cadastral boundary or proof of title."
        ),
        "location_address": "East Al-Robiki (Developers), 10th of Ramadan, Al-Sharqia, Egypt",
        "google_maps_url": "https://maps.app.goo.gl/dtAsXnwoXrsTe8m46?g_st=ic",
        "apple_maps_url": "https://maps.apple.com/?ll=30.2045514,31.7491324&q=AST-18%20reference%20pin",
        "latitude": 30.2045514,
        "longitude": 31.7491324,
        "coordinate_source": "Google Maps shared location",
        "cad_source_vertices_json": json.dumps([
            {"id": "P1", "x": 8007.104, "y": 3081.595},
            {"id": "P2", "x": 8041.712, "y": 3033.151},
            {"id": "P3", "x": 8071.001, "y": 3054.801},
            {"id": "P4", "x": 8036.296, "y": 3103.808},
        ]),
        "cad_source_units": "Unknown",
        "cad_calibration_status": "Evidence Required",
        "cad_boundary_review_status": "Not Submitted",
        "coordinate_status": "Submitted",
        "coordinate_review_note": (
            "Google reference pin resolved to 30.2045514, 31.7491324. "
            "This is not a surveyed parcel centroid or approved boundary."
        ),
        "verification_status": "Pending Review",
        "publication_status": "Unpublished",
        "license_status": "under_review",
        "internal_notes": (
            "Controlled import from the frozen v29/v30 reference audit. Recorded area: 2,180.95 m²; "
            "buildable ratio: 65%; recorded power: 300 kVA; sector: Food Industries. "
            "Legacy v29 NUCA converter anchor: E=379615, N=3342180 mapped to "
            "30.2045494,31.7491197 using linear divisors 96100 and 110850. This is a "
            "single approximate anchor/converter, not a documented CRS or a survey control "
            "network; do not use it as a calibration by itself. Google pin: "
            "30.2045514,31.7491324 (reference only). v30 candidate pin: "
            "30.2045494,31.7491197 (~1.24 m from Google). v19 candidate pin: "
            "30.2045033,31.7492350 (~11.22 m from Google). Candidate local CAD vertices "
            "assuming metres and perimeter order: P1 8007.104,3081.595; "
            "P2 8041.712,3033.151; P3 8071.001,3054.801; P4 8036.296,3103.808. "
            "Their CRS, datum, units, axis order and control-point relationship are unknown. "
            "Shoelace area is approximately 2,184.83 m² only under the metre/perimeter-order "
            "assumption; the corresponding perimeter is approximately 192.69 drawing units. "
            "Neither value is an approved measurement until units and CRS are confirmed. "
            "Do not transform these vertices or publish a polygon until authoritative "
            "DWG/DXF/survey CRS metadata and qualified review are supplied. "
            "All source attributes remain unverified."
        ),
    })
    with preserve_workflow_flags("egid_asset_seed_action"):
        doc.insert(ignore_permissions=True)

    return {
        "name": doc.name,
        "created": True,
        "coordinate_status": doc.coordinate_status,
        "verification_status": doc.verification_status,
        "publication_status": doc.publication_status,
    }


@frappe.whitelist(methods=["POST"])
def create_plot18_reference_draft():
    """Reviewer-only API wrapper for the controlled AST-18 reference draft."""
    from egid_core.security import require_verification_officer
    require_verification_officer("industrial_asset_reference_draft")
    return ensure_plot18_reference_draft()


@frappe.whitelist(methods=["POST"])
def review_asset_cad_boundary(asset_name, decision, note=None):
    """Record a human EGID decision on a previously calculated CAD boundary."""
    from egid_core.security import require_verification_officer
    require_verification_officer("industrial_asset_cad_boundary_review")
    asset_name = _clean_text(asset_name, _("Asset"), 140, required=True)
    decision = _clean_text(decision, _("CAD boundary decision"), 16, required=True)
    note = _clean_text(note, _("CAD review note"), MAX_TEXT_LENGTH, required=True)
    if decision not in ("Approved", "Rejected"):
        frappe.throw(_("CAD boundary decision must be Approved or Rejected."))
    doc = frappe.get_doc("EGID Industrial Asset", asset_name)
    if doc.cad_calibration_status != "Calculated - Pending Review":
        frappe.throw(_("Only a calculated CAD calibration awaiting review can be decided."))
    if doc.cad_calculated_by == frappe.session.user:
        frappe.throw(_("The person who calculated this boundary cannot decide it. Another verification officer must review it."), frappe.PermissionError)
    if doc.cad_source_units not in ("Meters", "Millimeters", "Feet") or not doc.cad_source_crs or not doc.cad_target_crs:
        frappe.throw(_("Explicit CAD units and source/target CRS definitions are required before boundary review."))
    if cint(doc.cad_control_points_count) < 4:
        frappe.throw(_("At least four survey control points are required before boundary review."))
    try:
        control_points = json.loads(doc.cad_control_points_json or "[]")
        residuals = json.loads(doc.cad_control_residuals_json or "[]")
        transformed_vertices = json.loads(doc.cad_transformed_vertices_json or "[]")
        map_vertices = json.loads(doc.cad_map_vertices_json or "[]")
        rms_error = float(doc.cad_rms_error_m)
        max_residual = float(doc.cad_max_residual_m)
        if (not isinstance(control_points, list) or len(control_points) < 4
                or not isinstance(residuals, list) or len(residuals) != len(control_points)
                or not isinstance(transformed_vertices, list) or len(transformed_vertices) < 3
                or not isinstance(map_vertices, list) or len(map_vertices) < 3
                or not math.isfinite(rms_error) or rms_error < 0
                or not math.isfinite(max_residual) or max_residual < 0
                or any(not math.isfinite(float(value)) or float(value) < 0 for value in residuals)):
            raise ValueError("Incomplete or invalid calibration evidence")
    except (TypeError, ValueError, json.JSONDecodeError):
        frappe.throw(_("Complete finite calibration, residual and transformed-boundary evidence is required."))
    doc.cad_calibration_status = decision
    doc.cad_boundary_review_status = "Verified" if decision == "Approved" else "Rejected"
    if note:
        existing = (doc.internal_notes or "").strip()
        doc.internal_notes = (existing + "\\n" if existing else "") + "CAD boundary review: " + note
    _save_asset_workflow(doc)
    doc.add_comment("Edit", _("CAD boundary {0} by {1}.").format(decision, frappe.session.user))
    return {"asset": doc.name, "calibration_status": doc.cad_calibration_status,
            "boundary_status": doc.cad_boundary_review_status}


@frappe.whitelist(methods=["POST"])
def calculate_asset_cad_calibration(asset_name, source_crs, target_crs,
                                    source_units, control_points_json,
                                    vertices_json):
    """Fit a reviewer-controlled CAD affine transform and store it pending survey review."""
    from egid_core.api.v1.cad import calibrate_affine, transform_polygon

    from egid_core.security import require_verification_officer
    require_verification_officer("industrial_asset_cad_calibration")
    if source_units not in ("Meters", "Millimeters", "Feet"):
        frappe.throw(_("Confirm the CAD drawing units before calibration."))
    source_crs = _clean_text(source_crs, _("Source CRS"), 120, required=True)
    target_crs = _clean_text(target_crs, _("Target projected CRS"), 120, required=True)
    try:
        from pyproj import CRS, Transformer
        target_definition = CRS.from_user_input(target_crs)
        if not target_definition.is_projected:
            frappe.throw(_("Target CRS must be a projected coordinate reference system."))
        if not target_definition.axis_info or any(
            abs(float(axis.unit_conversion_factor or 0) - 1.0) > 1e-9
            for axis in target_definition.axis_info[:2]
        ):
            frappe.throw(_("Target CRS axes must use metres."))
        to_wgs84 = Transformer.from_crs(target_definition, CRS.from_epsg(4326), always_xy=True)
        raw_controls = json.loads(control_points_json)
        raw_vertices = json.loads(vertices_json)
        if not isinstance(raw_controls, list) or len(raw_controls) < 4:
            frappe.throw(_("At least 4 well-distributed survey control points are required for a redundant calibration check."))
        controls = [dict(point) for point in raw_controls]
        vertices = [dict(point) for point in raw_vertices]
        if source_units == "Millimeters":
            scale = 0.001
        elif source_units == "Feet":
            scale = 0.3048
        else:
            scale = 1.0
        if scale != 1.0:
            for point in controls:
                point["source_x"] = float(point["source_x"]) * scale
                point["source_y"] = float(point["source_y"]) * scale
            for point in vertices:
                point["x"] = float(point["x"]) * scale
                point["y"] = float(point["y"]) * scale
        calibration = calibrate_affine(controls)
        measured = transform_polygon(vertices, calibration["parameters"])
        map_vertices = []
        for point in measured["vertices"]:
            longitude, latitude = to_wgs84.transform(point["x"], point["y"])
            if not (math.isfinite(latitude) and math.isfinite(longitude)
                    and -90 <= latitude <= 90 and -180 <= longitude <= 180):
                raise ValueError("Transformed parcel vertex is outside valid WGS84 bounds")
            map_vertices.append({"latitude": latitude, "longitude": longitude})
    except Exception as exc:
        frappe.throw(_("CAD calibration failed: {0}").format(str(exc)))

    doc = frappe.get_doc("EGID Industrial Asset", asset_name)
    doc.check_permission("write")
    doc.cad_source_crs = source_crs
    doc.cad_target_crs = target_crs
    doc.cad_source_units = source_units
    doc.cad_calibration_method = calibration["method"]
    doc.cad_control_points_json = json.dumps(raw_controls, ensure_ascii=False)
    doc.cad_affine_parameters_json = json.dumps(calibration["parameters"])
    doc.cad_calibration_status = "Calculated - Pending Review"
    doc.cad_control_points_count = calibration["control_points_count"]
    doc.cad_rms_error_m = calibration["rms_error_m"]
    doc.cad_control_residuals_json = json.dumps(calibration["residuals_m"])
    doc.cad_max_residual_m = calibration["max_residual_m"]
    doc.cad_measured_area_sqm = measured["area_sqm"]
    doc.cad_perimeter_m = measured["perimeter_m"]
    doc.cad_transformed_vertices_json = json.dumps(measured["vertices"])
    doc.cad_map_vertices_json = json.dumps(map_vertices)
    doc.cad_boundary_review_status = "Pending Survey Review"
    doc.cad_calculated_by = frappe.session.user
    _save_asset_workflow(doc)
    return {
        "asset": doc.name,
        "calibration_status": doc.cad_calibration_status,
        "control_points_count": calibration["control_points_count"],
        "rms_error_m": calibration["rms_error_m"],
        "max_residual_m": calibration["max_residual_m"],
        "area_sqm": measured["area_sqm"],
        "perimeter_m": measured["perimeter_m"],
        "boundary_status": doc.cad_boundary_review_status,
        "target_crs": target_crs,
        "target_units": "metres",
        "map_vertices_count": len(map_vertices),
        "note": "Projected coordinates only. This calculation does not approve or publish the parcel boundary.",
    }
