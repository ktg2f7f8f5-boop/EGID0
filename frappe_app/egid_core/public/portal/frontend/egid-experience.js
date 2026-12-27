/* Theme choice, phone back button, page links, and the path that joins one project journey. */
(function (window, document) {
  "use strict";
  const ar = () => document.documentElement.lang !== "en";
  const tr = (arabic, english) => ar() ? arabic : english;
  const main = document.getElementById("main");
  const page = () => main.lastElementChild;

  // ---- Theme: follows the device until the person chooses.
  const MODES = { auto: ["◐", "تلقائي", "Automatic"], light: ["☀", "فاتح", "Light"], dark: ["☾", "داكن", "Dark"] };
  const theme = window.EGIDTheme;
  function markTheme() {
    const [icon, arabic, english] = MODES[theme.mode()];
    const button = document.getElementById("themeBtn");
    button.textContent = icon;
    button.title = `${tr("المظهر", "Appearance")}: ${tr(arabic, english)}`;
    button.setAttribute("aria-label", button.title);
  }
  window.toggleTheme = () => {
    const names = Object.keys(MODES);
    const next = names[(names.indexOf(theme.mode()) + 1) % names.length];
    theme.set(next);
    markTheme();
    window.toastM(`${tr("المظهر", "Appearance")}: ${tr(MODES[next][1], MODES[next][2])}`);
  };
  window.EGIDThemeChoice = () => `<div class="egid-choice" role="group" aria-label="${tr("المظهر", "Appearance")}">${Object.entries(MODES)
    .map(([name, [, arabic, english]]) => `<button type="button" data-egid-theme="${name}" aria-pressed="${name === theme.mode()}">${tr(arabic, english)}</button>`).join("")}</div>`;
  document.addEventListener("click", (event) => {
    const choice = event.target.closest("[data-egid-theme]");
    if (!choice) return;
    theme.set(choice.dataset.egidTheme);
    markTheme();
    window.rerender();
  });
  document.addEventListener("egid-theme", () => window.rerender());

  // ---- The path between sections. It shows where the person is, not what they finished.
  const PATH = [
    ["opps", "الفرصة", "Opportunity", ["opps", "opp", "map"]],
    ["calc", "الجدوى", "Feasibility", ["calc", "req_analyzer"]],
    ["consult", "الاستشارة", "Consultation", ["consult", "services", "egidsvc", "svc"]],
    ["workspace", "الطلبات", "Requests", ["workspace"]],
    ["projects", "المشروع", "Project", ["projects", "egidstage", "stage"]]
  ];
  function addPath(name) {
    const current = PATH.findIndex((step) => step[3].includes(name));
    if (current < 0) return;
    const path = document.createElement("nav");
    path.className = "egid-path no-print";
    path.setAttribute("aria-label", tr("خطوات رحلتك مع EGID", "Your steps with EGID"));
    path.innerHTML = PATH.map(([view, arabic, english], index) =>
      `<button type="button" data-egid-step="${view}"${index === current ? ' aria-current="step"' : ""}><b>${index + 1}</b>${tr(arabic, english)}</button>`).join("");
    const strip = page().querySelector(".ios-nav-strip");
    if (strip) strip.after(path); else page().prepend(path);
  }
  function addStageSteps(name, arg) {
    if (name !== "egidstage") return;
    const stages = window.EGID_STAGES || [];
    const index = stages[Number(arg)] ? Number(arg) : 0;
    const button = (target, text) => stages[target]
      ? `<button class="btn sec" type="button" data-egid-stage="${target}">${text}<br><b></b></button>` : "";
    const steps = document.createElement("div");
    steps.className = "egid-steps no-print";
    steps.innerHTML = button(index - 1, tr("المرحلة السابقة", "Previous stage")) + button(index + 1, tr("المرحلة التالية", "Next stage"));
    steps.querySelectorAll("[data-egid-stage]").forEach((node) => {
      const stage = stages[Number(node.dataset.egidStage)];
      node.querySelector("b").textContent = tr(stage.ar, stage.en);
    });
    const count = document.createElement("p");
    count.className = "note";
    count.textContent = tr(`المرحلة ${index + 1} من ${stages.length}`, `Stage ${index + 1} of ${stages.length}`);
    const ask = document.createElement("button");
    ask.className = "btn";
    ask.type = "button";
    ask.dataset.egidNewRequest = "Service Request";
    ask.textContent = tr("اطلب خدمة لهذه المرحلة", "Request a service for this stage");
    const actions = page().querySelector(".v13-page-actions");
    for (const node of [count, steps, ask]) actions ? actions.before(node) : page().append(node);
  }
  // ---- The "More" page and the side menu, in groups. Every section stays reachable.
  const GROUPS = [
    ["مشروعي", "My project", ["projects", "workspace", "comms", "acc"]],
    ["السوق والخدمات", "Market and services", ["opps", "map", "services", "consult", "store", "supply", "rooms", "deal"]],
    ["الأدوات والأدلة", "Tools and directories", ["calc", "lic", "entities9", "news", "export"]],
    ["الإعدادات والمساعدة", "Settings and help", ["settings"]]
  ];
  const TOOLS = [["glossBtn", "📖", "القاموس", "Glossary"], ["aiBtn", "✦", "المساعد الذكي", "Smart assistant"], ["printExportBtn", "🖨️", "طباعة وتصدير", "Print and export"]];
  function sections() {
    const news = ((window.EGID_SITE_CONTENT || {}).items || []).some((item) => item.kind === "News");
    const cell = (attribute, text) => `<div class="cell" role="button" tabindex="0" ${attribute}><span>${text}</span><span class="chev">›</span></div>`;
    return GROUPS.map(([arabic, english, views], index) => {
      const rows = views.filter((view) => canSee(view) && (view !== "news" || news)).map((view) => cell(`data-go="${view}"`, t(view)));
      const pages = [["operating-tracks"], ["partners", "investors"], ["company-setup", "land-allocation", "building-permit", "operating-licence", "activity-guide", "laws"]][index] || [];
      for (const key of pages) {
        const info = (DATA.legalPages || {})[key];
        if (info) rows.push(cell(`data-go="legal" data-arg="${key}"`, esc(tr(info.arT, info.enT))));
      }
      if (index === GROUPS.length - 1) rows.push(...TOOLS.map(([id, icon, arabicName, englishName]) => cell(`data-egid-tool="${id}"`, `${icon} ${tr(arabicName, englishName)}`)));
      return rows.length ? `<div class="hdr egid-group-title">${tr(arabic, english)}</div><div class="group">${rows.join("")}</div>` : "";
    }).join("");
  }
  window.buildDrawer = () => {
    const status = document.getElementById("egidBackendStatus");
    const drawer = document.getElementById("drawer");
    drawer.innerHTML = sections();
    const note = document.createElement("p");
    note.className = "note";
    note.textContent = status ? status.textContent : "";
    drawer.append(note);
  };
  document.addEventListener("click", (event) => {
    const tool = event.target.closest("[data-egid-tool]");
    if (!tool) return;
    event.stopImmediatePropagation();
    closeAll();
    document.getElementById(tool.dataset.egidTool).click();
  }, true);
  document.addEventListener("keydown", (event) => {
    if ((event.key === "Enter" || event.key === " ") && event.target.matches('[role="button"]')) { event.preventDefault(); event.target.click(); }
    if (event.key === "Escape" && overlayOpen()) closeAll();
  });
  const menu = document.getElementById("drawerBtn");
  menu.setAttribute("role", "button");
  menu.tabIndex = 0;
  const nameMenu = () => menu.setAttribute("aria-label", tr("القائمة", "Menu"));

  // Printing belongs to the pages that hold a report. The menu prints any page.
  const REPORTS = ["opp", "projects", "egidstage", "workspace", "calc", "req_analyzer", "lic", "deal", "legal", "export", "admin"];

  document.addEventListener("click", (event) => {
    const step = event.target.closest("[data-egid-step], [data-egid-stage]");
    if (!step) return;
    event.stopImmediatePropagation();
    if (step.dataset.egidStep) window.go(step.dataset.egidStep);
    else window.go("egidstage", step.dataset.egidStage);
  }, true);

  const render = window.render;
  window.render = function (name, arg, push) {
    const result = render.call(this, name, arg, push);
    if (name === "more") {
      const list = page().querySelector(".group");
      if (list) { const box = document.createElement("div"); box.innerHTML = sections(); list.replaceWith(box); }
    }
    const print = page().querySelector(".v13-page-actions");
    if (print) print.hidden = !REPORTS.includes(name);
    addPath(name);
    addStageSteps(name, arg);
    const links = document.getElementById("egid-portal-links");
    if (links && ["home", "acc"].includes(name)) {
      const row = document.createElement("nav");
      row.className = "egid-home-links no-print";
      row.setAttribute("aria-label", tr("حسابك", "Your account"));
      row.append(...[...links.children].map((link) => {
        const copy = document.createElement("a");
        copy.href = link.getAttribute("href");
        copy.textContent = tr(link.dataset.ar, link.dataset.en);
        copy.hidden = link.hidden;
        return copy;
      }));
      const hero = page().querySelector(".v24-hero, .ios-nav-strip");
      const first = hero || page().firstElementChild;
      if (first) first.after(row); else page().append(row);
    }
    return result;
  };

  // ---- The browser history follows the interface, so Back returns one step instead of leaving the site.
  const VIEWS = /^(home|opps|opp|map|services|egidsvc|consult|calc|req_analyzer|store|supply|lic|projects|egidstage|workspace|deal|rooms|room|comms|export|entities9|news|legal|more|acc|settings)$/;
  const address = (item) => "#/" + item.view + (item.arg ? "/" + encodeURIComponent(item.arg) : "");
  const overlayOpen = () => Boolean(document.querySelector(".sheet.show, .drawer.show"));
  const keepPlace = () => { if (hist[hi] && page()) hist[hi].top = page().scrollTop; };
  const showStep = window.histGo;
  let restoring = false;

  const go = window.go;
  window.go = function (name, arg, push) {
    const before = hist[hi];
    keepPlace();
    go.call(this, name, arg, push);
    if (!restoring && push !== false && hist[hi] !== before) window.history.pushState({ egid: hi }, "", address(hist[hi]));
  };
  window.histGo = (index) => { if (index >= 0 && index < hist.length && index !== hi) window.history.go(index - hi); };
  window.addEventListener("popstate", (event) => {
    if (overlayOpen()) {
      // Back closes the open window first and stays on the same page.
      closeAll();
      window.history.pushState({ egid: hi }, "", address(hist[hi]));
      return;
    }
    const index = event.state && event.state.egid;
    if (hist[index]) {
      keepPlace();
      showStep(index);
      const top = hist[index].top;
      if (top) requestAnimationFrame(() => { if (page()) page().scrollTop = top; });
    } else openAddress();
  });

  function openAddress() {
    const [name, arg] = window.location.hash.replace(/^#\/?/, "").split("/");
    if (!VIEWS.test(name)) return false;
    let value;
    try { value = arg ? decodeURIComponent(arg) : undefined; } catch (_error) { return false; }
    const open = () => {
      restoring = true;
      window.go(name, value);
      restoring = false;
      window.history.replaceState({ egid: hi }, "", address(hist[hi]));
    };
    if (name !== "opp") { open(); return true; }
    // A linked opportunity waits for the published list, so another one is never shown in its place.
    const deadline = Date.now() + 10000;
    (function wait() {
      if (allAssets().some((row) => String(row.id) === value)) open();
      else if (Date.now() < deadline) setTimeout(wait, 250);
      else { window.go("opps"); window.toastM(tr("هذه الفرصة غير متاحة الآن.", "This opportunity is not available now.")); }
    })();
    return true;
  }

  const linked = window.location.hash;
  window.history.replaceState({ egid: hi }, "", linked || window.location.pathname + window.location.search);
  markTheme();
  nameMenu();
  document.addEventListener("egid:languagechange", () => { markTheme(); nameMenu(); });
  if (!openAddress()) window.rerender();
})(window, document);
