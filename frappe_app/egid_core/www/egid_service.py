"""Public page of one reviewed and published EGID service."""

import frappe
from frappe.utils import strip_html

no_cache = 1
sitemap = 0


def get_context(context):
    from egid_core import seo
    from egid_core.interface_language import get_interface_language

    context.interface_language = language = frappe.local.lang = get_interface_language()
    service = seo.published_service((frappe.form_dict.get("service_code") or "").strip())
    if not service:
        raise frappe.PageDoesNotExistError

    def text(field):
        return strip_html(service.get(f"{field}_{language}") or service.get(f"{field}_ar") or "").strip()

    context.seo = seo.service_page(service, language)
    context.heading = text("title")
    context.title = text("seo_title") or context.heading + " | EGID"
    context.summary = text("description")
    context.deliverables = text("deliverables")
    context.limitations = text("limitations")
    context.description = text("meta_description") or context.summary[:160]
    context.structured_data = {
        "@context": "https://schema.org", "@type": "Service", "name": context.heading,
        "description": context.description, "url": context.seo["canonical"], "areaServed": "EG",
        "provider": {"@type": "Organization", "name": seo.SITE_NAME[language]},
    }
    context.show_sidebar = False
    context.no_breadcrumbs = True
    return context
