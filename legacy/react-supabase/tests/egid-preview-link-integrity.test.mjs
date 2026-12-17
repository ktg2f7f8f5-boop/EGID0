import test from "node:test";
import assert from "node:assert/strict";
import { readFile, access } from "node:fs/promises";

const html = await readFile(new URL("../index.html", import.meta.url), "utf8");

test("all literal local preview href and src assets resolve inside the repository", async () => {
  const refs = [...html.matchAll(/(?:href|src)=["']([^"']+)["']/g)].map(match => match[1]);
  const local = [...new Set(refs.filter(value =>
    value && !value.includes("${") &&
    !/^(?:[a-z]+:|#|\/\/)/i.test(value)
  ).map(value => value.split(/[?#]/)[0]))];
  assert.ok(local.length > 0, "preview has local assets to validate");
  for (const asset of local) {
    await access(new URL("../" + asset.replace(/^\.\//, ""), import.meta.url));
  }
});

test("preview exposes no production indexing and clearly labels itself as a demo", () => {
  assert.match(html, /noindex, nofollow/);
  assert.match(html, /نسخة تجريبية/);
  assert.match(html, /ليست الموقع الرسمي أو منصة تشغيل إنتاجية/);
});
