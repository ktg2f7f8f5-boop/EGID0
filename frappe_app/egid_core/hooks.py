app_name = "egid_core"
app_title = "EGID Core"
app_publisher = "EGID"
app_description = "Integrated industrial lifecycle platform"
app_license = "MIT"

# Keep the application modular and independent from EGID0's Supabase schema.
# Business permissions must be enforced server-side through Frappe roles and
# DocType permission rules; hiding UI controls is never an authorization boundary.

before_install = "egid_core.install.ensure_roles"
after_install = "egid_core.install.after_install"
after_migrate = "egid_core.install.after_migrate"

# Record-level authorization: server-side enforcement, not UI-only controls.
permission_query_conditions = {
    "Industrial Property": "egid_core.permissions.industrial_property_query",
    "Service Request": "egid_core.permissions.service_request_query",
    "Audit Event": "egid_core.permissions.audit_event_query",
    "Industrial Project": "egid_core.permissions.industrial_project_query",
    "Organization": "egid_core.permissions.organization_query",
    "Organization Member": "egid_core.permissions.organization_member_query",
    "Investor Profile": "egid_core.permissions.investor_profile_query",
    "Expert Provider": "egid_core.permissions.expert_provider_query",
    "Project Phase": "egid_core.permissions.project_phase_query",
    "Project Task": "egid_core.permissions.project_task_query",
    "Consultation Booking": "egid_core.permissions.consultation_booking_query",
    "Payment Reference": "egid_core.permissions.payment_reference_query",
}

has_permission = {
    "Industrial Property": "egid_core.permissions.industrial_property_has_permission",
    "Service Request": "egid_core.permissions.service_request_has_permission",
    "Audit Event": "egid_core.permissions.audit_event_has_permission",
    "Industrial Project": "egid_core.permissions.industrial_project_has_permission",
    "Organization": "egid_core.permissions.organization_has_permission",
    "Organization Member": "egid_core.permissions.organization_member_has_permission",
    "Investor Profile": "egid_core.permissions.investor_profile_has_permission",
    "Expert Provider": "egid_core.permissions.expert_provider_has_permission",
    "Project Phase": "egid_core.permissions.project_phase_has_permission",
    "Project Task": "egid_core.permissions.project_task_has_permission",
    "Consultation Booking": "egid_core.permissions.consultation_booking_has_permission",
    "Payment Reference": "egid_core.permissions.payment_reference_has_permission",
}


# Portal users receive a dedicated least-privilege role at account creation.
doc_events = {
    "User": {
        "after_insert": "egid_core.permissions.assign_egid_customer_role",
    }
}
