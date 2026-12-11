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

# The approved customer experience remains a separate frontend. Frappe Desk is the
# operational back office and authoritative application layer.
