"""Which site section each step of a visitor or client belongs to. A test fails when a step that writes is added and is not named here."""

# New work: the server refuses it while its section does not work.
SECTION_OF = {
    "requests.create_service_request": "the kind of the request, the section that was named, and the section of the service",
    "requests.request_consultation_slot": "Consulting and Experts",
    "expert_sessions.request_expert_session": "Consulting and Experts",
    "assets.submit_asset": "Opportunities",
    "assets.submit_inquiry": "Opportunities, and Deal Room for a deal",
    "requirements.save_my_requirement": "Opportunities",
    "onboarding.submit_client_onboarding": "Account Registration",
    "messages.send_message": "Messages",
    "partners.send_company_message": "Messages",
}
# Work that is already open goes on while a section is closed.
OPEN_WORK = """
    requests.update_service_request requests.cancel_service_request requests.submit_consultation_transfer_reference messages.mark_read
    brokerage.acknowledge_viewing experts.rate_session expert_sessions.save_expert_availability expert_sessions.delete_expert_availability
    expert_sessions.get_my_expert_availability expert_sessions.get_my_expert_sessions expert_sessions.manage_expert_session notices.mark_all_read
    onboarding.get_client_onboarding_status
""".split()
# An account and its protection are never closed.
ACCOUNT = """
    account_security.get_recovery_options account_security.request_phone_code account_security.confirm_phone_code account_security.get_security_status
    account_security.set_two_step account_security.create_recovery_codes account_security.use_recovery_code account_security.reset_staff_authenticator
    money_seats.update_password money_seats.enter_password_again live_sessions.ended
""".split()
# Steps of the staff, module by module. Each asks for the role itself.
STAFF = {
    "ai_operations": """
    assign_agent_manager review_agent_task review_escalated_agent_task assign_agent_task
    """.split(),
    "ai_team": """
    submit_record decide_record disable_record stop_outside_engines open_agent_runtime close_agent_runtime
    """.split(),
    "assets": """
    review_asset_coordinates review_asset_license review_asset update_inquiry publish_asset pause_asset_publication create_plot18_reference_draft
    review_asset_cad_boundary calculate_asset_cad_calibration
    """.split(),
    "assistant": """
    ask ask_gemini
    """.split(),
    "brokerage": """
    submit_mandate return_mandate approve_mandate transition_viewing open_case_from_inquiry transition_offer complete_deal confirm_deal return_deal
    issue_commission_invoice record_commission_receipt review_commission_receipt_owner_approval reconcile_commission_receipt qualify_brokerage_case
    assign_brokerage_case transition_brokerage_case
    """.split(),
    "company_accounts": """
    submit_company_bank_change review_company_bank_change decide_company_bank_change
    """.split(),
    "compliance": """
    create_license_compliance_record transition_license_compliance_record assign_compliance_responsibility
    """.split(),
    "content": """
    submit_service_for_review review_service_catalog_item publish_service_catalog_item set_service_availability
    """.split(),
    "contracting": """
    submit_for_review review_contractor suspend_contractor issue_boq cancel_boq propose_award decide_award review_drawing decide_handover
    """.split(),
    "deal_rules": """
    set_deal_limit name_deal_substitute end_deal_substitute
    """.split(),
    "documents": """
    approve_template retire_template
    """.split(),
    "experts": """
    decide_review
    """.split(),
    "finance": """
    approve_finance_policy retire_finance_policy
    """.split(),
    "finance_approvals": """
    finance_review_consultation_payment owner_approve_consultation_payment
    """.split(),
    "master_data": """
    submit_customer decide_customer submit_supplier_change review_supplier_change confirm_supplier_exception decide_supplier_change
    """.split(),
    "messages": """
    write_reply submit_reply review_reply approve_reply withdraw_reply
    """.split(),
    "money_seats": """
    ask_for_money_seat decide_money_seat close_money_seat
    """.split(),
    "onboarding": """
    review_client_onboarding suspend_egid_client reinstate_egid_client
    """.split(),
    "partners": """
    submit_company review_company suspend_company assign_request submit_assignment decide_assignment close_assignment pass_to_client return_to_company
    pass_to_company write_to_company
    """.split(),
    "payment_releases": """
    submit_payment_release review_payment_release decide_payment_release withdraw_payment_release pay_release reverse_payment_release
    """.split(),
    "projects": """
    create_egid_project create_project_from_service_request create_project_from_brokerage_deal add_project_reference transition_egid_project
    assign_project_domain_owner add_egid_project_comment assign_egid_project_manager change_project_client update_egid_project_responsibility
    add_egid_project_milestone apply_egid_project_path update_egid_project_milestone
    """.split(),
    "rc7_catalog": """
    seed_rc7_service_catalog_drafts seed_rc7_project_templates review_rc7_reference_template approve_rc7_stage_mapping publish_rc7_reference_template
    """.split(),
    "report_recipients": """
    ask_for_recipient decide_recipient end_recipient cancel_link
    """.split(),
    "requests": """
    transition_service_request confirm_external_provider_agreement upload_private_request_file confirm_service_cost set_consultation_fee
    review_consultation_payment record_consultation_payment confirm_consultation_appointment review_service_request_financials
    approve_service_request_financial_disclosure
    """.split(),
    "role_grants": """
    ask_for_roles decide_role_grant withdraw_role_grant
    """.split(),
    "shared_access": """
    manager_approve owner_decide revoke
    """.split(),
    "site_content": """
    save_texts hide_block show_block save_section delete_section restore_examples remove_examples approve_item
    """.split(),
    "store": """
    add_demo_products remove_demo_products submit_product_for_review review_product publish_product withdraw_product
    """.split(),
    "supplier_payments": """
    submit_supplier_payment review_supplier_payment decide_supplier_payment withdraw_supplier_payment pay_supplier reverse_supplier_payment
    """.split(),
}
# Sections that take no new work of their own. A request that names one of them, or a service that belongs to it, is refused with it.
SHOWN_ONLY = ("Licences", "Projects", "Workspace", "Rooms", "Feasibility Calculator", "Export and Print", "Directories and News")
