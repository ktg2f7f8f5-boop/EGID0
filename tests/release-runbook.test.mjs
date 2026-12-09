import test from 'node:test';
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';

const read = (path) => readFile(new URL(path, import.meta.url), 'utf8');

test('release runbook preserves local-first development and controlled promotion', async () => {
  const doc = await read('../docs/LOCAL_FIRST_RELEASE_RUNBOOK.md');
  assert.match(doc, /Do not publish every development build to a public host/);
  assert.match(doc, /disposable Frappe Bench site/);
  assert.match(doc, /bench --site <disposable-site> run-tests --app egid_core/);
  assert.match(doc, /Customer A cannot list, fetch, update, or delete Customer B's requests/);
  assert.match(doc, /does not satisfy the live Bench\/MariaDB/);
  assert.match(doc, /internal server and internal DNS\/domain/);
  assert.match(doc, /does not claim a Bench site, MariaDB server/);
});

test('browser environment example documents the optional read-only Frappe catalogue switch', async () => {
  const env = await read('../.env.example');
  assert.match(env, /VITE_FRAPPE_BASE_URL=/);
  assert.match(env, /VITE_EGID_CATALOGUE_BACKEND=supabase/);
  assert.match(env, /VITE_EGID_CATALOGUE_BACKEND=frappe/);
  assert.match(env, /Never put Frappe API keys/);
});
