import re

import frappe
from frappe import _
from frappe.model.document import Document


SERVICE_CODE_RE = re.compile(r"^[a-z][a-z0-9_]{2,63}$")
ALLOWED_AVAILABILITY = {
    "قيد الإعداد",
    "متاحة",
    "متاحة بشروط",
    "إحالة إلى مقدم خارجي معتمد",
    "متوقفة مؤقتًا",
    "غير متاحة حاليًا",
}


class EGIDServiceCatalogItem(Document):
    def validate(self):
        if getattr(frappe.flags, "egid_service_catalog_seed_action", False):
            if frappe.session.user != "Administrator":
                frappe.throw(_("Catalog bootstrap flag is restricted to the Frappe migration actor."), frappe.PermissionError)
        else:
            from egid_core.security import require_project_manager, require_system_manager
            roles = set(frappe.get_roles(frappe.session.user))
            if "EGID Project Manager" in roles:
                require_project_manager("service_catalog_document_write")
            elif "System Manager" in roles:
                require_system_manager("service_catalog_document_governance")
            else:
                frappe.throw(_("إدارة محتوى الخدمات متاحة لمدير المشروع أو مدير نظام مستقل فقط."), frappe.PermissionError)

        if not SERVICE_CODE_RE.fullmatch(self.service_code or ""):
            frappe.throw(_("Service code must use lowercase letters, digits and underscores."))

        if self.availability_status not in ALLOWED_AVAILABILITY:
            frappe.throw(_("Unsupported EGID service availability status."))

        if self.canonical_path and (
            not self.canonical_path.startswith("/")
            or self.canonical_path.startswith("//")
            or "://" in self.canonical_path
        ):
            frappe.throw(_("Canonical path must be a local absolute path."))

        if self.is_new():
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
            if self.publication_status != "Draft" and any(self.has_value_changed(field.fieldname) for field in self.meta.fields if field.fieldname not in protected):
                self.update({"publication_status": "Draft", "indexing_status": "Noindex", "technical_review_status": "Pending" if self.requires_technical_review else "Not Required",
                             "legal_review_status": "Pending" if self.requires_legal_review else "Not Required", "reviewed_by": None, "reviewed_on": None, "published_by": None, "published_on": None})
                frappe.msgprint(_("The text changed, so it is a draft again and visitors do not see it. Send it for review."), alert=True)

        if self.external_provider_allowed:
            self.written_agreement_required = 1

        if self.publication_status == "Published":
            if not self.reviewed_by or not self.reviewed_on or not self.published_by or not self.published_on:
                frappe.throw(_("Published service content requires a completed review and publication record."))
            if self.availability_status in ("قيد الإعداد", "غير متاحة حاليًا", "متوقفة مؤقتًا"):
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

    def on_update(self):
        from egid_core.site_content import clear_payload
        clear_payload()  # published lines are not replaced by the text tool

    def on_trash(self):
        frappe.throw(_("Service catalog records are retained for publication and change audit and cannot be deleted."), frappe.PermissionError)
