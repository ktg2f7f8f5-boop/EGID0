/* Staff edits to the public site.
 * Applies saved texts, images, hidden blocks and added sections, and gives EGID staff an edit mode.
 * Everything is inserted as plain text; every change is authorized again by the server.
 */
(function (window, document) {
  "use strict";
  const root = document.documentElement;
  const embedded = window.EGID_SITE_CONTENT;
  const EMPTY = { texts: { ar: {}, en: {} }, hidden: [], sections: [] };
  let content = embedded || EMPTY;
  let editing = false;
  const lang = () => (root.lang || "ar").startsWith("en") ? "en" : "ar";
  const tr = (arabic, english) => lang() === "ar" ? arabic : english;
  const clean = (text) => String(text || "").replace(/\s+/g, " ").trim();
  const hasWords = (text) => /[A-Za-z\u0621-\u064a]/.test(text);
  const ATTRIBUTES = ["placeholder", "title", "aria-label", "alt"];
  // Only a file uploaded to EGID can be shown; its name is encoded, so it can never act as a script or another address.
  const uploadedImage = (value) => {
    const match = /^\/files\/([^/\\?#]+)$/.exec(String(value || ""));
    return match ? "/files/" + encodeURIComponent(match[1]) : "";
  };

  // Customer and staff records: their text must never be copied into the public site content.
  const PRIVATE = "#egid-live-journey,#egid-portal-status,#egid-project-list,#egid-request-list,.egid-portal__hero,.egid-portal__metrics strong,#onboarding-tracking code,#onboarding-notice,#status-notice";

  // The edit tools, and the consent wording that EGID stores as evidence, are never replaced.
  const isFixed = (node) => {
    const element = node.nodeType === 1 ? node : node.parentElement;
    if (!element || element.closest(PRIVATE + ",[data-egid-fixed],script,style,noscript,textarea")) return true;
    return Boolean(element.closest("label")?.querySelector('input[id*="consent"]'));
  };

  // Remembers what the page itself wrote, so an edit can be changed or undone without a reload.
  const written = new WeakMap();
  const sourceOf = (node, key, current) => {
    const slots = written.get(node);
    const slot = slots && slots[key];
    return slot && slot.applied === current ? slot.source : current;
  };
  const remember = (node, key, source, applied) => {
    const slots = written.get(node) || {};
    slots[key] = { source, applied };
    written.set(node, slots);
  };

  function replaceText(node) {
    const source = sourceOf(node, "text", node.data);
    const custom = content.texts[lang()][clean(source)];
    const next = custom === undefined ? source : source.match(/^\s*/)[0] + custom + source.match(/\s*$/)[0];
    if (next !== node.data) node.nodeValue = next;
    remember(node, "text", source, next);
  }
  function replaceAttributes(element) {
    for (const name of ATTRIBUTES) {
      const current = element.getAttribute(name);
      if (!current) continue;
      const source = sourceOf(element, name, current);
      const custom = content.texts[lang()][clean(source)];
      const next = custom === undefined ? source : custom;
      if (next !== current) element.setAttribute(name, next);
      remember(element, name, source, next);
    }
    if (element.tagName === "IMG" && element.getAttribute("src")) replaceImage(element);
  }
  function replaceImage(image) {
    const current = image.getAttribute("src");
    const source = sourceOf(image, "src", current);
    const custom = uploadedImage(content.texts[lang()][clean(source)]);
    if (custom && custom !== current) image.src = custom;
    else if (!custom && source !== current) image.src = encodeURI(source);
    remember(image, "src", source, image.getAttribute("src"));
  }
  const textsIn = (element) => {
    const walker = document.createTreeWalker(element, NodeFilter.SHOW_TEXT);
    const nodes = [];
    while (walker.nextNode()) if (hasWords(walker.currentNode.data) && !isFixed(walker.currentNode)) nodes.push(walker.currentNode);
    return nodes;
  };
  const source = (node) => clean(sourceOf(node, "text", node.data));

  const pageName = () => {
    if (!document.getElementById("main")) return window.location.pathname.replace(/^\/|\/$/g, "") || "home";
    const current = typeof hist !== "undefined" && hist[hi];
    return (current && current.view) || "home";
  };
  const pageElement = () => document.querySelector("#main .page:last-child") || (document.getElementById("main") ? null : document.querySelector("main") || document.body);
  const ITEM = ".cell,.tile,.card,.hdr,.btn,.btn-g,.chip,.pill,button,a,li,p,h1,h2,h3,h4";
  const SECTION = ".group,.card,.grid,section";
  function blockOf(node, level) {
    const page = pageElement();
    const block = node.parentElement && node.parentElement.closest(level === "Section" ? SECTION : ITEM);
    return block && page && page !== block && page.contains(block) ? block : null;
  }
  // A block is recognised by the first words in it, on its own page only.
  const titleOf = (block) => { const first = textsIn(block)[0]; return first ? source(first) : ""; };

  function applyHidden(page) {
    const wanted = content.hidden.filter((entry) => entry.page === pageName());
    page.querySelectorAll("[data-egid-hidden]").forEach((node) => {
      if (!wanted.some((entry) => entry.name === node.dataset.egidHidden)) node.removeAttribute("data-egid-hidden");
    });
    if (!wanted.length) return;
    for (const node of textsIn(page)) {
      for (const entry of wanted) {
        if (source(node) !== entry[`title_${lang()}`]) continue;
        const block = blockOf(node, entry.level);
        if (block && titleOf(block) === source(node) && !block.dataset.egidHidden) block.dataset.egidHidden = entry.name;
      }
    }
  }

  function sectionElement(row) {
    const box = document.createElement("section");
    box.className = "card";
    box.dataset.egidSection = row.name;
    box.dataset.egidFixed = "";
    const add = (tag, text, className) => {
      if (!text) return null;
      const node = document.createElement(tag);
      node.textContent = text;
      if (className) node.className = className;
      box.append(node);
      return node;
    };
    if (uploadedImage(row.image)) {
      const image = document.createElement("img");
      image.src = uploadedImage(row.image);
      image.alt = "";
      image.loading = "lazy";
      image.style.cssText = "width:100%;max-height:220px;object-fit:cover;border-radius:12px;margin-bottom:10px";
      box.append(image);
    }
    add("h3", row[`title_${lang()}`]);
    const body = add("p", row[`body_${lang()}`], "note");
    if (body) body.style.whiteSpace = "pre-line";
    const link = add("button", row.button_link && row[`button_${lang()}`], "btn");
    if (link) {
      link.type = "button";
      link.addEventListener("click", (event) => {
        event.stopPropagation();
        if (/^[a-zA-Z0-9_]+$/.test(row.button_link)) typeof window.go === "function" ? window.go(row.button_link) : window.location.assign("/");
        else if (/^\/(?![/\\])/.test(row.button_link)) window.location.assign("/" + row.button_link.slice(1));
        else if (row.button_link.startsWith("https://")) window.location.assign("https://" + row.button_link.slice(8));
      });
    }
    return box;
  }
  function applySections(page) {
    const rows = content.sections.filter((row) => row.page === pageName());
    const stamp = JSON.stringify([lang(), rows]);
    if (page.dataset.egidSections === stamp || (!rows.length && !page.dataset.egidSections)) return;
    page.dataset.egidSections = stamp;
    page.querySelectorAll("[data-egid-section]").forEach((node) => node.remove());
    const strip = page.querySelector(":scope > .ios-nav-strip");
    const top = strip ? strip.nextSibling : page.firstChild;
    const actions = page.querySelector(":scope > .v13-page-actions");
    rows.forEach((row) => page.insertBefore(sectionElement(row), row.position === "Top" ? top : actions));
  }

  function apply(start) {
    const from = start && start.isConnected ? start : document.body;
    if (!from) return;
    if (from.nodeType === 3) { if (!isFixed(from)) replaceText(from); return; }
    textsIn(from).forEach(replaceText);
    [from, ...from.querySelectorAll([...ATTRIBUTES, "src"].map((name) => `[${name}]`).join(","))].forEach((node) => {
      if (!isFixed(node)) replaceAttributes(node);
    });
  }
  function applyPage() {
    const page = pageElement();
    if (page) { applySections(page); applyHidden(page); }
  }
  const observer = new MutationObserver((changes) => {
    const touched = new Set();
    for (const change of changes) {
      if (change.type === "characterData") touched.add(change.target);
      else change.addedNodes.forEach((node) => { if (node.nodeType === 1 || node.nodeType === 3) touched.add(node); });
    }
    if (!touched.size) return;
    touched.forEach((node) => { if (node.isConnected) apply(node); });
    applyPage();
    // Our own edits must not start another round.
    observer.takeRecords();
  });
  function start() {
    apply();
    applyPage();
    observer.observe(document.body, { childList: true, subtree: true, characterData: true });
  }

  const style = document.createElement("style");
  style.textContent = `html:not(.egid-editing) [data-egid-hidden]{display:none!important}
.egid-editing [data-egid-hidden]{opacity:.4;outline:2px dashed #ff6b6b}
.egid-editor #main .page{padding-top:64px}
.egid-editing #main .page *:hover{cursor:pointer}
.egid-editing [data-egid-section]{outline:2px dashed #cbb082}
#egid-edit-bar{position:fixed;top:calc(env(safe-area-inset-top,0px) + 58px);inset-inline-start:12px;z-index:35;display:flex;gap:6px}
#egid-edit-bar button,#egid-editor button{font:700 13px/1.4 inherit;font-family:inherit;padding:9px 14px;border-radius:12px;border:1px solid #cbb082;background:#cbb082;color:#111;cursor:pointer}
#egid-edit-bar button.quiet,#egid-editor button.quiet{background:#1b1e24;color:#f6f6f8}
#egid-editor{width:min(560px,94vw);max-height:88vh;overflow:auto;border:1px solid #cbb082;border-radius:18px;background:#131519;color:#f6f6f8;padding:18px;font-family:inherit}
#egid-editor::backdrop{background:rgba(0,0,0,.6)}
#egid-editor label{display:block;margin:10px 0 4px;font-size:13px}
#egid-editor textarea,#egid-editor input,#egid-editor select{width:100%;box-sizing:border-box;padding:10px;border-radius:10px;border:1px solid #555;background:#0b0c0e;color:#f6f6f8;font:15px/1.6 inherit;font-family:inherit}
#egid-editor .row{display:flex;flex-wrap:wrap;gap:8px;margin-top:14px}
#egid-editor p{font-size:13px;margin:6px 0;color:#c9ccd3}#egid-editor [role=alert]{color:#ff8a8a}`;
  document.head.append(style);
  if (document.body && document.readyState !== "loading") start();
  else document.addEventListener("DOMContentLoaded", start);

  // ---- Edit mode, for EGID staff only -------------------------------------------------------
  const make = (tag, props, ...children) => {
    const node = Object.assign(document.createElement(tag), props || {});
    node.append(...children.filter((child) => child !== null && child !== undefined));
    return node;
  };
  let api;
  let dialog;
  let bar;
  const refresh = (next) => { content = next; apply(); applyPage(); observer.takeRecords(); };

  function open(title, ...children) {
    const problem = make("p", { hidden: true });
    problem.setAttribute("role", "alert");
    dialog.replaceChildren(make("h3", { textContent: title }), ...children.filter(Boolean), problem);
    dialog.dir = root.dir;
    if (!dialog.open) dialog.showModal();
    return problem;
  }
  const button = (text, run, quiet) => {
    const node = make("button", { type: "button", textContent: text, className: quiet ? "quiet" : "" });
    node.addEventListener("click", async () => {
      const problem = dialog.querySelector("[role=alert]");
      node.disabled = true;
      try { await run(); } catch (error) {
        if (problem) { problem.textContent = error.message; problem.hidden = false; }
      } finally { node.disabled = false; }
    });
    return node;
  };
  const send = async (method, args) => { refresh(await api.siteContent(method, args)); dialog.close(); };
  const row = (...nodes) => make("div", { className: "row" }, ...nodes);
  const field = (label, control) => make("div", {}, make("label", {}, label, control));

  // Builds the same page in the other language to find the matching text, without touching the screen.
  function counterpart(text) {
    if (typeof view !== "function" || typeof LANG === "undefined" || !document.getElementById("main")) return "";
    const current = lang();
    const other = current === "ar" ? "en" : "ar";
    const entry = hist[hi] || { view: "home" };
    const collect = (language) => {
      LANG = language;
      root.lang = language;
      const box = document.createElement("template");
      box.innerHTML = view(entry.view, entry.arg).h;
      const walker = document.createTreeWalker(box.content, NodeFilter.SHOW_TEXT);
      const list = [];
      while (walker.nextNode()) if (clean(walker.currentNode.data)) list.push(clean(walker.currentNode.data));
      return list;
    };
    try {
      const here = collect(current);
      const there = collect(other);
      const found = here.indexOf(text) >= 0 && here.length === there.length ? there[here.indexOf(text)] : "";
      const expected = other === "ar" ? /[\u0621-\u064a]/ : /[A-Za-z]/;
      return expected.test(found) && found !== text ? found : "";
    } catch (_error) {
      return "";
    } finally {
      LANG = current;
      root.lang = current;
    }
  }
  const pair = (text) => ({ [lang()]: text, [lang() === "ar" ? "en" : "ar"]: counterpart(text) });

  function editText(original, target, node) {
    const both = pair(original);
    const inputs = {};
    const area = (language, label) => {
      if (!both[language]) return null;
      inputs[language] = make("textarea", { rows: 3, dir: language === "ar" ? "rtl" : "ltr", maxLength: 5000 });
      inputs[language].value = content.texts[language][both[language]] ?? both[language];
      return field(label, inputs[language]);
    };
    const save = (pick) => send("save_texts", {
      entries: Object.keys(inputs).map((language) => ({ language, original: both[language], custom: pick(language) }))
    });
    const hide = (level) => {
      const block = node && blockOf(node, level);
      if (!block) return null;
      return button(level === "Item" ? tr("إخفاء العنصر", "Hide this item") : tr("إخفاء القسم كله", "Hide the whole section"), () => {
        const titles = pair(titleOf(block));
        return send("hide_block", { page: pageName(), level, title_ar: titles.ar, title_en: titles.en });
      }, true);
    };
    const other = lang() === "ar" ? "en" : "ar";
    open(tr("تعديل النص", "Edit text"),
      area("ar", tr("النص العربي", "Arabic text")), area("en", tr("النص الإنجليزي", "English text")),
      make("p", { textContent: tr("يتغير النص في كل مكان يظهر فيه. اتركه فارغًا لحذفه.", "The text changes everywhere it appears. Leave it empty to remove it.") }),
      both[other] ? null : make("p", { textContent: tr("لتعديل النسخة الإنجليزية أو إخفائها، بدّل لغة الموقع ثم اضغط على النص نفسه.", "To edit or hide the Arabic version, switch the site language and select the same text.") }),
      row(button(tr("حفظ", "Save"), () => save((language) => inputs[language].value)),
        button(tr("استرجاع الأصل", "Restore original"), () => save(() => null), true),
        hide("Item"), hide("Section")),
      row(target ? button(tr("فتح هذا العنصر", "Open this item"), () => { dialog.close(); passThrough(target); }, true) : null,
        button(tr("إلغاء", "Cancel"), () => dialog.close(), true)));
  }

  function filePicker(onDone) {
    const input = make("input", { type: "file", accept: "image/png,image/jpeg,image/webp" });
    input.addEventListener("change", async () => {
      const problem = dialog.querySelector("[role=alert]");
      try { onDone(await api.uploadSiteImage(input.files[0])); problem.hidden = true; } catch (error) {
        problem.textContent = error.message;
        problem.hidden = false;
      }
    });
    return input;
  }
  function editImage(image) {
    const original = clean(sourceOf(image, "src", image.getAttribute("src")));
    let next = "";
    const save = (custom) => send("save_texts", { entries: ["ar", "en"].map((language) => ({ language, original, custom })) });
    open(tr("تغيير الصورة", "Change image"), field(tr("صورة جديدة", "New image"), filePicker((url) => { next = url; })),
      row(button(tr("حفظ", "Save"), () => {
        if (!next) throw new Error(tr("اختر صورة أولًا.", "Choose an image first."));
        return save(next);
      }), button(tr("استرجاع الأصل", "Restore original"), () => save(null), true), button(tr("إلغاء", "Cancel"), () => dialog.close(), true)));
  }

  function editSection(section) {
    const values = section || { page: pageName(), position: "Bottom" };
    const inputs = {};
    const line = (name, label, tag, props) => {
      inputs[name] = make(tag || "input", { value: values[name] ?? "", ...(props || {}) });
      if (tag === "textarea") inputs[name].rows = 4;
      return field(label, inputs[name]);
    };
    const position = make("select", {}, new Option(tr("أعلى الصفحة", "Top of page"), "Top"), new Option(tr("أسفل الصفحة", "Bottom of page"), "Bottom"));
    position.value = values.position;
    let image = values.image || "";
    open(section ? tr("تعديل القسم", "Edit section") : tr("إضافة قسم", "Add section"),
      line("title_ar", tr("العنوان بالعربية", "Arabic title")), line("title_en", tr("العنوان بالإنجليزية", "English title")),
      line("body_ar", tr("النص العربي", "Arabic text"), "textarea"), line("body_en", tr("النص الإنجليزي", "English text"), "textarea"),
      field(tr("صورة (اختياري)", "Image (optional)"), filePicker((url) => { image = url; })),
      line("button_ar", tr("نص الزر بالعربية (اختياري)", "Arabic button text (optional)")), line("button_en", tr("نص الزر بالإنجليزية (اختياري)", "English button text (optional)")),
      line("button_link", tr("رابط الزر، مثل opps أو https://…", "Button link, such as opps or https://…"), "input", { dir: "ltr" }),
      field(tr("المكان", "Position"), position), line("sort_order", tr("الترتيب", "Order"), "input", { type: "number" }),
      row(button(tr("حفظ", "Save"), () => send("save_section", {
        name: section ? section.name : null,
        section: { ...Object.fromEntries(Object.entries(inputs).map(([key, input]) => [key, input.value])), image, position: position.value, page: values.page }
      })), section ? button(tr("حذف القسم", "Delete section"), () => {
        if (window.confirm(tr("حذف هذا القسم نهائيًا؟", "Delete this section permanently?"))) return send("delete_section", { name: section.name });
      }, true) : null, button(tr("إلغاء", "Cancel"), () => dialog.close(), true)));
  }

  let passing = false;
  function passThrough(target) { passing = true; try { target.click(); } finally { passing = false; } }
  function setEditing(on) {
    editing = on;
    root.classList.toggle("egid-editing", on);
    drawBar();
  }
  function drawBar() {
    bar.replaceChildren(...(editing ? [
      button(tr("✓ إنهاء التعديل", "✓ Finish editing"), () => setEditing(false)),
      button(tr("＋ إضافة قسم", "＋ Add section"), () => editSection(null), true),
      button(tr("☰ الخدمات والمصطلحات والصفحات", "☰ Services, terms and pages"), () => window.open("/app/egid-site-item", "_blank", "noopener"), true)
    ] : [button(tr("✏️ تعديل المحتوى", "✏️ Edit content"), () => setEditing(true))]));
  }

  function pickText(event) {
    const point = document.caretRangeFromPoint && document.caretRangeFromPoint(event.clientX, event.clientY);
    const hit = point && point.startContainer;
    if (hit && hit.nodeType === 3 && event.target.contains(hit) && hasWords(hit.data)) return hit;
    return textsIn(event.target)[0] || null;
  }
  window.addEventListener("click", (event) => {
    if (!editing || passing || !event.target.closest || event.target.closest("#egid-editor,#egid-edit-bar,#langBtn,#back")) return;
    event.preventDefault();
    event.stopPropagation();
    event.stopImmediatePropagation();
    const section = event.target.closest("[data-egid-section]");
    if (section) return editSection(content.sections.find((item) => item.name === section.dataset.egidSection));
    const hidden = event.target.closest("[data-egid-hidden]");
    if (hidden) {
      open(tr("عنصر مخفي", "Hidden item"), make("p", { textContent: titleOf(hidden) }),
        row(button(tr("إظهاره مرة أخرى", "Show it again"), () => send("show_block", { name: hidden.dataset.egidHidden })), button(tr("إلغاء", "Cancel"), () => dialog.close(), true)));
      return;
    }
    if (isFixed(event.target)) {
      open(tr("نص ثابت", "Fixed text"), make("p", { textContent: tr("نص الموافقة القانونية وبيانات الحسابات لا تُعدَّل من هنا.", "Legal consent wording and account data cannot be edited here.") }), row(button(tr("إغلاق", "Close"), () => dialog.close())));
      return;
    }
    const target = event.target;
    if (target.tagName === "IMG") return editImage(target);
    if (target.placeholder) return editText(clean(sourceOf(target, "placeholder", target.placeholder)), target, null);
    const node = pickText(event);
    if (node) return editText(source(node), target, node);
    const label = target.closest("[aria-label],[title]");
    if (label) {
      const name = label.hasAttribute("aria-label") ? "aria-label" : "title";
      editText(clean(sourceOf(label, name, label.getAttribute(name))), target, null);
    }
  }, true);

  async function setup() {
    if (!window.EGIDFrappeClient) return;
    api = window.EGIDFrappeClient.create({ basePath: "/", timeoutMs: 30000 });
    if (!embedded) api.getSiteContent().then(refresh).catch(() => {});
    const context = await api.getContext();
    if (!context.capabilities.edit_site_content) return;
    dialog = make("dialog", { id: "egid-editor" });
    bar = make("div", { id: "egid-edit-bar" });
    dialog.dataset.egidFixed = "";
    bar.dataset.egidFixed = "";
    document.body.append(dialog, bar);
    root.classList.add("egid-editor");
    drawBar();
    new MutationObserver(drawBar).observe(root, { attributes: true, attributeFilter: ["lang"] });
  }
  window.addEventListener("load", () => setup().catch(() => {}));
})(window, document);
