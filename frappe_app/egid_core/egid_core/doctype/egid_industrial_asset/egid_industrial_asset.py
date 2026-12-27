from urllib.parse import urlparse
import math

import frappe
from frappe import _
from frappe.model import no_value_fields, table_fields
from frappe.model.document import Document
from frappe.utils.data import cast

from egid_core.asset_steps import OWNER


ALLOWED_MAP_HOSTS = {
    "google.com",
    "www.google.com",
    "maps.google.com",
    "maps.app.goo.gl",
    "goo.gl",
}

# Written by the review, coordinate, licence, calibration and publication actions only.
WORKFLOW = (
    "submitted_by", "verification_status", "reviewed_by", "reviewed_on",
    "publication_status", "published_on", "license_status", "license_expiry_date",
    "latitude", "longitude", "coordinate_source", "coordinate_status",
    "coordinate_reviewed_by", "coordinate_reviewed_on", "coordinate_review_note",
    "cad_target_crs", "cad_control_points_json", "cad_affine_parameters_json", "cad_calibration_status",
    "cad_control_points_count", "cad_control_residuals_json", "cad_rms_error_m", "cad_max_residual_m",
    "cad_measured_area_sqm", "cad_perimeter_m", "cad_transformed_vertices_json", "cad_map_vertices_json",
    "cad_calculated_by", "cad_boundary_review_status",
)


def validate_google_maps_url(value):
    if not value:
        return
    try:
        parsed = urlparse(value.strip())
        port = parsed.port
    except ValueError:
        frappe.throw(_("Enter a valid HTTPS Google Maps share link."))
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
        frappe.throw(_("Enter a valid HTTPS Google Maps share link."))


def _plain(doc, only=None, without=()):
    """The values as text, so that a form that sends a date or a number as text has not changed it."""
    return {field.fieldname: str(cast(field.fieldtype, doc.get(field.fieldname)) or "") for field in doc.meta.fields
            if field.fieldtype not in (*no_value_fields, *table_fields) and field.fieldname not in without and (only is None or field.fieldname in only)}


class EGIDIndustrialAsset(Document):
    def validate(self):
        from egid_core.classification import normalize_location, validate_activity
        normalize_location(self)
        validate_activity(self)
        if (self.area_sqm or 0) < 0:
            frappe.throw(_("Area must be greater than zero."))

        for fieldname in ("plot_length_m", "plot_width_m", "building_height_m", "clear_height_m", "electrical_capacity_kva"):
            value = self.get(fieldname)
            # Frappe materializes blank Float fields as 0.0; treat that framework default as not supplied.
            if value in (None, "", 0, 0.0):
                continue
            try:
                numeric_value = float(value)
            except (TypeError, ValueError):
                frappe.throw("%s must be a valid positive number when supplied." % fieldname.replace("_", " ").title())
            if not math.isfinite(numeric_value) or numeric_value < 0:
                frappe.throw("%s must be a valid positive number when supplied." % fieldname.replace("_", " ").title())

        if any(row.checked_on and frappe.utils.getdate(row.checked_on) > frappe.utils.getdate() for row in self.get("data_sources") or []):
            frappe.throw(_("A detail cannot be checked on a future date."))
        if self.payment_method not in ("Installments", "Cash or Installments"):
            self.down_payment_percent = self.installment_months = 0
        if not 0 <= float(self.down_payment_percent or 0) <= 100:
            frappe.throw(_("Down payment must be between 0 and 100 percent."))
        if int(self.installment_months or 0) < 0:
            frappe.throw(_("Installment period cannot be negative."))

        for fieldname in ("land_area_sqm", "built_area_sqm", "asking_price"):
            value = self.get(fieldname)
            # Optional Frappe numeric fields may materialize as 0.0 when omitted.
            if value in (None, "", 0, 0.0):
                continue
            try:
                numeric_value = float(value)
            except (TypeError, ValueError):
                frappe.throw("%s must be a valid number when supplied." % fieldname.replace("_", " ").title())
            if not math.isfinite(numeric_value) or numeric_value < 0:
                frappe.throw("%s must be a finite non-negative number." % fieldname.replace("_", " ").title())
        # Blank floats become 0.0, so only a recorded area being replaced by zero is an error here.
        # The submission API rejects an explicitly entered zero.
        before = self.get_doc_before_save()
        if before and before.area_sqm and not self.area_sqm:
            frappe.throw(_("Area must be greater than zero."))
        if before and before.land_area_sqm and self.land_area_sqm == 0:
            frappe.throw(_("Land area must be greater than zero when supplied."))

        if self.currency and self.currency not in ("EGP", "USD", "EUR"):
            frappe.throw(_("Unsupported currency."))
        if self.license_status and self.license_status not in (
            "under_review", "valid", "renewed", "renewal_required", "expired", "unavailable"
        ):
            frappe.throw(_("Unsupported industrial licence status."))

        validate_google_maps_url(self.google_maps_url)

        coordinate_statuses = ("Not Provided", "Submitted", "Verified", "Rejected")
        if self.coordinate_status and self.coordinate_status not in coordinate_statuses:
            frappe.throw(_("Unsupported coordinate review status."))
        # Frappe may materialize blank Float fields as 0.0, and Select defaults
        # can be populated even when the client supplied no coordinates. The
        # server-controlled status distinguishes that empty pair from a real
        # 0,0 point: coordinate submission APIs set it to "Submitted".
        coordinates_defaulted_empty = (
            self.coordinate_status in (None, "", "Not Provided")
            and self.latitude in (None, "", 0, 0.0)
            and self.longitude in (None, "", 0, 0.0)
        )
        has_latitude = self.latitude is not None and self.latitude != "" and not coordinates_defaulted_empty
        has_longitude = self.longitude is not None and self.longitude != "" and not coordinates_defaulted_empty
        if has_latitude != has_longitude:
            frappe.throw(_("Latitude and longitude must be supplied together."))
        if has_latitude and (not math.isfinite(self.latitude) or not (-90 <= self.latitude <= 90)):
            frappe.throw(_("Latitude must be between -90 and 90."))
        if has_longitude and (not math.isfinite(self.longitude) or not (-180 <= self.longitude <= 180)):
            frappe.throw(_("Longitude must be between -180 and 180."))
        if has_latitude and not self.coordinate_source:
            frappe.throw(_("Coordinate source is required when coordinates are supplied."))
        if self.coordinate_status == "Verified":
            if not has_latitude or not self.coordinate_source or not self.coordinate_reviewed_by:
                frappe.throw(_("Verified coordinates require coordinates, a source and a reviewer."))

        if getattr(frappe.flags, "egid_asset_seed_action", False):
            if frappe.session.user != "Administrator":
                frappe.throw(_("Asset reference seed flag is restricted to Frappe migration."), frappe.PermissionError)
        elif getattr(frappe.flags, "egid_asset_step_action", False) and not self.is_new():
            pass  # asset_steps.record_step has checked the role that owns this step, and changes nothing else.
        elif self.is_new():
            from egid_core.security import require_egid_client, require_system_manager
            roles = set(frappe.get_roles(frappe.session.user))
            if "EGID Client" in roles:
                require_egid_client("industrial_asset_document_create")
            elif "System Manager" in roles:
                require_system_manager("industrial_asset_document_create")
            else:
                frappe.throw(_("إنشاء الأصل متاح للعميل أو مدير نظام مستقل فقط."), frappe.PermissionError)
        else:
            from egid_core.security import require_system_manager, require_verification_officer
            roles = set(frappe.get_roles(frappe.session.user))
            if "EGID Verification Officer" in roles:
                require_verification_officer("industrial_asset_document_update")
            elif "System Manager" in roles:
                require_system_manager("industrial_asset_document_update")
            else:
                frappe.throw(_("تعديل بيانات الأصل متاح لمسؤول تحقق أو مدير نظام مستقل فقط."), frappe.PermissionError)

        if self.is_new():
            self.submitted_by = frappe.session.user
            if self.get("review_steps"):
                frappe.throw(_("New assets must pass the EGID review workflow."))
            if self.verification_status in ("Verified", "Rejected"):
                frappe.throw(_("New assets must pass the EGID review workflow."))
            if self.publication_status == "Published" or self.reviewed_by or self.reviewed_on or self.published_on:
                frappe.throw(_("New assets cannot be pre-reviewed or pre-published."))
            if self.coordinate_status == "Verified" or self.coordinate_reviewed_by or self.coordinate_reviewed_on:
                frappe.throw(_("New assets cannot contain pre-verified coordinates."))
        else:
            previous = self.get_doc_before_save()
            if previous and not getattr(frappe.flags, "egid_asset_workflow_action", False):
                changed = _plain(self, WORKFLOW) != _plain(previous, WORKFLOW)
                recorded = lambda doc: [[str(row.get(key) or "") for key in ("step", "result", "checked_by", "checked_on", "note")] for row in doc.get("review_steps") or []]
                if changed or recorded(self) != recorded(previous):
                    frappe.throw(
                        _("Verification and publication fields can only be changed through EGID workflow actions.")
                    )

            if previous and self._facts() != previous._facts():
                if previous.publication_status == "Published":
                    frappe.throw(_("Pause publication before you change what visitors see. The owner approves the new facts before they are published again."))
                # The owner approved other facts, so that decision ends here.
                self.set("review_steps", [row for row in self.get("review_steps") or [] if row.step != OWNER])

        from egid_core.asset_steps import approval_status
        self.approval_status = approval_status(self)
        if self.publication_status == "Published":
            if self.verification_status != "Verified":
                frappe.throw(_("Only verified industrial assets can be published."))
            if not self.reviewed_by:
                frappe.throw(_("A reviewer is required before publication."))

    def _facts(self):
        """Everything the owner looks at, with the place on the map: the whole record except the state of its reviews, the sources that the verifier adds, and the internal note."""
        return [_plain(self, without=("internal_notes", "approval_status", *WORKFLOW)), _plain(self, ("latitude", "longitude", "coordinate_source"))]

    def on_trash(self):
        frappe.throw(_("Industrial asset records are retained for verification and publication audit and cannot be deleted."), frappe.PermissionError)
