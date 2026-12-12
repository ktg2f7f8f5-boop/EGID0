/**
 * Optional EGID Core / Frappe portal client.
 *
 * This adapter is intentionally opt-in. Existing EGID0 Supabase flows remain
 * the active backend until a Frappe site is provisioned and acceptance-tested.
 */
export type FrappeProperty = {
  name: string
  property_title: string
  property_type: string
  city: string
  industrial_zone?: string
  area_sqm: number
  built_up_area_sqm?: number
  publication_status: 'Published'
}

export type FrappeExpert = {
  name: string
  provider_name: string
  provider_type: string
  service_category: string
  specialties?: string
  city?: string
  approval_status: 'Approved'
}

export type FrappeCatalogue = {
  properties: FrappeProperty[]
  experts: FrappeExpert[]
}

export type FrappeServiceRequest = {
  name: string
  status: string
  organization_ref: string | null
  correlation_id: string
}

export type FrappeConsultationBooking = {
  name: string
  starts_at: string
  duration_minutes: number
  session_amount: number
  currency: 'EGP' | 'USD' | 'EUR'
  booking_status: 'Requested' | 'Confirmed' | 'Cancelled' | 'Completed'
  payment_status: 'Awaiting Transfer' | 'Verified' | 'Rejected'
}

export type FrappePaymentReference = {
  name: string
  booking: string
  amount: number
  currency: 'EGP' | 'USD' | 'EUR'
  reference_text: string
  status: 'Submitted' | 'Verified' | 'Rejected'
}

type FrappeEnvelope<T> = { message?: T; exc?: string; _server_messages?: string }
type FrappeHttpMethod = 'GET' | 'POST'

declare global {
  interface Window {
    csrf_token?: string
  }
}

const configuredBaseUrl = (import.meta.env.VITE_FRAPPE_BASE_URL || '').trim().replace(/\/+$/, '')

export const frappeConfigured = configuredBaseUrl.length > 0

// Public catalogue reads can be moved independently; customer writes remain on
// the currently authenticated backend until identity federation is implemented.
export const frappeCatalogueEnabled =
  frappeConfigured && import.meta.env.VITE_EGID_CATALOGUE_BACKEND === 'frappe'

function endpoint(method: string): string {
  if (!frappeConfigured) throw new Error('EGID Core is not configured. Set VITE_FRAPPE_BASE_URL after the Frappe site passes acceptance tests.')
  return configuredBaseUrl + '/api/method/egid_core.api.' + method
}

async function call<T>(
  method: string,
  args: Record<string, string | number | undefined> = {},
  httpMethod: FrappeHttpMethod = 'POST',
): Promise<T> {
  const headers: Record<string, string> = { Accept: 'application/json' }
  if (httpMethod === 'POST') headers['Content-Type'] = 'application/json'
  if (typeof window !== 'undefined' && window.csrf_token) headers['X-Frappe-CSRF-Token'] = window.csrf_token

  const url = new URL(endpoint(method))
  const options: RequestInit = {
    method: httpMethod,
    credentials: 'include',
    headers,
  }
  if (httpMethod === 'GET') {
    for (const [key, value] of Object.entries(args)) {
      if (value !== undefined) url.searchParams.set(key, String(value))
    }
  } else {
    options.body = JSON.stringify(args)
  }

  const response = await fetch(url.toString(), options)
  const payload = await response.json().catch(() => ({})) as FrappeEnvelope<T>
  if (!response.ok || payload.exc) {
    throw new Error(payload._server_messages || 'EGID Core request failed (' + response.status + ').')
  }
  if (!('message' in payload)) throw new Error('EGID Core returned an invalid response.')
  return payload.message as T
}

export const frappePortal = {
  getPublicCatalogue: () => call<FrappeCatalogue>('get_public_catalogue', {}, 'GET'),
  createServiceRequest: (input: {
    subject: string
    request_type: string
    details?: string
    organization_ref?: string
  }) => call<FrappeServiceRequest>('create_service_request', input, 'POST'),
  getMyServiceRequests: (limit = 30) =>
    call<Array<{ name: string; subject: string; request_type: string; status: string; creation: string; modified: string }>>('get_my_service_requests', { limit }, 'GET'),
  createConsultationBooking: (input: { starts_at: string; idempotency_key: string; duration_minutes?: number; organization_ref?: string }) =>
    call<FrappeConsultationBooking>('create_consultation_booking', input, 'POST'),
  getMyConsultationBookings: (limit = 30) =>
    call<FrappeConsultationBooking[]>('get_my_consultation_bookings', { limit }, 'GET'),
  getMyPaymentReferences: (limit = 30) =>
    call<FrappePaymentReference[]>('get_my_payment_references', { limit }, 'GET'),
  submitPaymentReference: (input: { booking: string; reference_text: string }) =>
    call<FrappePaymentReference>('submit_payment_reference', input, 'POST'),
  setConsultationBookingAmount: (input: { booking: string; amount: number; currency?: 'EGP' | 'USD' | 'EUR' }) =>
    call<{ name: string; session_amount: number; currency: string }>('set_consultation_booking_amount', input, 'POST'),
  reviewPaymentReference: (input: { payment_reference: string; status: 'Verified' | 'Rejected'; review_notes?: string }) =>
    call<{ name: string; status: string; verified_by?: string | null; verified_at?: string | null }>('review_payment_reference', input, 'POST'),
  confirmConsultationBooking: (input: { booking: string }) =>
    call<{ name: string; booking_status: string; payment_status: string }>('confirm_consultation_booking', input, 'POST'),
}
