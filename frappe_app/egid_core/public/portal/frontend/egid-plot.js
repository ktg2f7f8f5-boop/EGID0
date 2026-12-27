/* One plot tool for the site and the staff pages: reads survey points, draws the plot, shows it on the map, measures, prints and exports.
   It never sends a file anywhere and never decides that a boundary is approved: the server does. */
(function () {
  "use strict";
  // The static preview keeps these files in another folder.
  const assets = () => window.EGID_ASSET_BASE || "/assets/egid_core/";
  const esc = (value) => String(value == null ? "" : value).replace(/[&<>"']/g, (mark) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[mark]));
  const words = (lang) => (ar, en) => (lang === "en" ? en : ar);
  const show = (value, digits) => Number(value).toLocaleString("en-US", { maximumFractionDigits: digits == null ? 2 : digits });
  const list = (value) => {
    try { const found = typeof value === "string" ? JSON.parse(value || "[]") : value; return Array.isArray(found) ? found : []; } catch (_) { return []; }
  };
  const good = (points, a, b) => points.length >= 3 && points.every((point) => point && [point[a], point[b]].every((value) => value != null && value !== "" && Number.isFinite(Number(value))));
  const shoelace = (points) => points.reduce((sum, point, index) => {
    const next = points[(index + 1) % points.length];
    return sum + point.x * next.y - next.x * point.y;
  }, 0) / 2;

  // Each side with its length and the direction it faces, worked out from the points themselves.
  function sides(points) {
    const turn = shoelace(points) >= 0 ? 1 : -1;
    return points.map((from, index) => {
      const to = points[(index + 1) % points.length];
      const x = (to.y - from.y) * turn, y = -(to.x - from.x) * turn;
      const face = Math.abs(y) >= Math.abs(x) ? (y >= 0 ? ["بحري", "North"] : ["قبلي", "South"]) : (x >= 0 ? ["شرقي", "East"] : ["غربي", "West"]);
      return { from: index + 1, to: ((index + 1) % points.length) + 1, length: Math.hypot(to.x - from.x, to.y - from.y), face };
    });
  }

  /* Reading points: a DXF drawing, a table (CSV or pasted text) or a JSON list. Returns { shapes: [[{id,x,y}]], units }. */
  function readDxf(text) {
    const lines = text.split(/\r\n|\r|\n/), pairs = [];
    for (let index = 0; index + 1 < lines.length; index += 2) pairs.push([Number(lines[index].trim()), lines[index + 1].trim()]);
    const unit = pairs.findIndex(([code, value]) => code === 9 && value === "$INSUNITS");
    const units = unit < 0 ? "" : { 2: "Feet", 4: "Millimeters", 6: "Meters" }[Number((pairs[unit + 1] || [])[1])] || "";
    const shapes = [];
    let inside = false, shape = null, kind = "";
    const finish = () => { if (shape && shape.points.length >= 3) shapes.push(shape); shape = null; };
    pairs.forEach(([code, value], index) => {
      if (code === 2 && index && pairs[index - 1][1] === "SECTION") { inside = value === "ENTITIES"; return; }
      if (!inside) return;
      if (code === 0) {
        if (value === "VERTEX" && shape) { kind = "VERTEX"; shape.points.push({}); return; }
        finish(); kind = value;
        if (value === "LWPOLYLINE" || value === "POLYLINE") shape = { points: [], closed: false, curved: false };
      } else if (shape) {
        const last = shape.points[shape.points.length - 1];
        if (code === 70 && kind !== "VERTEX") shape.closed = Boolean(Number(value) & 1);
        else if (code === 42 && Math.abs(Number(value)) > 1e-9) shape.curved = true;
        else if (kind === "LWPOLYLINE" && code === 10) shape.points.push({ x: Number(value) });
        else if (kind === "VERTEX" && code === 10) last.x = Number(value);
        else if (code === 20 && last && kind !== "POLYLINE") last.y = Number(value);
      }
    });
    finish();
    const closed = shapes.filter((item) => {
      const first = item.points[0], last = item.points[item.points.length - 1];
      const same = Math.hypot(first.x - last.x, first.y - last.y) < 1e-9;
      if (same) item.points.pop();
      return (item.closed || same) && good(item.points, "x", "y");
    });
    if (closed.some((item) => item.curved)) throw new Error("curved");
    return { units, shapes: closed.map((item) => item.points) };
  }

  function readRows(text, width) {
    return text.split(/\r\n|\r|\n/).map((line) => {
      const cells = line.trim().split(/[,;\t]+|\s+/).map((cell) => cell.replace(/^"|"$/g, "")).filter(Boolean);
      const isNumber = (cell) => /^[-+]?(\d+\.?\d*|\.\d+)(e[-+]?\d+)?$/i.test(cell);
      if (cells.length < width || !cells.slice(-width).every(isNumber)) return null;
      return { id: cells.length > width ? cells.slice(0, -width).join(" ") : "", values: cells.slice(-width).map(Number) };
    }).filter(Boolean);
  }

  function readPoints(text) {
    const source = String(text || "").trim();
    let result;
    if (/^\s*0\s*[\r\n]+\s*SECTION/i.test(source) || /\bLWPOLYLINE\b|\bENTITIES\b/.test(source)) result = readDxf(source);
    else if (/^[[{]/.test(source)) {
      const data = JSON.parse(source);
      const feature = data.type === "FeatureCollection" ? (data.features || [])[0] : data;
      const geometry = feature && feature.geometry ? feature.geometry : feature;
      if (geometry && geometry.type === "Polygon") {
        const ring = geometry.coordinates[0].slice(0, -1).map(([x, y]) => ({ x: Number(x), y: Number(y) }));
        // Longitude and latitude are degrees. They are not a drawing in metres and cannot be calibrated as one.
        if (ring.every((point) => Math.abs(point.x) <= 180 && Math.abs(point.y) <= 90)) throw new Error("degrees");
        result = { units: "", shapes: [ring] };
      } else result = { units: "", shapes: [Array.isArray(data) ? data : []] };
    } else result = { units: "", shapes: [readRows(source, 2).map((row) => ({ id: row.id, x: row.values[0], y: row.values[1] }))] };
    result.shapes = result.shapes.filter((points) => good(points, "x", "y"))
      .map((points) => points.map((point, index) => ({ id: String(point.id || `P${index + 1}`), x: Number(point.x), y: Number(point.y) })))
      .sort((one, two) => Math.abs(shoelace(two)) - Math.abs(shoelace(one)));
    if (!result.shapes.length) throw new Error("empty");
    return result;
  }

  function readControls(text) {
    const source = String(text || "").trim();
    if (source.startsWith("[")) return JSON.parse(source);
    return readRows(source, 4).map((row, index) => ({ id: row.id || `CP${index + 1}`, source_x: row.values[0], source_y: row.values[1], target_x: row.values[2], target_y: row.values[3] }));
  }

  /* Drawing: grid, corners, side lengths, area and the north of the coordinate grid. */
  function svg(points, options) {
    const { lang, area, unit, draft, title, north } = options || {}, tr = words(lang);
    if (!good(points, "x", "y")) return "";
    points = points.map((point) => ({ x: Number(point.x), y: Number(point.y) }));
    const xs = points.map((point) => point.x), ys = points.map((point) => point.y);
    const minX = Math.min(...xs), maxX = Math.max(...xs), minY = Math.min(...ys), maxY = Math.max(...ys);
    const W = 440, H = 300, scale = Math.min((W - 170) / Math.max(maxX - minX, 0.001), (H - 110) / Math.max(maxY - minY, 0.001));
    const left = (W - (maxX - minX) * scale) / 2, top = (H - (maxY - minY) * scale) / 2;
    const at = points.map((point) => ({ x: left + (point.x - minX) * scale, y: top + (maxY - point.y) * scale }));
    const middle = { x: at.reduce((sum, point) => sum + point.x, 0) / at.length, y: at.reduce((sum, point) => sum + point.y, 0) / at.length };
    const away = (point, distance) => {
      const x = point.x - middle.x, y = point.y - middle.y, size = Math.hypot(x, y) || 1;
      return { x: (point.x + (x / size) * distance).toFixed(1), y: (point.y + (y / size) * distance + 3.5).toFixed(1) };
    };
    const measure = unit === undefined ? tr("م", "m") : unit;
    // A drawing with many corners keeps its corner names; the lengths stay readable in the table.
    const lengths = points.length > 12 ? "" : sides(points).map((side, index) => {
      const next = at[(index + 1) % at.length], spot = away({ x: (at[index].x + next.x) / 2, y: (at[index].y + next.y) / 2 }, 26);
      return `<text x="${spot.x}" y="${spot.y}" font-size="11" font-weight="700" text-anchor="middle" fill="currentColor">${esc(show(side.length))} ${esc(measure)}</text>`;
    }).join("");
    const lines = [...Array(19)].map((_, index) => `<path d="M${index * 24 + 4} 0V${H}" />`).join("") + [...Array(12)].map((_, index) => `<path d="M0 ${index * 24 + 18}H${W}" />`).join("");
    return `<svg viewBox="0 0 ${W} ${H}" direction="ltr" role="img" aria-label="${esc(title || tr("رسم حدود القطعة", "Drawing of the plot boundary"))}" style="display:block;width:100%;max-height:340px;border:1px solid var(--line, var(--border-color, #ccc));border-radius:12px" xmlns="http://www.w3.org/2000/svg">
      <g stroke="#bd9650" stroke-opacity=".14" stroke-width=".8">${lines}</g>
      <polygon points="${at.map((point) => `${point.x.toFixed(1)},${point.y.toFixed(1)}`).join(" ")}" fill="#bd9650" fill-opacity="${draft ? ".07" : ".2"}" stroke="#bd9650" stroke-width="2.6"${draft ? ' stroke-dasharray="7 5"' : ""}/>
      ${lengths}${at.map((point, index) => { const spot = away(point, 14); return `<circle cx="${point.x.toFixed(1)}" cy="${point.y.toFixed(1)}" r="4" fill="#bd9650"/><text x="${spot.x}" y="${spot.y}" font-size="11" font-weight="700" text-anchor="middle" fill="currentColor">P${index + 1}</text>`; }).join("")}
      ${area ? `<text x="${middle.x.toFixed(1)}" y="${(middle.y + 5).toFixed(1)}" font-size="14" font-weight="700" text-anchor="middle" fill="currentColor">${esc(show(area))} ${tr("م²", "m²")}</text>` : ""}
      ${north === false ? "" : `<g transform="translate(412 30)" fill="none" stroke="currentColor"><path d="M0 14V-12M-5 -5L0 -13L5 -5" stroke-width="1.6"/><text x="-13" y="4" font-size="11" font-weight="700" text-anchor="middle" fill="currentColor" stroke="none">N</text></g>`}</svg>`;
  }

  /* Map links open a place in the person's own map app. MAPS.ME has no web page, so its link needs the app. */
  function links(latitude, longitude, name, lang, style) {
    if (latitude == null || longitude == null || latitude === "" || longitude === "") return "";
    const lat = Number(latitude), lng = Number(longitude), label = encodeURIComponent(name || "EGID"), tr = words(lang);
    if (!(Math.abs(lat) <= 90 && Math.abs(lng) <= 180) || (!lat && !lng)) return "";
    return [[`https://www.google.com/maps/search/?api=1&query=${lat},${lng}`, "Google Maps"], [`https://maps.apple.com/?ll=${lat},${lng}&q=${label}`, "Apple Maps"],
      [`https://earth.google.com/web/search/${lat},${lng}`, "Google Earth"],
      [`mapswithme://map?v=1&ll=${lat},${lng}&n=${label}`, "MAPS.ME", tr("يفتح في التطبيق لو متثبت على جهازك", "Opens in the app if it is installed on your device")]]
      .map(([url, text, hint]) => `<a class="${esc(style || "chip")}" data-egid-map-app href="${esc(url)}"${hint ? ` title="${esc(hint)}"` : ' target="_blank" rel="noopener noreferrer"'}>📍 ${text}</a>`).join(" ");
  }

  const center = (geo) => ({ latitude: geo.reduce((sum, point) => sum + Number(point.latitude), 0) / geo.length, longitude: geo.reduce((sum, point) => sum + Number(point.longitude), 0) / geo.length });

  let loading = null;
  function leaflet() {
    if (window.L && window.L.map) return Promise.resolve(window.L);
    loading = loading || new Promise((resolve, reject) => {
      const style = document.createElement("link"), script = document.createElement("script");
      style.rel = "stylesheet"; style.href = assets() + "vendor/leaflet/leaflet.css";
      script.src = assets() + "vendor/leaflet/leaflet.js";
      script.onload = () => resolve(window.L); script.onerror = () => { loading = null; reject(new Error("map")); };
      document.head.append(style, script);
    });
    return loading;
  }

  // Tap points on the map: distance between them, then the area. A rough guide, never a survey.
  function measureOn(map, button, output, lang) {
    const tr = words(lang), layer = window.L.layerGroup().addTo(map);
    let points = [], active = false;
    const draw = () => {
      layer.clearLayers();
      points.forEach((point) => window.L.circleMarker(point, { radius: 5, color: "#0a84ff" }).addTo(layer));
      if (points.length > 1) window.L.polyline(points, { color: "#0a84ff", weight: 2 }).addTo(layer);
      if (points.length > 2) window.L.polygon(points, { color: "#0a84ff", weight: 1, fillOpacity: 0.12 }).addTo(layer);
      const length = points.slice(1).reduce((sum, point, index) => sum + map.distance(points[index], point), 0);
      const turn = Math.PI / 180, first = points[0];
      const flat = points.map((point) => ({ x: (point.lng - first.lng) * turn * 6371008.8 * Math.cos(first.lat * turn), y: (point.lat - first.lat) * turn * 6371008.8 }));
      output.textContent = !active && !points.length ? "" : points.length < 2 ? tr("اضغط على الخريطة لتحديد نقاط القياس.", "Tap the map to place the measuring points.")
        : `${tr("المسافة", "Distance")}: ${length >= 1000 ? `${show(length / 1000)} ${tr("كم", "km")}` : `${show(length, 0)} ${tr("م", "m")}`}${
          points.length > 2 ? ` · ${tr("المساحة", "Area")}: ${show(Math.abs(shoelace(flat)), 0)} ${tr("م²", "m²")}` : ""} — ${tr("قياس تقريبي وليس رفعًا مساحيًا.", "Approximate, not a survey.")}`;
    };
    button.onclick = () => {
      active = !active;
      if (active) points = [];
      button.classList.toggle("on", active); button.setAttribute("aria-pressed", String(active));
      button.textContent = active ? `✓ ${tr("إنهاء القياس", "Finish")}` : `📏 ${tr("قياس", "Measure")}`;
      draw();
    };
    map.on("click", (event) => { if (active) { points.push(event.latlng); draw(); } });
  }

  function mapInto(box, plot) {
    const holder = box.querySelector("[data-plot-map]");
    if (!holder) return;
    leaflet().then((L) => {
      if (!holder.isConnected || holder._egidMap) return;
      const map = holder._egidMap = L.map(holder, { scrollWheelZoom: false });
      const tiles = (name) => L.tileLayer(`https://server.arcgisonline.com/ArcGIS/rest/services/${name}/MapServer/tile/{z}/{y}/{x}`, { maxZoom: 21, maxNativeZoom: 18, attribution: "© Esri" });
      const tr = words(plot.lang), satellite = tiles("World_Imagery").addTo(map);
      L.control.layers({ [tr("قمر صناعي", "Satellite")]: satellite, [tr("شوارع", "Streets")]: tiles("World_Street_Map"), [tr("طبوغرافي", "Topographic")]: tiles("World_Topo_Map") }).addTo(map);
      L.control.scale({ imperial: false }).addTo(map);
      const ring = plot.geo.map((point) => [Number(point.latitude), Number(point.longitude)]);
      const shape = L.polygon(ring, { color: "#e0b45c", weight: 3, fillOpacity: 0.2, dashArray: plot.approved ? null : "8 6" }).addTo(map);
      ring.forEach((point, index) => L.circleMarker(point, { radius: 4, color: "#e0b45c", fillOpacity: 1 }).bindTooltip(`P${index + 1}`, { permanent: ring.length <= 12, direction: "top" }).addTo(map));
      map.fitBounds(shape.getBounds(), { padding: [36, 36], maxZoom: 19 });
      measureOn(map, box.querySelector("[data-plot-measure]"), box.querySelector("[data-plot-measured]"), plot.lang);
      // The page may still be opening when the map starts.
      setTimeout(() => holder.isConnected && map.invalidateSize().fitBounds(shape.getBounds(), { padding: [36, 36], maxZoom: 19 }), 350);
    }).catch(() => { holder.textContent = words(plot.lang)("تعذر تحميل الخريطة.", "The map could not load."); });
  }

  /* Files */
  const note = (plot) => plot.approved
    ? words(plot.lang)("حدود راجعتها EGID للعرض، ولا تغني عن المستند المساحي الرسمي.", "Boundary reviewed by EGID for display. It does not replace the official survey document.")
    : plot.raw ? words(plot.lang)("رسم المصدر قبل المعايرة: مكانه على الأرض ووحداته لم تُعتمد بعد.", "Source drawing before calibration: its place on the ground and its units are not approved yet.")
      : words(plot.lang)("مسودة لم تُعتمد حدودها بعد.", "Draft: the boundary is not approved yet.");
  const files = {
    geojson: (plot) => JSON.stringify({ type: "FeatureCollection", features: [{ type: "Feature",
      properties: { code: plot.code, name: plot.name, area_sqm: plot.area, perimeter_m: plot.perimeter, survey_crs: plot.crs, approved: Boolean(plot.approved), note: note(plot) },
      geometry: { type: "Polygon", coordinates: [[...plot.geo, plot.geo[0]].map((point) => [Number(point.longitude), Number(point.latitude)])] } }] }, null, 2),
    kml: (plot) => `<?xml version="1.0" encoding="UTF-8"?>\n<kml xmlns="http://www.opengis.net/kml/2.2"><Document><name>${esc(plot.code)}</name><Placemark><name>${esc(plot.name || plot.code)}</name><description>${esc(note(plot))}</description><Style><LineStyle><color>ff5cb4e0</color><width>3</width></LineStyle><PolyStyle><color>405cb4e0</color></PolyStyle></Style><Polygon><outerBoundaryIs><LinearRing><coordinates>${[...plot.geo, plot.geo[0]].map((point) => `${Number(point.longitude)},${Number(point.latitude)},0`).join(" ")}</coordinates></LinearRing></outerBoundaryIs></Polygon></Placemark></Document></kml>\n`,
    csv: (plot) => `\ufeffPoint,${plot.raw ? "X,Y" : "Easting,Northing"},Latitude,Longitude,Side,Side length (${plot.unit === "" ? "drawing units" : "m"})\r\n${sides(plot.points).map((side, index) => [`P${index + 1}`, plot.points[index].x, plot.points[index].y,
      (plot.geo[index] || {}).latitude, (plot.geo[index] || {}).longitude, `P${side.from}-P${side.to}`, side.length.toFixed(3)].join(",")).join("\r\n")}\r\n`,
    dxf: (plot) => {
      const out = [0, "SECTION", 2, "HEADER", 9, "$ACADVER", 1, "AC1009", 9, "$INSUNITS", 70, 6, 0, "ENDSEC", 0, "SECTION", 2, "ENTITIES", 0, "POLYLINE", 8, "PLOT", 66, 1, 10, 0, 20, 0, 30, 0, 70, 1];
      plot.points.forEach((point) => out.push(0, "VERTEX", 8, "PLOT", 10, point.x, 20, point.y, 30, 0));
      out.push(0, "SEQEND", 8, "PLOT");
      plot.points.forEach((point, index) => out.push(0, "TEXT", 8, "POINTS", 10, point.x, 20, point.y, 30, 0, 40, 1, 1, `P${index + 1}`));
      return `${out.concat(0, "ENDSEC", 0, "EOF").join("\r\n")}\r\n`;
    },
  };
  const TYPES = { geojson: "application/geo+json", kml: "application/vnd.google-earth.kml+xml", csv: "text/csv;charset=utf-8", dxf: "application/dxf" };
  function download(plot, kind) {
    const link = document.createElement("a");
    link.href = URL.createObjectURL(new Blob([files[kind](plot)], { type: TYPES[kind] }));
    link.download = `${String(plot.code || "plot").replace(/[^\w-]+/g, "-")}${plot.approved ? "" : "-draft"}.${kind}`;
    document.body.append(link); link.click();
    setTimeout(() => { URL.revokeObjectURL(link.href); link.remove(); }, 1000);
  }

  /* One A4 page for every print of the site. A hidden frame prints on iPhone too and no pop-up blocker can stop it. */
  // The number depends on the content alone: two copies with the same number say the same thing.
  function reportNumber(text) {
    let hash = 2166136261;
    for (const letter of String(text)) hash = Math.imul(hash ^ letter.codePointAt(0), 16777619) >>> 0;
    return "R-" + hash.toString(36).toUpperCase().padStart(7, "0");
  }

  // Add a language here and every print dialog offers it. "words" must also know its texts.
  const LANGUAGES = { ar: { name: "العربية", only: "عربي فقط", dir: "rtl", locale: "ar-EG" }, en: { name: "English", only: "English only", dir: "ltr", locale: "en-GB" } };
  const FONT = () => [["arabic", "U+600-6FF,U+750-77F,U+FB50-FDFF,U+FE70-FEFC"], ["latin", "U+0-24F,U+2000-206F,U+2190-2193,U+2212"]].flatMap(([script, range]) => [400, 700].map((weight) =>
    `@font-face{font-family:"IBM Plex Sans Arabic";font-weight:${weight};src:url("${assets()}fonts/ibm-plex-sans-arabic-${script}-${weight}-normal.woff2") format("woff2");unicode-range:${range}}`)).join("");

  // "parts" holds the same document once per language. Each language starts on its own page, under one report number.
  function print({ parts, title, body, lang, footer }) {
    const pages = parts || [{ lang, title, body }], frame = document.createElement("iframe");
    const number = reportNumber(pages.map((part) => part.title + part.body).join("")), now = new Date();
    document.querySelectorAll("#egid-print-frame").forEach((old) => old.remove());
    frame.id = "egid-print-frame"; frame.setAttribute("aria-hidden", "true"); frame.tabIndex = -1;
    frame.style.cssText = "position:fixed;right:0;bottom:0;width:1px;height:1px;border:0;opacity:0;pointer-events:none";
    frame.onload = async () => {
      const fonts = frame.contentDocument.fonts;
      // The paper waits for its font, but never more than 3 seconds.
      if (fonts) await Promise.race([fonts.ready, new Promise((done) => setTimeout(done, 3000))]);
      if (frame.isConnected) { frame.contentWindow.focus(); frame.contentWindow.print(); }
    };
    const paper = (part) => {
      const language = LANGUAGES[part.lang] ? part.lang : "ar", tr = words(language);
      return `<section class="wrap" lang="${language}" dir="${LANGUAGES[language].dir}">
      <header><div><h1>EGID — ${tr("بوابة مصر للتنمية الصناعية", "Egypt Gate for Industrial Development")}</h1><div>${esc(part.title)}</div></div><div><bdi>${esc(now.toLocaleString(LANGUAGES[language].locale))}</bdi></div></header>
      ${part.body}<footer><span>EGID · ${tr("رقم التقرير", "Report No.")} <bdi>${number}</bdi></span><span>${esc(footer || "")}</span></footer></section>`;
    };
    const first = LANGUAGES[pages[0].lang] ? pages[0].lang : "ar";
    frame.srcdoc = `<!DOCTYPE html><html lang="${first}" dir="${LANGUAGES[first].dir}"><head><meta charset="UTF-8"><title>EGID - ${esc(pages[0].title)}</title><style>${FONT()}
      @page{size:A4 portrait;margin:12mm}*{box-sizing:border-box}body{font-family:"IBM Plex Sans Arabic",Cairo,system-ui,sans-serif;color:#111827;background:#fff;margin:0;font-size:11pt;line-height:1.5;-webkit-print-color-adjust:exact;print-color-adjust:exact}
      .wrap{width:100%;max-width:186mm;margin:0 auto}.wrap+.wrap{break-before:page}header,footer{display:flex;justify-content:space-between;gap:10mm}header{border-bottom:2.5px solid #8f6d34;padding-bottom:8px;margin-bottom:14px}h1{margin:0;font-size:15pt;color:#705324}
      h2,.hdr{font-size:12pt;font-weight:700;color:#705324;border-bottom:1px solid #e4e4e7;margin:14px 0 8px;break-after:avoid}a{color:#1d4ed8}table{width:100%;border-collapse:collapse;margin-bottom:10px;font-size:9.5pt;table-layout:fixed;overflow-wrap:anywhere}th,td{border:1px solid #d4d4d8;padding:5px 6px;text-align:start}th{background:#f4f4f6;color:#705324}
      tr,svg,.card,.cell{break-inside:avoid}.card,.group{border:1px solid #d4d4d8;border-radius:8px;padding:10px;margin-bottom:10px}.cell{display:flex;justify-content:space-between;padding:5px 0;border-bottom:1px solid #e4e4e7}.cell:last-child{border:0}.val{font-weight:700}
      footer{margin-top:16px;border-top:1px solid #d4d4d8;padding-top:6px;font-size:8.5pt;color:#52525b}.leaflet-container,[data-plot-tools]{display:none}</style></head><body>${pages.map(paper).join("")}</body></html>`;
    document.body.append(frame);
  }

  /* Asks for the print language every time: all languages together, or one alone.
     "render" returns { title, body } for one language and may take its time; "done" runs when all are ready. */
  function printChoice({ lang, render, footer, done }) {
    const tr = words(lang), codes = Object.keys(LANGUAGES), dialog = document.createElement("dialog");
    document.querySelectorAll("#egid-print-choice").forEach((old) => old.remove());
    dialog.id = "egid-print-choice"; dialog.dir = lang === "en" ? "ltr" : "rtl";
    dialog.setAttribute("aria-label", tr("لغة الطباعة", "Print language"));
    dialog.style.cssText = "margin:auto;width:min(92vw,380px);padding:18px;border:1px solid var(--line,#d4d4d8);border-radius:16px;background:var(--card,#fff);color:var(--text,#111827);font:inherit";
    const look = "display:block;width:100%;min-height:46px;margin-top:10px;padding:8px 12px;border:1px solid var(--gold,#8f6d34);border-radius:12px;background:transparent;color:inherit;font:inherit;font-weight:700;cursor:pointer";
    dialog.innerHTML = `<b style="font-size:17px">🖨️ ${tr("اختر لغة الطباعة", "Choose the print language")}</b>
      <button type="button" style="${look}" data-print-languages="${codes.join(",")}">${codes.map((code) => LANGUAGES[code].name).join(" + ")}</button>
      ${codes.map((code) => `<button type="button" style="${look}" lang="${code}" data-print-languages="${code}">${LANGUAGES[code].only}</button>`).join("")}
      <button type="button" style="${look};border-color:transparent;font-weight:400" data-print-cancel>${tr("إلغاء", "Cancel")}</button><p role="status" style="margin:8px 0 0"></p>`;
    const status = dialog.querySelector("[role=status]");
    dialog.addEventListener("close", () => dialog.remove());
    dialog.addEventListener("click", async (event) => {
      if (event.target === dialog || event.target.closest("[data-print-cancel]")) return dialog.close();
      const choice = event.target.closest("[data-print-languages]");
      if (!choice) return;
      dialog.querySelectorAll("button").forEach((button) => { button.disabled = true; });
      status.textContent = tr("جارٍ تجهيز الورق…", "Preparing the pages…");
      const parts = [];
      let failed = false;
      try {
        for (const code of choice.dataset.printLanguages.split(",")) parts.push({ lang: code, ...await render(code) });
      } catch (error) { failed = true; console.error(error); }
      if (done) done();
      if (failed) {
        status.textContent = tr("تعذر تجهيز الطباعة. حاول مرة أخرى.", "The print could not be prepared. Try again.");
        dialog.querySelectorAll("button").forEach((button) => { button.disabled = false; });
        return;
      }
      dialog.close();
      print({ parts, footer });
    });
    document.body.append(dialog);
    dialog.showModal();
  }

  const table = (plot) => {
    const tr = words(plot.lang), cell = (value) => `<td><bdi dir="ltr">${esc(value)}</bdi></td>`;
    return `<table class="v9-tbl table table-bordered table-sm"><thead><tr><th>${tr("الضلع", "Side")}</th>${plot.raw ? "" : `<th>${tr("الاتجاه", "Faces")}</th>`}<th>${tr("الطول", "Length")}</th></tr></thead><tbody>${sides(plot.points).map((side) =>
      `<tr>${cell(`P${side.from} – P${side.to}`)}${plot.raw ? "" : `<td>${tr(...side.face)}</td>`}${cell(`${show(side.length, 3)}${plot.unit === "" ? "" : " m"}`)}</tr>`).join("")}</tbody></table>
      <table class="v9-tbl table table-bordered table-sm"><thead><tr><th>${tr("النقطة", "Point")}</th>${plot.raw ? "<th>X</th><th>Y</th>" : "<th>E</th><th>N</th><th>Lat</th><th>Lon</th>"}</tr></thead><tbody>${plot.points.map((point, index) => {
        const geo = plot.geo[index]; return `<tr>${cell(`P${index + 1}`)}${cell(point.x.toFixed(3))}${cell(point.y.toFixed(3))}${plot.raw ? "" : cell(geo ? Number(geo.latitude).toFixed(7) : "—") + cell(geo ? Number(geo.longitude).toFixed(7) : "—")}</tr>`; }).join("")}</tbody></table>`;
  };
  const facts = (plot) => {
    const tr = words(plot.lang);
    if (plot.area == null) return "";
    return `<p><b>${tr("المساحة", "Area")}:</b> ${esc(show(plot.area))} ${tr("م²", "m²")} · <b>${tr("المحيط", "Perimeter")}:</b> ${esc(show(plot.perimeter))} ${tr("م", "m")}${plot.crs ? ` · <b>${tr("نظام الإحداثيات", "Coordinate system")}:</b> <bdi>${esc(plot.crs)}</bdi>` : ""}</p>`;
  };
  /* The printed sheet: every recorded value the reader was given, and nothing that is missing or unknown. */
  const VALUES = { "Industrial Land": "أرض صناعية", Factory: "مصنع", Warehouse: "مخزن", Workshop: "ورشة", "Full Project": "مشروع كامل", Opportunity: "فرصة", Sale: "بيع", Lease: "إيجار", Investment: "استثمار", Usufruct: "حق انتفاع",
    Meters: "أمتار", Millimeters: "مليمترات", Feet: "أقدام", "2D Affine Least Squares": "تحويل أفيني ثنائي الأبعاد بالمربعات الصغرى", "Not Started": "لم يبدأ", "Evidence Required": "مطلوب أدلة", "Calculated - Pending Review": "محسوبة وتنتظر المراجعة",
    Approved: "معتمد", Rejected: "مرفوض", "Not Submitted": "لم يُقدَّم", "Pending Survey Review": "تنتظر المراجعة المساحية", Verified: "تم التحقق", Submitted: "مُقدَّم", "Under Review": "قيد المراجعة", "Pending Review": "تنتظر المراجعة",
    "Owner supplied pin": "نقطة قدّمها المالك", "Google Maps shared location": "موقع مشترك من خرائط Google", "EGID field survey": "رفع ميداني من EGID", "Official GIS reference": "مرجع رسمي لنظم المعلومات الجغرافية", "Supporting document": "مستند مؤيد",
    Cash: "نقدًا", Installments: "تقسيط", "Cash or Installments": "نقدًا أو تقسيط", Negotiable: "قابل للتفاوض", under_review: "قيد المراجعة", valid: "سارية", renewed: "مجددة", renewal_required: "تحتاج تجديدًا", expired: "منتهية", unavailable: "غير متاحة",
    Steel: "حديد", "Reinforced Concrete": "خرسانة مسلحة", Mixed: "مختلط", Other: "أخرى", Connected: "موصَّل", Available: "متاح", "Not Available": "غير متاح", Pending: "قيد الانتظار", "Non-compliant": "غير مطابق", Disputed: "متنازع عليه", "Not Required": "غير مطلوب",
    Unpublished: "غير منشور", Published: "منشور", Paused: "متوقف مؤقتًا", Archived: "مؤرشف" };
  const SECTIONS = [
    ["بيانات القطعة", "Plot details", [["asset_reference_code", "الكود المرجعي", "Reference code"], ["asset_type", "النوع", "Type"], ["transaction_type", "نوع التعامل", "Transaction"], ["governorate", "المحافظة", "Governorate"], ["city", "المدينة", "City"],
      ["industrial_zone", "المنطقة الصناعية", "Industrial zone"], ["block_number", "البلوك", "Block"], ["plot_number", "رقم القطعة", "Plot number"], ["industrial_activity", "النشاط", "Activity"], ["location_address", "العنوان", "Address"],
      ["land_area_sqm", "مساحة الأرض المسجلة", "Recorded land area", "m²"], ["built_area_sqm", "المساحة المبنية", "Built area", "m²"], ["plot_length_m", "الطول", "Length", "m"], ["plot_width_m", "العرض", "Width", "m"],
      ["building_height_m", "ارتفاع المبنى", "Building height", "m"], ["clear_height_m", "الارتفاع الصافي", "Clear height", "m"], ["building_structure_type", "نوع الإنشاء", "Structure"],
      ["asking_price", "السعر المطلوب", "Asking price", "currency"], ["payment_method", "طريقة السداد", "Payment"], ["down_payment_percent", "المقدم", "Down payment", "%"], ["installment_months", "عدد شهور التقسيط", "Instalment months"]]],
    ["الحدود والجيران", "Neighbours", [["neighbour_north", "بحري", "North"], ["neighbour_south", "قبلي", "South"], ["neighbour_east", "شرقي", "East"], ["neighbour_west", "غربي", "West"]]],
    ["المرافق والتراخيص", "Utilities and licences", [["electrical_capacity_kva", "القدرة الكهربائية", "Electrical capacity", "kVA"], ["electrical_connection_status", "الكهرباء", "Electricity"], ["water_status", "المياه", "Water"], ["drainage_status", "الصرف", "Drainage"],
      ["natural_gas_status", "الغاز الطبيعي", "Natural gas"], ["telecom_status", "الاتصالات", "Telecom"], ["fire_safety_status", "الحماية من الحريق", "Fire safety"], ["ownership_status", "مراجعة الملكية", "Ownership review"],
      ["building_permit_status", "رخصة البناء", "Building permit"], ["license_status", "الرخصة", "Licence"], ["license_expiry_date", "انتهاء الرخصة", "Licence expiry"]]],
    ["المعايرة", "Calibration", [["cad_calibration_status", "حالة المعايرة", "Calibration status"], ["cad_boundary_review_status", "مراجعة الحدود", "Boundary review"], ["cad_source_crs", "نظام إحداثيات الرسم", "Drawing coordinate system"],
      ["cad_source_units", "وحدات الرسم", "Drawing units"], ["cad_target_crs", "النظام المستهدف", "Target coordinate system"], ["cad_calibration_method", "طريقة المعايرة", "Method"], ["cad_control_points_count", "عدد نقاط التحكم", "Control points"],
      ["cad_rms_error_m", "الخطأ التربيعي المتوسط RMS", "RMS error", "m", 4], ["cad_max_residual_m", "أقصى انحراف", "Largest residual", "m", 4], ["cad_measured_area_sqm", "المساحة المحسوبة", "Calculated area", "m²"], ["cad_perimeter_m", "المحيط المحسوب", "Calculated perimeter", "m"]]],
    ["الموقع المرجعي والمراجعة", "Reference place and review", [["latitude", "خط العرض", "Latitude", "", 7], ["longitude", "خط الطول", "Longitude", "", 7], ["coordinate_source", "مصدر الموقع", "Source of the place"], ["coordinate_status", "حالة الموقع", "State of the place"],
      ["coordinate_reviewed_on", "تاريخ مراجعة الموقع", "Place reviewed on"], ["verification_status", "حالة التحقق", "Verification"], ["reviewed_on", "تاريخ التحقق", "Verified on"], ["publication_status", "حالة النشر", "Publication"]]],
  ];
  // The record stores the number of the activity; the sheet prints its name, or nothing when the name is not known here.
  function activity(asset, tr) {
    const id = asset.industrial_activity, page = typeof window === "undefined" ? {} : window;
    const row = ((page.EGID_SITE_CONTENT || {}).classification || []).find((item) => item.name === id) || { title_ar: asset.activity_ar, title_en: asset.activity_en };
    const title = !row.title_ar && id && page.frappe && page.frappe.utils && page.frappe.utils.get_link_title ? page.frappe.utils.get_link_title("EGID Classification", id) : "";
    return id ? tr(row.title_ar, row.title_en) || (title === id ? "" : title) : "";
  }
  const EMPTY = [null, undefined, "", "Unknown", "Not Provided"];
  function details(plot) {
    const tr = words(plot.lang), asset = { ...plot.asset, industrial_activity: activity(plot.asset || {}, tr) }, blank = (value) => EMPTY.includes(value) || (typeof value === "number" && !value) || value === "0" || value === "0.0";
    const value = (raw, unit, digits) => typeof raw === "number" ? `${raw.toLocaleString("en-US", { maximumFractionDigits: digits == null ? 2 : digits, useGrouping: digits !== 7 })}${unit ? ` ${unit === "currency" ? asset.currency || "EGP" : unit}` : ""}` : tr(VALUES[raw] || raw, String(raw).replace(/^[a-z]/, (letter) => letter.toUpperCase()).replace(/_/g, " "));
    // A zero is a real result only for the calibration error of a calculated plot.
    const has = ([key]) => /^cad_(rms|max)/.test(key) ? Boolean(asset.cad_transformed_vertices_json) && asset[key] != null : !blank(asset[key]);
    return SECTIONS.map(([ar, en, fields]) => {
      const cells = fields.filter(has).map(([key, labelAr, labelEn, unit, digits]) => `<th>${tr(labelAr, labelEn)}</th><td><bdi>${esc(value(asset[key], unit, digits))}</bdi></td>`);
      if (cells.length % 2) cells.push("<th></th><td></td>");
      return cells.length ? `<h2>${tr(ar, en)}</h2><table data-sheet><tbody>${cells.map((cell, index) => (index % 2 ? `${cell}</tr>` : `<tr>${cell}`)).join("")}</tbody></table>` : "";
    }).join("") + controls(plot) + sources(plot);
  }
  function controls(plot) {
    const asset = plot.asset || {}, points = list(asset.cad_control_points_json), errors = list(asset.cad_control_residuals_json), tr = words(plot.lang);
    if (!points.length) return "";
    const cell = (value) => `<td><bdi dir="ltr">${esc(value == null ? "—" : value)}</bdi></td>`;
    return `<h2>${tr("نقاط التحكم والانحراف عند كل نقطة", "Control points and the residual at each")}</h2><table><thead><tr><th>${tr("النقطة", "Point")}</th><th>X</th><th>Y</th><th>E</th><th>N</th><th>${tr("الانحراف (م)", "Residual (m)")}</th></tr></thead><tbody>${points.map((point, index) =>
      `<tr>${[point.id || `CP${index + 1}`, point.source_x, point.source_y, point.target_x, point.target_y, errors[index] == null ? null : Number(errors[index]).toFixed(4)].map(cell).join("")}</tr>`).join("")}</tbody></table>`;
  }
  function sources(plot) {
    const rows = list((plot.asset || {}).data_sources), tr = words(plot.lang);
    return rows.length ? `<h2>${tr("مصادر البيانات", "Data sources")}</h2><table><thead><tr><th>${tr("البيان", "Item")}</th><th>${tr("المصدر", "Source")}</th><th>${tr("تاريخ المراجعة", "Checked on")}</th></tr></thead><tbody>${rows.map((row) =>
      `<tr><td>${esc(row.datum)}</td><td>${esc(row.source)}</td><td><bdi>${esc(row.checked_on || "—")}</bdi></td></tr>`).join("")}</tbody></table>` : "";
  }

  // The satellite picture on paper: plain images with the outline over them, so it prints without a live map.
  function paperMap(plot) {
    const tr = words(plot.lang), pin = plot.pin && [plot.pin], ring = plot.geo.length ? plot.geo : pin;
    if (!ring) return "";
    const W = 700, H = 380, world = (point, zoom) => { const size = 256 * 2 ** zoom, lat = Number(point.latitude) * Math.PI / 180;
      return { x: (Number(point.longitude) + 180) / 360 * size, y: (1 - Math.asinh(Math.tan(lat)) / Math.PI) / 2 * size }; };
    let zoom = 18, at, box;
    for (; zoom > 2; zoom -= 1) {
      at = ring.map((point) => world(point, zoom));
      box = [Math.min(...at.map((p) => p.x)), Math.max(...at.map((p) => p.x)), Math.min(...at.map((p) => p.y)), Math.max(...at.map((p) => p.y))];
      if (box[1] - box[0] < W * 0.7 && box[3] - box[2] < H * 0.7) break;
    }
    const x0 = Math.round((box[0] + box[1]) / 2 - W / 2), y0 = Math.round((box[2] + box[3]) / 2 - H / 2), images = [];
    for (let x = Math.floor(x0 / 256); x * 256 < x0 + W; x += 1) for (let y = Math.floor(y0 / 256); y * 256 < y0 + H; y += 1)
      images.push(`<img alt="" src="https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/${zoom}/${y}/${x}" style="position:absolute;left:${(x * 256 - x0) / W * 100}%;top:${(y * 256 - y0) / H * 100}%;width:${25600 / W}%;height:${25600 / H}%">`);
    const spots = at.map((p) => [(p.x - x0).toFixed(1), (p.y - y0).toFixed(1)]);
    const shape = plot.geo.length ? `<polygon points="${spots.map((p) => p.join(",")).join(" ")}" fill="#ffd34d" fill-opacity=".15" stroke="#ffd34d" stroke-width="3"${plot.approved ? "" : ' stroke-dasharray="8 6"'}/>${spots.map((p, index) =>
      `<text x="${p[0]}" y="${p[1] - 7}" font-size="14" font-weight="700" text-anchor="middle" fill="#fff" stroke="#000" stroke-width="3" paint-order="stroke">P${index + 1}</text>`).join("")}` : `<circle cx="${spots[0][0]}" cy="${spots[0][1]}" r="7" fill="#d33" stroke="#fff" stroke-width="2.5"/>`;
    return `<h2>${plot.geo.length ? tr("القطعة على صورة القمر الصناعي", "The plot on satellite imagery") : tr("الموقع المرجعي على صورة القمر الصناعي", "The reference place on satellite imagery")}</h2>
      <div data-paper-map class="group" style="position:relative;overflow:hidden;padding:0;aspect-ratio:${W}/${H}">${images.join("")}<svg viewBox="0 0 ${W} ${H}" direction="ltr" style="position:absolute;inset:0;width:100%;height:100%" xmlns="http://www.w3.org/2000/svg">${shape}</svg></div>
      <p style="font-size:8.5pt">${plot.geo.length ? "" : `${tr("نقطة مرجعية فقط، وليست حدود القطعة.", "A reference point only, not the plot boundary.")} `}<bdi dir="ltr">© Esri, Maxar, Earthstar Geographics</bdi></p>`;
  }
  function printPlot(plot) {
    const page = (lang) => {
      const copy = plot.asset && fromAsset(plot.asset, { lang, drawing: plot.raw }) || { ...plot, lang };
      return { title: `${words(lang)("بطاقة القطعة", "Plot sheet")} — ${copy.code}`, body: sheet(copy) };
    };
    return printChoice({ lang: plot.lang, footer: plot.code, render: page });
  }
  function sheet(plot) {
    const tr = words(plot.lang);
    return `<h2>${esc(plot.name || plot.code)}</h2>${plot.place ? `<p>${esc(plot.place)}</p>` : ""}<p><b>${esc(note(plot))}</b></p>${facts(plot)}${svg(plot.points, { lang: plot.lang, area: plot.area, unit: plot.unit, draft: !plot.approved, north: !plot.raw })}
      <h2>${tr("الأضلاع والنقاط", "Sides and points")}</h2>${table(plot)}${paperMap(plot)}${details(plot)}`;
  }

  // Builds a plot from a saved asset. Staff can also ask for the raw drawing of an asset that has no calculated boundary yet.
  function fromAsset(asset, extra) {
    const calculated = list(asset.cad_transformed_vertices_json), geo = list(asset.cad_map_vertices_json);
    const raw = !good(calculated, "x", "y") && extra && extra.drawing;
    const points = (raw ? list(asset.cad_source_vertices_json) : calculated).map((point) => ({ x: Number(point && point.x), y: Number(point && point.y) }));
    if (!good(points, "x", "y")) return null;
    const metres = !raw || asset.cad_source_units === "Meters", place = [asset.latitude, asset.longitude].map(Number);
    return { code: asset.asset_reference_code || asset.name, name: (extra && extra.lang === "en" && asset.title_en) || asset.title_ar || asset.asset_title || asset.name, place: [asset.industrial_zone, asset.city, asset.governorate].filter(Boolean).join(" · "),
      points, geo: !raw && good(geo, "latitude", "longitude") ? geo : [], pin: place.every((value) => Number.isFinite(value) && value) ? { latitude: place[0], longitude: place[1] } : null,
      area: raw ? (metres ? Math.abs(shoelace(points)) : null) : asset.cad_measured_area_sqm, perimeter: raw ? (metres ? sides(points).reduce((sum, side) => sum + side.length, 0) : null) : asset.cad_perimeter_m,
      raw, unit: metres ? undefined : "", crs: raw ? asset.cad_source_crs : asset.cad_target_crs, asset, approved: !raw && asset.cad_calibration_status === "Approved" && asset.cad_boundary_review_status === "Verified", ...extra };
  }

  function html(plot) {
    const tr = words(plot.lang), style = plot.button || "chip";
    const button = (kind, text) => `<button type="button" class="${esc(style)}" data-plot-do="${kind}">${text}</button>`;
    const middle = plot.geo.length ? center(plot.geo) : plot.pin;
    return `<div data-egid-plot>${svg(plot.points, { lang: plot.lang, area: plot.area, unit: plot.unit, draft: !plot.approved, north: !plot.raw })}
      ${plot.geo.length ? `<div data-plot-map style="height:320px;border-radius:12px;margin-top:10px;overflow:hidden;z-index:0" role="application" aria-label="${tr("القطعة على الخريطة", "The plot on the map")}"></div><p class="note text-muted" data-plot-measured role="status"></p>` : ""}
      <div data-plot-tools style="display:flex;flex-wrap:wrap;gap:8px;margin:10px 0">${plot.geo.length ? `<button type="button" class="${esc(style)}" data-plot-measure aria-pressed="false">📏 ${tr("قياس", "Measure")}</button>` : ""}
        ${button("print", `🖨️ ${tr("طباعة بطاقة القطعة", "Print the plot sheet")}`)}${plot.geo.length ? button("geojson", "GeoJSON") + button("kml", "KML (Google Earth)") : ""}${plot.raw ? "" : button("dxf", "DXF (AutoCAD)")}${button("csv", "CSV (Excel)")}
        ${middle ? links(middle.latitude, middle.longitude, plot.name, plot.lang, style) : ""}</div>
      <div style="overflow-x:auto">${table(plot)}</div><p class="note text-muted">${esc(note(plot))}</p></div>`;
  }
  function mount(box, plot) {
    box.querySelectorAll("[data-plot-do]").forEach((button) => { button.onclick = () => (button.dataset.plotDo === "print" ? printPlot(plot) : download(plot, button.dataset.plotDo)); });
    mapInto(box, plot);
  }

  const PROBLEMS = { curved: ["الرسم فيه أضلاع منحنية. اطلب من المسّاح نقاطًا بأضلاع مستقيمة.", "The drawing has curved sides. Ask the surveyor for points with straight sides."],
    degrees: ["النقاط دي بخطوط الطول والعرض. المعايرة محتاجة نقاط الرسم بالمتر.", "These points are longitude and latitude. Calibration needs the drawing points in metres."],
    empty: ["لم نجد حدودًا مغلقة من 3 نقاط على الأقل.", "No closed boundary of at least 3 points was found."] };
  const problem = (error, lang) => words(lang)(...(PROBLEMS[error && error.message] || PROBLEMS.empty));

  const api = { readPoints, readControls, sides, svg, links, measureOn, files, print, printChoice, printPlot, sheet, fromAsset, html, mount, problem };
  if (typeof window !== "undefined") window.EGIDPlot = api;
  if (typeof module !== "undefined") module.exports = api;
})();
