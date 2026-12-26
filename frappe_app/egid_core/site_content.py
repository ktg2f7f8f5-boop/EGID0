"""Staff edits to the public site: replaced texts and images, hidden blocks and added sections."""
import re
from html import unescape

import frappe
from frappe import _

EDITOR_ROLES = ("EGID Project Manager", "System Manager", "EGID Owner")
CACHE_KEY = "egid_site_content"
SECTION_FIELDS = [
    "name", "page", "position", "sort_order", "title_ar", "title_en", "body_ar", "body_en",
    "image", "button_ar", "button_en", "button_link",
]


def require_content_editor(action):
    from egid_core.security import require_owner_approver, require_project_manager, require_system_manager

    roles = frappe.get_roles()
    if "EGID Owner" in roles:
        return require_owner_approver(action)
    if "System Manager" in roles:
        return require_system_manager(action)
    return require_project_manager(action)


def normalize(text):
    # Frappe stores "&" as "&amp;" in some texts; the site inserts plain text, never HTML.
    return re.sub(r"\s+", " ", unescape(str(text or ""))).strip()


def clean_page(page):
    page = str(page or "").strip()
    if not re.fullmatch(r"[a-zA-Z0-9_/-]{1,80}", page):
        frappe.throw(_("Unknown site page."))
    return page


def clear_payload():
    frappe.cache.delete_value(CACHE_KEY)
    # A visitor may refill the cache before this change is saved, so clear it again afterwards.
    frappe.db.after_commit.add(lambda: frappe.cache.delete_value(CACHE_KEY))


def get_payload():
    return frappe.cache.get_value(CACHE_KEY, build_payload)


def build_payload():
    texts = {"ar": {}, "en": {}}
    for row in frappe.get_all("EGID Site Text", fields=["language", "original_text", "custom_text"], limit=0):
        texts[row.language][normalize(row.original_text)] = unescape(row.custom_text or "")
    hidden = frappe.get_all("EGID Hidden Block", fields=["name", "page", "level", "title_ar", "title_en"], limit=0)
    sections = frappe.get_all(
        "EGID Site Section", filters={"published": 1}, fields=SECTION_FIELDS,
        order_by="sort_order asc, creation asc", limit=0)
    for row in hidden + sections:
        for field, value in row.items():
            if field.endswith(("_ar", "_en")):
                row[field] = unescape(value or "")
    return {"texts": texts, "hidden": hidden, "sections": sections}
