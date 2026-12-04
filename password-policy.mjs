/**
 * EGID0 signup password preflight policy.
 *
 * This is a client-side usability mirror only. Supabase Auth server settings
 * remain authoritative and must be configured separately in the dashboard.
 */
const MIN_PASSWORD_LENGTH = 12
const ALLOWED_PASSWORD_SYMBOLS = new Set(Array.from("!@#$%^&*()_+-=[]{};':\\\"|<>?,./`~"))

export function evaluatePasswordPolicy(password) {
  const characters = Array.from(password)
  const checks = {
    minLength: characters.length >= MIN_PASSWORD_LENGTH,
    lowercase: characters.some((ch) => ch >= 'a' && ch <= 'z'),
    uppercase: characters.some((ch) => ch >= 'A' && ch <= 'Z'),
    number: characters.some((ch) => ch >= '0' && ch <= '9'),
    symbol: characters.some((ch) => ALLOWED_PASSWORD_SYMBOLS.has(ch)),
  }
  return {
    valid: Object.values(checks).every(Boolean),
    checks,
  }
}
