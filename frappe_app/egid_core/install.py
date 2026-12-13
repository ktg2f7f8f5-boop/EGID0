import frappe


EGID_ROLES = {
    "EGID Client": False,
    "EGID Verification Officer": True,
    "EGID Brokerage Officer": True,
    "EGID Finance Officer": True,
    "EGID Project Manager": True,
    "EGID Consultant": True,
    "EGID Expert": False,
    "EGID Read Only Auditor": True,
    "EGID AI Operations Manager": True,
    "EGID AI Agent Supervisor": True,
}


def ensure_roles():
    """Idempotently provision EGID roles and enforce their intended Desk access."""
    for role_name, desk_access in EGID_ROLES.items():
        if not frappe.db.exists("Role", role_name):
            frappe.get_doc({
                "doctype": "Role",
                "role_name": role_name,
                "desk_access": desk_access,
            }).insert(ignore_permissions=True)
        else:
            frappe.db.set_value("Role", role_name, "desk_access", desk_access, update_modified=False)


def before_install():
    ensure_roles()


def after_install():
    ensure_roles()


def after_migrate():
    """Restore EGID roles and synchronize the native customer portal menu."""
    ensure_roles()
    ensure_plot18_reference_draft()
    if frappe.db.exists("DocType", "Portal Settings"):
        frappe.get_single("Portal Settings").sync_menu()


def ensure_plot18_reference_draft():
    """Create AST-18 once as an internal, unpublished reference draft.

    The Google pin is recorded as submitted evidence only. Candidate CAD
    vertices remain local coordinates with an unknown CRS and are never
    transformed or published by this seed.
    """
    if not frappe.db.exists("DocType", "EGID Industrial Asset"):
        return None

    filters = {"asset_reference_code": "AST-18"}
    existing = frappe.db.exists("EGID Industrial Asset", filters)
    if existing:
        return existing

    doc = frappe.get_doc({
        "doctype": "EGID Industrial Asset",
        "asset_title": "قطعة أرض صناعية رقم 18 — شرق الروبيكي",
        "asset_type": "Industrial Land",
        "governorate": "الشرقية",
        "city": "العاشر من رمضان",
        "industrial_zone": "شرق الروبيكي (مطورين)",
        "area_sqm": 2180.95,
        "land_area_sqm": 2180.95,
        "title_ar": "قطعة أرض صناعية رقم 18 — شرق الروبيكي",
        "title_en": "Industrial Plot 18 — East Al-Robiki",
        "description_ar": "سجل مرجعي داخلي قيد مراجعة الموقع والحدود المساحية. لا يمثل اعتماداً قانونياً أو إعلاناً تجارياً.",
        "description_en": "Internal reference draft pending location and cadastral boundary review. Not a legal certification or public listing.",
        "location_address": "10th of Ramadan City 1, Al-Sharqia, Egypt — Google coordinate pin; parcel corners are not verified.",
        "google_maps_url": "https://maps.app.goo.gl/H2cSUKrJHyFkRFi46?g_st=ic",
        "latitude": 30.2045514,
        "longitude": 31.7491324,
        "coordinate_source": "Google Maps shared location",
        "coordinate_status": "Submitted",
        "coordinate_reference_note": (
            "Resolved Google pin: 30.2045514, 31.7491324; Plus Code 6P3X+RMC. "
            "Google displays a coordinate-only pin, not a named plot. "
            "Reference v30 pin 30.2045494, 31.7491197 is about 1.24 m away; "
            "older v19 pin 30.2045033, 31.7492350 is about 11.22 m away. "
            "Keep all as provenance evidence; Google pin is the current reference candidate."
        ),
        "google_plus_code": "6P3X+RMC",
        "apple_maps_url": "https://maps.apple.com/?ll=30.2045514,31.7491324&q=AST-18%20reference%20pin",
        "boundary_review_status": "Pending CRS Confirmation",
        "coordinate_reference_system": "UNKNOWN — do not transform local CAD vertices until source CRS, datum, units and control are confirmed.",
        "boundary_vertices_local": (
            '[{"point":"P1","easting":8007.104,"northing":3081.595},'
            '{"point":"P2","easting":8041.712,"northing":3033.151},'
            '{"point":"P3","easting":8071.001,"northing":3054.801},'
            '{"point":"P4","easting":8036.296,"northing":3103.808}]'
        ),
        "boundary_area_calculated_sqm": 2184.83,
        "boundary_area_reference_sqm": 2180.95,
        "boundary_provenance_note": (
            "Four candidate vertices transcribed from earlier AutoCAD reference material. "
            "Assuming metres and perimeter order P1-P2-P3-P4, shoelace area is about 2184.83 m2. "
            "This arithmetic consistency check does not establish CRS, units, vertex order, survey accuracy or title boundary. "
            "No polygon geometry is created. Qualified survey/CRS review is required."
        ),
        "license_status": "under_review",
        "verification_status": "Pending Review",
        "publication_status": "Unpublished",
        "internal_notes": (
            "EGID internal seed from verified Google short-link resolution and frozen v29/v30 reference review. "
            "Do not publish, mark coordinates Verified, or treat candidate CAD vertices as legal parcel boundaries "
            "until an authorized reviewer approves the source survey and CRS."
        ),
        "asset_reference_code": "AST-18",
    })
    doc.insert(ignore_permissions=True)
    return doc.name
