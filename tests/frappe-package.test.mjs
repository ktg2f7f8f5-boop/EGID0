import test from 'node:test'
import assert from 'node:assert/strict'
import { spawnSync } from 'node:child_process'
import { stat, readFile, readdir } from 'node:fs/promises'
import { join } from 'node:path'

const read = (path) => readFile(new URL('../' + path, import.meta.url), 'utf8')

test('standalone Frappe packaging script produces a Bench-installable app layout', async () => {
  const result = spawnSync('python3', ['scripts/package_frappe_app.py'], {
    cwd: new URL('../', import.meta.url),
    encoding: 'utf8',
  })
  assert.equal(result.status, 0, result.stderr || result.stdout)
  for (const path of [
    'frappe_app_dist/setup.py',
    'frappe_app_dist/MANIFEST.in',
    'frappe_app_dist/egid_core/hooks.py',
    'frappe_app_dist/egid_core/api.py',
    'frappe_app_dist/egid_core/modules.txt',
  ]) {
    const info = await stat(new URL('../' + path, import.meta.url))
    assert.ok(info.isFile(), path)
  }
})

test('Frappe package instructions clearly distinguish CI validation from live runtime acceptance', async () => {
  const readme = await read('frappe_app/README.md')
  const testing = await read('frappe_app/TESTING.md')
  assert.match(readme, /bench --site <disposable-site> install-app egid_core/)
  assert.match(readme, /does \*\*not\*\* claim that Frappe has been installed/)
  assert.match(testing, /cannot read another customer's request/)
  assert.match(testing, /MariaDB/)
})

test('Frappe Select DocType options use real newline separators', async () => {
  const root = new URL('../frappe_app/egid_core/doctype/', import.meta.url)
  async function collectJson(directory) {
    const entries = await readdir(directory, { withFileTypes: true })
    const nested = await Promise.all(entries.map((entry) => {
      const path = join(directory, entry.name)
      return entry.isDirectory()
        ? collectJson(path)
        : entry.isFile() && entry.name.endsWith('.json') ? [path] : []
    }))
    return nested.flat()
  }

  const files = await collectJson(root.pathname)
  const selectFields = []
  for (const file of files) {
    const doc = JSON.parse(await readFile(file, 'utf8'))
    for (const field of doc.fields || []) {
      if (field.fieldtype !== 'Select' || typeof field.options !== 'string') continue
      assert.equal(
        field.options.includes('\\n'),
        false,
        \`\${file}: \${field.fieldname} contains a literal backslash-n instead of line separators\`,
      )
      if (field.options.includes('\n')) {
        selectFields.push(\`\${doc.name}.\${field.fieldname}\`)
      }
    }
  }

  assert.ok(selectFields.length > 0, 'expected multi-option Select fields to use newline separators')
})
