"""The page behind a link to a scheduled report. The link alone opens nothing, see egid_core.report_mail."""
import frappe
from frappe import _

no_cache = 1
sitemap = 0


def get_context(context):
    from egid_core.interface_language import get_interface_language
    from egid_core.report_mail import page

    context.interface_language = frappe.local.lang = get_interface_language()
    context.no_index = 1
    if frappe.session.user == "Guest":
        frappe.local.flags.redirect_location = "/login?" + frappe.utils.urlencode({"redirect-to": "/egid-report?" + frappe.utils.urlencode({"key": frappe.form_dict.get("key") or ""})})
        raise frappe.Redirect
    context.report = page(frappe.form_dict.get("key"))
    context.title = _("Report")
