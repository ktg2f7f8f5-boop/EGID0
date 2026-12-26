/* Frappe Desk actions for the EGID company store review workflow. */
frappe.ui.form.on("EGID Store Product", {
  refresh(frm) {
    if (frm.is_new()) return;
    const manager = frappe.user.has_role("EGID Project Manager");
    const verifier = frappe.user.has_role("EGID Verification Officer");
    const status = frm.doc.publication_status;
    const demo = frm.doc.is_demo;
    if (status !== "Draft" && !demo) frm.disable_form();

    const run = (method, args) => frappe.call({
      method: "egid_core.api.v1.store." + method,
      args: { name: frm.doc.name, ...args },
      freeze: true,
      callback: () => frm.reload_doc(),
    });
    const button = (label, action) => frm.add_custom_button(__(label), action, __("EGID Review"));
    const withReason = (title, action) => () => frappe.prompt(
      [{ fieldname: "reason", label: __("Reason"), fieldtype: "Small Text", reqd: 1 }],
      (values) => action(values.reason), __(title),
    );

    if (status === "Draft" && manager) {
      button(demo ? "Show in store" : "Send for review", () => {
        if (frm.is_dirty()) return frappe.msgprint(__("Save your changes first."));
        run("submit_product_for_review");
      });
    }
    if (status === "In Review" && verifier) {
      const claims = [
        ["stock_status", "stock_status_verified"], ["lead_time_days", "lead_time_verified"],
        ["warranty_months", "warranty_verified"], ["certifications", "certifications_verified"],
      ].filter(([claim]) => frm.doc[claim]);
      const check = (fieldname) => ({ fieldname, label: __(frm.fields_dict[fieldname].df.label), fieldtype: "Check" });
      button("Approve product", () => frappe.prompt(
        [
          { ...check("supplier_identity_verified"), reqd: 1 },
          ...claims.map(([, verified]) => check(verified)),
          { fieldname: "notes", label: __("Internal Review Notes"), fieldtype: "Small Text" },
        ],
        (values) => run("review_product", { decision: "Approved", ...values }), __("Approve product"),
      ));
      button("Return to draft", withReason("Return to draft", (notes) => run("review_product", { decision: "Rejected", notes })));
    }
    if (status === "Approved" && verifier) {
      button("Publish in store", () => frappe.confirm(
        __("Customers will see this product in the store. Publish it?"), () => run("publish_product")));
    }
    if ((status === "Approved" || status === "Published") && (manager || verifier)) {
      button("Withdraw from store", withReason("Withdraw from store", (reason) => run("withdraw_product", { reason })));
    }
  },
});
