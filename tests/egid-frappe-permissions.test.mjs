import test from "node:test";
import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";

const api = await readFile(new URL("../frappe_app/egid_core/api/v1/assets.py", import.meta.url), "utf8");

test("review queue is server-role-gated and exposes only unpublished review records", () => {
  assert.match(api, /def list_review_queue\(/);
  assert.match(api, /_require_asset_review_access\("asset_review_queue_read"\)/);
  assert.match(api, /"publication_status": "Unpublished"/);
  assert.match(api, /"verification_status": verification_status/);
  assert.doesNotMatch(api.slice(api.indexOf("def list_review_queue"), api.indexOf("def list_inquiries")), /internal_notes/);
});

test("inquiry queue and workflow updates are restricted to brokerage staff or system managers", () => {
  assert.match(api, /def list_inquiries\(/);
  assert.match(api, /def update_inquiry\(/);
  const list = api.slice(api.indexOf("def list_inquiries"), api.indexOf("def update_inquiry"));
  const update = api.slice(api.indexOf("def update_inquiry"), api.indexOf("def publish_asset"));
  assert.match(list, /_require_brokerage_access\("asset_inquiry_queue_read"\)/);
  assert.match(update, /_require_brokerage_access\("asset_inquiry_update"\)/);
  assert.match(update, /"New", "Under Review", "Contacted", "Closed"/);
  assert.match(update, /doc\.add_comment\("Edit"/);
  assert.match(update, /assignee_roles = set\(frappe\.get_roles\(assigned_to\)\)/);
  assert.match(update, /assignee_roles\.intersection\(\{"System Manager", "EGID Brokerage Officer"\}\)/);
});

test("public listing remains restricted to verified and published assets", () => {
  const list = api.slice(api.lastIndexOf("@frappe.whitelist", api.indexOf("def list_published")), api.indexOf("def submit_asset"));
  assert.match(list, /"verification_status": "Verified"/);
  assert.match(list, /"publication_status": "Published"/);
});


test("internal asset notes are protected by field permission level one", async () => {
  const { readFile } = await import("node:fs/promises");
  const { default: assert } = await import("node:assert/strict");
  const doctype = JSON.parse(await readFile(new URL("../frappe_app/egid_core/egid_core/doctype/egid_industrial_asset/egid_industrial_asset.json", import.meta.url), "utf8"));
  const notes = doctype.fields.find((field) => field.fieldname === "internal_notes");
  assert.equal(notes?.permlevel, 1);
  assert.ok(doctype.permissions.some((entry) => entry.role === "System Manager" && entry.permlevel === 1 && entry.read === 1 && entry.write === 1));
  assert.ok(doctype.permissions.some((entry) => entry.role === "EGID Verification Officer" && entry.permlevel === 1 && entry.read === 1 && entry.write === 1));
  assert.ok(!doctype.permissions.some((entry) => entry.role === "EGID Brokerage Officer" && entry.permlevel === 1));
  assert.ok(!doctype.permissions.some((entry) => entry.role === "EGID Read Only Auditor" && entry.permlevel === 1));
});

test("EGID operational roles are re-provisioned after migrations", async () => {
  const { readFile } = await import("node:fs/promises");
  const hooks = await readFile(new URL("../frappe_app/egid_core/hooks.py", import.meta.url), "utf8");
  const installer = await readFile(new URL("../frappe_app/egid_core/install.py", import.meta.url), "utf8");
  assert.match(hooks, /after_migrate\s*=\s*"egid_core\.install\.after_migrate"/);
  assert.match(installer, /def after_migrate\(\):[\s\S]*?\n\s*ensure_roles\(\)/);
  assert.match(installer, /"EGID Client": False/);
  assert.match(installer, /"EGID Verification Officer": True/);
});


test("client asset submissions cannot self-verify or self-publish", () => {
  const submitStart = api.indexOf("def submit_asset");
  const submitEnd = api.indexOf("\n\n@frappe.whitelist", submitStart);
  const submit = api.slice(submitStart, submitEnd);
  assert.match(submit, /"verification_status": "Pending Review"/);
  assert.match(submit, /"publication_status": "Unpublished"/);
  assert.doesNotMatch(submit, /reviewed_by|published_on/);
});

test("published assets must be paused before a new review decision", () => {
  const review = api.slice(api.indexOf("def review_asset("), api.indexOf("def _require_any_role"));
  assert.match(review, /if doc\.publication_status == "Published"/);
  assert.match(review, /Pause publication before changing a published asset review/);
  assert.match(review, /decision not in \("Verified", "Rejected"\)/);
});

test("publication requires a verified asset with a recorded reviewer", () => {
  const publish = api.slice(api.indexOf("def publish_asset"));
  assert.match(publish, /doc\.verification_status != "Verified" or not doc\.reviewed_by/);
  assert.match(publish, /doc\.publication_status = "Published"/);
  assert.match(publish, /doc\.published_on = frappe\.utils\.now_datetime\(\)/);
});

test("asset submission validates bounded text, supported types, area and map URL", () => {
  const submit = api.slice(api.indexOf("def submit_asset"), api.indexOf("def submit_inquiry"));
  assert.match(submit, /MAX_TITLE_LENGTH/);
  assert.match(submit, /Unsupported industrial asset type/);
  assert.match(submit, /Unsupported transaction type/);
  assert.match(submit, /area_value <= 0 or area_value > 100000000/);
  assert.match(submit, /_validate_maps_url\(google_maps_url\)/);
});


test("review, publish and pause actions create audit comments", () => {
  const review = api.slice(api.indexOf("def review_asset("), api.indexOf("def _require_any_role"));
  const publish = api.slice(api.indexOf("def publish_asset"), api.indexOf("def pause_asset_publication"));
  const pause = api.slice(api.indexOf("def pause_asset_publication"));
  assert.match(review, /doc\.add_comment\("Edit"/);
  assert.match(publish, /doc\.add_comment\("Edit"/);
  assert.match(pause, /doc\.add_comment\("Edit"/);
  assert.match(pause, /doc\.publication_status = "Unpublished"/);
  assert.match(pause, /require_verification_officer\("industrial_asset_publication_pause"\)/);
});

test("asset verification and publication approvals require an independent verifier", () => {
  for (const [name, action] of [
    ["review_asset_coordinates", "industrial_asset_coordinate_review"],
    ["review_asset_license", "industrial_asset_license_review"],
    ["review_asset", "industrial_asset_verification"],
    ["publish_asset", "industrial_asset_publication"],
    ["review_asset_cad_boundary", "industrial_asset_cad_boundary_review"],
    ["calculate_asset_cad_calibration", "industrial_asset_cad_calibration"]
  ]) {
    const start = api.indexOf(`def ${name}(`);
    const nextFunction = api.indexOf("\n\ndef ", start + 5);
    const nextDecorator = api.indexOf("\n\n@frappe.whitelist", start + 5);
    const ends = [nextFunction, nextDecorator].filter(index => index >= 0);
    const end = ends.length ? Math.min(...ends) : -1;
    const block = api.slice(start, end < 0 ? undefined : end);
    assert.match(block, /require_verification_officer\("(?:industrial_asset_coordinate_review|industrial_asset_license_review|industrial_asset_verification|industrial_asset_publication|industrial_asset_cad_boundary_review|industrial_asset_cad_calibration)"\)/ , name);
    assert.doesNotMatch(block, /System Manager/ , name);
  }
});

test("pause preserves verification and publication timestamp history", () => {
  const pause = api.slice(api.indexOf("def pause_asset_publication"));
  assert.match(pause, /doc\.publication_status = "Unpublished"/);
  assert.doesNotMatch(pause, /doc\.verification_status\s*=/);
  assert.doesNotMatch(pause, /doc\.reviewed_by\s*=/);
  assert.doesNotMatch(pause, /doc\.published_on\s*=/);
});

test("pause and publication operations are idempotent", () => {
  const publish = api.slice(api.indexOf("def publish_asset"), api.indexOf("def pause_asset_publication"));
  const pause = api.slice(api.indexOf("def pause_asset_publication"));
  assert.match(publish, /if doc\.publication_status == "Published"[\s\S]*?"changed": False/);
  assert.match(pause, /if doc\.publication_status != "Published"[\s\S]*?"changed": False/);
});


test("DocType controller blocks direct Desk bypass of verification and publication workflow", async () => {
  const { readFile } = await import("node:fs/promises");
  const controller = await readFile(new URL("../frappe_app/egid_core/egid_core/doctype/egid_industrial_asset/egid_industrial_asset.py", import.meta.url), "utf8");
  assert.match(controller, /WORKFLOW = \([\s\S]*?"verification_status"[\s\S]*?"publication_status"/);
  assert.match(controller, /self\.is_new\(\)/);
  assert.match(controller, /self\.get_doc_before_save\(\)/);
  assert.match(controller, /egid_asset_workflow_action/);
  assert.match(controller, /can only be changed through EGID workflow actions/);
  assert.match(controller, /New assets cannot be pre-reviewed or pre-published/);
});

test("every step of a sale that the server offers has a button somewhere", async () => {
  // Found on 27 December 2026: the owner could approve a commission receipt over HTTP only, and nobody could pause a published asset in the Desk.
  const { readFile, readdir } = await import("node:fs/promises");
  const app = new URL("../frappe_app/egid_core/", import.meta.url), files = (await readdir(app, { recursive: true })).filter((name) => /\.(js|html)$/.test(name) && !name.includes("node_modules"));
  const screens = (await Promise.all(files.map((name) => readFile(new URL(name, app), "utf8")))).join("\n");
  const frozen = ["issue_commission_invoice"]; // waits for approved rates
  for (const module of ["brokerage", "assets", "supplier_payments", "payment_releases", "company_accounts"]) {
    const code = await readFile(new URL(`api/v1/${module}.py`, app), "utf8");
    const steps = [...code.matchAll(/@frappe\.whitelist\([^\n]*\)\n(?:@[^\n]*\n)*def (\w+)/g)].map((match) => match[1]);
    assert.ok(steps.length, module);
    assert.deepEqual(steps.filter((step) => !frozen.includes(step) && !new RegExp(`\\b${step}\\b`).test(screens)), [], module);
  }
});

test("the shared workflow flag context restores prior state even when a save fails", async () => {
  const { readFile } = await import("node:fs/promises");
  const helper = await readFile(new URL("../frappe_app/egid_core/workflow_flags.py", import.meta.url), "utf8");
  assert.match(helper, /@contextmanager\ndef preserve_workflow_flags\(/);
  assert.match(helper, /yield\n    finally:[\s\S]*?if was_present:\n\s+flags\[name\] = value\n\s+else:\n\s+flags\.pop\(name, None\)/);
});

test("only the review, publish and pause endpoints use the guarded workflow save", () => {
  assert.match(api, /def _save_asset_workflow\(doc\):(?:(?!\ndef )[\s\S])*?\n    with preserve_workflow_flags\("egid_asset_workflow_action"\):\n        doc\.save\(ignore_permissions=True\)/);
  const review = api.slice(api.indexOf("def review_asset("), api.indexOf("def _require_any_role"));
  const publish = api.slice(api.indexOf("def publish_asset"), api.indexOf("def pause_asset_publication"));
  const pause = api.slice(api.indexOf("def pause_asset_publication"));
  assert.match(review, /_save_asset_workflow\(doc\)/);
  assert.match(publish, /_save_asset_workflow\(doc\)/);
  assert.match(pause, /_save_asset_workflow\(doc\)/);
});


test("inquiry DocType binds ownership and initial status to the authenticated submitter", async () => {
  const { readFile } = await import("node:fs/promises");
  const controller = await readFile(new URL("../frappe_app/egid_core/egid_core/doctype/egid_asset_inquiry/egid_asset_inquiry.py", import.meta.url), "utf8");
  assert.match(controller, /if self\.is_new\(\):[\s\S]*?require_egid_client\("asset_inquiry_document_create"\)/);
  assert.match(controller, /self\.requested_by = frappe\.session\.user/);
  assert.match(controller, /self\.status = "New"/);
  assert.match(controller, /self\.assigned_to = None/);
});

test("inquiry ownership and workflow cannot be changed directly through Desk saves", async () => {
  const { readFile } = await import("node:fs/promises");
  const controller = await readFile(new URL("../frappe_app/egid_core/egid_core/doctype/egid_asset_inquiry/egid_asset_inquiry.py", import.meta.url), "utf8");
  assert.match(controller, /protected_fields = \("asset", "inquiry_kind", "requested_by", "status", "assigned_to"\)/);
  assert.match(controller, /get_doc_before_save\(\)/);
  assert.match(controller, /egid_inquiry_workflow_action/);
  assert.match(controller, /can only be changed through EGID workflow actions/);
});

test("only the brokerage workflow endpoint uses the guarded inquiry save", () => {
  assert.match(api, /def _save_inquiry_workflow\(doc\):(?:(?!\ndef )[\s\S])*?\n    with preserve_workflow_flags\("egid_inquiry_workflow_action"\):\n        doc\.save\(ignore_permissions=True\)/);
  const update = api.slice(api.indexOf("def update_inquiry"), api.indexOf("def publish_asset"));
  assert.match(update, /_save_inquiry_workflow\(doc\)/);
  assert.doesNotMatch(update, /doc\.save\(ignore_permissions=True\)/);
});


test("Google Maps links reject nonstandard HTTPS ports and malformed port syntax", async () => {
  const { readFile } = await import("node:fs/promises");
  const controller = await readFile(new URL("../frappe_app/egid_core/egid_core/doctype/egid_industrial_asset/egid_industrial_asset.py", import.meta.url), "utf8");
  assert.match(controller, /port = parsed\.port/);
  assert.match(controller, /except ValueError:/);
  assert.match(controller, /port in \(None, 443\)/);
  assert.match(controller, /host in ALLOWED_MAP_HOSTS/);
  assert.match(controller, /parsed\.scheme == "https"/);
  assert.match(controller, /not parsed\.username/);
  assert.match(controller, /not parsed\.password/);
});


test("inquiry creation is limited to signed-in users and verified published assets", async () => {
  const { readFile } = await import("node:fs/promises");
  const controller = await readFile(new URL("../frappe_app/egid_core/egid_core/doctype/egid_asset_inquiry/egid_asset_inquiry.py", import.meta.url), "utf8");
  const inquiryStart = api.indexOf("def submit_inquiry");
  const submit = api.slice(inquiryStart, api.indexOf("def review_asset(", inquiryStart));
  assert.match(controller, /asset\.publication_status != "Published" or asset\.verification_status != "Verified"/);
  assert.match(controller, /require_egid_client\("asset_inquiry_document_create"\)/);
  assert.match(submit, /require_egid_client\("industrial_asset_inquiry_submission"\)/);
  assert.match(submit, /asset_doc\.verification_status != "Verified" or asset_doc\.publication_status != "Published"/);
  assert.match(submit, /"requested_by": frappe\.session\.user/);
  const inquiryPayload = submit.slice(submit.indexOf("doc = frappe.get_doc({"), submit.indexOf("\n    })", submit.indexOf("doc = frappe.get_doc({")));
  assert.doesNotMatch(inquiryPayload, /"status"\s*:/);
});

test("client inquiry DocType grants owner-scoped read without granting write", async () => {
  const { readFile } = await import("node:fs/promises");
  const doctype = JSON.parse(await readFile(new URL("../frappe_app/egid_core/egid_core/doctype/egid_asset_inquiry/egid_asset_inquiry.json", import.meta.url), "utf8"));
  const client = doctype.permissions.find((entry) => entry.role === "EGID Client");
  assert.equal(client?.create, 1);
  assert.equal(client?.read, 1);
  assert.notEqual(client?.write, 1);
  assert.notEqual(client?.delete, 1);
});


test("public catalogue is guest-readable, bounded and excludes private workflow fields", async () => {
  const bootstrap = await readFile(new URL("../frappe_app/egid_core/api/v1/bootstrap.py", import.meta.url), "utf8");
  const list = api.slice(api.lastIndexOf("@frappe.whitelist", api.indexOf("def list_published")), api.indexOf("def submit_asset"));
  assert.match(list, /@frappe\.whitelist\(allow_guest=True,\s*methods=\["GET"\]\)/);
  assert.match(list, /start = max\(cint\(start\), 0\)/);
  assert.match(list, /page_length = min\(max\(cint\(page_length\), 1\), 50\)/);
  const fields = list.slice(list.indexOf("fields=["), list.indexOf("],", list.indexOf("fields=[")));
  for (const field of ["name", "asset_title", "asset_type", "city", "area_sqm", "transaction_type", "description", "location_address", "google_maps_url"]) {
    assert.match(fields, new RegExp("\"" + field + "\""));
  }
  for (const privateField of ["internal_notes", "submitted_by", "reviewed_by", "reviewed_on", "published_on"]) {
    assert.doesNotMatch(fields, new RegExp("\"" + privateField + "\""));
  }
  assert.match(bootstrap, /@frappe\.whitelist\(allow_guest=True,\s*methods=\["GET"\]\)/);
});

test("bootstrap exposes guest-safe context and derives privileged capabilities from session roles", async () => {
  const bootstrap = await readFile(new URL("../frappe_app/egid_core/api/v1/bootstrap.py", import.meta.url), "utf8");
  assert.match(bootstrap, /authenticated = bool\(user and user != "Guest"\)/);
  assert.match(bootstrap, /roles = frappe\.get_roles\(user\) if authenticated else \[\]/);
  assert.match(bootstrap, /"read_published_assets": True/);
  assert.match(bootstrap, /"submit_asset": client_only/);
  assert.match(bootstrap, /"create_inquiry": client_only/);
  assert.match(bootstrap, /verifier = dedicated\("EGID Verification Officer"\)/);
  assert.match(bootstrap, /brokerage = dedicated\("EGID Brokerage Officer"\)/);
});
