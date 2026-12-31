import test from "node:test";
import assert from "node:assert/strict";
import { readFile, readdir } from "node:fs/promises";

const folder = new URL("../.github/workflows/", import.meta.url);
const names = (await readdir(folder)).filter((name) => /\.ya?ml$/.test(name));
// CodeQL stores what it found, so it writes there. No other workflow writes anything.
const WRITES = { "codeql.yml": ["security-events: write"] };

test("each workflow names the rights of its token, and writes only what is listed here", async () => {
  assert.ok(names.length >= 6);
  for (const name of names) {
    const text = await readFile(new URL(name, folder), "utf8");
    assert.match(text, /^( {4})?permissions:$/m, name + " names no rights");
    assert.match(text, /^\s+contents: read$/m, name + " does not limit the code to reading");
    const writes = [...text.matchAll(/^\s*([\w-]+: write|permissions:\s*write-all)\b/gm)].map((found) => found[1]);
    assert.deepEqual(writes, WRITES[name] ?? [], name + " writes something else");
  }
});
