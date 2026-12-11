import test from "node:test";
import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";

const app = await readFile(new URL("../App.tsx", import.meta.url), "utf8");

function quotedValues(source) {
  return [...source.matchAll(/'([a-z][a-z0-9_-]*)'/g)].map(match => match[1]);
}

test("React section registry, navigation, guest access and rendered views stay in parity", () => {
  const sectionType = app.match(/type Section = ([^\n]+)/);
  assert.ok(sectionType, "Section union exists");
  const sectionIds = quotedValues(sectionType[1]);

  const navBlock = app.match(/const nav:\s*\{id:Section; icon:string\}\[\]\s*=\s*\[([\s\S]*?)\]/);
  assert.ok(navBlock, "navigation registry exists");
  const navIds = [...navBlock[1].matchAll(/id:'([a-z][a-z0-9_-]*)'/g)].map(match => match[1]);
  assert.deepEqual(navIds, sectionIds, "every section appears exactly once in primary navigation");

  const guestBlock = app.match(/const guestPreviewSections:\s*Section\[\]\s*=\s*\[([^\]]*)\]/);
  assert.ok(guestBlock, "guest preview allowlist exists");
  const guestIds = quotedValues(guestBlock[1]);
  assert.ok(guestIds.every(id => sectionIds.includes(id)), "guest preview only exposes registered sections");
  assert.ok(!guestIds.includes("admin"), "admin is never part of the guest preview allowlist");

  const mobileBlock = app.match(/const mobilePrimaryIds:\s*Section\[\]\s*=\s*\[([^\]]*)\]/);
  assert.ok(mobileBlock, "mobile primary navigation exists");
  const mobileIds = quotedValues(mobileBlock[1]);
  assert.ok(mobileIds.length > 0, "mobile primary navigation is not empty");
  assert.ok(mobileIds.every(id => sectionIds.includes(id)), "mobile navigation only uses registered sections");

  const renderedIds = new Set([...app.matchAll(/section\s*===\s*'([a-z][a-z0-9_-]*)'/g)].map(match => match[1]));
  for (const id of sectionIds) {
    assert.ok(renderedIds.has(id), "section has a render branch: " + id);
  }
  assert.match(app, /nav\.filter\(item => item\.id !== 'admin' \|\| adminAccess\)/, "admin navigation requires verified access");
});
