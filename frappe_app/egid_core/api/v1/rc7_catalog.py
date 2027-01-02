"""Frappe endpoints for the RC7 content reference and curated service catalog."""
import frappe

from egid_core.workflow_flags import preserve_workflow_flags
from frappe import _
from frappe.utils import cint, strip_html

from egid_core.api.v1.rc7_content import (
    CONTENT_STATUS,
    CONTENT_VERSION,
    DEMO_CONTENT_EXCLUDED,
    GUIDE_SECTIONS,
    OPERATING_WORKFLOWS,
    OPTIONAL_STAGES,
    PROJECT_STAGES,
    SERVICE_CATEGORIES,
    SOURCE_CAPTURED_ON,
    SOURCE_NAME,
)

PUBLIC_AVAILABILITY = ["متاحة", "متاحة بشروط", "إحالة إلى مقدم خارجي معتمد"]
PUBLIC_FIELDS = (
    "name", "service_code", "title_ar", "title_en", "category_ar",
    "category_en", "description_ar", "description_en", "deliverables_ar", "deliverables_en",
    "limitations_ar", "limitations_en", "availability_status",
    "slug_ar", "slug_en", "modified",
)


STAFF_ROLES = {
    "System Manager", "EGID Project Manager", "EGID Verification Officer",
    "EGID Brokerage Officer", "EGID Finance Officer", "EGID Read Only Auditor",
}


def _require_system_manager(action):
    from egid_core.security import require_system_manager
    return require_system_manager(action)


def _is_internal_user():
    user = frappe.session.user
    roles = set(frappe.get_roles(user))
    if user in {"Guest", "Administrator"} or not roles.intersection(STAFF_ROLES):
        return False
    from egid_core.security import has_conflicted_egid_roles
    return not has_conflicted_egid_roles(roles)


@frappe.whitelist(allow_guest=True, methods=["GET"])
def get_reference_catalog(include_internal_fields=0):
    """Return RC7 process templates with explicit draft status; never imply live availability."""
    internal = _is_internal_user()
    stages = []
    for source in PROJECT_STAGES:
        item = {key: value for key, value in source.items()
                if key not in ("reference_duration", "reference_cost", "reference_risk")}
        item["content_status"] = CONTENT_STATUS
        item["review_status"] = "Pending EGID operational/legal review"
        if internal and str(include_internal_fields).lower() in ("1", "true", "yes"):
            item.update({
                "reference_duration": source.get("reference_duration"),
                "reference_cost": source.get("reference_cost"),
                "reference_risk": source.get("reference_risk"),
            })
        stages.append(item)

    import json
    published_stages = []
    published_workflows = []
    if frappe.db.exists("DocType", "EGID Project Stage Template"):
        rows = frappe.get_all(
            "EGID Project Stage Template",
            filters={"publication_status": "Published", "review_status": "Approved",
                     "mapping_status": "Approved", "is_optional": 0},
            fields=["template_code", "sequence", "title_ar", "title_en",
                    "description_ar", "description_en", "mapped_lifecycle_stage",
                    "required_documents_json", "tasks_json", "completion_gate"],
            order_by="sequence asc",
            limit_page_length=50,
        )
        for row in rows:
            row["number"] = row.get("sequence")
            for fieldname in ("required_documents_json", "tasks_json"):
                try:
                    row[fieldname.replace("_json", "")] = json.loads(row.get(fieldname) or "[]")
                except (TypeError, ValueError):
                    row[fieldname.replace("_json", "")] = []
            published_stages.append(row)
    if frappe.db.exists("DocType", "EGID Operating Workflow Template"):
        rows = frappe.get_all(
            "EGID Operating Workflow Template",
            filters={"publication_status": "Published", "review_status": "Approved"},
            fields=["workflow_code", "title_ar", "title_en",
                    "participants_reference", "scope_reference", "steps_json"],
            order_by="workflow_code asc",
            limit_page_length=50,
        )
        for row in rows:
            try:
                row["steps"] = json.loads(row.get("steps_json") or "[]")
            except (TypeError, ValueError):
                row["steps"] = []
            row["scope"] = row.get("scope_reference")
            row["participants"] = row.get("participants_reference")
            published_workflows.append(row)

    return {
        "schema_version": CONTENT_VERSION,
        "source": {"name": SOURCE_NAME, "captured_on": SOURCE_CAPTURED_ON},
        "content_status": CONTENT_STATUS,
        "project_stages": stages,
        "published_project_stages": published_stages,
        "optional_project_stages": OPTIONAL_STAGES,
        "published_operating_workflows": published_workflows,
        "service_categories": SERVICE_CATEGORIES,
        "guide_sections": GUIDE_SECTIONS,
        "operating_workflows": OPERATING_WORKFLOWS,
        "demo_content_excluded": DEMO_CONTENT_EXCLUDED,
        "notice": _(
            "هذه قوالب مرجعية مستخرجة من RC7 ولم تعتمد بعد كإجراءات أو مدد أو أسعار رسمية. "
            "لا تمثل حالة تشغيلية أو موافقة جهة حكومية."
        ),
    }


@frappe.whitelist(allow_guest=True, methods=["GET"])
def get_published_service_catalog(start=0, page_length=50, category=None):
    """Expose only human-reviewed, published service records to the public portal."""
    start = max(cint(start), 0)
    page_length = min(max(cint(page_length), 1), 100)
    filters = {
        "publication_status": "Published",
        "availability_status": ["in", PUBLIC_AVAILABILITY],
    }
    if category:
        filters["category_ar"] = strip_html(str(category)).strip()[:120]

    if not frappe.db.exists("DocType", "EGID Service Catalog Item"):
        return {"items": [], "start": start, "page_length": page_length}

    rows = frappe.get_all(
        "EGID Service Catalog Item",
        filters=filters,
        fields=list(PUBLIC_FIELDS),
        order_by="category_ar asc, title_ar asc",
        start=start,
        page_length=page_length,
    )
    return {"items": _clean(rows), "start": start, "page_length": page_length}


@frappe.whitelist(allow_guest=True, methods=["GET"])
def get_stopped_services():
    """Published services that take no new request now, each with its state and the text for visitors."""
    from egid_core.control_center import SERVICE_STATES, still_to_come, texts_of

    rows = _clean(frappe.get_all("EGID Service Catalog Item", filters={"publication_status": "Published", "availability_status": ["not in", PUBLIC_AVAILABILITY]},
                                 fields=[*PUBLIC_FIELDS, "returns_on"], order_by="category_ar asc, title_ar asc", limit=100))
    for row in rows:
        row["state"], row["returns_on"] = SERVICE_STATES[row.availability_status], still_to_come(row.returns_on)
        row.update(texts_of(frappe._dict(status=row["state"])))
    return {"items": rows}


def _clean(rows):
    for row in rows:
        row["description_ar"] = strip_html(row.get("description_ar") or "")
        row["description_en"] = strip_html(row.get("description_en") or "")
        row["deliverables_ar"] = strip_html(row.get("deliverables_ar") or "")
        row["deliverables_en"] = strip_html(row.get("deliverables_en") or "")
        row["limitations_ar"] = strip_html(row.get("limitations_ar") or "")
        row["limitations_en"] = strip_html(row.get("limitations_en") or "")
    return rows


@frappe.whitelist(methods=["POST"])
def seed_rc7_service_catalog_drafts():
    """Idempotently import missing RC7 service categories as unpublished Frappe drafts."""
    _require_system_manager("rc7_service_catalog_seed")

    created, existing = [], []
    for item in SERVICE_CATEGORIES:
        code = item["code"]
        found = frappe.db.get_value("EGID Service Catalog Item", {"service_code": code}, "name")
        if found:
            existing.append(found)
            continue
        doc = frappe.get_doc({
            "doctype": "EGID Service Catalog Item",
            "service_code": code,
            "title_ar": item["title_ar"],
            "title_en": item["title_en"],
            "category_ar": item["category_ar"],
            "category_en": item["category_en"],
            "description_ar": item["description_ar"],
            "description_en": item["description_en"],
            "availability_status": "قيد الإعداد",
            "availability_reason": "Imported from RC7 reference; EGID must confirm scope, delivery model and availability.",
            "publication_status": "Draft",
            "indexing_status": "Noindex",
            "schema_type": "None",
        })
        doc.insert(ignore_permissions=True)
        created.append(doc.name)

    return {
        "created": created,
        "already_present": existing,
        "created_count": len(created),
        "existing_count": len(existing),
        "publication_status": "Draft",
        "availability_status": "قيد الإعداد",
        "message": _("No service was approved or published by this import."),
    }


@frappe.whitelist(methods=["POST"])
def seed_rc7_project_templates():
    """Import RC7 stage and workflow templates as governed, unpublished Frappe records."""
    _require_system_manager("rc7_project_template_seed")

    import json
    from egid_core.api.v1.rc7_content import OPTIONAL_STAGES

    stage_mapping = {
        1: "Opportunity",
        2: "Pre-Feasibility",
        3: "Site Selection / Land / Facility Acquisition",
        4: "Feasibility / Design & Engineering",
        5: "Licensing",
        6: "Construction & Installation",
        7: "Procurement",
        8: "Licensing / Pre-Operation",
        9: "Operation",
        10: "Pre-Operation",
        11: "Operation",
        12: "Operation",
        13: "Expansion",
        14: "Closed",
    }
    created_stages, existing_stages = [], []
    stage_rows = [
        {**row, "template_code": "RC7-STAGE-%02d" % row["number"],
         "sequence": row["number"], "is_optional": 0,
         "mapped_lifecycle_stage": stage_mapping[row["number"]]}
        for row in PROJECT_STAGES
    ]
    stage_rows.extend([
        {
            "template_code": row["id"].replace("OPT-", "RC7-OPTIONAL-"),
            "sequence": 100 + index,
            "is_optional": 1,
            "title_ar": row["title_ar"],
            "title_en": row["title_en"],
            "description_ar": row["description_ar"],
            "description_en": row["description_en"],
            "documents": [],
            "tasks": [row["description_ar"]],
            "completion_gate": "يحدد مدير المشروع بوابة الإنجاز بعد مراجعة نطاق المشروع.",
            "owner_reference": "يحدد بعد المراجعة",
            "authority_reference": "يحدد بعد المراجعة",
            "mapped_lifecycle_stage": "Procurement / Operation / Expansion — mapping review required",
            "reference_duration": "",
            "reference_cost": "",
            "reference_risk": "",
            "source_label": SOURCE_NAME,
            "source_url": "",
        }
        for index, row in enumerate(OPTIONAL_STAGES, start=1)
    ])

    for row in stage_rows:
        code = row["template_code"]
        found = frappe.db.get_value("EGID Project Stage Template", {"template_code": code}, "name")
        if found:
            existing_stages.append(found)
            continue
        doc = frappe.get_doc({
            "doctype": "EGID Project Stage Template",
            "template_code": code,
            "sequence": row["sequence"],
            "is_optional": row["is_optional"],
            "title_ar": row["title_ar"],
            "title_en": row.get("title_en"),
            "description_ar": row["description_ar"],
            "description_en": row.get("description_en"),
            "owner_reference": row.get("owner_reference"),
            "authority_reference": row.get("authority_reference"),
            "required_documents_json": json.dumps(row.get("documents", []), ensure_ascii=False),
            "tasks_json": json.dumps(row.get("tasks", []), ensure_ascii=False),
            "completion_gate": row.get("completion_gate"),
            "mapped_lifecycle_stage": row.get("mapped_lifecycle_stage"),
            "mapping_status": "Pending Review",
            "reference_duration": row.get("reference_duration"),
            "reference_cost": row.get("reference_cost"),
            "reference_risk": row.get("reference_risk"),
            "source_label": row.get("source_label"),
            "source_url": row.get("source_url"),
            "publication_status": "Draft",
            "indexing_status": "Noindex",
            "review_status": "Pending Review",
            "review_notes": "Imported from RC7; mapping, legal content, authority, cost and duration require EGID review.",
        })
        doc.insert(ignore_permissions=True)
        created_stages.append(doc.name)

    created_workflows, existing_workflows = [], []
    for row in OPERATING_WORKFLOWS:
        code = "RC7-" + row["code"]
        found = frappe.db.get_value("EGID Operating Workflow Template", {"workflow_code": code}, "name")
        if found:
            existing_workflows.append(found)
            continue
        doc = frappe.get_doc({
            "doctype": "EGID Operating Workflow Template",
            "workflow_code": code,
            "title_ar": row["title_ar"],
            "title_en": row["title_en"],
            "participants_reference": row["participants"],
            "scope_reference": row["scope"],
            "steps_json": json.dumps(row["steps"], ensure_ascii=False),
            "publication_status": "Draft",
            "indexing_status": "Noindex",
            "review_status": "Pending Review",
            "review_notes": "Imported from RC7; confirm ownership, handoffs, permissions and actual Frappe workflow before adoption.",
        })
        doc.insert(ignore_permissions=True)
        created_workflows.append(doc.name)

    return {
        "created_stage_templates": created_stages,
        "existing_stage_templates": existing_stages,
        "created_workflow_templates": created_workflows,
        "existing_workflow_templates": existing_workflows,
        "stage_templates_created_count": len(created_stages),
        "workflow_templates_created_count": len(created_workflows),
        "publication_status": "Draft",
        "indexing_status": "Noindex",
        "mapping_status": "Pending Review",
        "message": _("No project workflow, stage mapping or public content was activated by this import."),
    }


@frappe.whitelist(methods=["POST"])
def review_rc7_reference_template(doctype, name, decision, note=None):
    """System Manager review gate for imported stage/workflow templates."""
    _require_system_manager("rc7_reference_review")
    allowed_doctypes = {"EGID Project Stage Template", "EGID Operating Workflow Template"}
    if doctype not in allowed_doctypes:
        frappe.throw(_("Unsupported reference template type."))
    if decision not in ("Approved", "Rejected"):
        frappe.throw(_("Decision must be Approved or Rejected."))

    doc = frappe.get_doc(doctype, name)
    if doc.publication_status not in ("Draft", "In Review"):
        frappe.throw(_("Only draft or in-review reference templates can be reviewed."))
    from egid_core.governance import refuse_self_approval
    refuse_self_approval(doc, last_step=False)
    doc.review_status = decision
    doc.publication_status = "Approved" if decision == "Approved" else "Archived"
    if doctype == "EGID Project Stage Template" and decision == "Approved":
        if doc.mapping_status != "Approved":
            frappe.throw(_("The V16 lifecycle mapping must be approved separately before approving this stage template."))
    if note:
        doc.review_notes = note
    with preserve_workflow_flags("egid_rc7_review_action"):
        doc.save(ignore_permissions=True)

    doc.add_comment("Edit", _("RC7 reference template {0} by {1}.").format(
        decision, frappe.session.user))
    return {"name": doc.name, "doctype": doctype,
            "review_status": doc.review_status, "publication_status": doc.publication_status}


@frappe.whitelist(methods=["POST"])
def approve_rc7_stage_mapping(name, decision, note=None):
    """Approve/reject the proposed mapping without changing canonical project states."""
    _require_system_manager("rc7_stage_mapping_approval")
    if decision not in ("Approved", "Rejected"):
        frappe.throw(_("Mapping decision must be Approved or Rejected."))
    if decision == "Rejected" and not (note or "").strip():
        frappe.throw(_("A reason is required."))
    doc = frappe.get_doc("EGID Project Stage Template", name)
    if doc.publication_status not in ("Draft", "In Review"):
        frappe.throw(_("Only an unpublished stage template can be mapped."))
    if decision == "Approved" and not doc.mapped_lifecycle_stage:
        frappe.throw(_("A V16 lifecycle mapping is required."))
    doc.mapping_status = decision
    if note:
        existing = (doc.review_notes or "").strip()
        doc.review_notes = (existing + "\n" if existing else "") + note
    with preserve_workflow_flags("egid_rc7_mapping_action"):
        doc.save(ignore_permissions=True)

    return {"name": doc.name, "mapping_status": doc.mapping_status,
            "project_lifecycle_unchanged": True}


@frappe.whitelist(methods=["POST"])
def publish_rc7_reference_template(doctype, name, allow_indexing=0):
    """Publish only a separately reviewed template; stage mapping approval is mandatory."""
    _require_system_manager("rc7_reference_publication")
    allowed_doctypes = {"EGID Project Stage Template", "EGID Operating Workflow Template"}
    if doctype not in allowed_doctypes:
        frappe.throw(_("Unsupported reference template type."))
    doc = frappe.get_doc(doctype, name)
    if doc.publication_status != "Approved" or doc.review_status != "Approved":
        frappe.throw(_("Only approved reference templates can be published."))
    if doctype == "EGID Project Stage Template" and doc.mapping_status != "Approved":
        frappe.throw(_("Approve the V16 lifecycle mapping before publishing this stage template."))
    doc.publication_status = "Published"
    doc.indexing_status = "Index" if str(allow_indexing).lower() in ("1", "true", "yes") else "Noindex"
    with preserve_workflow_flags("egid_rc7_publication_action"):
        doc.save(ignore_permissions=True)

    doc.add_comment("Edit", _("RC7 reference template published by {0}.").format(frappe.session.user))
    return {"name": doc.name, "doctype": doctype,
            "publication_status": doc.publication_status,
            "indexing_status": doc.indexing_status}
