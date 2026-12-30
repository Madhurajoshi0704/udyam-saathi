// Thin typed client for the FastAPI backend. Types mirror apps/api/app/schemas/api.py.
// (Plan: generate these from /openapi.json with openapi-typescript once the contract is frozen.)

export type Lang = 'mr' | 'hi' | 'en'

export interface BusinessProfile {
  display_name?: string | null
  product_summary?: string | null
  sector?: Sector | null
  state?: 'MH'
  district?: string | null
  sells_from_home?: boolean | null
  channels: string[]
  expected_monthly_units?: number | null
  expected_annual_turnover_inr?: string | null
  has_employees?: boolean | null
  stage?: 'idea' | 'testing' | 'selling'
  age_years?: number | null
  self_fund_inr?: string | null
}

export interface TrustStamp { verified: boolean; text: string }
export interface Citation {
  record_id: string; record_key: string; title: string; source_url: string
  source_title: string; effective_from: string; trust_stamp: TrustStamp
}
export interface ChecklistItem {
  record_key: string; kind: 'rule' | 'procedure' | 'scheme'; status: string
  reason: string | null; missing_fields: string[]; citation: Citation
}
export type Sector = 'home_food' | 'clothing' | 'beauty' | 'crafts' | 'other'
export interface ProfileOut { profile: BusinessProfile; confirmed: boolean; checklist: ChecklistItem[] }
export interface ExtractOut { profile_draft: BusinessProfile; missing_fields: string[]; next_question: string | null; questions?: Record<string, string> }
// The record picks behind an answer, sent back to read the same answer in another language.
export interface AskReplay { pick: Record<string, unknown>; sort: Record<string, unknown> }

export interface AskOut {
  replay?: AskReplay | null
  kind?: 'answer' | 'start'; intro?: string | null; note?: string | null
  items?: { title: string; summary: string; citation: Citation }[]
  steps?: string[]; suggestions?: string[]; ask_back?: string[]
  partial_note?: string | null; partial?: { title: string; summary: string; citation: Citation }[]; advice?: string[]
  from_document?: { answer: string; quote: string; title: string; issuer: string; source_url: string; page: number | null; published_on: string | null; read_on: string } | null
  answered: boolean; answer: string | null; citations: Citation[]; abstain_reason: string | null; busy?: boolean
  for_you: { record_key: string; title: string; status: string; reason: string }[]
  message: string | null; handoff: { title: string; summary: string; source_url: string }[]
}
export interface NetworkPerson {
  id: string; kind: string; name: string; district: string | null; languages: string[]; helps_with: string[]
  bio: string; is_demo: boolean; match: string[]
}
export interface Network { offices: { title: string; summary: string; source_url: string; citation: Citation }[]; people: NetworkPerson[] }
export interface CostLine { name: string; amount_inr: string }
export interface CostsDraft {
  ingredients: CostLine[]; one_time_costs: CostLine[]; fuel_per_batch_inr?: string; pieces_per_batch?: number
  packaging_per_piece_inr?: string; price_per_piece_inr?: string; monthly_volume?: number; hours_per_batch?: string
}
export interface CostingInput {
  ingredients: CostLine[]; fuel_per_batch_inr: string; pieces_per_batch: number
  packaging_per_piece_inr: string; one_time_costs: CostLine[]; monthly_fixed_costs_inr?: string
  price_per_piece_inr: string; monthly_volume: number; working_capital_batches?: number; hours_per_batch?: string
}
export interface Scenario { key: string; contribution_per_piece_inr: string; margin_pct: string; monthly_profit_inr: string; breakeven_units: number | null }
export interface CostingResult {
  batch_cost_inr: string; variable_cost_per_piece_inr: string; contribution_per_piece_inr: string
  margin_pct: string; one_time_total_inr: string; breakeven_units: number | null
  monthly_profit_inr: string; cash_needed_inr: string; scenarios: Scenario[]; warnings: string[]
  hours_per_month: string | null; earning_per_hour_inr: string | null
}
export interface CostingOut { result: CostingResult; explanation: string | null; explanation_verified: boolean }

export interface Product { id: string; name: string; price_inr: string | null; description: string | null; is_available: boolean; has_costing: boolean }
export interface Catalogue { slug: string | null; title: string | null; is_published: boolean; products: Product[] }
export interface PublicCatalogue {
  title: string; seller: string | null; district: string | null; lang: Lang
  products: { id: string; name: string; price_inr: string; description: string | null }[]
}
export interface PreorderIn { product_id: string; quantity: number; customer_name: string; customer_phone: string; pickup_date: string; note?: string; website?: string }
export interface PreorderReceipt { ref: string; product: string; quantity: number; amount_inr: string; pickup_date: string }
export type OrderStatus = 'new' | 'confirmed' | 'fulfilled' | 'cancelled'
export interface Order {
  id: string; ref: string | null; product: string; quantity: number; amount_inr: string; customer_name: string
  customer_phone: string | null; pickup_date: string; note: string | null; status: OrderStatus; created_at: string
}
export type ExpenseCategory = 'ingredients' | 'packaging' | 'equipment' | 'fuel' | 'other'
export interface Expense { id: string; spent_on: string; category: ExpenseCategory; amount_inr: string; note: string | null }
export interface Goal { label: string; cost_inr: string }
export interface Progress {
  orders: number; pieces: number; sales_inr: string; expenses_inr: string; earned_inr: string | null
  uncosted_orders: number; waiting_orders: number; waiting_pieces: number; goal: Goal | null; goal_pct: number | null; pieces_to_goal: number | null; unlocked: boolean
  has_costing: boolean; published: boolean
}

export interface InterviewStart { questions: { id: string; text: string }[]; has_costing: boolean; orders: number }
export interface InterviewAnswerIn { lang: Lang; question_id: string; answer: string; follow_ups_used: number; follow_up?: string; first_answer?: string }
export interface InterviewAnswer {
  follow_up: string | null; follow_up_line: string | null; covered: string[]; no_loan: boolean; good: string[]; next_time: string[]
}
export interface InterviewSummary {
  covered: number; total: number; practise_again: string[]; verdict: string; verdict_text: string; goal_note: string | null
  stronger: { text: string; to: string }[]; papers: { title: string; summary: string; citation: Citation } | null
}

export class ApiError extends Error {
  status: number
  code: string
  fields: Record<string, string>
  constructor(status: number, code: string, message: string, fields: Record<string, string> = {}) {
    super(message)
    this.status = status
    this.code = code
    this.fields = fields
  }
}

const BASE = '/api/v1'
const TIMEOUT_MS = 30_000

async function call<T>(method: string, path: string, token: string | null, body?: unknown, form?: FormData, extra?: Record<string, string>): Promise<T> {
  const headers: Record<string, string> = { ...extra }
  if (token) headers.Authorization = `Bearer ${token}`
  if (body !== undefined) headers['Content-Type'] = 'application/json'
  // A request that hangs (cold server, bad network) must not leave a button greyed out forever.
  let res: Response
  try {
    res = await fetch(BASE + path, {
      method, headers, body: form ?? (body !== undefined ? JSON.stringify(body) : undefined),
      signal: AbortSignal.timeout(TIMEOUT_MS),
    })
  } catch {
    throw new ApiError(0, 'NETWORK', 'Could not reach the server. Check your internet and try again.')
  }
  if (res.status === 204) return undefined as T
  const data = await res.json().catch(() => ({}))
  if (!res.ok) {
    const e = data?.error ?? {}
    throw new ApiError(res.status, e.code ?? 'ERROR', e.message ?? res.statusText, e.fields)
  }
  return data as T
}

// A one-time code. channel "none": no SMS service is set up, so nothing was sent.
export interface OtpOut { request_id: string; channel: 'sms' | 'none' }
export interface ProfileChange { title: string; before: string | null; after: string | null }
// How she proves a change of district or business is hers: a code, or her PIN while there is no SMS.
export interface ChangeProof { request_id?: string; code?: string; pin?: string }

export const api = {
  forgotCode: (phone: string) => call<OtpOut>('POST', '/auth/otp', null, { phone }),
  resetPin: (request_id: string, code: string, pin: string) =>
    call<{ token: string }>('POST', '/auth/reset-pin', null, { request_id, code, pin }),
  account: (t: string) => call<{ is_demo: boolean; otp_channel: 'sms' | 'none' }>('GET', '/me/account', t),
  changeCode: (t: string, phone: string) => call<OtpOut>('POST', '/me/otp', t, { phone }),
  previewProfile: (t: string, p: BusinessProfile, lang: Lang) =>
    call<{ needs_confirm: boolean; changes: ProfileChange[] }>('POST', `/profile/preview?lang=${lang}`, t, p),
  register: (phone: string, pin: string, lang: Lang) =>
    call<{ token: string }>('POST', '/auth/register', null, { phone, pin, lang, consent: true }),
  unlock: (phone: string, pin: string) => call<{ token: string }>('POST', '/auth/unlock', null, { phone, pin }),
  me: (t: string, lang: Lang) => call<ProfileOut | null>('GET', `/me?lang=${lang}`, t),
  deleteMe: (t: string, pin: string) => call<void>('DELETE', '/me', t, { pin }),
  transcribe: (t: string, audio: Blob, lang: Lang) => {
    const f = new FormData()
    // The name's ending matches the recording (iPhones record mp4, Android webm).
    const ext = audio.type.includes('mp4') ? 'm4a' : audio.type.includes('ogg') ? 'ogg' : 'webm'
    f.append('audio', audio, `speech.${ext}`)
    f.append('lang', lang)
    return call<{ text: string; is_sample: boolean }>('POST', '/voice/transcribe', t, undefined, f)
  },
  speak: (t: string, text: string, lang: Lang) => call<{ audio_b64: string | null; mime: string | null }>('POST', '/voice/speak', t, { text, lang }),
  extract: (t: string, text: string, lang: Lang, current?: BusinessProfile) =>
    call<ExtractOut>('POST', '/profile/extract', t, { text, lang, current_profile: current }),
  saveProfile: (t: string, p: BusinessProfile, lang: Lang, proof?: ChangeProof) =>
    call<ProfileOut>('PUT', `/profile?lang=${lang}&confirm=true`, t, p, undefined, {
      ...(proof?.request_id ? { 'X-Otp-Request': proof.request_id } : {}),
      ...(proof?.code ? { 'X-Otp-Code': proof.code } : {}),
      ...(proof?.pin ? { 'X-Pin': proof.pin } : {}),
    }),
  checklist: (t: string, lang: Lang) => call<ProfileOut>('GET', `/compliance/checklist?lang=${lang}`, t),
  ask: (t: string, question: string, lang: Lang, history: { q: string; a: string }[] = [], replay?: AskReplay | null) =>
    call<AskOut>('POST', '/ask', t, { question, lang, history, replay: replay ?? null }),
  starters: (t: string, lang: Lang) => call<string[]>('GET', `/ask/starters?lang=${lang}`, t),
  network: (t: string, lang: Lang) => call<Network>('GET', `/network?lang=${lang}`, t),
  intro: (t: string, id: string, ask: string, lang: Lang) => call<{ request_id: string; text: string; can_send: boolean }>('POST', `/network/${id}/intro`, t, { ask, lang }),
  extractCosts: (t: string, text: string, lang: Lang, service = false) => call<CostsDraft>('POST', '/costing/extract', t, { text, lang, service }),
  costing: (t: string, product_name: string, inputs: CostingInput, lang: Lang, service = false) =>
    call<CostingOut>('POST', '/costing', t, { product_name, inputs, lang, service }),

  // Proof-of-Demand
  catalogue: (t: string) => call<Catalogue>('GET', '/catalogue', t),
  publish: (t: string, title: string) => call<Catalogue>('POST', '/catalogue/publish', t, { title }),
  unpublish: (t: string) => call<Catalogue>('POST', '/catalogue/unpublish', t),
  addProduct: (t: string, p: { name: string; price_inr: string; is_available: boolean }) => call<Product>('POST', '/products', t, p),
  updateProduct: (t: string, id: string, p: { name: string; price_inr: string; is_available: boolean; description?: string | null }) =>
    call<Product>('PUT', `/products/${id}`, t, p),
  orders: (t: string) => call<Order[]>('GET', '/orders', t),
  setOrderStatus: (t: string, id: string, status: OrderStatus) => call<void>('PUT', `/orders/${id}/status`, t, { status }),
  expenses: (t: string) => call<Expense[]>('GET', '/expenses', t),
  addExpense: (t: string, e: Omit<Expense, 'id'>) => call<Expense>('POST', '/expenses', t, e),
  deleteExpense: (t: string, id: string) => call<void>('DELETE', `/expenses/${id}`, t),
  setGoal: (t: string, g: Goal) => call<Progress>('PUT', '/goal', t, g),
  progress: (t: string) => call<Progress>('GET', '/progress', t),

  // Loan interview practice
  interview: (t: string, lang: Lang) => call<InterviewStart>('GET', `/interview?lang=${lang}`, t),
  interviewAnswer: (t: string, a: InterviewAnswerIn) => call<InterviewAnswer>('POST', '/interview/answer', t, a),
  interviewSummary: (t: string, lang: Lang, answers: { question_id: string; covered: string[]; no_loan: boolean }[]) =>
    call<InterviewSummary>('POST', '/interview/summary', t, { lang, answers }),
  interviewVoice: (t: string, line: string, lang: Lang) =>
    call<{ audio_b64: string | null; mime: string | null }>('GET', `/interview/voice/${line}?lang=${lang}`, t),

  // PDFs come as files, so they skip the JSON helper.
  document: async (t: string, kind: 'launch_plan' | 'family_brief', lang: Lang): Promise<Blob> => {
    let res: Response
    try {
      res = await fetch(`${BASE}/documents/${kind}.pdf?lang=${lang}`, { headers: { Authorization: `Bearer ${t}` }, signal: AbortSignal.timeout(TIMEOUT_MS) })
    } catch {
      throw new ApiError(0, 'NETWORK', 'Could not reach the server.')
    }
    if (!res.ok) throw new ApiError(res.status, 'ERROR', res.statusText)
    return res.blob()
  },

  // Her customers' page: no login.
  publicCatalogue: (slug: string) => call<PublicCatalogue>('GET', `/public/c/${encodeURIComponent(slug)}`, null),
  preorder: (slug: string, o: PreorderIn) => call<PreorderReceipt>('POST', `/public/c/${encodeURIComponent(slug)}/preorders`, null, o),
}

export function warmUp() {
  fetch(`${BASE}/health`, { signal: AbortSignal.timeout(TIMEOUT_MS) }).catch(() => { /* only a warm-up */ })
}
