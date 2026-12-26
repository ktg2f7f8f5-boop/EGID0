"""Search-engine metadata, public service pages and sitemap.

Nothing is offered to search engines until an administrator sets `egid_public_indexing` to 1 in
site_config.json at launch. Service pages also need the reviewed "Index" status of their own record.
"""

import frappe
from frappe.utils import cint, escape_html, get_url
from frappe.website.page_renderers.base_renderer import BaseRenderer
from werkzeug.wrappers import Response

SITE_NAME = {
    "ar": "EGID — بوابة مصر للتنمية الصناعية",
    "en": "EGID — Egypt Gate for Industrial Development",
}
LIVE_DESCRIPTION = {
    "ar": "أراضٍ ومصانع وفرص صناعية، ودراسات جدوى وتراخيص وتصميم وتنفيذ وتشغيل، في رحلة واحدة من الفكرة إلى الإنتاج في مصر.",
    "en": "Industrial land, factories and opportunities, with feasibility, licensing, design, construction and operation in one journey from idea to production in Egypt.",
}
PREVIEW_DESCRIPTION = {
    "ar": "معاينة تجريبية لمنظومة EGID — بوابة مصر للتنمية الصناعية. ليست الموقع الرسمي أو منصة تشغيل إنتاجية.",
    "en": "Preview of the EGID system — Egypt Gate for Industrial Development. Not the official site or a production platform.",
}
SERVICE_FIELDS = [
    "service_code", "title_ar", "title_en", "description_ar", "description_en", "deliverables_ar", "deliverables_en",
    "limitations_ar", "limitations_en", "seo_title_ar", "seo_title_en", "meta_description_ar", "meta_description_en",
    "indexing_status", "modified",
]


def indexing_enabled():
    return bool(cint(frappe.conf.get("egid_public_indexing")))


def _robots(allowed):
    return "index, follow" if allowed else "noindex, nofollow"


def _alternates(path, language):
    url_ar = get_url(path)
    url_en = url_ar + "?_lang=en"
    return {"url_ar": url_ar, "url_en": url_en, "canonical": url_en if language == "en" else url_ar}


def homepage(language):
    live = indexing_enabled()
    page = _alternates("/", language)
    page.update({
        "robots": _robots(live),
        "description": (LIVE_DESCRIPTION if live else PREVIEW_DESCRIPTION)[language],
        "image": get_url("/assets/egid_core/portal/icon-512.png"),
    })
    page["structured_data"] = {
        "@context": "https://schema.org", "@type": "Organization", "name": SITE_NAME[language],
        "url": page["url_ar"], "logo": page["image"], "description": page["description"],
    }
    return page


def published_service(service_code):
    from egid_core.api.v1.rc7_catalog import PUBLIC_AVAILABILITY

    rows = frappe.get_all(
        "EGID Service Catalog Item",
        filters={
            "service_code": service_code, "publication_status": "Published",
            "availability_status": ["in", PUBLIC_AVAILABILITY],
        },
        fields=SERVICE_FIELDS, limit=1,
    )
    return rows[0] if rows else None


def service_page(service, language):
    page = _alternates("/services/" + service.service_code, language)
    page["robots"] = _robots(indexing_enabled() and service.indexing_status == "Index")
    return page


def sitemap_entries():
    if not indexing_enabled():
        return []
    from egid_core.api.v1.rc7_catalog import PUBLIC_AVAILABILITY

    entries = [(get_url("/"), None)]
    for row in frappe.get_all(
        "EGID Service Catalog Item",
        filters={
            "publication_status": "Published", "indexing_status": "Index",
            "availability_status": ["in", PUBLIC_AVAILABILITY],
        },
        fields=["service_code", "modified"], order_by="service_code asc",
    ):
        entries.append((get_url("/services/" + row.service_code), row.modified))
    return entries


class SitemapRenderer(BaseRenderer):
    """Replaces Frappe's sitemap, which would list login and other unrelated framework pages."""

    def can_render(self):
        return self.path.strip("/") == "sitemap.xml"

    def render(self):
        rows = "".join(
            "<url><loc>" + escape_html(url) + "</loc>"
            + (f"<lastmod>{modified:%Y-%m-%d}</lastmod>" if modified else "") + "</url>"
            for url, modified in sitemap_entries()
        )
        body = (
            '<?xml version="1.0" encoding="UTF-8"?>'
            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">' + rows + "</urlset>"
        )
        return Response(body, status=200, mimetype="application/xml")
