import frappe
from frappe import _
from frappe.model.document import Document


PROTECTED_REVIEW_FIELDS = {
    "review_status", "review_notes", "publication_status", "indexing_status",
    "mapping_status", "mapped_lifecycle_stage",
}


class EGIDProjectStageTemplate(Document):
    def validate(self):
        from egid_core.security import require_project_manager, require_system_manager

        roles = set(frappe.get_roles(frappe.session.user))
        if "System Manager" in roles:
            require_system_manager("rc7_stage_document_write")
        elif "EGID Project Manager" in roles:
            require_project_manager("rc7_stage_document_write")
        else:
            frappe.throw(
                _("Reference template changes require a dedicated Project Manager or System Manager."),
                frappe.PermissionError,
            )

        if self.is_new():
            if self.publication_status != "Draft" or self.indexing_status != "Noindex":
                frappe.throw(_("New RC7 stage templates must start as Draft and Noindex."))
            if self.review_status not in ("Pending Review", "Pending") or self.mapping_status not in ("Pending Review", "Pending"):
                frappe.throw(_("New RC7 stage templates cannot be pre-reviewed or pre-mapped."))
            return

        previous = self.get_doc_before_save()
        if not previous:
            return
        changed = {
            field.fieldname for field in self.meta.fields
            if field.fieldname and previous.get(field.fieldname) != self.get(field.fieldname)
        }
        changed_protected = changed.intersection(PROTECTED_REVIEW_FIELDS)
        action_fields = {
            "egid_rc7_review_action": {"review_status", "review_notes", "publication_status"},
            "egid_rc7_mapping_action": {"mapping_status", "review_notes"},
            "egid_rc7_publication_action": {"publication_status", "indexing_status"},
        }
        active = {
            name: fields for name, fields in action_fields.items()
            if getattr(frappe.flags, name, False)
        }
        if changed_protected:
            if len(active) != 1 or not changed_protected.issubset(next(iter(active.values()))):
                frappe.throw(
                    _("Review, mapping and publication fields can only change through RC7 governance APIs."),
                    frappe.PermissionError,
                )
            require_system_manager("rc7_stage_controlled_action")
        elif active:
            allowed = set().union(*active.values())
            if changed - allowed:
                frappe.throw(
                    _("An RC7 governance action cannot modify unrelated reference fields."),
                    frappe.PermissionError,
                )
        elif changed and (self.publication_status != "Draft" or self.review_status != "Pending Review"):
            # An approval belongs to the text that was read. Another text starts again.
            self.update({"publication_status": "Draft", "indexing_status": "Noindex", "review_status": "Pending Review", "mapping_status": "Pending Review"})

    def on_trash(self):
        frappe.throw(_("RC7 reference templates are retained for audit and cannot be deleted."), frappe.PermissionError)
