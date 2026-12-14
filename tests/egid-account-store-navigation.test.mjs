import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";

const html = fs.readFileSync("index.html", "utf8");
const registry = JSON.parse(fs.readFileSync("frappe_app/egid_core/config/egid_future_modules.json", "utf8"));

test("Account remains the prominent central destination and is not treated as dormant", () => {
  assert.match(html, /const TABS = \[\['home',[\s\S]*?\['acc','👤','acc'\],[\s\S]*?\['more','⋯','more'\]\]/);
  assert.match(html, /v === 'acc'[\s\S]*?class="tab acc"/);
  assert.equal(registry.modules.customer_account_hub.status, "Existing and active");
  assert.equal(registry.modules.customer_account_hub.enabled, true);
  assert.equal(registry.modules.customer_account_hub.customer_visible, true);
});

test("Company Store is available only as a role-gated preview inside More", () => {
  assert.match(html, /if \(p === 'store'\) return mat\.allow\.includes\('more'\)/);
  assert.match(html, /\['calc','rooms','supply','comms','workspace','consult','lic','store','export','settings'\]/);
  assert.match(html, /if \(name === 'store'\)[\s\S]*?Experimental preview/);
  assert.match(html, /if \(name === 'more'\)[\s\S]*?data-go="\$\{v\}"/);
  assert.equal(registry.modules.company_product_store.status, "Experimental preview");
  assert.equal(registry.modules.company_product_store.experimental_preview_enabled, true);
  assert.equal(registry.modules.company_product_store.api_exposed, false);
  assert.equal(registry.modules.company_product_store.product_inquiries_enabled, false);
  assert.equal(registry.modules.company_product_store.checkout_enabled, false);
  assert.equal(registry.modules.company_product_store.payment_processing_enabled, false);
});

test("Store preview contains category placeholders only, not supplier/product claims", () => {
  const start = html.indexOf("if (name === 'store')");
  const end = html.indexOf("if (name === 'more')", start);
  assert.ok(start >= 0 && end > start);
  const storeView = html.slice(start, end);
  assert.match(storeView, /Coming soon|قريباً/);
  assert.match(storeView, /not real offers|ليست عروضاً حقيقية/);
  // Explanatory copy may explicitly say that checkout/payment are disabled.
  // Guard against operational commerce wiring, not safety wording.
  assert.doesNotMatch(storeView, /SUPPLY_CATALOG|submitInquiry|createOrder|placeOrder|checkoutForm|paymentForm|data-(?:checkout|payment|order|inquiry)=/i);
  assert.doesNotMatch(storeView, /(?:EGID-|SKU[-_])\\w{4,}|(?:EGP|USD|EUR)\\s*[0-9]/);
  assert.match(storeView, /Production & Packaging Lines|خطوط إنتاج وتعبئة/);
  assert.match(storeView, /Coming soon|قريباً/);
});
