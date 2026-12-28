"""Two pages of Frappe show what stands in no table of their own, so the rules of the records did not reach them."""
import frappe
from frappe import _
from frappe.core.doctype.audit_trail.audit_trail import AuditTrail
from frappe.core.doctype.rq_job.rq_job import RQJob


def _names_only(job):
    """The contents of a waiting message are for its receiver: sign-in codes stand in them. Name, queue and state are enough to look after the jobs."""
    if frappe.session.user != "Administrator":
        job.arguments = job.exc_info = None
    return job


class NamedJob(RQJob):
    def load_from_db(self):
        super().load_from_db()
        _names_only(self)

    @staticmethod
    def get_list(filters=None, start=0, page_length=20, order_by="creation desc", fields=None, as_list=False, **kwargs):
        jobs = [_names_only(job) for job in RQJob.get_list(filters=filters, start=start, page_length=page_length, order_by=order_by)]
        return [[job.get(field) if isinstance(field, str) else None for field in fields or ["name"]] for job in jobs] if as_list else jobs


class FairComparison(AuditTrail):
    def get_amended_documents(self):
        from egid_core.refusals import record

        names = super().get_amended_documents()
        for name in {self.document, *names}:
            if not frappe.has_permission(self.doctype_name, "read", doc=name):
                reason = _("Only records that you may open are compared.")
                record("comparison", reason, record_type=self.doctype_name, record_name=name)
                frappe.throw(reason, frappe.PermissionError)
        return names
