import assert from "node:assert/strict";
import { mkdir, writeFile } from "node:fs/promises";
import { chromium } from "playwright";

const baseUrl = process.env.EGID_BASE_URL || "http://127.0.0.1:8000";
const email = "egid-browser-client@example.test";
const password = process.env.EGID_E2E_PASSWORD;
assert.ok(password && password.length >= 24, "Missing generated CI browser password");

await mkdir("artifacts", { recursive: true });
const browser = await chromium.launch({ headless: true });
const results = { baseUrl, checks: [], startedAt: new Date().toISOString() };
let clientPage;
// Playwright's own waitForFunction needs eval, which the site's content policy rightly blocks.
async function until(page, condition) {
  const end = Date.now() + 30000;
  while (!(await page.evaluate(condition).catch(() => false))) {
    if (Date.now() > end) throw new Error(`Timed out waiting for ${condition}`);
    await page.waitForTimeout(100);
  }
}

try {
  // Anonymous visitors must never receive the authenticated customer portal.
  const guestContext = await browser.newContext();
  const guestPage = await guestContext.newPage();
  const guestResponse = await guestPage.goto(`${baseUrl}/egid-portal`, { waitUntil: "domcontentloaded" });
  const guestHasPortal = await guestPage.locator("#egid-portal").count();
  const guestWasRedirectedToLogin = new URL(guestPage.url()).pathname.startsWith("/login");
  assert.equal(guestHasPortal, 0, "Guest unexpectedly rendered the EGID customer portal");
  assert.ok((guestResponse?.status() ?? 0) === 403 || guestWasRedirectedToLogin,
    `Guest access was not denied (HTTP ${guestResponse?.status()}, URL ${guestPage.url()})`);
  results.checks.push({ name: "guest_denied", passed: true, status: guestResponse?.status(), redirected: guestWasRedirectedToLogin });
  await guestContext.close();

  // Sign in using the disposable Website User that has only the EGID Client role.
  const clientContext = await browser.newContext();
  clientPage = await clientContext.newPage();
  results.pageErrors = [];
  clientPage.on("pageerror", error => results.pageErrors.push(String(error)));
  await clientPage.goto(`${baseUrl}/login`, { waitUntil: "domcontentloaded" });
  // Without an email or SMS account, recovery says so instead of claiming that a message was sent.
  await clientPage.evaluate(() => { window.location.hash = "#forgot"; });
  await clientPage.locator("#egid-phone-recovery").getByText(/برقم الهاتف غير مفعّلة بعد|by phone is not active yet/).waitFor({ state: "visible", timeout: 30000 });
  await clientPage.evaluate(() => { window.location.hash = "#login"; });
  // The same account opens with its phone, however the phone is written.
  await clientPage.locator("#login_email").fill("+20 100 000 0001");
  await clientPage.locator("#login_password").fill(password);
  await clientPage.getByRole("button", { name: "Continue", exact: true }).click();
  await clientPage.waitForURL(url => !url.pathname.startsWith("/login"), { timeout: 30000 });
  results.checks.push({ name: "client_login", passed: true, finalUrl: clientPage.url() });

  await clientPage.goto(`${baseUrl}/egid-portal`, { waitUntil: "domcontentloaded" });
  await clientPage.locator("#egid-portal").waitFor({ state: "visible", timeout: 30000 });
  const cairoFontState = await clientPage.evaluate(async () => {
    await document.fonts.load("400 16px Cairo", "مرحباً EGID");
    await document.fonts.load("700 16px Cairo", "مرحباً EGID");
    await document.fonts.ready;
    const faces = Array.from(document.fonts).filter(face => face.family.replace(/["']/g, "") === "Cairo");
    return {
      family: getComputedStyle(document.querySelector("#egid-portal")).fontFamily,
      loadedWeights: faces.filter(face => face.status === "loaded").map(face => face.weight),
      resources: performance.getEntriesByType("resource").map(entry => entry.name).filter(url => url.includes("/assets/egid_core/fonts/")),
    };
  });
  assert.match(cairoFontState.family, /Cairo/i, "EGID portal must use the approved Cairo font family");
  assert.ok(cairoFontState.loadedWeights.includes("400") && cairoFontState.loadedWeights.includes("700"),
    "Both regular and bold Cairo font faces must load from Frappe assets");
  assert.ok(cairoFontState.resources.some(url => url.includes("cairo-arabic-400-normal.woff2")),
    "Arabic Cairo font must be served from the packaged Frappe public directory");
  results.checks.push({ name: "cairo_font_loaded_from_frappe_package", passed: true, family: cairoFontState.family });
  assert.equal(await clientPage.locator("#egid-portal").getAttribute("dir"), "rtl");
  assert.match(await clientPage.locator("h1[data-i18n='welcome']").innerText(), /مرحباً/);
  await until(clientPage, () => {
    const status = document.querySelector("#egid-portal-status");
    return status && (
      status.textContent.trim() === "" ||
      status.classList.contains("egid-portal__error")
    );
  });
  const portalStatus = await clientPage.locator("#egid-portal-status").innerText();
  assert.equal(portalStatus, "", `Portal data API did not complete successfully: ${portalStatus}; page errors: ${results.pageErrors.join(" | ")}`);
  const requestsCount = await clientPage.locator("#egid-requests-count").innerText();
  const projectsCount = await clientPage.locator("#egid-projects-count").innerText();
  assert.notEqual(requestsCount, "—", "Portal request count did not load");
  assert.notEqual(projectsCount, "—", "Portal project count did not load");
  assert.equal(requestsCount, "1", "The seeded client's own service request was not visible");
  assert.equal(projectsCount, "1", "The seeded client's own project was not visible");
  results.checks.push({ name: "authenticated_portal_owner_data_loaded", passed: true, requestsCount, projectsCount });

  // RC7 guide/catalog must mount and render from the live Frappe APIs, not merely exist in hooks.
  const rc7 = clientPage.locator(".egid-portal__rc7-content");
  await rc7.waitFor({ state: "visible", timeout: 30000 });
  await until(clientPage, () => {
    const stages = document.querySelector("#egid-v16-project-stages");
    const workflows = document.querySelector("#egid-v16-workflows");
    const services = document.querySelector("#egid-v16-services");
    const opportunities = document.querySelector("#egid-v16-opportunities");
    const loading = value => value && /جارٍ تحميل|Loading/.test(value.textContent || "");
    return stages && workflows && services && opportunities &&
      !loading(stages) && !loading(workflows) && !loading(services) && !loading(opportunities);
  });
  assert.ok(await rc7.locator("#egid-customer-guide").isVisible(), "RC7 customer guide did not render");
  assert.ok(await rc7.locator("#egid-v16-project-stages .egid-portal__stage-card").count() > 0,
    "RC7 project stages did not render from the reference catalog API");
  assert.ok(await rc7.locator("#egid-v16-workflows .egid-portal__workflow-card").count() > 0,
    "RC7 operating workflows did not render from the reference catalog API");
  assert.doesNotMatch(await rc7.locator("#egid-v16-services").innerText(), /تعذر تحميل|could not be loaded/,
    "Published service catalog API failed");
  assert.doesNotMatch(await rc7.locator("#egid-v16-opportunities").innerText(), /تعذر تحميل|could not be loaded/,
    "Published opportunity API failed");
  results.checks.push({
    name: "rc7_guide_catalog_and_reference_content_rendered",
    passed: true,
    stages: await rc7.locator("#egid-v16-project-stages .egid-portal__stage-card").count(),
    workflows: await rc7.locator("#egid-v16-workflows .egid-portal__workflow-card").count(),
    servicesText: (await rc7.locator("#egid-v16-services").innerText()).slice(0, 180),
    opportunitiesText: (await rc7.locator("#egid-v16-opportunities").innerText()).slice(0, 180)
  });

  const guideInput = rc7.locator("#egid-guide-query");
  await guideInput.fill("ترخيص");
  await rc7.locator("#egid-guide-search").click();
  await rc7.locator("#egid-guide-results .egid-portal__guide-result").first().waitFor({ state: "visible", timeout: 10000 });
  assert.ok(await rc7.locator("#egid-guide-results .egid-portal__guide-result").count() > 0,
    "RC7 guide search did not return relevant content");
  results.checks.push({ name: "rc7_guide_search_returns_content", passed: true });
  const firstGuideTarget = rc7.locator("#egid-guide-results [data-guide-target]").first();
  assert.ok(await firstGuideTarget.count() > 0, "RC7 guide results did not expose an in-page destination");
  const guideTargetId = await firstGuideTarget.getAttribute("data-guide-target");
  assert.ok(await clientPage.locator(`[id="${guideTargetId}"]`).count() > 0,
    `RC7 guide destination does not exist: ${guideTargetId}`);
  await firstGuideTarget.click();
  await clientPage.locator(`[id="${guideTargetId}"]`).waitFor({ state: "attached" });
  assert.equal(await clientPage.locator(`[id="${guideTargetId}"]`).getAttribute("tabindex"), "-1");
  results.checks.push({ name: "rc7_guide_navigation_target_works", passed: true });

  await clientPage.locator("#egid-portal-language").click();
  await until(clientPage, () => document.querySelector("#egid-portal")?.getAttribute("dir") === "ltr");
  await until(clientPage, () => document.querySelector("#egid-customer-guide h2")?.textContent.includes("EGID Personal Guide"));
  assert.match(await clientPage.locator("h1[data-i18n='welcome']").innerText(), /^Welcome,/);
  assert.ok((await clientPage.locator("#egid-customer-guide h2").innerText()).includes("EGID Personal Guide"),
    "RC7 guide heading did not switch to English");
  assert.ok(await clientPage.locator("#egid-v16-project-stages .egid-portal__stage-card").count() > 0,
    "RC7 stage cards disappeared after switching to English");
  results.checks.push({ name: "rc7_english_ltr_rendered", passed: true });
  await clientPage.screenshot({ path: "artifacts/egid-portal-client.png", fullPage: true });
  results.checks.push({ name: "english_ltr_toggle", passed: true });

  await clientPage.locator("#egid-portal-language").click();
  await until(clientPage, () => document.querySelector("#egid-portal")?.getAttribute("dir") === "rtl");
  await until(clientPage, () => document.querySelector("#egid-customer-guide h2")?.textContent.includes("المساعد الشخصي ودليل EGID"));
  assert.match(await clientPage.locator("h1[data-i18n='welcome']").innerText(), /^مرحباً/);
  assert.ok((await clientPage.locator("#egid-customer-guide h2").innerText()).includes("دليل EGID"),
    "RC7 guide heading did not restore Arabic");
  results.checks.push({ name: "arabic_rtl_restore", passed: true });

  // The public interface shows the same account data and saves requests through the server.
  await clientPage.goto(`${baseUrl}/`, { waitUntil: "domcontentloaded" });
  const page = clientPage.locator("#main .page").last();
  await until(clientPage, () => document.querySelector('.tabs .tab[data-v="projects"]'));
  await clientPage.evaluate(() => window.go("workspace"));
  await page.getByText(/^Browser acceptance opportunity/).waitFor({ state: "visible", timeout: 30000 });
  await page.getByText(/^Browser acceptance project/).waitFor({ state: "visible", timeout: 30000 });
  results.checks.push({ name: "interface_shows_owner_records", passed: true });

  await page.locator('[data-egid-new-request="Service Request"]').click();
  const subject = `Interface request ${Date.now()}`;
  await clientPage.locator("#egid-rq-subject").fill(subject);
  await clientPage.locator("#egid-rq-name").fill("EGID Browser Test Client");
  await clientPage.locator("#egid-rq-phone").fill("01000000001");
  await clientPage.locator("#egid-rq-send").click();
  await clientPage.locator("#egid-rq-error").waitFor({ state: "visible" });
  await clientPage.locator("#egid-rq-consent").check();
  await clientPage.locator("#egid-rq-send").click();
  await page.getByText(subject).waitFor({ state: "visible", timeout: 30000 });
  await clientPage.reload({ waitUntil: "domcontentloaded" });
  await until(clientPage, () => typeof window.go === "function");
  await clientPage.evaluate(() => window.go("workspace"));
  await page.getByText(subject).waitFor({ state: "visible", timeout: 30000 });
  results.checks.push({ name: "interface_request_saved_on_server_after_consent", passed: true });
  await clientPage.screenshot({ path: "artifacts/egid-interface-client.png", fullPage: true });

  await clientPage.evaluate(() => window.go("services"));
  // The full service list from RC1 is selectable, and the selection reaches the server form.
  await page.locator('[data-go="egidsvc"]').first().waitFor({ state: "visible", timeout: 30000 });
  assert.equal(await page.locator('[data-go="egidsvc"]').count(), 16, "The services page must list the 13 RC1 services and the three added ones");
  // Only a service that EGID opened can be booked; the others take a special request.
  await clientPage.evaluate(() => window.go("egidsvc", "0"));
  await page.locator("#v23-submit").waitFor({ state: "visible" });
  await clientPage.evaluate(() => window.go("egidsvc", "10"));
  await page.locator("[data-reqsvc]").waitFor({ state: "visible" });
  assert.equal(await page.locator("#v23-submit").count(), 0, "A service that is coming soon must not open a booking");
  await clientPage.evaluate(() => window.go("legal", "privacy"));
  await page.getByText("تحت المراجعة").waitFor({ state: "visible" });
  // The dictionary covers every section, opens over the page, and never moves it or changes its language.
  const before = await clientPage.evaluate(() => [location.hash, document.documentElement.lang, document.querySelector("#main").lastElementChild.innerText]);
  await clientPage.evaluate(() => document.getElementById("glossBtn").click());
  assert.ok(await clientPage.locator("#egid-words .egid-word").count() >= 120, "The dictionary list did not load");
  for (const section of ["المصطلحات", "أقسام الموقع", "الخدمات", "مراحل المشروع", "الجهات الرسمية"]) assert.equal(await clientPage.locator("#egid-words .hdr", { hasText: section }).count(), 1, section);
  await clientPage.locator("#egid-word-search").fill("رخصه البناء");
  assert.match(await clientPage.locator("#egid-words").innerText(), /رخصة البناء/);
  await clientPage.locator("#egid-words .egid-word").first().click();
  assert.deepEqual(await clientPage.evaluate(() => [location.hash, document.documentElement.lang, document.querySelector("#main").lastElementChild.innerText]), before);
  results.checks.push({ name: "dictionary_covers_the_site_without_leaving_the_page", passed: true });
  results.checks.push({ name: "editable_lists_and_service_availability", passed: true });

  // Official bodies come from the editable list, with secure links only.
  await clientPage.evaluate(() => { closeAll(); window.go("entities9"); });
  await page.locator('a.chip[href^="https://"]').first().waitFor({ state: "visible" });
  assert.equal(await page.locator('a.chip[target="_blank"]:not([href^="https://"])').count(), 0, "An official link is not secure");

  // The client corrects a request, then sees how far each published opportunity matches the saved needs.
  await clientPage.evaluate(() => { state.wsTab = "req"; window.go("workspace"); });
  await page.locator("[data-egid-edit]").first().click();
  const corrected = `Corrected request ${Date.now()}`;
  await clientPage.locator("#egid-ed-subject").fill(corrected);
  await clientPage.locator("[data-egid-edit-save]").click();
  await page.getByText(corrected).first().waitFor({ state: "visible", timeout: 30000 });
  await clientPage.evaluate(() => window.go("acc"));
  await page.locator("[data-egid-requirement]").first().click();
  await clientPage.locator("#egid-need-asset_type").selectOption("Factory");
  await clientPage.locator("#egid-need-minimum_area_sqm").fill("400");
  await clientPage.locator("[data-egid-save-requirement]").click();
  await clientPage.locator("#sheetBody").getByText(/^\d+%$/).first().waitFor({ state: "visible", timeout: 30000 });
  await clientPage.screenshot({ path: "artifacts/egid-interface-matches.png" });
  await clientPage.evaluate(() => { closeAll(); document.getElementById("sheetBody").replaceChildren(); window.go("opps"); });
  await until(clientPage, () => allAssets().some((row) => !row.example));
  await page.locator('[data-pick="licensed"]').check();
  await page.getByText("لا توجد فرص بهذه المواصفات").waitFor({ state: "visible" });
  await page.locator('[data-pick="licensed"]').uncheck();
  results.checks.push({ name: "request_edited_and_matches_shown", passed: true });

  // A client withdraws a request that nobody has started to review.
  await clientPage.evaluate(() => { state.wsTab = "req"; window.go("workspace"); });
  const cancel = page.locator("[data-egid-cancel]").first();
  await cancel.waitFor({ state: "visible", timeout: 30000 });
  const cancelled = await cancel.getAttribute("data-egid-cancel");
  await cancel.click();
  await clientPage.locator("[data-egid-cancel-confirm]").click();
  await page.locator(`[data-egid-cancel="${cancelled}"]`).waitFor({ state: "detached", timeout: 30000 });
  await page.getByText("ملغي").first().waitFor({ state: "visible" });
  results.checks.push({ name: "client_cancels_unreviewed_request", passed: true });

  // A viewing request about a real asset is stored against that asset and shown to its client.
  await clientPage.evaluate(() => { closeAll(); window.go("opps"); });
  await until(clientPage, () => allAssets().some((row) => !row.example));
  // An approved plot is drawn, put on the map, exported and printed. The map pictures themselves come from another site, so they are not checked.
  await clientPage.evaluate(() => window.go("opp", allAssets().find((row) => row.cadBoundaryReviewStatus === "Verified").id));
  const plotBox = page.locator("[data-egid-plot]");
  await plotBox.locator("svg polygon").first().waitFor({ state: "visible" });
  await plotBox.locator(".leaflet-overlay-pane path").first().waitFor({ state: "attached", timeout: 30000 });
  assert.match(await plotBox.innerText(), /40 .*1,200/s);
  assert.equal(await plotBox.locator('a[href^="mapswithme://"]').count(), 1);
  await plotBox.scrollIntoViewIfNeeded();
  await plotBox.locator("[data-plot-measure]").click();
  const mapBox = await plotBox.locator("[data-plot-map]").boundingBox();
  for (const [x, y] of [[0.3, 0.3], [0.7, 0.3], [0.7, 0.7]]) await clientPage.mouse.click(mapBox.x + mapBox.width * x, mapBox.y + mapBox.height * y);
  assert.match(await plotBox.locator("[data-plot-measured]").innerText(), /المساحة/);
  for (const kind of ["geojson", "kml", "dxf", "csv"]) {
    const [file] = await Promise.all([clientPage.waitForEvent("download"), plotBox.locator(`[data-plot-do="${kind}"]`).click()]);
    assert.match(file.suggestedFilename(), new RegExp(`\\.${kind}$`));
  }
  await clientPage.screenshot({ path: "artifacts/egid-interface-plot.png", fullPage: true });
  await plotBox.locator('[data-plot-do="print"]').click();
  // Printing asks for the language first: both, Arabic only or English only.
  await clientPage.locator('[data-print-languages="ar"]').click();
  const printed = clientPage.frameLocator("#egid-print-frame");
  await printed.locator("svg polygon").first().waitFor({ state: "attached" });
  assert.equal(await printed.locator("[data-paper-map] polygon").count(), 1);
  assert.match(await printed.locator("body").innerText(), /بيانات القطعة[\s\S]*المعايرة[\s\S]*حالة المعايرة/);
  assert.match(await printed.locator("footer").innerText(), /R-[0-9A-Z]{7}/);
  assert.equal(await printed.locator("section.wrap").count(), 1);
  await plotBox.locator('[data-plot-do="print"]').click();
  await clientPage.locator('[data-print-languages="ar,en"]').click();
  await printed.locator('section.wrap[lang="en"] svg polygon').first().waitFor({ state: "attached" });
  assert.match(await printed.locator('section.wrap[lang="en"]').innerText(), /Plot sheet[\s\S]*Sides and points/);
  assert.match(await printed.locator('section.wrap[lang="ar"]').innerText(), /بطاقة القطعة/);
  results.checks.push({ name: "approved_plot_drawn_measured_exported_printed", passed: true });

  // The 14 steps come from the record, and the client's priorities change the order of the compared opportunities.
  assert.equal(await page.locator("#egid-steps .cell").count(), 14);
  assert.equal(await page.locator("#egid-steps").innerText().then((text) => /لم تبدأ/.test(text)), false);
  await clientPage.evaluate(() => { state.compareIds = [allAssets().find((row) => !row.example).id, allAssets().find((row) => row.example).id]; window.go("opps"); });
  await page.locator("#egid-ranking .cell").nth(1).waitFor({ state: "visible" });
  const percents = () => page.locator("#egid-ranking .val").allInnerTexts();
  const first = (await percents()).join();
  for (const key of ["area", "power", "services", "license"]) await page.locator(`[data-egid-weight="${key}"]`).selectOption("0");
  assert.notEqual((await percents()).join(), first);
  await clientPage.screenshot({ path: "artifacts/egid-interface-priorities.png", fullPage: true });
  await clientPage.evaluate(() => { state.compareIds = []; });
  results.checks.push({ name: "recorded_steps_and_client_priorities", passed: true });

  // Any page prints in the chosen language, then stays as the client left it.
  await clientPage.evaluate(() => window.go("lic"));
  await clientPage.locator(".v13-act-btn.gold").last().click();
  await clientPage.locator('[data-print-languages="en"]').click();
  await printed.locator('section.wrap[lang="en"] > header', { hasText: "Licences" }).waitFor({ state: "attached" });
  assert.equal(await printed.locator("section.wrap").count(), 1);
  assert.doesNotMatch(await printed.locator("h1").innerText(), /[\u0621-\u064a]/);
  assert.deepEqual(await clientPage.evaluate(() => [LANG, document.documentElement.dir, location.hash]), ["ar", "rtl", "#/lic"]);
  assert.equal(await clientPage.locator(".egid-print-cover").count(), 0);
  results.checks.push({ name: "print_in_arabic_english_or_both", passed: true });

  await clientPage.evaluate(() => window.go("opp", allAssets().find((row) => !row.example).id));
  await page.locator("[data-add]").first().click();
  await clientPage.locator("#egid-rq-window").selectOption("19:00–22:00");
  const viewing = `Interface viewing ${Date.now()}`;
  await clientPage.locator("#egid-rq-subject").fill(viewing);
  await clientPage.locator("#egid-rq-name").fill("EGID Browser Test Client");
  await clientPage.locator("#egid-rq-phone").fill("01000000001");
  await clientPage.locator("#egid-rq-date").fill(new Date(Date.now() + 7 * 86400000).toISOString().slice(0, 10));
  await clientPage.locator("#egid-rq-consent").check();
  await clientPage.locator("#egid-rq-send").click();
  await page.getByText(viewing).waitFor({ state: "visible", timeout: 30000 });
  await page.getByText("19:00–22:00").first().waitFor({ state: "visible" });
  await clientPage.screenshot({ path: "artifacts/egid-interface-viewing.png", fullPage: true });
  results.checks.push({ name: "asset_viewing_request_saved_on_server", passed: true });

  await clientPage.evaluate(() => { document.getElementById("sheetBody").replaceChildren(); window.go("services"); });
  await page.locator(".v23-scope").first().check();
  await page.locator("#v23-submit").click();
  await clientPage.locator("#egid-rq-subject").waitFor({ state: "visible" });
  // Empty the closed sheet, so the booking below cannot be typed into it.
  await clientPage.evaluate(() => { closeAll(); document.getElementById("sheetBody").replaceChildren(); });
  for (const [view, selector] of [["opps", '[data-go="opp"]:has-text("🧪")'], ["supply", ".v23-scope"], ["rooms", "[data-room]"], ["deal", "[data-deal]"]]) {
    await clientPage.evaluate((name) => window.go(name), view);
    await page.locator(selector).first().waitFor({ state: "visible", timeout: 30000 });
    if (view !== "deal") assert.match(await page.locator(selector).first().evaluate((node) => (node.closest(".cell") || node).textContent), /🧪/, `${view} shows an example without its label`);
  }
  // Every example carries the label, and a real asset never does.
  assert.ok(await clientPage.evaluate(() => allAssets().every((row) => /🧪/.test(row.name) === Boolean(row.example))), "Example labels do not match the records");
  results.checks.push({ name: "rc1_sections_show_labelled_examples", passed: true });

  // A published expert opens with a price and previous work, and booking it creates that expert's session.
  await clientPage.evaluate(() => { closeAll(); window.go("consult"); });
  await page.locator("#egid-experts [data-egid-expert]", { hasText: "خبير اختبار المتصفح" }).first().click();
  const book = clientPage.locator("[data-egid-book-expert]");
  await book.waitFor({ state: "visible" });
  assert.match(await clientPage.locator("#sheetBody").textContent(), /عمل تجريبي سابق/);
  await clientPage.screenshot({ path: "artifacts/egid-interface-expert.png" });
  await book.click();
  assert.equal(await clientPage.locator("#egid-rq-phone").inputValue(), "01000000001", "The account phone was not filled in");
  const chosen = `Expert booking ${Date.now()}`;
  await clientPage.locator("#egid-rq-subject").fill(chosen);
  await clientPage.locator("#egid-rq-name").fill("EGID Browser Test Client");
  await clientPage.locator("#egid-rq-phone").fill("01000000001");
  await clientPage.locator("#egid-rq-consent").check();
  await clientPage.locator("#egid-rq-send").click();
  await page.getByText(chosen).first().waitFor({ state: "visible", timeout: 30000 });
  const sessions = await clientPage.evaluate(() => fetch("/api/method/egid_core.api.v1.experts.get_my_sessions").then((reply) => reply.json()));
  assert.ok(sessions.message.items.some((row) => row.asked_ar?.includes("خبير اختبار المتصفح")), "The chosen expert is not on the session");
  results.checks.push({ name: "published_expert_booked_from_interface", passed: true });

  // Back returns one step inside the site, closes an open window first, and a page link opens its page.
  await clientPage.evaluate(() => { closeAll(); document.getElementById("sheetBody").replaceChildren(); window.go("services"); window.go("projects"); window.go("egidstage", "2"); });
  await page.locator('[data-egid-stage="3"]').click();
  await page.getByText("المرحلة 4 من 14").waitFor({ state: "visible" });
  await clientPage.goBack();
  await page.getByText("المرحلة 3 من 14").waitFor({ state: "visible" });
  await clientPage.evaluate(() => showSheet("Window", "<p>Open window</p>"));
  await clientPage.goBack();
  await clientPage.locator(".sheet.show").waitFor({ state: "hidden" });
  assert.equal(await clientPage.evaluate(() => hist[hi].view), "egidstage", "Back left the page instead of closing the window");
  await clientPage.goBack();
  assert.equal(await clientPage.evaluate(() => new Promise((done) => setTimeout(() => done(hist[hi].view), 300))), "projects");
  await page.locator('[data-egid-step="workspace"]').click();
  await clientPage.reload({ waitUntil: "domcontentloaded" });
  await until(clientPage, () => typeof hist !== "undefined" && hist[hi]?.view === "workspace");
  results.checks.push({ name: "back_button_page_links_and_journey_path", passed: true });

  // The theme follows the device until the person chooses, and the choice stays after a reload.
  const shown = () => clientPage.evaluate(() => document.documentElement.dataset.theme);
  await clientPage.emulateMedia({ colorScheme: "light" });
  await until(clientPage, () => document.documentElement.dataset.theme === "light");
  await clientPage.emulateMedia({ colorScheme: "dark" });
  await until(clientPage, () => document.documentElement.dataset.theme === "dark");
  await clientPage.locator("#themeBtn").click();
  await clientPage.reload({ waitUntil: "domcontentloaded" });
  assert.equal(await shown(), "light", "The chosen theme was not kept");
  await clientPage.locator("#themeBtn").click();
  await clientPage.locator("#themeBtn").click();
  assert.equal(await clientPage.evaluate(() => window.EGIDTheme.mode()), "auto");
  results.checks.push({ name: "theme_automatic_and_saved_choice", passed: true });

  // A section closed in the control center shows its message instead of its content.
  await clientPage.evaluate(() => { closeAll(); document.getElementById("sheetBody").replaceChildren(); window.go("calc"); });
  await page.getByText("قفل تجريبي للاختبار").first().waitFor({ state: "visible", timeout: 30000 });
  await clientPage.screenshot({ path: "artifacts/egid-interface-closed-section.png" });
  results.checks.push({ name: "closed_section_shows_its_message", passed: true });

  // The booking card must carry the chosen date and time to the server.
  await clientPage.evaluate(() => window.go("consult"));
  const slotDay = new Date(Date.now() + 7 * 86400000).toISOString().slice(0, 10);
  await page.locator("#bk-dt").fill(slotDay);
  await page.locator("#bk-sl").selectOption("noon");
  await page.locator("#btn-book-slot").click();
  const booking = `Interface booking ${Date.now()}`;
  await clientPage.locator("#egid-rq-subject").fill(booking);
  await clientPage.locator("#egid-rq-name").fill("EGID Browser Test Client");
  await clientPage.locator("#egid-rq-consent").check();
  await clientPage.locator("#egid-rq-send").click();
  await page.getByText(booking).waitFor({ state: "visible", timeout: 30000 });
  const upload = await clientPage.evaluate(async () => {
    const context = await (await fetch("/api/method/egid_core.api.v1.bootstrap.get_context")).json();
    const body = new FormData();
    body.append("file", new Blob(["synthetic"]), "synthetic.txt");
    const response = await fetch("/api/method/upload_file", {
      method: "POST", headers: { "X-Frappe-CSRF-Token": context.message.csrf_token }, body
    });
    return response.status;
  });
  assert.equal(upload, 403, "A customer upload was accepted");
  results.checks.push({ name: "interface_booking_sent_and_upload_denied", passed: true });

  // Company store: browse a published product and send a quotation request to the server.
  await clientPage.evaluate(() => window.go("store"));
  await page.locator('[data-store-category="Industrial Machinery"]').click();
  await page.locator("[data-egid-product]").first().click();
  const sheet = clientPage.locator("#sheetBody");
  assert.match(await sheet.innerText(), /يُصنع عند الطلب/, "A verified claim is not shown");
  assert.match(await sheet.innerText(), /غير مُتحقق منه/, "An unverified claim is not labelled");
  assert.doesNotMatch(await sheet.innerText(), /Synthetic Supplier/, "The supplier name reached a customer");
  await clientPage.screenshot({ path: "artifacts/egid-store-product.png" });
  await clientPage.locator("[data-egid-quote]").click();
  const quotation = `Interface quotation ${Date.now()}`;
  await clientPage.locator("#egid-rq-subject").fill(quotation);
  await clientPage.locator("#egid-rq-quantity").fill("3");
  await clientPage.locator("#egid-rq-name").fill("EGID Browser Test Client");
  await clientPage.locator("#egid-rq-consent").check();
  await clientPage.locator("#egid-rq-send").click();
  await page.getByText(quotation).waitFor({ state: "visible", timeout: 30000 });
  results.checks.push({ name: "store_quotation_request_sent", passed: true });

  // Every screen: nothing under the notch or home bar, no sideways scroll, no text below 12px.
  const deviceContext = await browser.newContext();
  const devicePage = await deviceContext.newPage();
  devicePage.on("pageerror", error => results.pageErrors.push(String(error)));
  const devtools = await deviceContext.newCDPSession(devicePage);
  await devicePage.goto(baseUrl, { waitUntil: "load" });
  const devices = [
    ["small phone", 360, 740, { top: 24 }], ["notch phone", 393, 852, { top: 59, bottom: 34 }],
    ["notch phone rotated", 852, 393, { left: 59, right: 59, bottom: 21 }], ["folded phone", 280, 653, {}],
    ["tablet", 820, 1180, { top: 24, bottom: 20 }], ["tablet rotated", 1180, 820, { top: 24, bottom: 20 }],
    ["laptop", 1280, 720, {}], ["wide desktop", 1920, 1080, {}]
  ];
  for (const [device, width, height, edges] of devices) {
    const insets = { top: 0, right: 0, bottom: 0, left: 0, ...edges };
    await devicePage.setViewportSize({ width, height });
    await devtools.send("Emulation.setSafeAreaInsetsOverride", { insets });
    for (const view of ["home", "opps", "services", "projects", "acc"]) {
      const faults = await devicePage.evaluate(async ([name, safe]) => {
        window.render(name);
        await new Promise(resolve => setTimeout(resolve, 60));
        const found = [];
        const current = document.getElementById("main").lastElementChild;
        if (document.documentElement.scrollWidth > innerWidth || current.scrollWidth > current.clientWidth + 1) found.push("sideways scroll");
        for (const node of document.querySelectorAll("#home, #drawerBtn, .tabs button, .tabs .tab, #contactFab")) {
          const box = node.getBoundingClientRect();
          if (box.width && (box.left < safe.left || box.right > innerWidth - safe.right || box.top < safe.top || box.bottom > innerHeight - safe.bottom + 1)) found.push(`${node.id || node.className} is under a screen edge`);
        }
        for (const node of current.querySelectorAll("*")) {
          const box = node.getBoundingClientRect();
          const text = [...node.childNodes].some(child => child.nodeType === 3 && child.textContent.trim());
          if (text && box.width && parseFloat(getComputedStyle(node).fontSize) < 12) found.push(`small text: ${node.textContent.trim().slice(0, 30)}`);
          if (node.matches(".card, .group") && box.width && node.scrollHeight > node.clientHeight + 2) found.push(`cut card: ${node.textContent.trim().slice(0, 30)}`);
        }
        return [...new Set(found)];
      }, [view, insets]);
      assert.deepEqual(faults, [], `${device} (${width}x${height}), ${view}`);
    }
  }
  await deviceContext.close();
  results.checks.push({ name: "every_screen_size_rotation_and_notch_fits", passed: true, devices: devices.length });

  const manifestResponse = await clientPage.request.get(`${baseUrl}/manifest.webmanifest`);
  assert.equal(manifestResponse.status(), 200);
  assert.match(manifestResponse.headers()["content-type"], /application\/manifest\+json/);
  assert.equal((await clientPage.request.get(`${baseUrl}/sw.js`)).status(), 200);
  results.checks.push({ name: "interface_manifest_and_service_worker_served", passed: true });
  assert.deepEqual(results.pageErrors, [], "The interface raised JavaScript errors");

  results.finishedAt = new Date().toISOString();
  results.status = "passed";
  await writeFile("artifacts/egid-portal-browser-results.json", JSON.stringify(results, null, 2));
  console.log(JSON.stringify(results, null, 2));
} catch (error) {
  results.status = "failed";
  results.error = String(error?.stack || error);
  results.finishedAt = new Date().toISOString();
  if (clientPage) {
    try { await clientPage.screenshot({ path: "artifacts/egid-portal-client.png", fullPage: true }); } catch {}
  }
  await writeFile("artifacts/egid-portal-browser-results.json", JSON.stringify(results, null, 2));
  console.error(JSON.stringify(results, null, 2));
  throw error;
} finally {
  await browser.close();
}
