"""Edit mode for the public site. Every write is authorized again in the document controllers."""
import frappe
from frappe import _

from egid_core import site_content
from egid_core.egid_core.doctype.egid_site_text.egid_site_text import text_key

MAX_ENTRIES = 4
MAX_TEXT_LENGTH = 5000
SECTION_FIELDS = [field for field in site_content.SECTION_FIELDS if field != "name"]


@frappe.whitelist(allow_guest=True, methods=["GET"])
def get_content():
    return site_content.get_payload()


@frappe.whitelist(methods=["POST"])
def save_texts(entries):
    """Replace texts; a missing replacement, or the original itself, restores the original."""
    site_content.require_content_editor("site_text_save")
    entries = frappe.parse_json(entries)
    if not isinstance(entries, list) or not 0 < len(entries) <= MAX_ENTRIES:
        frappe.throw(_("Invalid content change."))
    for entry in entries:
        language, original, custom = entry.get("language"), entry.get("original"), entry.get("custom")
        if language not in ("ar", "en") or max(len(str(original or "")), len(str(custom or ""))) > MAX_TEXT_LENGTH:
            frappe.throw(_("Invalid content change."))
        existing = frappe.db.get_value("EGID Site Text", {"text_key": text_key(language, original)})
        if custom is None or str(custom).strip() == site_content.normalize(original):
            if existing:
                frappe.delete_doc("EGID Site Text", existing)
            continue
        doc = frappe.get_doc("EGID Site Text", existing) if existing else frappe.new_doc("EGID Site Text")
        doc.update({"language": language, "original_text": original, "custom_text": str(custom)})
        doc.save()
    return site_content.build_payload()


@frappe.whitelist(methods=["POST"])
def hide_block(page, level, title_ar=None, title_en=None):
    site_content.require_content_editor("site_block_hide")
    values = {"page": page, "level": level, "title_ar": site_content.normalize(title_ar),
              "title_en": site_content.normalize(title_en)}
    if not frappe.db.exists("EGID Hidden Block", values):
        frappe.get_doc({"doctype": "EGID Hidden Block", **values}).insert()
    return site_content.build_payload()


@frappe.whitelist(methods=["POST"])
def show_block(name):
    site_content.require_content_editor("site_block_show")
    frappe.delete_doc("EGID Hidden Block", name)
    return site_content.build_payload()


@frappe.whitelist(methods=["POST"])
def save_section(section, name=None):
    site_content.require_content_editor("site_section_save")
    values = frappe.parse_json(section)
    if not isinstance(values, dict):
        frappe.throw(_("Invalid content change."))
    doc = frappe.get_doc("EGID Site Section", name) if name else frappe.new_doc("EGID Site Section")
    doc.update({field: values.get(field) for field in SECTION_FIELDS if field in values})
    doc.save()
    return site_content.build_payload()


@frappe.whitelist(methods=["POST"])
def delete_section(name):
    site_content.require_content_editor("site_section_remove")
    frappe.delete_doc("EGID Site Section", name)
    return site_content.build_payload()


@frappe.whitelist(methods=["POST"])
def restore_examples():
    site_content.require_content_editor("site_examples_restore")
    return {"added": site_content.add_missing_examples()}


@frappe.whitelist(methods=["POST"])
def remove_examples():
    site_content.require_content_editor("site_examples_remove")
    names = frappe.get_all("EGID Site Example", pluck="name")
    for name in names:
        frappe.delete_doc("EGID Site Example", name)
    return {"deleted": len(names)}


@frappe.whitelist(methods=["POST"])
def approve_item(name):
    """The owner confirms the text, so the site stops showing it as under review."""
    from egid_core.governance import refuse_self_approval
    from egid_core.security import require_owner_approver
    from egid_core.workflow_flags import preserve_workflow_flags
    require_owner_approver("site_item_approval")
    doc = frappe.get_doc("EGID Site Item", name)
    refuse_self_approval(doc)
    site_content.refuse_unfinished(doc.details_ar, doc.details_en)
    doc.review_status = "Approved"
    with preserve_workflow_flags("egid_site_item_approval"):
        doc.save()
    return {"name": doc.name, "review_status": doc.review_status}
