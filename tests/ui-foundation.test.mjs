import test from 'node:test'
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'

const app = readFileSync(new URL('../App.tsx', import.meta.url), 'utf8')
const component = readFileSync(new URL('../UiFoundation.tsx', import.meta.url), 'utf8')
const styles = readFileSync(new URL('../ui-foundation.css', import.meta.url), 'utf8')

test('UI foundation is mounted in the main application and receives the live language state', () => {
  assert.match(app, /import UiFoundation from '\.\/UiFoundation'/)
  assert.match(app, /<UiFoundation lang=\{lang\} onLanguageChange=\{setLang\} \/>/)
})
test('theme preference is persisted and applied at document root', () => {
  assert.match(component, /egid0-theme/)
  assert.match(component, /document\.documentElement\.dataset\.theme = theme/)
  assert.match(styles, /data-theme="dark"/)
})
test('glossary supports Arabic and English search', () => {
  assert.match(component, /glossary\.filter/)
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
  assert.match(app, /useState<Property\\[\\] >?\\(demoProperties\\)/)
  assert.match(app, /setProperties\\(guestPreview \\? demoProperties : \\[\\]\\)/)
  assert.match(app, /data\\?\\.length \\? data : guestPreview \\? demoProperties : \\[\\]/)
})
