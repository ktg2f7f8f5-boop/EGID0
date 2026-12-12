app_name = "egid_core"
app_title = "EGID Core"
app_publisher = "EGID"
app_description = "Integrated industrial development, brokerage and project operations"
app_email = ""
app_license = "MIT"

before_install = "egid_core.install.before_install"
after_install = "egid_core.install.after_install"
# Frappe runs this hook after site migrations; keep EGID operational roles deterministic.
after_migrate = "egid_core.install.after_migrate"

# Customer inquiry visibility is owner-scoped; staff queues remain role-controlled.
permission_query_conditions = {
    "EGID Asset Inquiry": "egid_core.permissions.asset_inquiry_query",
}
has_permission = {
    "EGID Asset Inquiry": "egid_core.permissions.asset_inquiry_has_permission",
}

# Frappe Desk is the primary staff/administration interface. Frappe Web Portal is
# the default customer/expert experience. React is outside the current target
# implementation scope; do not add parallel frontend workflows or duplicate ownership.
