/* Top management: decisions that wait, then the state of the whole work. The server decides what each role may see. */
frappe.pages["egid-management"].on_page_load = (wrapper) => {
  const page = frappe.ui.make_app_page({ parent: wrapper, title: __("Management Dashboard"), single_column: true });
  const safe = (value) => frappe.utils.escape_html(String(value ?? ""));
  const body = document.createElement("div");
  body.className = "egid-management";
  page.body.append(body);
  let lists = [];

  const card = (item, waiting) => {
    const look = `egid-management__card${item.alert ? " is-alert" : waiting && item.count ? " is-waiting" : ""}`;
    const inside = `<span>${safe(__(item.label))}</span><strong>${safe(item.count)}</strong>`;
    if (!item.doctype) return `<div class="${look}">${inside}</div>`;
    lists.push(item);
    return `<button type="button" class="${look}" data-list="${lists.length - 1}">${inside}</button>`;
  };
  const section = (title, items, waiting) => `<section><h4>${safe(title)}</h4><div class="egid-management__cards">${items.map((item) => card(item, waiting)).join("")}</div></section>`;

  const load = () => frappe.call({ method: "egid_core.api.v1.management.get_management_overview", type: "GET" }).then(({ message }) => {
    lists = [];
    const waiting = message.decisions.filter((item) => item.count);
    const closed = message.closed.map((row) => row.section);
    body.innerHTML = (message.decisions.length ? waiting.length ? section(__("Waiting for your decision"), waiting, true)
      : `<section><h4>${__("Waiting for your decision")}</h4><p class="text-muted">${__("Nothing waits for you now.")}</p></section>` : "")
      + message.groups.map((group) => section(__(group.title), group.items)).join("")
      + `<section><h4>${__("Readiness to Operate")}</h4><div class="egid-management__ready">${message.readiness.map((item) =>
        `<span>${item.ready ? "✅" : "⏳"} ${safe(__(item.label))}: <b>${item.ready ? __("Ready") : __("Not ready yet")}</b></span>`).join("")}</div>
        ${closed.length ? `<p class="mt-3">🔧 ${__("Closed for maintenance")}: ${closed.map((name) => safe(__(name))).join(" · ")}</p>` : ""}</section>`;
  });
  body.addEventListener("click", (event) => {
    const target = event.target.closest("[data-list]");
    if (!target) return;
    const { doctype, filters } = lists[Number(target.dataset.list)];
    frappe.set_route("List", doctype, "List", filters);
  });
  page.set_primary_action(__("Refresh"), load);
  page.add_inner_button(__("EGID Control Center"), () => frappe.set_route("Form", "EGID Control Center"));
  wrapper.egidLoad = load;
};
frappe.pages["egid-management"].on_page_show = (wrapper) => wrapper.egidLoad();
