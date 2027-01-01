import re

import frappe
from frappe import _

from egid_core.ai_team import AIRecord, refuse_secrets


class EGIDAIAnswer(AIRecord):
    """One ready answer that the visitor guide and the staff assistants give."""

    def check(self):
        words = [word.strip() for word in re.split(r"[,،\n]", self.keywords or "")]
        self.keywords = ", ".join(dict.fromkeys(word for word in words if len(word) > 1))
        if not self.keywords:
            frappe.throw(_("Write at least one keyword."))
        refuse_secrets(self.answer_ar, self.answer_en)
        self.check_replacement()
