// The matrix in docs/security/AUTHORIZATION_MATRIX.md is written from the permission rows of every EGID record.
// A permission that changes without the matrix fails here, so each change is seen in review.
// To write it again: EGID_WRITE_MATRIX=1 node --test tests/egid-authorization-matrix.test.mjs
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import test from "node:test";

const root = path.resolve(import.meta.dirname, "..");
const app = path.join(root, "frappe_app/egid_core");
const file = path.join(root, "docs/security/AUTHORIZATION_MATRIX.md");
const LETTERS = [["read", "R"], ["create", "C"], ["write", "W"], ["delete", "D"]];
const SHORT = {
  "EGID Owner": "Owner", "System Manager": "System", "EGID Project Manager": "Projects", "EGID Verification Officer": "Verification",
  "EGID Brokerage Officer": "Brokerage", "EGID Finance Officer": "Finance", "EGID Read Only Auditor": "Auditor", "EGID Consultant": "Consultant",
  "EGID Expert": "Expert", "EGID Client": "Client", "EGID Company": "Company", "EGID AI Operations Manager": "AI manager", "EGID AI Agent Supervisor": "AI supervisor",
};

function records() {
  const found = [];
  for (const area of fs.readdirSync(app)) {
    const folder = path.join(app, area, "doctype");
    if (!fs.existsSync(folder)) continue;
    for (const name of fs.readdirSync(folder)) {
      const json = path.join(folder, name, `${name}.json`);
      if (!fs.existsSync(json)) continue;
      const doc = JSON.parse(fs.readFileSync(json, "utf8"));
      if (doc.doctype === "DocType" && !doc.istable) found.push(doc);
    }
  }
  return found.sort((a, b) => a.name.localeCompare(b.name, "en"));
}

function cell(doc, role) {
  const rows = doc.permissions.filter((row) => row.role === role && !row.permlevel);
  const letters = LETTERS.filter(([right]) => rows.some((row) => row[right])).map(([, letter]) => letter).join("");
  return letters ? letters + (rows.every((row) => row.if_owner) ? "*" : "") : "·";
}

function render(docs) {
  const roles = Object.keys(SHORT);
  return [
    "# Authorization matrix", "",
    "Written from the permission rows of every EGID record. `tests/egid-authorization-matrix.test.mjs` fails when they differ.", "",
    "R read, C create, W change, D delete, `*` only one's own record, `·` nothing. This is the widest a role can reach. Three more layers only narrow it:", "",
    "- `permissions.py` limits which rows a person sees: a client, an expert or a company sees only its own.",
    "- Each record's controller refuses a direct change of a status, an approval or a protected field, also with W.",
    "- `security.py` refuses a step to an account that holds conflicting duties.", "",
    "A client and a company have almost no row here on purpose: they work through the portal API, which returns only their own records.", "",
    `| Record | ${roles.map((role) => SHORT[role]).join(" | ")} |`, `|---|${roles.map(() => "---").join("|")}|`,
    ...docs.map((doc) => `| ${doc.name} | ${roles.map((role) => cell(doc, role)).join(" | ")} |`), "",
  ].join("\n");
}

test("the authorization matrix matches the permissions of every record", () => {
  const text = render(records());
  if (process.env.EGID_WRITE_MATRIX) fs.writeFileSync(file, text);
  assert.equal(fs.readFileSync(file, "utf8"), text);
});

test("no role outside the known ones holds a permission, and visitors hold none", () => {
  const used = new Set(records().flatMap((doc) => doc.permissions.map((row) => row.role)));
  assert.deepEqual([...used].filter((role) => !SHORT[role]), []);
});

test("the auditor only reads", () => {
  for (const doc of records()) assert.match(cell(doc, "EGID Read Only Auditor"), /^(R\*?|·)$/, doc.name);
});
