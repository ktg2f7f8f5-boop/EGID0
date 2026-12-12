import frappe


def verify_installation():
    """Small post-test smoke check for the disposable Frappe v16 site."""
    expected = (
        "EGID Industrial Asset", "EGID Asset Inquiry",
        "EGID Brokerage Case", "EGID Brokerage Mandate", "EGID Brokerage Viewing",
        "EGID Brokerage Offer", "EGID Brokerage Deal",
        "EGID Brokerage Commission", "EGID Brokerage Payment Receipt",
    )
    missing = [name for name in expected if not frappe.db.exists("DocType", name)]
    if missing:
        raise RuntimeError("Missing EGID DocTypes: " + ", ".join(missing))

    from egid_core.api.v1.health import get_health
    health = get_health()
    if health.get("status") != "available" or health.get("database") != "available":
        raise RuntimeError("EGID health endpoint did not report an available database")

    return {
        "status": "passed",
        "frappe_version": frappe.__version__,
        "doctypes": list(expected),
        "database": health["database"],
    }
