/* The licence type comes from the managed list only. */
frappe.ui.form.on("EGID License Compliance Record", {
  setup: (frm) => frm.set_query("license_class", () => ({ filters: { kind: "Licence Type", enabled: 1 } })),
});
