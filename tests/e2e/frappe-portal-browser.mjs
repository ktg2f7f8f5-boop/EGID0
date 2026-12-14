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
  await clientPage.locator("#login_email").fill(email);
  await clientPage.locator("#login_password").fill(password);
  await clientPage.getByRole("button", { name: "Continue", exact: true }).click();
  await clientPage.waitForURL(url => !url.pathname.startsWith("/login"), { timeout: 30000 });
  results.checks.push({ name: "client_login", passed: true, finalUrl: clientPage.url() });

  await clientPage.goto(`${baseUrl}/egid-portal`, { waitUntil: "domcontentloaded" });
  await clientPage.locator("#egid-portal").waitFor({ state: "visible", timeout: 30000 });
  assert.equal(await clientPage.locator("#egid-portal").getAttribute("dir"), "rtl");
  assert.match(await clientPage.locator("h1[data-i18n='welcome']").innerText(), /مرحباً/);
  await clientPage.waitForFunction(() => {
    const status = document.querySelector("#egid-portal-status");
    return status && (
      status.textContent.trim() === "" ||
      status.classList.contains("egid-portal__error")
    );
  }, { timeout: 30000 });
  const portalStatus = await clientPage.locator("#egid-portal-status").innerText();
  assert.equal(portalStatus, "", `Portal data API did not complete successfully: ${portalStatus}; page errors: ${results.pageErrors.join(" | ")}`);
  const requestsCount = await clientPage.locator("#egid-requests-count").innerText();
  const projectsCount = await clientPage.locator("#egid-projects-count").innerText();
  assert.notEqual(requestsCount, "—", "Portal request count did not load");
  assert.notEqual(projectsCount, "—", "Portal project count did not load");
  assert.equal(requestsCount, "1", "The seeded client's own service request was not visible");
  assert.equal(projectsCount, "1", "The seeded client's own project was not visible");
  results.checks.push({ name: "authenticated_portal_owner_data_loaded", passed: true, requestsCount, projectsCount });

  await clientPage.locator("#egid-portal-language").click();
  await clientPage.waitForFunction(() => document.querySelector("#egid-portal")?.getAttribute("dir") === "ltr");
  assert.match(await clientPage.locator("h1[data-i18n='welcome']").innerText(), /^Welcome,/);
  await clientPage.screenshot({ path: "artifacts/egid-portal-client.png", fullPage: true });
  results.checks.push({ name: "english_ltr_toggle", passed: true });

  await clientPage.locator("#egid-portal-language").click();
  await clientPage.waitForFunction(() => document.querySelector("#egid-portal")?.getAttribute("dir") === "rtl");
  assert.match(await clientPage.locator("h1[data-i18n='welcome']").innerText(), /^مرحباً/);
  results.checks.push({ name: "arabic_rtl_restore", passed: true });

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
