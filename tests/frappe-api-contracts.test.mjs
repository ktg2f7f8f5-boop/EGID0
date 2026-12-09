import test from 'node:test'
import assert from 'node:assert/strict'
import { readFile } from 'node:fs/promises'

const read = (path) => readFile(new URL(path, import.meta.url), 'utf8')

test('Frappe public catalogue exposes only approved and published records with explicit fields', async () => {
  const api = await read('../frappe_app/egid_core/api.py')
  assert.ok(api.includes('@frappe.whitelist(allow_guest=True)'))
  assert.ok(api.includes('def get_public_catalogue'))
  assert.ok(api.includes('"publication_status": "Published"'))
  assert.ok(api.includes('"ownership_status": "Owner Verified"'))
  assert.ok(api.includes('"approval_status": "Approved"'))
  assert.ok(api.includes('PUBLIC_PROPERTY_FIELDS'))
  assert.ok(api.includes('PUBLIC_EXPERT_FIELDS'))
  assert.ok(!api.includes('fields=["*"]'))
})

test('Frappe customer request API derives ownership from authenticated session and audits creation', async () => {
  const api = await read('../frappe_app/egid_core/api.py')
  assert.ok(api.includes('user = frappe.session.user'))
  assert.ok(api.includes('user == "Guest"'))
  assert.ok(api.includes('"requester_name": requester_name'))
  assert.ok(api.includes('"requester_contact": requester_contact'))
  assert.ok(api.includes('doc.insert(ignore_permissions=True)'))
  assert.ok(api.includes('from egid_core.doctype.audit_event.audit_event import record_audit_event'))
  assert.ok(api.includes('record_audit_event('))
  assert.ok(api.includes('action="Service Request Created"'))
  assert.ok(api.includes('correlation_id=correlation_id'))
  const audit = await read('../frappe_app/egid_core/doctype/audit_event/audit_event.py')
  assert.ok(audit.includes('"doctype": "Audit Event"'))
  assert.ok(audit.includes('egid_audit_write_context'))
  assert.ok(api.includes('filters={"owner": user}'))
  assert.ok(!api.includes('"owner": doc.owner'))
  assert.ok(!api.includes('owner=frappe.form_dict'))
  assert.ok(!api.includes('owner=owner'))
})

test('Frappe portal browser adapter is opt-in and sends session credentials plus CSRF token', async () => {
  const client = await read('../frappe-client.ts')
  assert.ok(client.includes('VITE_FRAPPE_BASE_URL'))
  assert.ok(client.includes("credentials: 'include'"))
  assert.ok(client.includes('X-Frappe-CSRF-Token'))
  assert.ok(client.includes('get_public_catalogue'))
  assert.ok(client.includes('create_service_request'))
  assert.ok(client.includes('get_my_service_requests'))
  assert.ok(client.includes('frappeConfigured'))
  assert.ok(client.includes('correlation_id: string'))
  assert.ok(!client.includes('owner: string'))
})

test('Frappe property types are normalized to the React catalogue keys', async () => {
  const app = await read('../App.tsx')
  const doctype = JSON.parse(await read('../frappe_app/egid_core/doctype/industrial_property/industrial_property.json'))
  assert.ok(app.includes("property_type: item.property_type.trim().toLowerCase().replace(/\\s+/g, '_')"))
  const propertyType = doctype.fields.find((field) => field.fieldname === 'property_type')
  assert.ok(propertyType.options.includes('\\n'))
  assert.ok(!propertyType.options.includes('\\\\n'))
})

test('customer Service Request access is read-only and owner-or-membership scoped', async () => {
  const doctype = await read('../frappe_app/egid_core/doctype/service_request/service_request.json')
  const permissions = JSON.parse(doctype).permissions
  const websiteUser = permissions.find((permission) => permission.role === 'EGID Customer')
  assert.ok(websiteUser)
  assert.equal(websiteUser.read, 1)
  assert.equal(websiteUser.if_owner || 0, 0)
  assert.equal(websiteUser.write, 0)
  assert.equal(websiteUser.create, 0)
  assert.equal(websiteUser.delete, 0)
  const hooks = await read('../frappe_app/egid_core/permissions.py')
  assert.ok(hooks.includes('doc.owner == user'))
  assert.ok(hooks.includes('owner ='))
  assert.ok(hooks.includes('assign_egid_customer_role'))
  const install = await read('../frappe_app/egid_core/install.py')
  assert.ok(install.includes('"EGID Customer"'))
  const hooksConfig = await read('../frappe_app/egid_core/hooks.py')
  assert.ok(hooksConfig.includes('before_install = "egid_core.install.ensure_roles"'))
})
