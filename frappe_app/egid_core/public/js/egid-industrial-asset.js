/* Only listed activities can classify an asset. A calculated plot can be drawn, shown on the map, printed and exported. */
frappe.ui.form.on("EGID Industrial Asset", {
  setup(frm) {
    frm.set_query("industrial_activity", () => ({ filters: { kind: "Industrial Activity", enabled: 1 } }));
  },
  refresh(frm) {
    if (frm.is_new()) return;
    frm.add_custom_button(__("Plot Drawing and Map"), () => frappe.require("/assets/egid_core/portal/frontend/egid-plot.js", () => {
      const tools = window.EGIDPlot, lang = frappe.boot.lang === "en" ? "en" : "ar", style = "btn btn-default btn-sm";
      const plot = tools.fromAsset(frm.doc, { lang, button: style });
      const dialog = new frappe.ui.Dialog({ title: __("Plot Drawing and Map"), size: "large", fields: [{ fieldname: "plot", fieldtype: "HTML" }] });
      const box = dialog.fields_dict.plot.$wrapper;
      box.html(plot ? tools.html(plot) : `<p>${__("This asset has no calculated boundary yet. Calibrate it from the asset review page.")}</p>
        ${tools.links(frm.doc.latitude, frm.doc.longitude, frm.doc.asset_title, lang, style)}`);
      dialog.show();
      dialog.$wrapper.one("shown.bs.modal", () => plot && tools.mount(box[0], plot));
    }));
    if (frappe.user.has_role(["EGID Verification Officer", "System Manager"])) frm.add_custom_button(__("Asset Review"), () => frappe.set_route("egid-asset-review"));
  },
});
