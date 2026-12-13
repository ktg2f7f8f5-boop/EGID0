import test from 'node:test'
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'

const app = readFileSync(new URL('../App.tsx', import.meta.url), 'utf8')
const component = readFileSync(new URL('../UiFoundation.tsx', import.meta.url), 'utf8')
const styles = readFileSync(new URL('../ui-foundation.css', import.meta.url), 'utf8')

test('UI foundation is mounted in the main application and receives the live language state', () => {
  assert.match(app, /import UiFoundation from '\.\/UiFoundation'/)
  assert.match(app, /<UiFoundation lang=\{lang\} onLanguageChange=\{setLang\} dictionaryRows=\{dictionaryRows\} \/>/)
})
test('theme preference is persisted and applied at document root', () => {
  assert.match(component, /egid0-theme/)
  assert.match(component, /document\.documentElement\.dataset\.theme = theme/)
  assert.match(styles, /data-theme="dark"/)
})
test('glossary supports Arabic and English search', () => {
  assert.match(component, /terms\.filter/)
  assert.match(component, /Industrial brokerage/)
  assert.match(component, /الوساطة الصناعية/)
})
test('contact links are shown only when configured; no fake contacts are embedded', () => {
  assert.match(component, /VITE_EGID_WHATSAPP_URL/)
  assert.match(component, /activeContacts\.length/)
  assert.match(component, /Public contact channels have not been approved/)
  assert.doesNotMatch(component, /0100\s?\d{3}/)
})
test('mobile safe-area and reduced-motion support are included', () => {
  assert.match(styles, /safe-area-inset-bottom/)
  assert.match(styles, /prefers-reduced-motion/)
})


test('guest preview preserves clearly labelled demo properties when the live catalogue is empty or unavailable', () => {
  assert.ok(app.includes('useState<Property[]>(demoProperties)'))
  assert.ok(app.includes('setProperties(guestPreview ? demoProperties : [])'))
  assert.ok(app.includes('data?.length ? data : guestPreview ? demoProperties : []'))
})


test('service request CTA opens the request form directly in the workspace', () => {
  assert.ok(app.includes('onClick={()=>setRequestOpen(true)}'))
  assert.match(app, /{requestOpen && <div className="modal-backdrop"/)
})

test('admin record updates use compare-and-set status guards', () => {
  assert.match(app, /\.eq\(statusColumn,expectedStatus\)\.select\('id'\)\.maybeSingle\(\)/)
  assert.match(app, /if\(!data\)\{setNotice\(isAr\?'تغيرت الحالة بالفعل/)
  assert.match(app, /adminUpdate\('service_requests',item\.id,item\.status,/)
  assert.match(app, /adminUpdate\('projects',item\.id,item\.status,/)
})


test('admin queues expose shared search and status filters for service requests and projects', () => {
  assert.ok(app.includes('const [adminQueueQuery,setAdminQueueQuery]'))
  assert.ok(app.includes('const [adminQueueStatus,setAdminQueueStatus]'))
  assert.match(app, /filteredAdminRequests = useMemo/)
  assert.match(app, /filteredAdminProjects = useMemo/)
  assert.match(app, /adminQueueStatuses = useMemo/)
  assert.match(app, /adminQueueStatuses\.map\(status/)
  assert.ok(app.includes("setAdminQueueStatus('all')"))
})
