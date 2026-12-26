/* Restore or remove the example records shown on the public site. */
frappe.listview_settings["EGID Site Example"] = {
  onload(listview) {
    if (!["EGID Project Manager", "EGID Owner", "System Manager"].some((role) => frappe.user.has_role(role))) return;
    const run = (method, message) => frappe.call({
      method: "egid_core.api.v1.site_content." + method,
      type: "POST",
      freeze: true,
      callback(response) {
        frappe.show_alert(message(response.message));
        listview.refresh();
      },
    });
    listview.page.add_inner_button(__("Restore examples"), () =>
      run("restore_examples", (result) => __("Added: {0}", [result.added])));
    listview.page.add_inner_button(__("Remove all examples"), () =>
      frappe.confirm(__("Remove all examples from the site?"), () =>
        run("remove_examples", (result) => __("Deleted: {0}", [result.deleted]))));
  },
};
