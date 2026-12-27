"""Governorates, industrial cities and activities: the editable lists that classify opportunities."""
import re

import frappe
from frappe import _

DOCTYPE = "EGID Classification"
FIELDS = ["name", "kind", "title_ar", "title_en", "governorate"]
ZONE = ["authority", "source_url", "checked_on", "details_ar", "details_en", "allowed_ar", "allowed_en"]
LETTERS = str.maketrans({"أ": "ا", "إ": "ا", "آ": "ا", "ة": "ه", "ى": "ي"})


def _key(text):
    text = re.sub(r"\s+", " ", str(text or "")).strip().casefold().translate(LETTERS)
    return re.sub(r"^al[- ]", "", text)


def ratio_value(title):
    """The number that a building ratio starts with, or None when it is not a real percentage."""
    found = re.match(r"\s*(\d+(?:\.\d+)?)\s*[%٪]", str(title or ""))
    value = float(found.group(1)) if found else 0
    return value if 1 <= value <= 100 else None


def items(enabled_only=True):
    rows = frappe.get_all(DOCTYPE, filters={"enabled": 1} if enabled_only else {}, fields=FIELDS + ZONE,
                          order_by="sort_order asc, creation asc", limit=0)
    # Most rows have no city details, so only the recorded ones travel with every page.
    return [frappe._dict({key: str(value) if key == "checked_on" else value for key, value in row.items() if value or key in FIELDS}) for row in rows]


def find(kind, title, enabled_only=True):
    """Match a title in either language, ignoring the usual spelling variants."""
    key = _key(title)
    return next((row for row in items(enabled_only) if key and row.kind == kind
                 and key in (_key(row.title_ar), _key(row.title_en))), None)


def normalize_location(doc):
    """Store the listed spelling, and refuse a city placed in the wrong governorate.

    A city or governorate that is not listed is kept as written: the city list holds only officially sourced entries.
    """
    if not doc.is_new() and not (doc.has_value_changed("governorate") or doc.has_value_changed("city")):
        return
    governorate = find("Governorate", doc.governorate)
    if governorate:
        doc.governorate = governorate.title_ar
    city = find("Industrial City", doc.city)
    if not city:
        return
    doc.city = city.title_ar
    parent = frappe.db.get_value(DOCTYPE, city.governorate, "title_ar")
    if not doc.governorate:
        doc.governorate = parent
    elif doc.governorate != parent:
        frappe.throw(_("The city {0} belongs to the governorate {1}.").format(doc.city, parent))


def validate_activity(doc):
    if doc.industrial_activity and (doc.is_new() or doc.has_value_changed("industrial_activity")):
        row = frappe.db.get_value(DOCTYPE, doc.industrial_activity, ["kind", "enabled"], as_dict=True)
        if not row or row.kind != "Industrial Activity" or not row.enabled:
            frappe.throw(_("Choose an industrial activity from the list."))


def seed_once():
    """Add the starting lists to a site once. Later updates never bring back what staff removed."""
    if frappe.db.get_default("egid_classification_seeded"):
        return
    data = frappe.get_file_json(frappe.get_app_path("egid_core", "egid_core", "classification_seed.json"))
    frappe.flags.egid_seed_classification = True
    try:
        for order, (title_ar, title_en, cities) in enumerate(data["governorates"], 1):
            parent = _add("Governorate", title_ar, title_en, order)
            for city_order, (city_ar, city_en) in enumerate(cities, 1):
                _add("Industrial City", city_ar, city_en, city_order, parent)
        for order, (title_ar, title_en) in enumerate(data["activities"], 1):
            _add("Industrial Activity", title_ar, title_en, order)
    finally:
        frappe.flags.egid_seed_classification = False
    frappe.db.set_default("egid_classification_seeded", "1")


def seed_added_activities_once():
    """Add the official sectors that the first list lacked, once. A removed one never comes back."""
    if frappe.db.get_default("egid_added_activities_seeded"):
        return
    data = frappe.get_file_json(frappe.get_app_path("egid_core", "egid_core", "classification_seed.json"))
    frappe.flags.egid_seed_classification = True
    try:
        for order, (title_ar, title_en) in enumerate(data["added_activities"], 1):
            # "Other" holds place 8 and stays last.
            _add("Industrial Activity", title_ar, title_en, 100 + order)
        other = find("Industrial Activity", "أخرى", enabled_only=False)
        if other:
            doc = frappe.get_doc(DOCTYPE, other.name)
            doc.sort_order = 999
            doc.save()
    finally:
        frappe.flags.egid_seed_classification = False
    frappe.db.set_default("egid_added_activities_seeded", "1")


def seed_building_ratios_once():
    """Add the starting building ratios of the calculator, once. Staff then add, change or delete them."""
    if frappe.db.get_default("egid_building_ratios_seeded"):
        return
    data = frappe.get_file_json(frappe.get_app_path("egid_core", "egid_core", "classification_seed.json"))
    frappe.flags.egid_seed_classification = True
    try:
        for order, (title_ar, title_en) in enumerate(data["building_ratios"], 1):
            _add("Building Ratio", title_ar, title_en, order)
    finally:
        frappe.flags.egid_seed_classification = False
    frappe.db.set_default("egid_building_ratios_seeded", "1")


def seed_licence_types_once():
    """Add the starting licence types once, then point the older records at them."""
    if frappe.db.get_default("egid_licence_types_seeded"):
        return
    data = frappe.get_file_json(frappe.get_app_path("egid_core", "egid_core", "classification_seed.json"))
    frappe.flags.egid_seed_classification = True
    try:
        for order, (title_ar, title_en) in enumerate(data["licence_types"], 1):
            name = _add("Licence Type", title_ar, title_en, order)
            frappe.db.set_value("EGID License Compliance Record", {"license_type": title_en, "license_class": ["is", "not set"]},
                                "license_class", name, update_modified=False)
    finally:
        frappe.flags.egid_seed_classification = False
    frappe.db.set_default("egid_licence_types_seeded", "1")


def set_licence_type(doc):
    """The managed type decides. A record that gives only the older type name is matched to the list."""
    if not doc.license_class:
        wanted = doc.other_license_type if doc.license_type == "Other" else doc.license_type
        row = find("Licence Type", wanted) if wanted else None
        doc.license_class = row.name if row else None
    if not doc.license_class:
        if not doc.license_type:
            frappe.throw(_("Choose a licence type from the list."))
        return
    row = frappe.db.get_value(DOCTYPE, doc.license_class, ["kind", "enabled", "title_ar", "title_en"], as_dict=True)
    # A type that was switched off stays on the records that already use it.
    if not row or row.kind != "Licence Type" or (not row.enabled and (doc.is_new() or doc.has_value_changed("license_class"))):
        frappe.throw(_("Choose a licence type from the list."))
    known = doc.meta.get_field("license_type").options.split("\n")
    doc.license_type = row.title_en if row.title_en in known else "Other"
    doc.other_license_type = row.title_ar if doc.license_type == "Other" else None


def _add(kind, title_ar, title_en, order, governorate=None):
    existing = find(kind, title_ar, enabled_only=False)
    if existing:
        return existing.name
    return frappe.get_doc({"doctype": DOCTYPE, "kind": kind, "title_ar": title_ar, "title_en": title_en,
                           "governorate": governorate, "sort_order": order}).insert().name
