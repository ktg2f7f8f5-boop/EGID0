"""Project execution records that managers prepare and someone else decides on."""
import frappe
from frappe import _
from frappe.model.document import Document

from egid_core.security import record_refusal


def line_alone(doc, method=None):
    """Every document: before_validate and on_trash. Frappe calls these for a line only when it is written or deleted by itself. A line belongs to its record: the record is saved,
    with its rules, its locks and its entry in the log."""
    if doc.meta.istable and frappe.local.module_app.get(frappe.scrub(doc.meta.module or "")) == "egid_core":
        said = _("A line is changed with its record. Open the record and save it there.")
        record_refusal("line_alone", said, frappe._dict(doctype=doc.get("parenttype") or doc.doctype, name=doc.get("parent") or doc.name))
        frappe.throw(said, frappe.PermissionError)


def lines_of_another(doc, method=None):
    """Every document: before_validate, and before_update_after_submit and before_cancel, where Frappe leaves that out. A record is saved with its own lines and new ones. Frappe finds a line by its name alone, whichever record it belongs to."""
    if frappe.flags.in_install or frappe.flags.in_migrate:  # the server's holder, and forms that come with a version
        return
    for field in doc.meta.get_table_fields():
        if frappe.get_meta(field.options).get("is_virtual"):
            continue
        names = [row.name for row in doc.get(field.fieldname) or [] if row.name]
        for line in frappe.get_all(field.options, {"name": ["in", names]}, ["parent", "parenttype", "parentfield"], limit=0) if names else ():
            if (line.parent, line.parenttype, line.parentfield) != (doc.name, doc.doctype, field.fieldname):
                said = _("A line of another record cannot be taken into this one.")
                record_refusal("line_of_another", said, frappe._dict(doctype=line.parenttype, name=line.parent))
                frappe.throw(said, frappe.PermissionError)


class ControlledRecord(Document):
    WORKFLOW_FIELDS = ()
    EDITABLE = ("Draft",)
    DELETABLE = ("Draft",)

    def require_editor(self, action):
        from egid_core.security import require_project_manager

        return require_project_manager(action)

    def check(self):
        """Rules of one record type, on every direct save."""

    def validate(self):
        if getattr(frappe.flags, "egid_contracting_action", False):
            return
        self.require_editor("contracting_record_write")
        previous = self.get_doc_before_save()
        if previous is None:
            if self.WORKFLOW_FIELDS:
                self.status = "Draft"
            for field in self.WORKFLOW_FIELDS[1:]:
                self.set(field, None)
        elif self.WORKFLOW_FIELDS and (previous.status not in self.EDITABLE or any(
                self.has_value_changed(field) and (self.get(field) or None) != (previous.get(field) or None) for field in self.WORKFLOW_FIELDS)):
            record_refusal("controlled_record", "changed outside its approval actions", self)
            frappe.throw(_("This record can only change through its approval actions."), frappe.PermissionError)
        self.check()

    def on_trash(self):
        self.require_editor("contracting_record_delete")
        if self.WORKFLOW_FIELDS and self.status not in self.DELETABLE:
            if len(self.DELETABLE) > 1:
                frappe.throw(_("Disable it first, then delete it."))
            frappe.throw(_("Only a draft can be deleted."))
