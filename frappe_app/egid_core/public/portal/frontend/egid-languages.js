/* Printing in the client's choice of language, and one dictionary for the whole site. Neither changes the open page. */
(function (window, document) {
  "use strict";
  const ar = () => document.documentElement.lang !== "en";
  const tr = (arabic, english) => ar() ? arabic : english;
  const main = document.getElementById("main");
  const page = () => main.lastElementChild;
  const content = window.EGID_SITE_CONTENT || {};

  // ---- Printing. The other language is drawn under a cover, copied to paper, and the page returns as it was.
  const FIELDS = "input, textarea, select";
  const readFields = () => [...page().querySelectorAll(FIELDS)].map((node) => [node.value, node.checked, node.selectedIndex]);
  function writeFields(values) {
    const nodes = [...page().querySelectorAll(FIELDS)];
    if (nodes.length !== values.length) return;
    nodes.forEach((node, index) => {
      const [value, checked, selected] = values[index];
      if (node.type === "file") return;
      if (node.tagName === "SELECT") node.selectedIndex = selected;
      else if (node.type === "checkbox" || node.type === "radio") node.checked = checked;
      else node.value = value;
    });
  }
  // Some pages add the client's own records a moment after they open. Wait until the page stops changing.
  const settled = () => new Promise((resolve) => {
    let quiet;
    const finish = () => { watcher.disconnect(); clearTimeout(quiet); clearTimeout(limit); resolve(); };
    const watcher = new MutationObserver(() => { clearTimeout(quiet); quiet = setTimeout(finish, 350); });
    const limit = setTimeout(finish, 5000);
    watcher.observe(main, { childList: true, subtree: true, characterData: true });
    quiet = setTimeout(finish, 450);
  });
  function speak(language) {
    LANG = language;
    document.documentElement.lang = language;
    document.documentElement.dir = language === "ar" ? "rtl" : "ltr";
    window.rerender();
  }
  window.printA4PdfReport = function (mode) {
    const original = LANG, top = page().scrollTop, values = readFields();
    let cover = null;
    const support = (window.EGID_CONFIG && window.EGID_CONFIG.support) || {};
    window.EGIDPlot.printChoice({
      lang: original,
      footer: [support.email, support.phone].filter(Boolean).join(" · "),
      render: async (language) => {
        if (language !== LANG) {
          if (!cover) {
            cover = document.createElement("div");
            cover.className = "egid-print-cover";
            document.body.append(cover);
          }
          speak(language);
          await settled();
          writeFields(values);
        }
        return window.egidPrintBody(mode);
      },
      done: () => {
        if (!cover) return;
        if (LANG !== original) speak(original);
        // The first redraw is immediate; records that arrive later keep their own place.
        writeFields(values);
        page().scrollTop = top;
        cover.remove();
        cover = null;
      }
    });
  };

  // ---- The dictionary: every section, service, stage, body and term, in all languages, over the open page.
  const items = (kind) => (content.items || []).filter((row) => row.kind === kind);
  const short = (text) => { const line = String(text || "").split("\n")[0].trim(); return line.length > 180 ? `${line.slice(0, 177)}…` : line; };
  const fromItem = (row) => ({ ar: row.title_ar, en: row.title_en, descAr: short(row.details_ar), descEn: short(row.details_en) });
  const VIEWS = ["home", "opps", "map", "services", "consult", "store", "calc", "lic", "supply", "rooms", "deal", "projects", "workspace", "comms", "entities9", "news", "export", "acc", "settings", "more"];
  function groups() {
    const lists = (content.classification || []).filter((row) => row.kind !== "Building Ratio");
    const kinds = [...new Set(lists.map((row) => row.kind))].map((kind) => [KINDS[kind] || [kind, kind], lists.filter((row) => row.kind === kind).map((row) => ({ ar: row.title_ar, en: row.title_en }))]);
    return [
      [["المصطلحات", "Terms"], items("Glossary Term").map(fromItem)],
      [["أقسام الموقع", "Site sections"], VIEWS.map((view) => ({ ar: L.ar[view], en: L.en[view] }))],
      [["الخدمات", "Services"], items("Service").map(fromItem)],
      [["مراحل المشروع", "Project stages"], (window.EGID_STAGES || []).map((row) => ({ ar: row.ar, en: row.en }))],
      [["مراحل الصفقة", "Deal steps"], DATA.deal10.map((row) => ({ ar: row.a, en: row.aEn, descAr: row.r, descEn: row.rEn }))],
      [["تخصصات الخبراء", "Expert specialties"], items("Expert Specialty").map(fromItem)],
      [["الجهات الرسمية", "Official bodies"], items("Government Body").map(fromItem)],
      [["المراجع والقوانين", "References and laws"], items("Official Reference").map(fromItem)],
      [["المطورون الصناعيون", "Industrial developers"], items("Industrial Developer").map(fromItem)],
      [["صفحات المعلومات", "Information pages"], items("Information Page").map(fromItem)],
      ...kinds
    ].map(([name, rows]) => [name, rows.filter((row) => row.ar || row.en)]).filter(([, rows]) => rows.length);
  }
  const KINDS = { "Industrial Activity": ["الأنشطة الصناعية", "Industrial activities"], "Industrial City": ["المدن الصناعية", "Industrial cities"], Governorate: ["المحافظات", "Governorates"] };
  // Letters that people write in more than one way count as the same letter.
  const plain = (text) => String(text || "").toLowerCase().normalize("NFKD").replace(/[\u064b-\u065f\u0670\u0640\u0300-\u036f]/g, "")
    .replace(/[أإآٱ]/g, "ا").replace(/ى/g, "ي").replace(/ة/g, "ه").replace(/\s+/g, " ").trim();
  // Staff add more languages in Desk (Translation). A translated term then shows here with no change to the site.
  const more = content.languages || [];

  window.openGloss = function () {
    const sections = groups(), arabic = ar();
    const here = plain(page().innerText);
    const onPage = (row) => [row.ar, row.en].some((text) => plain(text).length > 2 && here.includes(plain(text)));
    const entry = (row) => {
      const others = more.map((language) => [language, language.words[row.en] || language.words[row.ar]]).filter(([, text]) => text);
      return `<div class="egid-word"><div><b lang="ar" dir="rtl">${esc(row.ar)}</b><b lang="en" dir="ltr">${esc(row.en)}</b></div>${
        others.map(([language, text]) => `<div lang="${esc(language.code)}" dir="${language.rtl ? "rtl" : "ltr"}"><small>${esc(language.name)}</small> ${esc(text)}</div>`).join("")}${
        (arabic ? row.descAr : row.descEn) ? `<small>${esc(arabic ? row.descAr : row.descEn)}</small>` : ""}</div>`;
    };
    showSheet(`📖 ${tr("قاموس الموقع", "Site dictionary")}`, `<div class="egid-dictionary">
      <input type="search" id="egid-word-search" autocomplete="off" placeholder="${tr("ابحث بالعربي أو الإنجليزي", "Search in Arabic or English")}" aria-label="${tr("ابحث في القاموس", "Search the dictionary")}">
      <div class="egid-word-filter" role="group" aria-label="${tr("أقسام القاموس", "Dictionary sections")}">${
        [["all", tr("الكل", "All")], ["page", tr("في هذه الصفحة", "On this page")], ...sections.map(([name], index) => [index, name[arabic ? 0 : 1]])]
          .map(([value, text]) => `<button type="button" class="chip" data-word-group="${value}" aria-pressed="${value === "all"}">${esc(text)}</button>`).join("")}</div>
      <p class="note" role="status"></p><div id="egid-words"></div></div>`);
    const box = document.querySelector("#sheetBody .egid-dictionary"), search = box.querySelector("input");
    let chosen = "all";
    const draw = () => {
      const query = plain(search.value);
      let count = 0;
      box.querySelector("#egid-words").innerHTML = sections.map(([name, rows], index) => {
        if (chosen !== "all" && chosen !== "page" && chosen !== String(index)) return "";
        const found = rows.filter((row) => (chosen !== "page" || onPage(row)) && (!query || plain([row.ar, row.en, row.descAr, row.descEn, ...more.map((language) => language.words[row.en] || language.words[row.ar])].join(" ")).includes(query)));
        count += found.length;
        return found.length ? `<div class="hdr">${esc(name[arabic ? 0 : 1])}</div><div class="egid-word-list">${found.map(entry).join("")}</div>` : "";
      }).join("");
      box.querySelector("[role=status]").textContent = count ? tr(`عدد الكلمات: ${count}`, `Words: ${count}`) : tr("لا توجد نتيجة. جرّب كلمة أخرى.", "No result. Try another word.");
    };
    search.addEventListener("input", draw);
    box.querySelector(".egid-word-filter").addEventListener("click", (event) => {
      const button = event.target.closest("[data-word-group]");
      if (!button) return;
      event.stopPropagation();
      chosen = button.dataset.wordGroup;
      box.querySelectorAll("[data-word-group]").forEach((node) => node.setAttribute("aria-pressed", String(node === button)));
      draw();
    });
    draw();
  };
  document.getElementById("glossBtn").onclick = window.openGloss;
})(window, document);
