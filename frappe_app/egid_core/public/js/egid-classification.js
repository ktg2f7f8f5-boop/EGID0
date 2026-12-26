/* A city belongs to one of the listed governorates. */
frappe.ui.form.on("EGID Classification", {
  setup(frm) {
    frm.set_query("governorate", () => ({ filters: { kind: "Governorate" } }));
  },
});
