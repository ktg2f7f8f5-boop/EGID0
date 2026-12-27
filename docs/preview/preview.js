/* Opens the real public interface of this branch without a server. It has no records, accounts or saving. */
(async function () {
  "use strict";
  const root = new URL("../../", location.href).pathname, app = root + "frappe_app/egid_core/";
  const load = async (path, kind) => {
    const response = await fetch(path, { cache: "no-cache" });
    if (!response.ok) throw new Error(path + " " + response.status);
    return response[kind]();
  };
  try {
    const [html, items, examples, lists, stages] = await Promise.all([
      load(app + "www/index.html", "text"), load(app + "egid_core/site_items.json", "json"), load(app + "egid_core/site_examples.json", "json"),
      load(app + "egid_core/classification_seed.json", "json"), load("stages.json", "json")]);

    let count = 0;
    const named = (rows, kind) => rows.map((row) => ({ name: `PREVIEW-${++count}`, ...(kind ? { kind } : {}), ...row }));
    const pair = ([title_ar, title_en]) => ({ title_ar, title_en });
    const governorates = named(lists.governorates.map(pair), "Governorate");
    const cities = lists.governorates.flatMap(([, , rows], index) => named(rows.map((row) => ({ ...pair(row), governorate: governorates[index].name })), "Industrial City"));
    const content = {
      texts: { ar: {}, en: {} }, hidden: [], sections: [], closed: [], languages: [], examples: named(examples), items: named(items),
      classification: [...governorates, ...cities, ...named([...lists.activities, ...lists.added_activities].map(pair), "Industrial Activity"), ...named(lists.building_ratios.map(pair), "Building Ratio")]
    };

    // The same page that Frappe fills on the server is filled here.
    const json = (value) => JSON.stringify(value).replace(/</g, "\\u003c");
    const values = {
      "interface_language": "ar", "'rtl' if interface_language == 'ar' else 'ltr'": "rtl", "title | e": "EGID — معاينة تجريبية",
      "seo.robots": "noindex,nofollow", "seo.structured_data | tojson": "{}", "site_content | tojson": json(content), "project_stages | tojson": json(stages)
    };
    const page = html.replace(/\{\{\s*([\s\S]*?)\s*\}\}/g, (_, name) => values[name] === undefined ? "" : values[name])
      .replaceAll("/assets/egid_core/", app + "public/");

    window.EGID_ASSET_BASE = app + "public/";
    const say = (ar, en) => document.documentElement.lang === "en" ? en : ar;
    const refuse = () => say("هذه معاينة فقط: لا يوجد سيرفر، ولا حسابات، ولا يُحفظ أي شيء.", "This is a preview only: there is no server, no account, and nothing is saved.");
    const answer = (body, status) => new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });
    const EMPTY = /\.(list_published|get_published_service_catalog|list_experts|list_products)$/;
    const network = window.fetch.bind(window);
    window.fetch = async (input, init) => {
      const url = new URL(typeof input === "string" ? input : input.url || String(input), location.href);
      if (url.origin !== location.origin || !url.pathname.startsWith("/api/")) return network(input, init);
      const reading = !init || !init.method || init.method === "GET";
      if (reading && url.pathname.endsWith(".get_context")) {
        return answer({ message: { user: "Guest", authenticated: false, roles: [], egid_roles: [], role_descriptions: {}, permission_matrix: {},
          language: document.documentElement.lang, contact: null, capabilities: { read_published_assets: true }, csrf_token: null } }, 200);
      }
      if (reading && EMPTY.test(url.pathname)) return answer({ message: { items: [], start: 0, page_length: 50 } }, 200);
      return answer({ exc_type: "PreviewOnly", _server_messages: JSON.stringify([JSON.stringify({ message: refuse() })]) }, 503);
    };
    // Sign-in, sign-up and staff pages live on the server only.
    window.EGID_PREVIEW_STOP = () => window.toastM ? window.toastM(refuse()) : alert(refuse());
    if (navigator.serviceWorker) navigator.serviceWorker.register = () => Promise.reject(new Error("preview"));

    document.open();
    document.write(page);
    document.close();
    window.addEventListener("click", (event) => {
      const link = event.target.closest && event.target.closest("a[href]");
      if (!link) return;
      const url = new URL(link.href, location.href);
      if (url.origin !== location.origin || url.pathname.startsWith(root)) return;
      event.preventDefault();
      event.stopImmediatePropagation();
      window.EGID_PREVIEW_STOP();
    }, true);
    const note = () => {
      const line = document.createElement("div");
      line.id = "egid-preview-note";
      line.style.cssText = "padding:6px 12px;background:#7c2d12;color:#fff;text-align:center;font-size:13px";
      line.textContent = "معاينة للشكل والتنقل فقط: بدون سيرفر أو حسابات أو حفظ — Preview only: no server, accounts or saving";
      document.body.prepend(line);
    };
    if (document.body) note(); else document.addEventListener("DOMContentLoaded", note);
  } catch (error) {
    console.error(error);
    const wait = document.getElementById("wait");
    if (wait) wait.textContent = "تعذر فتح المعاينة. حدّث الصفحة. / The preview did not open. Reload the page.";
  }
})();
