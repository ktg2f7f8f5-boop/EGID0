import frappe


def verify_installation():
    """Small post-test smoke check for the disposable Frappe v16 site."""
    expected = (
        "EGID Industrial Asset", "EGID Asset Inquiry",
        "EGID Brokerage Case", "EGID Brokerage Mandate", "EGID Brokerage Viewing",
        "EGID Brokerage Offer", "EGID Brokerage Deal",
        "EGID Brokerage Commission", "EGID Brokerage Payment Receipt",
    )
    missing = [name for name in expected if not frappe.db.exists("DocType", name)]
    if missing:
        raise RuntimeError("Missing EGID DocTypes: " + ", ".join(missing))

    # The CAD reviewer desk must be installed with its restricted role gate.
    if not frappe.db.exists("Page", "egid-asset-review"):
        raise RuntimeError("Missing restricted EGID Asset & CAD Review Desk page")
    page = frappe.get_doc("Page", "egid-asset-review")
    page_roles = {row.role for row in page.roles}
    if not {"System Manager", "EGID Verification Officer"}.issubset(page_roles):
        raise RuntimeError("EGID Asset & CAD Review page is missing its reviewer role gate")
    if not frappe.db.exists("Role", "EGID Verification Officer"):
        raise RuntimeError("Missing EGID Verification Officer role")

    # AST-18 must exist as an internal reference only, never pre-verified or published.
    ast18 = frappe.db.get_value(
        "EGID Industrial Asset",
        {"asset_reference_code": "AST-18"},
        ["name", "verification_status", "publication_status", "cad_source_units",
         "cad_calibration_status", "cad_boundary_review_status"],
        as_dict=True,
    )
    if not ast18:
        raise RuntimeError("Missing controlled AST-18 reference draft")
    if ast18.verification_status != "Pending Review" or ast18.publication_status != "Unpublished":
        raise RuntimeError("AST-18 must remain pending review and unpublished")
    if ast18.cad_source_units != "Unknown" or ast18.cad_calibration_status == "Approved":
        raise RuntimeError("AST-18 must not be calibrated or approved without survey evidence")
    if ast18.cad_boundary_review_status == "Verified":
        raise RuntimeError("AST-18 boundary must remain unverified until human survey review")

    required_cad_fields = (
        "cad_source_vertices_json", "cad_source_crs", "cad_source_units",
        "cad_target_crs", "cad_control_points_json", "cad_control_residuals_json",
        "cad_affine_parameters_json", "cad_transformed_vertices_json",
        "cad_map_vertices_json", "cad_calibration_status", "cad_boundary_review_status",
    )
    meta = frappe.get_meta("EGID Industrial Asset")
    missing_cad_fields = [field for field in required_cad_fields if not meta.has_field(field)]
    if missing_cad_fields:
        raise RuntimeError("Missing CAD evidence fields: " + ", ".join(missing_cad_fields))

    from egid_core.api.v1.health import get_health
    health = get_health()
    if health.get("status") != "available" or health.get("database") != "available":
        raise RuntimeError("EGID health endpoint did not report an available database")

    return {
        "status": "passed",
        "frappe_version": frappe.__version__,
        "doctypes": list(expected),
        "review_page": "egid-asset-review",
        "ast18": {
            "name": ast18.name,
            "verification_status": ast18.verification_status,
            "publication_status": ast18.publication_status,
            "cad_source_units": ast18.cad_source_units,
            "cad_calibration_status": ast18.cad_calibration_status,
            "cad_boundary_review_status": ast18.cad_boundary_review_status,
        },
        "database": health["database"],
    }
