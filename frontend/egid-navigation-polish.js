/* EGID V29 navigation improvements, consolidated into one V16-safe implementation.
 * One pointer listener only: history de-duplication, zero-race rerender, breadcrumbs,
 * and bidirectional RTL/LTR swipe. Existing role guards remain authoritative.
 */
(function (window, document) {
  "use strict";
  if (window.EGIDNavigationPolishInstalled) return;
  window.EGIDNavigationPolishInstalled = true;

  const isAr = () => (document.documentElement.lang || "ar").toLowerCase().startsWith("ar");
  const tr = (ar, en) => isAr() ? ar : en;
  const label = (key) => {
    try { return typeof t === "function" ? t(key) : key; }
    catch (_) { return key; }
  };

  const originalRender = window.render;
  if (typeof originalRender === "function") {
    window.render = function (name, arg, push) {
      const main = document.getElementById("main");
      if (!push && main && main.lastElementChild) main.lastElementChild.remove();
      originalRender(name, arg, push);
      const page = main && main.lastElementChild;
      if (!page || name === "home" || page.querySelector(".egid-v29-nav-strip")) return;
      const previous = typeof hi === "number" && hi > 0 && Array.isArray(hist)
        ? hist[hi - 1] : { view: "home" };
      const strip = document.createElement("nav");
      strip.className = "ios-nav-strip no-print egid-v29-nav-strip";
      strip.setAttribute("aria-label", tr("مسار التنقل","Breadcrumb navigation"));

      if (typeof hi === "number" && hi > 0) {
        const back = document.createElement("button");
        back.type = "button";
        back.className = "pill";
        back.textContent = tr("‹ رجوع خطوة","‹ Back");
        back.addEventListener("click", () => { if (typeof histGo === "function") histGo(hi - 1); });
        strip.appendChild(back);
      }
      const crumb = document.createElement("span");
      crumb.className = "crumb-mid";
      crumb.textContent = label(previous.view || "home") + (isAr() ? " ← " : " → ") + label(name);
      strip.appendChild(crumb);
      const home = document.createElement("button");
      home.type = "button";
      home.className = "pill";
      home.textContent = tr("⌂ الرئيسية","⌂ Home");
      home.addEventListener("click", () => { if (typeof window.go === "function") window.go("home"); });
      strip.appendChild(home);

      const printHeader = page.querySelector(".print-only-hdr");
      if (printHeader && printHeader.nextSibling) page.insertBefore(strip, printHeader.nextSibling);
      else page.prepend(strip);
    };
  }

  const originalGo = window.go;
  if (typeof originalGo === "function") {
    window.go = function (viewName, arg, push) {
      const shouldPush = push !== false;
      if (typeof window.canSee === "function" && !window.canSee(viewName)) {
        return originalGo.apply(this, arguments);
      }
      const current = Array.isArray(hist) && typeof hi === "number" ? hist[hi] : null;
      if (shouldPush && current && current.view === viewName &&
          String(current.arg || "") === String(arg || "")) {
        const page = document.getElementById("main")?.lastElementChild;
        if (page) page.scrollTo({ top: 0, behavior: "smooth" });
        if (typeof window.rerender === "function") window.rerender();
        if (typeof chrome === "function") chrome();
        if (typeof window.tabsMark === "function") window.tabsMark(viewName);
        return;
      }
      return originalGo.apply(this, arguments);
    };
  }

  const main = document.getElementById("main");
  if (main) {
    let startX = 0, startY = 0, deltaX = 0, active = false, pointerId = null;
    const excluded = "input,textarea,select,button,a,[contenteditable='true'],.chips,.tbl-wrap,.leaflet-container,.leaflet-control,canvas,svg,[data-no-swipe],.horizontal-scroll";
    const reset = () => {
      active = false;
      pointerId = null;
      const page = main.lastElementChild;
      if (page) {
        page.classList.remove("egid-nav-dragging");
        page.style.transform = "";
      }
    };
    main.addEventListener("pointerdown", event => {
      if (event.pointerType !== "touch" && event.pointerType !== "pen") return;
      if (event.isPrimary === false || (event.button != null && event.button !== 0)) return;
      if (event.target && event.target.closest && event.target.closest(excluded)) return;
      startX = event.clientX;
      startY = event.clientY;
      deltaX = 0;
      pointerId = event.pointerId;
      active = true;
    }, { passive: true });
    main.addEventListener("pointermove", event => {
      if (!active || event.pointerId !== pointerId) return;
      const dx = event.clientX - startX;
      const dy = event.clientY - startY;
      if (Math.abs(dy) > Math.abs(dx) + 12) { reset(); return; }
      deltaX = dx;
      if (Math.abs(dx) > 18) {
        const page = main.lastElementChild;
        if (page) {
          page.classList.add("egid-nav-dragging");
          page.style.transform = "translate3d(" + Math.max(-88, Math.min(88, dx * 0.28)) + "px,0,0)";
        }
      }
    }, { passive: true });
    main.addEventListener("pointerup", event => {
      if (!active || event.pointerId !== pointerId) return;
      const dx = deltaX;
      reset();
      if (Math.abs(dx) < Math.max(72, main.clientWidth * 0.16)) return;
      const rtl = document.documentElement.dir === "rtl";
      const back = rtl ? dx < 0 : dx > 0;
      if (back && typeof hi === "number" && hi > 0 && typeof histGo === "function") {
        histGo(hi - 1);
      } else if (!back && typeof hi === "number" && Array.isArray(hist) &&
                 hi < hist.length - 1 && typeof histGo === "function") {
        histGo(hi + 1);
      }
    }, { passive: true });
    main.addEventListener("pointercancel", reset, { passive: true });
    main.addEventListener("lostpointercapture", reset, { passive: true });
  }

  const style = document.createElement("style");
  style.id = "egid-v29-navigation-polish";
  style.textContent = ".egid-nav-dragging{transition:none!important;will-change:transform}.egid-v29-nav-strip{display:flex!important;align-items:center;gap:8px;min-width:0}#main{touch-action:pan-y}#main .tbl-wrap,#main .chips,#main .leaflet-container{touch-action:pan-x pan-y}.egid-v29-nav-strip .crumb-mid{flex:1;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;text-align:center;font-size:12px}.egid-v29-nav-strip button{flex:0 0 auto}";
  document.head.appendChild(style);
})(window, document);
