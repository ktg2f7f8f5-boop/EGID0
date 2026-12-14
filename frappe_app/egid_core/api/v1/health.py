import frappe


@frappe.whitelist(allow_guest=True, methods=["GET"])
def get_health():
    """Return a minimal readiness signal without exposing infrastructure details."""
    try:
        frappe.db.sql("SELECT 1")
    except Exception:
        frappe.local.response["http_status_code"] = 503
        return {"service": "egid-core", "status": "unavailable", "database": "unavailable"}

    return {
        "service": "egid-core",
        "status": "available",
        "database": "available",
        "api_version": "v1",
    }
