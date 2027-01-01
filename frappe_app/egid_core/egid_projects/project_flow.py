"""Rules that connect project steps: prerequisites, sub-projects and documented stops."""
import re

import frappe
from frappe import _
from frappe.utils import getdate, today

from egid_core.control_center import pauses, waited
from egid_core.governance import _plain
from egid_core.egid_projects.project_paths import EXCLUDED_STAGES

# What the officer confirmed when a step was finished.
FACTS = ("milestone_title", "title_en", "lifecycle_stage", "responsible_user", "planned_start", "started_on", "target_date", "completed_on", "completed_by", "planned_cost", "delay_reason")
FINISHED = ("Completed", "Cancelled", "Archived")
STEP_CODE = re.compile(r"S(\d+)")
STOP_INPUT = ("cause", "reason", "responsible_party", "responsible_name", "required_action",
              "review_date", "delay_impact", "management_decision")
STOP_REQUIRED = ("cause", "reason", "responsible_party", "required_action", "review_date")
STOP_FIELDS = (*STOP_INPUT, "step_code", "started_on", "started_by", "ended_on", "ended_by", "resume_note")


def dependencies(row):
    return [code.strip() for code in (row.depends_on or "").split(",") if code.strip()]


def assign_step_codes(doc):
    last = max((int(match[1]) for row in doc.milestones or []
                if (match := STEP_CODE.fullmatch(row.step_code or ""))), default=0)
    for row in doc.milestones or []:
        if not row.step_code:
            last += 1
            row.step_code = f"S{last:02d}"


def open_stop(doc, details, step_code=None):
    """Record why the project, or one of its steps, stops. Every answer is required before it stops."""
    details = frappe.parse_json(details) if details else {}
    if not isinstance(details, dict) or any(not str(details.get(field) or "").strip() for field in STOP_REQUIRED):
        frappe.throw(_("To stop work, record the cause, the reason, the responsible party, the required action and a review date."))
    if getdate(details["review_date"]) < getdate(today()):
        frappe.throw(_("The review date cannot be in the past."))
    doc.append("stop_reasons", {
        **{field: details.get(field) for field in STOP_INPUT},
        "step_code": step_code, "started_on": today(), "started_by": frappe.session.user,
    })


def close_stop(doc, note, step_code=None):
    """End the open stop, keeping it as history."""
    rows = [row for row in doc.stop_reasons or [] if not row.ended_on and (row.step_code or None) == step_code]
    if rows and not str(note or "").strip():
        frappe.throw(_("Record how the stop was resolved."))
    for row in rows:
        row.update({"ended_on": today(), "ended_by": frappe.session.user, "resume_note": note})


def _has_open_stop(doc, step_code=None):
    return any(not row.ended_on and (row.step_code or None) == step_code for row in doc.stop_reasons or [])


def _delivered(name):
    state = frappe.db.get_value("EGID Project", name, ["project_status", "project_stage"], as_dict=True)
    # A delivered project keeps the Closed stage when it is archived; a cancelled one never reaches it.
    return bool(state) and (
        state.project_status == "Completed" or (state.project_status == "Archived" and state.project_stage == "Closed"))


def _check_step_graph(doc):
    steps = {row.step_code: dependencies(row) for row in doc.milestones or []}
    if len(steps) != len(doc.milestones or []):
        frappe.throw(_("Two project steps have the same code."))
    for code, needed in steps.items():
        for other in needed:
            if other not in steps or other == code:
                frappe.throw(_("Step {0} depends on a step that does not exist in this project.").format(code))
    done = set()
    while len(done) < len(steps):
        ready = {code for code, needed in steps.items() if code not in done and done.issuperset(needed)}
        if not ready:
            frappe.throw(_("These steps wait for each other. Remove one of the dependencies."))
        done |= ready


def _check_schedule(row, old):
    """Dates in order, no negative cost, and no silent delay."""
    if (row.planned_cost or 0) < 0 or (row.actual_cost or 0) < 0:
        frappe.throw(_("A step cost cannot be negative."))
    if row.planned_start and row.target_date and getdate(row.planned_start) > getdate(row.target_date):
        frappe.throw(_("Step {0} cannot end before it starts.").format(row.step_code))
    if not old:
        return
    reason = (row.delay_reason or "").strip()
    postponed = old.target_date and (not row.target_date or getdate(row.target_date) > getdate(old.target_date))
    if postponed and (not reason or reason == (old.delay_reason or "").strip()):
        frappe.throw(_("Record a new delay reason before moving the date of step {0}.").format(row.step_code))
    finished_late = row.status == "Completed" and old.status != "Completed" and row.target_date \
        and getdate(row.completed_on) > waited(row.target_date, pauses("Projects"), row.creation)
    if finished_late and not reason:
        frappe.throw(_("Step {0} ended after its date. Record the delay reason.").format(row.step_code))


def _check_milestones(doc, previous):
    old_rows = {row.name: row for row in previous.milestones or []} if previous else {}
    by_flow = getattr(frappe.flags, "egid_project_milestone_action", False)
    statuses = {row.step_code: row.status for row in doc.milestones or []}
    kept = {row.name for row in doc.milestones or []}
    if any(name not in kept and old.status not in ("Not Started", "Deferred") for name, old in old_rows.items()):
        frappe.throw(_("A step that has started cannot be removed."), frappe.PermissionError)
    for row in doc.milestones or []:
        old = old_rows.get(row.name)
        _check_schedule(row, old)
        if old and old.status == "Completed" and not by_flow and any(_plain(row, row.meta.get_field(field)) != _plain(old, row.meta.get_field(field)) for field in FACTS):
            frappe.throw(_("Step {0} is finished and confirmed. Only its note and its actual cost can still change.").format(row.step_code), frappe.PermissionError)
        if not old and row.status not in ("Not Started", "Deferred"):
            frappe.throw(_("A new step always starts as Not Started."), frappe.PermissionError)
        if old and not by_flow and (
            (old.depends_on or "") != (row.depends_on or "") or (old.step_code and old.step_code != row.step_code)
        ):
            frappe.throw(_("Step dependencies change only through the project action, with a recorded reason."),
                         frappe.PermissionError)
        if not old or old.status == row.status:
            continue
        if row.status in ("In Progress", "Completed"):
            waiting = [code for code in dependencies(row) if statuses.get(code) != "Completed"]
            if waiting:
                frappe.throw(_("Step {0} cannot start before these steps are completed: {1}").format(
                    row.step_code, ", ".join(waiting)))
            if doc.project_status == "On Hold":
                frappe.throw(_("The project is on hold. Resume it before working on its steps."))
            if doc.prerequisite_project and not _delivered(doc.prerequisite_project):
                frappe.throw(_("This project waits for project {0} to be completed.").format(doc.prerequisite_project))
        if row.status == "Blocked" and not _has_open_stop(doc, row.step_code):
            frappe.throw(_("A step cannot stop without a recorded reason."))


def _check_stops(doc, previous):
    def snapshot(source):
        return {row.name: tuple(str(row.get(field) or "") for field in STOP_FIELDS) for row in source.stop_reasons or []}

    if snapshot(doc) != (snapshot(previous) if previous else {}) and not (
        getattr(frappe.flags, "egid_project_workflow_action", False)
        or getattr(frappe.flags, "egid_project_milestone_action", False)
    ):
        frappe.throw(_("Stop records change only when work stops or resumes."), frappe.PermissionError)
    open_rows = [] if doc.project_status in FINISHED else [row for row in doc.stop_reasons or [] if not row.ended_on]
    doc.open_stops = len(open_rows)
    doc.stop_review_date = min((getdate(row.review_date) for row in open_rows), default=None)


def _check_client(doc, previous):
    """Whoever is written here sees the whole project. Once work has started, only the owner hands it to another account."""
    if previous and previous.client_user and doc.client_user != previous.client_user and previous.project_status not in ("Draft", "Under Review") and not frappe.flags.egid_project_client_action:
        frappe.throw(_("This project already belongs to a client account. Only the owner can hand it to another one."), frappe.PermissionError)


def _check_links(doc, previous):
    if not previous and doc.parent_project and not doc.client_user:
        doc.client_user = frappe.db.get_value("EGID Project", doc.parent_project, "client_user")
    for field in ("parent_project", "prerequisite_project"):
        value = doc.get(field)
        if not value or (previous and previous.get(field) == value):
            continue
        # Follow the chain upwards; reaching this project again would make it wait for itself.
        seen, current = set(), value
        while current and current not in seen:
            if current == doc.name:
                frappe.throw(_("A project cannot be linked to itself, directly or through other projects."))
            seen.add(current)
            current = frappe.db.get_value("EGID Project", current, field)
        if field == "parent_project":
            parent = frappe.db.get_value("EGID Project", value, ["project_status", "client_user"], as_dict=True)
            if parent.project_status in FINISHED:
                frappe.throw(_("A finished project cannot receive sub-projects."))
            if (parent.client_user or None) != (doc.client_user or None):
                frappe.throw(_("A sub-project must belong to the same client account as its main project."),
                             frappe.PermissionError)
    if doc.prerequisite_project and doc.prerequisite_project == doc.parent_project:
        # The main project closes after its sub-projects, so waiting for it would never end.
        frappe.throw(_("A sub-project cannot wait for its own main project."))
    if previous and previous.prerequisite_project and previous.prerequisite_project != doc.prerequisite_project \
            and (not doc.last_status_note or doc.last_status_note == previous.last_status_note):
        frappe.throw(_("Record the reason in the status note before changing the project it waits for."))
    if doc.project_status == "Active" and doc.prerequisite_project and not _delivered(doc.prerequisite_project) and (
        not previous or previous.project_status != "Active"
        or previous.prerequisite_project != doc.prerequisite_project
    ):
        frappe.throw(_("This project waits for project {0} to be completed.").format(doc.prerequisite_project))


def _check_progress(doc, previous, stage_order):
    if not previous:
        return
    if doc.project_stage != previous.project_stage:
        if doc.project_stage in EXCLUDED_STAGES.get(doc.project_type, ()):
            frappe.throw(_("This stage is not part of the path of this project type."))
        if doc.project_status == "On Hold":
            frappe.throw(_("The project is on hold. Resume it before moving to another stage."))
        limit = stage_order.index(doc.project_stage)
        unfinished = [row.step_code for row in doc.milestones or []
                      if stage_order.index(row.lifecycle_stage) < limit and row.status not in ("Completed", "Deferred")]
        if unfinished:
            frappe.throw(_("Complete or defer the earlier steps before moving to this stage: {0}").format(", ".join(unfinished)))
    if doc.project_status != previous.project_status:
        if doc.project_status == "On Hold" and not _has_open_stop(doc):
            frappe.throw(_("A project cannot stop without a recorded reason."))
        if doc.project_status == "Completed" and doc.name:
            open_children = frappe.get_all("EGID Project", filters={
                "parent_project": doc.name, "project_status": ["not in", FINISHED]}, pluck="name")
            if open_children:
                frappe.throw(_("Finish the sub-projects first: {0}").format(", ".join(open_children)))


def validate(doc, previous, stage_order):
    assign_step_codes(doc)
    _check_step_graph(doc)
    _check_client(doc, previous)
    _check_links(doc, previous)
    _check_milestones(doc, previous)
    _check_progress(doc, previous, stage_order)
    _check_stops(doc, previous)
