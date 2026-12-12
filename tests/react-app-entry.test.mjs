import test from "node:test";
import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";

const appEntry = await readFile(new URL("../app/index.html", import.meta.url), "utf8");
const viteConfig = await readFile(new URL("../vite.config.ts", import.meta.url), "utf8");
const publishedLegacyEntry = await readFile(new URL("../index.html", import.meta.url), "utf8");

test("React app has an isolated HTML entrypoint without replacing the published legacy preview", () => {
  assert.match(appEntry, /<div id="root"><\/div>/, "React root exists");
  assert.match(appEntry, /<script type="module" src="\/main\.tsx"><\/script>/, "React main entry is loaded");
  assert.match(appEntry, /name="robots" content="noindex, nofollow"/, "application shell is excluded from indexing");
  assert.match(viteConfig, /app:\s*['"]app\/index\.html['"]/, "Vite builds the React app entry");
  assert.match(viteConfig, /legacy:\s*['"]index\.html['"]/, "Vite retains the legacy root entry");
  assert.doesNotMatch(publishedLegacyEntry, /<div id="root"><\/div>/, "legacy root is not silently replaced");
  assert.doesNotMatch(publishedLegacyEntry, /main\.tsx/, "legacy preview does not begin mounting React");
});
