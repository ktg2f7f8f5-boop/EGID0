frappe.ui.form.on("EGID Brokerage Payment Receipt", {
  refresh(frm) {
    const authorized = frappe.user.has_role("System Manager") ||
      frappe.user.has_role("EGID Finance Officer");
    if (!authorized || frm.is_new() ||
        frm.doc.reconciliation_status !== "Pending Reconciliation") {
      return;
    }

    frm.add_custom_button(__("Confirm Settlement"), () => {
      frappe.call({
        method: "egid_core.api.v1.brokerage.reconcile_commission_receipt",
        args: {name: frm.doc.name, reconciliation_status: "Reconciled"},
        freeze: true,
        freeze_message: __("Recording verified settlement…")
      }).then(() => frm.reload_doc());
    }, __("Finance"));

    frm.add_custom_button(__("Reject Settlement"), () => {
      frappe.call({
        method: "egid_core.api.v1.brokerage.reconcile_commission_receipt",
        args: {name: frm.doc.name, reconciliation_status: "Rejected"},
        freeze: true,
        freeze_message: __("Updating settlement review…")
      }).then(() => frm.reload_doc());
    }, __("Finance"));
  }
});
