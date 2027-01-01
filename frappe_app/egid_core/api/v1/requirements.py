"""What a client is looking for: one editable record per client account."""
import frappe
from frappe import _
from frappe.utils import flt

DOCTYPE = "EGID Client Requirement"
CHOICES = ("investor_type", "asset_type", "transaction_type", "industrial_activity", "first_city", "second_city", "funding_status")
NUMBERS = ("minimum_area_sqm", "maximum_budget")
FIELDS = (*CHOICES, *NUMBERS, "details")


@frappe.whitelist(methods=["GET"])
def get_my_requirement():
    from egid_core.security import require_egid_client

    user = require_egid_client("client_requirement_read")
    return frappe.db.get_value(DOCTYPE, {"client_user": user}, FIELDS, as_dict=True) or {}


@frappe.whitelist(methods=["POST"])
def save_my_requirement(requirement):
    from egid_core.security import limit_submissions, require_egid_client

    user = require_egid_client("client_requirement_write")
    values = frappe.parse_json(requirement)
    if not isinstance(values, dict):
        frappe.throw(_("Invalid requirement details."))
    limit_submissions("client_requirement")
    existing = frappe.db.get_value(DOCTYPE, {"client_user": user})
    doc = frappe.get_doc(DOCTYPE, existing) if existing else frappe.new_doc(DOCTYPE)  # a closed section refuses a new one: `control_center.guard_new`
    doc.client_user = user
    for field in CHOICES:
        doc.set(field, str(values.get(field) or "").strip()[:140])
    for field in NUMBERS:
        doc.set(field, flt(values.get(field)))
    doc.details = str(values.get("details") or "").strip()[:2000]
    doc.save(ignore_permissions=True)
    return {"name": doc.name}


# Weights of the criteria a client can fill. Only the filled ones count.
WEIGHTS = {"asset_type": 20, "transaction_type": 20, "city": 20, "minimum_area_sqm": 15, "maximum_budget": 15, "industrial_activity": 10}


def match(need, asset):
    """How far one asset meets a requirement. A value the asset does not record never counts as a match."""
    result = {"matched": [], "unmatched": [], "not_recorded": []}
    earned = total = 0

    def judge(field, known, share):
        nonlocal earned, total
        total += WEIGHTS[field]
        earned += WEIGHTS[field] * share if known else 0
        result["not_recorded" if not known else "matched" if share else "unmatched"].append(field)

    for field in ("asset_type", "transaction_type", "industrial_activity"):
        if need.get(field):
            judge(field, bool(asset.get(field)), int(asset.get(field) == need.get(field)))
    if need.get("first_city") or need.get("second_city"):
        # The alternative city is acceptable, but worth half of the preferred one.
        share = 1 if asset.city == need.get("first_city") or (not need.get("first_city") and asset.city == need.get("second_city")) \
            else 0.5 if asset.city and asset.city == need.get("second_city") else 0
        judge("city", bool(asset.city), share)
        result["alternative_city"] = share == 0.5
    if flt(need.get("minimum_area_sqm")):
        area = flt(asset.area_sqm) or flt(asset.land_area_sqm)
        judge("minimum_area_sqm", bool(area), int(area >= flt(need.get("minimum_area_sqm"))))
    if flt(need.get("maximum_budget")):
        # The budget is in Egyptian pounds; a price in another currency cannot be compared without an approved rate.
        known = bool(flt(asset.asking_price)) and asset.currency == "EGP"
        judge("maximum_budget", known, int(flt(asset.asking_price) <= flt(need.get("maximum_budget"))))
    result["percent"] = round(earned * 100 / total) if total else 0
    return result


def _matches(need):
    assets = frappe.get_all("EGID Industrial Asset", filters={"publication_status": "Published", "verification_status": "Verified"}, limit=0, fields=[
        "name", "asset_title", "title_ar", "title_en", "asset_type", "transaction_type", "industrial_activity", "city",
        "area_sqm", "land_area_sqm", "asking_price", "currency"])
    rows = [{"asset": asset.name, "title_ar": asset.title_ar or asset.asset_title, "title_en": asset.title_en or asset.asset_title,
             "city": asset.city, **match(need, asset)} for asset in assets]
    return sorted((row for row in rows if row["percent"]), key=lambda row: -row["percent"])[:10]


@frappe.whitelist(methods=["GET"])
def get_my_matches():
    """Published assets ordered by how far they meet the client's own requirement."""
    need = get_my_requirement()
    return {"has_requirement": any(need.get(field) for field in (*WEIGHTS, "first_city", "second_city")), "items": _matches(need) if need else []}


@frappe.whitelist(methods=["GET"])
def get_requirement_matches(requirement):
    """The same list for the staff who may read this client's requirement."""
    doc = frappe.get_doc(DOCTYPE, requirement)
    doc.check_permission("read")
    return {"items": _matches(doc)}
