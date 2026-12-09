import test from 'node:test'
import assert from 'node:assert/strict'
import { readFile } from 'node:fs/promises'

const read = (path) => readFile(new URL(path, import.meta.url), 'utf8')

test('Frappe public catalogue exposes only approved and published records with explicit fields', async () => {
  const api = await read('../frappe_app/egid_core/api.py')
  assert.match(api, /@frappe\\.whitelist\\(allow_guest=True\\)\\s+def get_public_catalogue/)
  assert.match(api, /"publication_status": "Published"/)
  assert.match(api, /"ownership_status": "Owner Verified"/)
  assert.match(api, /"approval_status": "Approved"/)
  assert.match(api, /PUBLIC_PROPERTY_FIELDS/)
  assert.match(api, /PUBLIC_EXPERT_FIELDS/)
  assert.doesNotMatch(api, /fields=\\["\\*"/)
})

test('Frappe customer request API derives ownership from authenticated session and audits creation', async () => {
  const api = await read('../frappe_app/egid_core/api.py')
  assert.match(api, /user = frappe\\.session\\.user/)
  assert.match(api, /user == "Guest"/)
  assert.match(api, /"requester_name": requester_name/)
  assert.match(api, /"requester_contact": requester_contact/)
  assert.match(api, /doc\\.insert\\(ignore_permissions=True\\)/)
  assert.match(api, /"doctype": "Audit Event"/)
  assert.match(api, /"action": "Service Request Created"/)
  assert.match(api, /"correlation_id": correlation_id/)
  assert.match(api, /filters=\\{"owner": user\\}/)
  assert.doesNotMatch(api, /"owner": doc\\.owner/)
  assert.doesNotMatch(api, /owner\\s*=\\s*frappe\\.form_dict|owner\\s*=\\s*owner/)
})

test('Frappe portal browser adapter is opt-in and sends session credentials plus CSRF token', async () => {
  const client = await read('../frappe-client.ts')
  assert.match(client, /VITE_FRAPPE_BASE_URL/)
  assert.match(client, /credentials: 'include'/)
  assert.match(client, /X-Frappe-CSRF-Token/)
  assert.match(client, /get_public_catalogue/)
  assert.match(client, /create_service_request/)
  assert.match(client, /get_my_service_requests/)
  assert.match(client, /frappeConfigured/)
  assert.match(client, /correlation_id: string/)
  assert.doesNotMatch(client, /owner: string/)
})
