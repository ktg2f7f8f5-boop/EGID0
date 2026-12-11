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
    parsed = urlparse(value.strip())
    host = (parsed.hostname or "").lower()
    is_google_maps = (
        host in ALLOWED_MAP_HOSTS
        and parsed.scheme == "https"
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

        validate_google_maps_url(self.google_maps_url)

        if self.publication_status == "Published":
            if self.verification_status != "Verified":
                frappe.throw("Only verified industrial assets can be published.")
            if not self.reviewed_by:
                frappe.throw("A reviewer is required before publication.")
