from frappe.utils import getdate, nowdate

from egid_core.egid_projects.controlled_record import ControlledRecord


class EGIDContractor(ControlledRecord):
    """A contractor may bid only while an independent review holds them qualified."""

    WORKFLOW_FIELDS = ("status", "qualified_until", "submitted_by", "decided_by", "decided_on", "decision_note")

    @property
    def is_qualified(self):
        return self.status == "Qualified" and bool(self.qualified_until) and getdate(self.qualified_until) >= getdate(nowdate())
