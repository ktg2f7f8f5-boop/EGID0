import re

import frappe
from frappe import _

from egid_core.ai_team import OUTSIDE, STAFF_ROLES, AIRecord, private_words, refuse_secrets


class EGIDAIAssistant(AIRecord):
    """One assistant or agent: its engine, model, words, people and limits. Nothing here gives it power to act."""

    def check(self):
        for field in ("title_ar", "title_en", "model", "runtime_agent_id"):
            self.set(field, (self.get(field) or "").strip())
        if self.provider == "EGID Knowledge":
            self.model = ""
        elif self.kind == "Visitor Guide":
            frappe.throw(_("The visitor guide answers from the ready answers only."))
        if self.model and not re.fullmatch(r"[A-Za-z0-9._-]{1,80}", self.model):
            frappe.throw(_("The model name is not valid."))
        if self.kind != "Agent":
            self.runtime_agent_id = ""
        if self.runtime_agent_id and not re.fullmatch(r"[a-z0-9_]{2,64}", self.runtime_agent_id):
            frappe.throw(_("The agent service ID may hold small English letters, numbers and _ only."))
        if {row.role for row in self.roles} - STAFF_ROLES:
            frappe.throw(_("Choose EGID staff roles only. Clients, experts and companies cannot use an internal assistant."))
        refuse_secrets(self.mission, self.deliverables, self.boundaries, self.instructions)
        if self.provider in OUTSIDE:
            texts = (self.title_en, self.purpose_en, self.mission, self.deliverables, self.boundaries, self.instructions)
            if any(map(private_words(), filter(None, texts))):
                frappe.throw(_("These words go to an outside engine. Remove contact details and the names of clients and companies first."))
        self.check_replacement()
