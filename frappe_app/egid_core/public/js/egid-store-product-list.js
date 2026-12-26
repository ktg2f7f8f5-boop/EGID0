/* Demo product actions for the EGID company store. */
frappe.listview_settings["EGID Store Product"] = {
  onload(listview) {
    if (!frappe.user.has_role("EGID Project Manager")) return;
    const run = (method, message) => frappe.call({
      method: "egid_core.api.v1.store." + method,
      type: "POST",
      freeze: true,
      callback(response) {
        frappe.show_alert(message(response.message));
        listview.refresh();
      },
    });
    listview.page.add_inner_button(__("Add demo products"), () =>
      run("add_demo_products", (result) => __("Added: {0}", [result.added])));
    listview.page.add_inner_button(__("Remove demo products"), () =>
      frappe.confirm(__("Remove all demo products from the store?"), () =>
        run("remove_demo_products", (result) =>
          __("Deleted: {0}. Hidden because customers requested them: {1}", [result.deleted, result.hidden]))));
  },
};
