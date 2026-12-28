"""The papers behind a record stay as they were approved, and no record is opened past its own rule.

Whoever uploaded a file may delete it in Frappe, also after others approved a payment that rests on it. A share or a public link opens one record to anybody, whatever the record's own rule says.
"""
import frappe
from frappe import _

from egid_core.security import recorded
from egid_core.site_code import _live, _ours

WRITTEN = {"evidence_reference"}  # fields of text that may hold the address of a file
HELD = ("file_url", "is_private", "content_hash", "attached_to_doctype", "attached_to_name")


def _fields():
    found = frappe.get_all("DocField", filters={"parenttype": "DocType"}, or_filters=[["fieldtype", "in", ["Attach", "Attach Image"]], ["fieldname", "in", list(WRITTEN)]], fields=["parent", "fieldname"], limit=0)
    return [(field.parent, field.fieldname) for field in found if _ours(field.parent)]


def supports(file_url):
    """The record that rests on this file, if there is one."""
    for doctype, field in _fields() if file_url else ():
        row = frappe.db.get_value(doctype, {field: file_url}, ["name", "parenttype", "parent"] if frappe.get_meta(doctype).istable else ["name"], as_dict=True)
        if row:
            return (row.get("parenttype") or doctype), (row.get("parent") or row.name)
    return None


@recorded
def keep(doc, method=None):
    """File: before_validate, because Frappe moves the file on the disk while it validates, and on_trash. Whoever needs another paper first puts it into the record, and the record's own rule decides whether that is still possible."""
    stored = None if doc.is_new() else frappe.db.get_value("File", doc.name, HELD, as_dict=True)
    if not stored:
        return
    # A paper that came without a record is attached to it later. After that it stays there, because who may read it follows from the record.
    changed = [field for field in HELD if (stored[field] or "") != (doc.get(field) or "") and (stored[field] or not field.startswith("attached_to"))]
    if (method == "on_trash" or changed or doc.get("content")) and supports(stored.file_url):
        frappe.throw(_("This file supports a record, so it is not deleted, replaced or made public. First put another file into the record."), frappe.PermissionError)


def _closed(doctype):
    """Our own records, and those of the accounts for which this application decides who reads them."""
    from egid_core.refusals import MONEY

    return _ours(doctype) or doctype in MONEY or any(path.startswith("egid_core.") for path in frappe.get_hooks("has_permission").get(doctype, []))


@recorded
def no_share(doc, method=None):
    """DocShare and Document Share Key: validate."""
    if _live() and _closed(doc.get("share_doctype") or doc.get("reference_doctype")):
        frappe.throw(_("Records of EGID are not opened to single people or by a link. Who reads them follows from the role and from the record itself."), frappe.PermissionError)


def opened():
    """What was shared before this rule: it still opens the record until somebody removes it."""
    return [f"{row.kind} {row.name}" for kind in ("share_doctype", "reference_doctype") for row in frappe.get_all({"share_doctype": "DocShare", "reference_doctype": "Document Share Key"}[kind], fields=["name", f"{kind} as kind"], limit=0)
            if _closed(row.kind)]
