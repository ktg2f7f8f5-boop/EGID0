"""The 14 approval steps of an opportunity. The number shown to visitors counts recorded checks only."""
import frappe
from frappe import _

from egid_core.governance import refuse_old_page
from egid_core.workflow_flags import preserve_workflow_flags

STEPS = ("Owner Submission", "Identity and Ownership", "Legal Deed", "Survey and Boundaries", "Current Licences", "Utilities and Power",
         "Environmental Requirements", "Civil Defence", "Site Inspection", "Reference Valuation", "Supervisor Review", "Final Document Check",
         "Owner Approval", "Published")
# These follow the record itself. A survey or a licence may also be marked as not needed.
AUTOMATIC = ("Owner Submission", "Survey and Boundaries", "Current Licences", "Published")
SUPERVISOR, OWNER = "Supervisor Review", "Owner Approval"
DONE = ("Passed", "Not Applicable")


def progress(asset, recorded):
    """The result of every step, from the asset's own state and its recorded checks."""
    results = {row.step: row.result for row in recorded}
    facts = {
        "Owner Submission": True,
        "Survey and Boundaries": asset.get("cad_calibration_status") == "Approved" and asset.get("cad_boundary_review_status") == "Verified",
        "Current Licences": asset.get("license_status") in ("valid", "renewed"),
        "Published": asset.get("publication_status") == "Published",
    }
    return [{"step": step, "result": "Passed" if facts.get(step) else results.get(step) or "Not Started"} for step in STEPS]


def approval_status(doc):
    """Whose turn it is: the first step of the record that has no accepted result."""
    waiting = next((row["step"] for row in progress(doc, doc.get("review_steps") or []) if row["result"] not in DONE), None)
    return {SUPERVISOR: "Awaiting Supervisor", OWNER: "Awaiting Owner", "Published": "Approved", None: "Approved"}.get(waiting, "Checks in Progress")


def for_assets(assets):
    recorded = {}
    for row in frappe.get_all("EGID Asset Review Step", filters={"parent": ["in", [asset.name for asset in assets] or [""]], "parenttype": "EGID Industrial Asset"},
                              fields=["parent", "step", "result"], limit=0):
        recorded.setdefault(row.parent, []).append(row)
    return {asset.name: progress(asset, recorded.get(asset.name, [])) for asset in assets}


@frappe.whitelist(methods=["POST"])
def record_step(asset, step, result, note=None):
    """Each check is signed by the role that owns it. The owner decides last, after every earlier step has a result."""
    from egid_core.api.v1.assets import _save_asset_workflow
    from egid_core.security import require_owner_approver, require_project_manager, require_verification_officer

    if step not in STEPS or result not in (*DONE, "Failed"):
        frappe.throw(_("Choose a step and its result from the list."))
    {SUPERVISOR: require_project_manager, OWNER: require_owner_approver}.get(step, require_verification_officer)("industrial_asset_step")
    if step in ("Owner Submission", "Published") or (step in AUTOMATIC and result != "Not Applicable"):
        frappe.throw(_("This step follows the asset record itself and is not entered by hand."))
    if step in (SUPERVISOR, OWNER) and result == "Not Applicable":
        frappe.throw(_("This approval cannot be skipped."))
    note = str(note or "").strip()[:500]
    if result != "Passed" and not note:
        frappe.throw(_("A reason is required."))
    doc = frappe.get_doc("EGID Industrial Asset", asset, for_update=True)
    refuse_old_page(doc)
    if doc.publication_status == "Published":
        frappe.throw(_("Pause publication before changing a published asset review."))
    if doc.submitted_by == frappe.session.user:
        frappe.throw(_("The person who submitted this asset cannot check it."), frappe.PermissionError)
    if step == OWNER and result == "Passed":
        waiting = [row["step"] for row in progress(doc, doc.review_steps)[:STEPS.index(OWNER)] if row["result"] not in DONE]
        if waiting:
            frappe.throw(_("Complete these steps before the owner approval: {0}").format(", ".join(_(name) for name in waiting)))
    row = next((row for row in doc.review_steps if row.step == step), None) or doc.append("review_steps", {"step": step})
    row.update({"result": result, "note": note, "checked_by": frappe.session.user, "checked_on": frappe.utils.now_datetime()})
    # A check that fails, or changes after the owner approved, needs a new owner approval.
    if step != OWNER:
        doc.set("review_steps", [item for item in doc.review_steps if item.step != OWNER])
    with preserve_workflow_flags("egid_asset_step_action"):
        _save_asset_workflow(doc)
    return progress(doc, doc.review_steps)
