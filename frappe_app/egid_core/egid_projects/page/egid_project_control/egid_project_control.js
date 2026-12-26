frappe.pages["egid-project-control"].on_page_load = function (wrapper) {
  const page = frappe.ui.make_app_page({
    parent: wrapper,
    title: __("EGID Project Control"),
    single_column: true,
  });

  const $body = $(page.body);
  $body.html(`
    <section class="egid-project-control">
      <div class="egid-project-control__intro">
        <div>
          <h3>${frappe.utils.escape_html(__("Project portfolio"))}</h3>
          <p>${frappe.utils.escape_html(__("A controlled overview of industrial projects across the EGID lifecycle."))}</p>
        </div>
        <button class="btn btn-default btn-sm egid-project-refresh" type="button">
          ${frappe.utils.escape_html(__("Refresh"))}
        </button>
      </div>
      <div class="egid-project-control__status" role="status" aria-live="polite"></div>
      <div class="egid-project-control__metrics"></div>
      <div class="egid-project-control__grid">
        <section>
          <h4>${frappe.utils.escape_html(__("Projects by status"))}</h4>
          <div class="egid-project-control__statuses"></div>
        </section>
        <section>
          <h4>${frappe.utils.escape_html(__("Projects by lifecycle stage"))}</h4>
          <div class="egid-project-control__stages"></div>
        </section>
      </div>
      <section class="egid-project-control__recent">
        <h4>${frappe.utils.escape_html(__("Recently updated projects"))}</h4>
        <div class="egid-project-control__table"></div>
      </section>
    </section>
  `);

  const $status = $body.find(".egid-project-control__status");
  const $metrics = $body.find(".egid-project-control__metrics");
  const $statuses = $body.find(".egid-project-control__statuses");
  const $stages = $body.find(".egid-project-control__stages");
  const $table = $body.find(".egid-project-control__table");

  const escape = (value) => frappe.utils.escape_html(String(value ?? ""));
  const renderCounts = (values) => {
    const entries = Object.entries(values || {});
    if (!entries.length) return `<p class="text-muted">${escape(__("No records yet"))}</p>`;
    return entries.map(([label, count]) => `
      <div class="egid-project-control__count">
        <span>${escape(__(label))}</span><strong>${escape(count)}</strong>
      </div>
    `).join("");
  };

  const load = () => {
    $status.text(__("Loading project portfolio…"));
    $metrics.empty();
    $statuses.empty();
    $stages.empty();
    $table.empty();

    frappe.call({
      method: "egid_core.api.v1.projects.get_egid_project_overview",
      type: "GET",
      callback: (response) => {
        const data = response.message || {};
        $status.text(data.scope === "assigned"
          ? __("Showing projects assigned to your EGID role.")
          : __("Showing the EGID project portfolio."));
        $metrics.html(`
          <div class="egid-project-control__metric">
            <span>${escape(__("Total projects"))}</span>
            <strong>${escape(data.total_projects || 0)}</strong>
          </div>
        `);
        $statuses.html(renderCounts(data.status_totals));
        $stages.html(renderCounts(data.stage_totals));

        const projects = data.recent_projects || [];
        if (!projects.length) {
          $table.html(`<p class="text-muted">${escape(__("No projects are available in your current scope."))}</p>`);
          return;
        }
        const rows = projects.map((project) => `
          <tr>
            <td><a href="/app/egid-project/${encodeURIComponent(project.name)}">${escape(project.project_title || project.name)}</a></td>
            <td>${escape(__(project.project_stage || ""))}</td>
            <td>${escape(__(project.project_status || ""))}</td>
            <td>${escape(project.project_manager || "—")}</td>
            <td>${escape(project.target_completion_date || "—")}</td>
          </tr>
        `).join("");
        $table.html(`
          <div class="table-responsive">
            <table class="table table-bordered table-hover">
              <thead><tr>
                <th>${escape(__("Project"))}</th>
                <th>${escape(__("Stage"))}</th>
                <th>${escape(__("Status"))}</th>
                <th>${escape(__("Project manager"))}</th>
                <th>${escape(__("Target completion"))}</th>
              </tr></thead>
              <tbody>${rows}</tbody>
            </table>
          </div>
        `);
      },
      error: () => {
        $status.text(__("Unable to load the project portfolio. Check your EGID role and try again."));
        frappe.msgprint({
          title: __("Project portfolio unavailable"),
          message: __("The server could not return the project overview. No project data was changed."),
          indicator: "orange",
        });
      },
    });
  };

  const canCreateProject = [
    "System Manager",
    "EGID Project Manager",
    "EGID Verification Officer",
  ].some((role) => frappe.user.has_role(role));
  if (canCreateProject) {
    page.set_primary_action(__("New Project"), () => frappe.new_doc("EGID Project"));
  }
  $body.on("click", ".egid-project-refresh", load);
  load();
};
