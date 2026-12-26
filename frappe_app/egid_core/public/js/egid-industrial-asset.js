/* Only listed activities can classify an asset. */
frappe.ui.form.on("EGID Industrial Asset", {
  setup(frm) {
    frm.set_query("industrial_activity", () => ({ filters: { kind: "Industrial Activity", enabled: 1 } }));
  },
});
