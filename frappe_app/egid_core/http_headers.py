"""Browser protection headers added to every response."""

import frappe

# The interface page also declares its own, stricter script and image sources.
CONTENT_POLICY = "frame-ancestors 'self'; base-uri 'self'; object-src 'self'"


def apply(response, request):
    headers = response.headers
    headers.setdefault("X-Content-Type-Options", "nosniff")
    headers.setdefault("X-Frame-Options", "SAMEORIGIN")
    headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    headers.setdefault("Permissions-Policy", "camera=(), microphone=(), payment=(), usb=()")
    headers.setdefault("Content-Security-Policy", CONTENT_POLICY)
    if frappe.utils.get_url().startswith("https://"):
        headers.setdefault("Strict-Transport-Security", "max-age=31536000")

    from egid_core.seo import indexing_enabled

    path = request.path
    public = path == "/" or path.startswith(("/services/", "/assets/")) or path in ("/robots.txt", "/sitemap.xml")
    if not (public and indexing_enabled()):
        headers.setdefault("X-Robots-Tag", "noindex, nofollow")
