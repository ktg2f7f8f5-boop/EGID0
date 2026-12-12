from urllib.parse import urlparse

import frappe
from frappe.model.document import Document


ALLOWED_MAP_HOSTS = {
    "google.com",
    "www.google.com",
    "maps.google.com",
    "maps.app.goo.gl",
    "goo.gl",
}


def validate_google_maps_url(value):
    if not value:
        return
    try:
        parsed = urlparse(value.strip())
        port = parsed.port
    except ValueError:
        frappe.throw("Enter a valid HTTPS Google Maps share link.")
    host = (parsed.hostname or "").lower()
    is_google_maps = (
        host in ALLOWED_MAP_HOSTS
        and parsed.scheme == "https"
        and port in (None, 443)
        and not parsed.username
        and not parsed.password
        and (
            host != "google.com" and host != "www.google.com"
            or parsed.path.startswith("/maps")
        )
    )
    if not is_google_maps:
        frappe.throw("Enter a valid HTTPS Google Maps share link.")


class EGIDIndustrialAsset(Document):
    def validate(self):
        if self.area_sqm is not None and self.area_sqm <= 0:
            frappe.throw("Area must be greater than zero.")

        for fieldname in ("land_area_sqm", "built_area_sqm", "asking_price"):
            value = self.get(fieldname)
            if value is not None and value < 0:
                frappe.throw("%s must be non-negative." % fieldname.replace("_", " ").title())
        if self.land_area_sqm is not None and self.land_area_sqm == 0:
            frappe.throw("Land area must be greater than zero when supplied.")

        if self.currency and self.currency not in ("EGP", "USD", "EUR"):
            frappe.throw("Unsupported currency.")
        if self.license_status and self.license_status not in (
            "under_review", "valid", "renewed", "renewal_required", "expired", "unavailable"
        ):
            frappe.throw("Unsupported industrial licence status.")

        validate_google_maps_url(self.google_maps_url)

        workflow_fields = (
            "submitted_by", "verification_status", "reviewed_by", "reviewed_on",
            "publication_status", "published_on", "license_status", "license_expiry_date",
        )
        if self.is_new():
            self.submitted_by = frappe.session.user
            if self.verification_status in ("Verified", "Rejected"):
                frappe.throw("New assets must pass the EGID review workflow.")
            if self.publication_status == "Published" or self.reviewed_by or self.reviewed_on or self.published_on:
                frappe.throw("New assets cannot be pre-reviewed or pre-published.")
        else:
            previous = self.get_doc_before_save()
            if previous and not getattr(frappe.flags, "egid_asset_workflow_action", False):
                changed = [field for field in workflow_fields if self.get(field) != previous.get(field)]
                if changed:
                    frappe.throw(
                        "Verification and publication fields can only be changed through EGID workflow actions."
                    )

        if self.publication_status == "Published":
            if self.verification_status != "Verified":
                frappe.throw("Only verified industrial assets can be published.")
            if not self.reviewed_by:
                frappe.throw("A reviewer is required before publication.")
