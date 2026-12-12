import test from 'node:test'
import assert from 'node:assert/strict'
import { readFile } from 'node:fs/promises'
import { evaluatePasswordPolicy } from '../password-policy.mjs'

test('accepts a synthetic password that meets all five requirements', () => {
  assert.equal(evaluatePasswordPolicy('Abcdef1!ghij').valid, true)
})

test('requires at least twelve characters', () => {
  const result = evaluatePasswordPolicy('Abc1!ghij')
  assert.equal(result.valid, false)
  assert.equal(result.checks.minLength, false)
})

test('requires a lowercase ASCII letter', () => {
  assert.equal(evaluatePasswordPolicy('ABCDEFG1!GHJ').checks.lowercase, false)
})

test('requires an uppercase ASCII letter', () => {
  assert.equal(evaluatePasswordPolicy('abcdef1!ghij').checks.uppercase, false)
})

test('requires an ASCII digit', () => {
  assert.equal(evaluatePasswordPolicy('Abcdefg!hijk').checks.number, false)
})

test('requires a symbol from the Supabase Auth documented set', () => {
  assert.equal(evaluatePasswordPolicy('Abcdef1ghijk').checks.symbol, false)
})

test('recognizes each documented punctuation symbol as a symbol', () => {
  const symbols = Array.from("!@#$%^&*()_+-=[]{};':\\\"|<>?,./`~")
  for (const symbol of symbols) {
    const candidate = 'Abcdef1' + symbol + 'ghij'
    assert.equal(evaluatePasswordPolicy(candidate).checks.symbol, true)
  }
})

test('does not arbitrarily reject Arabic or other Unicode characters', () => {
  assert.equal(evaluatePasswordPolicy('Abcdef1!ghمij').valid, true)
})

test('does not treat whitespace as the required symbol', () => {
  assert.equal(evaluatePasswordPolicy('Abcdef1 ghij').checks.symbol, false)
})

test('does not reject spaces when the documented symbol requirement is also met', () => {
  assert.equal(evaluatePasswordPolicy('Abcdef1! ghij').valid, true)
})

test('does not return or echo the supplied password', () => {
  const result = evaluatePasswordPolicy('synthetic-invalid-value')
  assert.equal(JSON.stringify(result).includes('synthetic-invalid-value'), false)
})

test('applies the stricter preflight only to signup, not existing sign-in input', async () => {
  const app = await readFile(new URL('../App.tsx', import.meta.url), 'utf8')
  assert.match(app, /if \(authMode==='signup'\) \{\s+const passwordPolicy = evaluatePasswordPolicy\(authPassword\)/)
  assert.match(app, /minLength=\{authMode==='signup'\?12:undefined\}/)
  assert.match(app, /signInWithPassword\(\{email:authEmail\.trim\(\),password:authPassword\}\)/)
  assert.match(app, /At least 12 characters/)
})
 
test('counts Unicode code points rather than UTF-16 code units', () => {
  assert.equal(evaluatePasswordPolicy('Abcdef1!😀abc').valid, true);
  assert.equal(evaluatePasswordPolicy('Abcdef1!😀ab').checks.minLength, false);
});

test('accepts the documented backslash, quote, and backtick symbols', () => {
  for (const symbol of ['\\\\', '"', "'", '`']) {
    assert.equal(evaluatePasswordPolicy('Abcdef1' + symbol + 'ghij').checks.symbol, true);
  }
});

test('does not treat emoji as a required punctuation symbol', () => {
  assert.equal(evaluatePasswordPolicy('Abcdef1😀ghij').checks.symbol, false);
});
