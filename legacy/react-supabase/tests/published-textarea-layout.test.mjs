import test from "node:test";
import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";

const css = await readFile(new URL("../frontend/egid-mobile-polish.css", import.meta.url), "utf8");
const html = await readFile(new URL("../index.html", import.meta.url), "utf8");

test("published preview loads the shared mobile polish stylesheet", () => {
  assert.match(html, /href="frontend\/egid-mobile-polish\.css"/);
});

test("multiline fields are width-constrained and have a finite maximum height", () => {
  assert.match(css, /:where\(textarea, \.cms-area\)[\s\S]*?max-width:\s*100%/);
  assert.match(css, /:where\(textarea, \.cms-area\)[\s\S]*?max-height:\s*min\(34dvh,\s*260px\)/);
  assert.match(css, /:where\(\.sheet textarea, \.dialog textarea, \.cms-area\)[\s\S]*?max-height:\s*min\(32dvh,\s*220px\)/);
});

test("multiline fields scroll internally instead of growing their parent indefinitely", () => {
  assert.match(css, /:where\(textarea, \.cms-area\)[\s\S]*?overflow-y:\s*auto/);
  assert.match(css, /:where\(textarea, \.cms-area\)[\s\S]*?overscroll-behavior:\s*contain/);
  assert.match(css, /:where\(\.sheet, \.dialog\)[\s\S]*?overscroll-behavior:\s*contain/);
});
