app_name = "egid_core"
app_title = "EGID Core"
app_publisher = "EGID"
app_description = "Integrated industrial lifecycle platform"
app_email = "engineering@egid.example"
app_license = "MIT"

# Keep the application modular and independent from EGID0's Supabase schema.
# Business permissions must be enforced server-side through Frappe roles and
# DocType permission rules; hiding UI controls is never an authorization boundary.

after_install = "egid_core.install.after_install"
