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

EXAMPLE_FIELDS = [
    "name", "kind", "category", "title_ar", "title_en", "place_ar", "place_en", "sector_ar", "sector_en",
    "operation", "structure", "area_sqm", "power_kva", "stage", "terms_ar", "terms_en", "details_ar", "details_en",
]


ITEM_FIELDS = [
    "name", "kind", "item_key", "title_ar", "title_en", "details_ar", "details_en", "points_ar", "points_en",
    "link_url", "availability", "review_status",
]


def refuse_unfinished(*texts):
    """Square brackets mark the parts that a lawyer or the company still has to fill in."""
    if any(re.search(r"\[[^\]]*\]", str(text or "")) for text in texts):
        frappe.throw(_("This text still has unfinished parts between square brackets."))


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
    from egid_core.control_center import still_to_come

    payload = frappe.cache.get_value(CACHE_KEY, build_payload)
    for row in payload["closed"]:  # a time may pass while this copy is kept
        if not still_to_come(row["reopens_on"]):
            row["reopens_at"] = row["reopens_on"] = None
    return payload


def approved_lines():
    """What somebody approved for the site, line by line. It changes in its own record, where the change waits for a new approval."""
    found = {}
    for doctype, filters, fields in (
        ("EGID Site Item", {"review_status": "Approved"}, ("title_ar", "title_en", "details_ar", "details_en", "points_ar", "points_en")),
        ("EGID Service Catalog Item", {"publication_status": "Published"}, ("title_ar", "title_en", "description_ar", "description_en", "deliverables_ar", "deliverables_en", "limitations_ar", "limitations_en")),
    ):
        for row in frappe.get_all(doctype, filters=filters, fields=["name", *fields], limit=0):
            for text in filter(None, (row[field] for field in fields)):
                found.update(dict.fromkeys(filter(None, map(normalize, (text, *str(text).splitlines()))), row.name))
    return found


def build_payload():
    texts, approved = {"ar": {}, "en": {}}, approved_lines()
    for row in frappe.get_all("EGID Site Text", fields=["language", "original_text", "custom_text"], limit=0):
        if normalize(row.original_text) not in approved:
            texts[row.language][normalize(row.original_text)] = unescape(row.custom_text or "")
    hidden = frappe.get_all("EGID Hidden Block", fields=["name", "page", "level", "title_ar", "title_en"], limit=0)
    sections = frappe.get_all(
        "EGID Site Section", filters={"published": 1}, fields=SECTION_FIELDS,
        order_by="sort_order asc, creation asc", limit=0)
    examples = frappe.get_all(
        "EGID Site Example", filters={"published": 1}, fields=EXAMPLE_FIELDS,
        order_by="sort_order asc, creation asc", limit=0)
    listed = frappe.get_all(
        "EGID Site Item", filters={"published": 1}, fields=ITEM_FIELDS,
        order_by="sort_order asc, creation asc", limit=0)
    for row in hidden + sections + examples + listed:
        for field, value in row.items():
            if field.endswith(("_ar", "_en")):
                row[field] = unescape(value or "")
    from egid_core.classification import items
    from egid_core.control_center import closed_sections
    # Licence types serve the staff records only.
    classification = [row for row in items() if row.kind != "Licence Type"]
    from egid_core.control_center import item_state
    for row in listed:
        row["state"] = item_state(row.availability) if row.kind == "Service" else None
    return {"texts": texts, "hidden": hidden, "sections": sections, "examples": examples, "items": listed,
            "classification": classification, "closed": closed_sections(), "languages": added_languages(listed + classification)}


def added_languages(items):
    """Languages beyond Arabic and English. Staff add them in Desk as Translation records of the listed titles."""
    sources = {normalize(row[field]) for row in items for field in ("title_ar", "title_en") if row.get(field)}
    found = {}
    # The public site shows a translation only of a title that it already shows.
    for row in frappe.get_all("Translation", filters={"language": ("not in", ["ar", "en"])},
                              fields=["language", "source_text", "translated_text"], order_by="modified asc", limit=0):
        source, text = normalize(row.source_text), normalize(row.translated_text)
        if source in sources and text:
            found.setdefault(row.language, {})[source] = text
    names = dict(frappe.get_all("Language", filters={"name": ("in", list(found) or [""])},
                                fields=["name", "language_name"], as_list=True, limit=0))
    return [{"code": code, "name": names.get(code) or code, "rtl": code.split("-")[0] in ("fa", "he", "ps", "ur"), "words": words}
            for code, words in sorted(found.items())]


def on_translation(doc, method=None):
    clear_payload()


def add_missing_examples():
    """Add the RC1 examples that are missing; an edited one keeps its edits."""
    added = 0
    for row in frappe.get_file_json(frappe.get_app_path("egid_core", "egid_core", "site_examples.json")):
        if not frappe.db.exists("EGID Site Example", {"kind": row["kind"], "sort_order": row["sort_order"]}):
            frappe.get_doc({"doctype": "EGID Site Example", **row}).insert()
            added += 1
    return added


def seed_examples_once():
    """Show the examples on a new site. After staff delete them, an update never brings them back."""
    if frappe.db.get_default("egid_site_examples_seeded"):
        return
    frappe.flags.egid_seed_examples = True
    try:
        add_missing_examples()
    finally:
        frappe.flags.egid_seed_examples = False
    frappe.db.set_default("egid_site_examples_seeded", "1")


def seed_items_once():
    """Move each built-in list into editable records, once. A list that staff empty later stays empty."""
    done = set(filter(None, (frappe.db.get_default("egid_site_item_kinds_seeded") or "").split(",")))
    # Pages added later name their own group, so an older site receives them once too.
    groups = {}
    for row in frappe.get_file_json(frappe.get_app_path("egid_core", "egid_core", "site_items.json")):
        groups.setdefault(row.pop("seed", None) or row["kind"], []).append(row)
    groups = {group: rows for group, rows in groups.items() if group not in done}
    if not groups:
        return
    frappe.flags.egid_seed_site_items = True
    try:
        for group, rows in groups.items():
            # A list that already holds records was filled before this marker existed.
            if group != rows[0]["kind"] or not frappe.db.exists("EGID Site Item", {"kind": group}):
                for row in rows:
                    if not row.get("item_key") or not frappe.db.exists("EGID Site Item", {"kind": row["kind"], "item_key": row["item_key"]}):
                        frappe.get_doc({"doctype": "EGID Site Item", "published": 1, **row}).insert()
            done.add(group)
    finally:
        frappe.flags.egid_seed_site_items = False
    frappe.db.set_default("egid_site_item_kinds_seeded", ",".join(sorted(done)))
