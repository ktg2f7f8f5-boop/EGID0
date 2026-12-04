export interface PasswordPolicyChecks {
  minLength: boolean
  lowercase: boolean
  uppercase: boolean
  number: boolean
  symbol: boolean
}

export interface PasswordPolicyResult {
  valid: boolean
  checks: PasswordPolicyChecks
}

export function evaluatePasswordPolicy(password: string): PasswordPolicyResult
