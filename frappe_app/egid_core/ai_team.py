"""The assistants, agents and ready answers of EGID as records that staff change, replace, enable, disable and delete.

The AI operations manager prepares, the owner enables, and stopping is immediate. The fixed safety rules in
api/v1/assistant.py always come first: a record can add words to them and can never remove them.
"""
import re

import frappe
from frappe import _

from egid_core.api.v1.assistant import INTERNAL_ASSISTANT_ROLES as STAFF_ROLES
from egid_core.contact_filter import _plain, find_contacts
from egid_core.egid_projects.controlled_record import ControlledRecord
from egid_core.workflow_flags import preserve_workflow_flags

ASSISTANT, ANSWER = "EGID AI Assistant", "EGID AI Answer"
OUTSIDE = ("OpenAI", "Gemini")
SECRET = re.compile(r"\b(?:sk-[\w-]{12,}|AIza[\w-]{20,}|gh[pousr]_\w{20,})|-----BEGIN |\bBearer\s+[\w.-]{12,}", re.IGNORECASE)
ANSWERS_LIMIT = 8000
CLIENT_NAMES = {
    "EGID Client Onboarding": ("applicant_name", "company_name"), "EGID Client Company": ("company_name",),
    "EGID Service Request": ("contact_name", "company_name"), "EGID Asset Inquiry": ("contact_name",),
    "EGID Partner Company": ("company_name", "representative_name"),
}


def refuse_secrets(*texts):
    if any(SECRET.search(text or "") for text in texts):
        frappe.throw(_("This text holds a secret key. Keys belong in the server settings only."))


def _words(text):
    return " " + " ".join(re.findall(r"\w+", _plain(text).casefold())) + " "


def private_words():
    """A check for one request: does a text hold contact details, or the name of a client or a company that EGID has on record?

    Only names of two words or more count. A single first name is also an ordinary word, so staff are asked to leave it out.
    """
    names = {name for doctype, fields in CLIENT_NAMES.items() for field in fields for name in frappe.get_all(doctype, pluck=field, distinct=True, limit=0)}
    names.update(frappe.get_all("User", {"user_type": "Website User", "name": ["not in", ["Guest"]]}, pluck="full_name", limit=0))
    names = {words for words in map(_words, filter(None, names)) if len(words.split()) > 1}

    def check(text, earlier=()):
        words = _words(text)
        return bool(find_contacts(text, earlier)) or any(name in words for name in names)

    return check


class AIRecord(ControlledRecord):
    WORKFLOW_FIELDS = ("status", "submitted_by", "decided_by", "decided_on", "decision_note")
    EDITABLE = DELETABLE = ("Draft", "Returned", "Disabled")

    def require_editor(self, action):
        from egid_core.api.v1.ai_operations import _require_manager_admin

        return _require_manager_admin()

    def check_replacement(self):
        if self.replaces and self.replaces == self.name:
            frappe.throw(_("A record cannot replace itself."))


def _may_use(row, roles):
    allowed = set(frappe.get_all("Has Role", {"parenttype": ASSISTANT, "parent": row.name}, pluck="role"))
    return not allowed or bool(allowed & set(roles))


def available(roles):
    """The enabled assistants that these roles may use, without their inner instructions."""
    rows = frappe.get_all(ASSISTANT, {"status": "Enabled", "kind": ["!=", "Visitor Guide"]},
                          ["name", "title_ar", "title_en", "kind", "provider", "purpose_ar", "purpose_en"], order_by="sort_order asc, creation asc", limit=0)
    return [row for row in rows if _may_use(row, roles)]


def pick(provider, name, roles):
    """The record that answers this question, or None. One that the owner has not enabled answers nobody, not even as a trial."""
    if name:
        row = frappe.db.get_value(ASSISTANT, {"name": str(name), "provider": provider}, ["name", "status"], as_dict=True)
        if not row or row.status != "Enabled" or not _may_use(row, roles):
            return None
        chosen = row.name
    else:
        chosen = next((row.name for row in available(roles) if row.provider == provider and row.kind == "Personal Assistant"), None)
    if not chosen:
        return None
    doc = frappe.get_doc(ASSISTANT, chosen)
    parts = [("Role", doc.title_en), ("Mission", doc.mission or doc.purpose_en), ("Deliverables", doc.deliverables),
             ("Boundaries", doc.boundaries), ("Extra instructions", doc.instructions)]
    return {"name": doc.name, "model": doc.model or None, "daily_limit": doc.daily_limit or 0,
            "instructions": "\n".join(f"{label}: {text.strip()}" for label, text in parts if (text or "").strip())}


def ready_answers(*audiences):
    return frappe.get_all(ANSWER, {"status": "Enabled", "audience": ["in", audiences]},
                          ["title_ar", "title_en", "keywords", "answer_ar", "answer_en", "route"], order_by="sort_order asc, creation asc", limit=0)


def answers_text(language, is_private):
    """The ready answers as approved knowledge for an outside engine, up to a fixed length. One with private words stays here."""
    text = ""
    for row in ready_answers("Visitors", "Staff", "Visitors and Staff"):
        line = f"- {row['title_' + language]}: {row['answer_' + language]}\n"
        if is_private(line):
            continue
        if len(text) + len(line) > ANSWERS_LIMIT:
            break
        text += line
    return text


def agent_is_enabled(agent_id):
    return bool(frappe.db.exists(ASSISTANT, {"kind": "Agent", "runtime_agent_id": agent_id, "status": "Enabled"}))


def seed_once():
    """Add the starting assistants, agents and answers once. What staff change or delete never comes back.

    The guides that already answer from EGID's own words start enabled. Everything with an outside engine starts as a draft.
    """
    if frappe.db.get_default("egid_ai_team_seeded"):
        return
    data = frappe.get_file_json(frappe.get_app_path("egid_core", "egid_operations", "ai_team_seed.json"))
    with preserve_workflow_flags("egid_contracting_action"):
        for doctype, rows in ((ASSISTANT, data["assistants"]), (ANSWER, data["answers"])):
            for order, row in enumerate(rows, 1):
                frappe.get_doc({"doctype": doctype, "sort_order": order * 10, "status": "Draft", **row}).insert(ignore_permissions=True)
    frappe.db.set_default("egid_ai_team_seeded", "1")
