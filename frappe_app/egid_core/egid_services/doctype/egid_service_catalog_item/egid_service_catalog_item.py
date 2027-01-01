import re

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import get_datetime, now_datetime


SERVICE_CODE_RE = re.compile(r"^[a-z][a-z0-9_]{2,63}$")
ALLOWED_AVAILABILITY = {
    "قيد الإعداد",
    "متاحة",
    "متاحة بشروط",
    "إحالة إلى مقدم خارجي معتمد",
    "متوقفة مؤقتًا",
    "غير متاحة حاليًا",
}


# The state of a service is not its text: it changes without a new review, and its own rules are below.
STATE = {"availability_status", "availability_reason", "returns_on"}


class EGIDServiceCatalogItem(Document):
    def validate(self):
        if getattr(frappe.flags, "egid_service_catalog_seed_action", False):
            if frappe.session.user != "Administrator":
                frappe.throw(_("Catalog bootstrap flag is restricted to the Frappe migration actor."), frappe.PermissionError)
        elif getattr(frappe.flags, "egid_service_return_action", False):
            self._only_the_state()  # the registered return time was reached
        else:
            from egid_core.security import require_project_manager, require_system_manager
            roles = set(frappe.get_roles(frappe.session.user))
            if "EGID Project Manager" in roles:
                require_project_manager("service_catalog_document_write")
            elif "System Manager" in roles:
                require_system_manager("service_catalog_document_governance")
            elif "EGID Owner" in roles:
                from egid_core.security import require_owner_approver
                require_owner_approver("service_catalog_state")
                self._only_the_state()
            else:
                frappe.throw(_("إدارة محتوى الخدمات متاحة لمدير المشروع أو مدير نظام مستقل فقط."), frappe.PermissionError)

        if not SERVICE_CODE_RE.fullmatch(self.service_code or ""):
            frappe.throw(_("Service code must use lowercase letters, digits and underscores."))

        if self.availability_status not in ALLOWED_AVAILABILITY:
            frappe.throw(_("Unsupported EGID service availability status."))
        from egid_core.control_center import known_section
        self.site_section = known_section(self.site_section)

        if self.canonical_path and (
            not self.canonical_path.startswith("/")
            or self.canonical_path.startswith("//")
            or "://" in self.canonical_path
        ):
            frappe.throw(_("Canonical path must be a local absolute path."))

        if self.is_new():
            self.returns_on = None  # it never worked, so there is nothing to return to
            if self.publication_status != "Draft" or self.indexing_status != "Noindex":
                frappe.throw(_("New service catalog items must start as Draft and Noindex."))
            if self.reviewed_by or self.reviewed_on or self.published_by or self.published_on:
                frappe.throw(_("New service catalog items cannot be pre-reviewed or pre-published."))
            if self.external_provider_allowed:
                self.written_agreement_required = 1
            return

        previous = self.get_doc_before_save()
        if previous and not getattr(frappe.flags, "egid_service_catalog_workflow_action", False):
            protected = (
                "publication_status", "indexing_status", "reviewed_by", "reviewed_on",
                "published_by", "published_on", "technical_review_status", "legal_review_status",
            )
            if any(self.get(field) != previous.get(field) for field in protected):
                frappe.throw(_("Review, publication and indexing fields can only change through EGID approval actions."))
            # An approval belongs to the text that was read. Another text starts again, also from the archive.
            if self.publication_status != "Draft" and any(self.has_value_changed(field.fieldname) for field in self.meta.fields if field.fieldname not in protected and field.fieldname not in STATE):
                self.update({"publication_status": "Draft", "indexing_status": "Noindex", "technical_review_status": "Pending" if self.requires_technical_review else "Not Required",
                             "legal_review_status": "Pending" if self.requires_legal_review else "Not Required", "reviewed_by": None, "reviewed_on": None, "published_by": None, "published_on": None})
                frappe.msgprint(_("The text changed, so it is a draft again and visitors do not see it. Send it for review."), alert=True)

        if previous:
            self._check_state(previous)

        if self.external_provider_allowed:
            self.written_agreement_required = 1

        if self.publication_status == "Published":
            if not self.reviewed_by or not self.reviewed_on or not self.published_by or not self.published_on:
                frappe.throw(_("Published service content requires a completed review and publication record."))
            # A page that visitors already know stays and says that the service stopped. A stopped service never starts a page.
            if self.availability_status in ("قيد الإعداد", "غير متاحة حاليًا", "متوقفة مؤقتًا") and not (previous and previous.publication_status == "Published"):
                frappe.throw(_("Unavailable or paused services cannot be published as active service pages."))
            if self.requires_technical_review and self.technical_review_status != "Approved":
                frappe.throw(_("Technical review must be approved before publication."))
            if self.requires_legal_review and self.legal_review_status != "Approved":
                frappe.throw(_("Legal review must be approved before publication."))
            if self.indexing_status == "Index" and not (
                self.slug_ar and self.seo_title_ar and self.meta_description_ar and self.canonical_path
            ):
                frappe.throw(_("Indexed Arabic pages require slug, SEO title, meta description and canonical path."))

        if self.publication_status != "Published" and self.indexing_status == "Index":
            frappe.throw(_("Only published service content may be indexed."))

    def _only_the_state(self):
        previous = self.get_doc_before_save()
        allowed = set(STATE)
        if getattr(frappe.flags, "egid_service_catalog_workflow_action", False) and self.publication_status in ("Draft", "Archived"):
            allowed |= {"publication_status", "indexing_status"}  # out of the archive into a draft, or into it: the review comes after
        if not previous or any(self.has_value_changed(field.fieldname) for field in self.meta.fields if field.fieldname not in allowed):
            frappe.throw(_("The owner changes only the state of a service here, not its text."), frappe.PermissionError)

    def _check_state(self, previous):
        from egid_core.control_center import OPEN, SERVICE_STATES, require_owner_to_open

        works, worked = (SERVICE_STATES[doc.availability_status] == OPEN for doc in (self, previous))
        by_time = bool(getattr(frappe.flags, "egid_service_return_action", False))
        if works:
            self.returns_on = None
        if self.returns_on and self.has_value_changed("returns_on"):
            if get_datetime(self.returns_on) <= now_datetime():
                frappe.throw(_("The reopening time must be in the future: {0}").format(self.title_en or self.title_ar))
            # A time that brings a stopped service back sooner is an opening too.
            if not worked and (not previous.returns_on or get_datetime(self.returns_on) < get_datetime(previous.returns_on)):
                require_owner_to_open("service_open")
        if works == worked or by_time:
            return
        # Also a service that stopped before changes were recorded.
        if works:
            require_owner_to_open("service_open")
        if worked and not (self.availability_reason or "").strip():
            frappe.throw(_("Record why the service stops."))

    def on_update(self):
        from egid_core.control_center import SERVICE_STATES, record_change
        previous = self.get_doc_before_save()
        if previous and previous.availability_status != self.availability_status:
            by_time = bool(getattr(frappe.flags, "egid_service_return_action", False))
            record_change("Service", self.name, SERVICE_STATES.get(previous.availability_status), SERVICE_STATES[self.availability_status],
                          _("The registered return time was reached.") if by_time else self.availability_reason, self.returns_on,
                          (previous.availability_status, self.availability_status), by_schedule=by_time)
        from egid_core.site_content import clear_payload
        clear_payload()  # published lines are not replaced by the text tool

    def on_trash(self):
        frappe.throw(_("Service catalog records are retained for publication and change audit and cannot be deleted."), frappe.PermissionError)
