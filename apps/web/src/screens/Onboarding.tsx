// Steps 3-5: she speaks, sees what we understood, answers follow-ups, edits and confirms.
import { useEffect, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { api, ApiError, type BusinessProfile, type ChangeProof, type OtpOut, type ProfileChange, type Sector } from '../lib/api'
import { useT } from '../lib/i18n'
import { useSession } from '../lib/session'
import { SpeakButton } from '../components/SpeakButton'
import { VoiceInput } from '../components/VoiceInput'
import { DISTRICTS, districtName } from '../lib/districts'

const SECTORS: Sector[] = ['home_food', 'clothing', 'beauty', 'crafts', 'other']
const CHANNELS = ['whatsapp', 'home_pickup', 'shop', 'ecommerce', 'events']
// She works from home unless she says otherwise; she can change it later.
const EMPTY: BusinessProfile = { channels: [], stage: 'idea', sells_from_home: true }

export function Onboarding({ initial, onDone }: { initial?: BusinessProfile; onDone: () => void }) {
  const { token, lang } = useSession()
  const t = useT()
  const nav = useNavigate()
  const [profile, setProfile] = useState<BusinessProfile>(initial ?? EMPTY)
  // Coming back to a saved draft, she is asked to check it rather than start again.
  const [question, setQuestion] = useState<string>(initial?.product_summary || initial?.district ? t.isThisRight : t.tellUs)
  const [heard, setHeard] = useState<string[]>([])
  // "Not sure yet" is a fine answer: she skips the question and fills it later.
  const [pending, setPending] = useState<[string, string][]>([])
  const [skipped, setSkipped] = useState<string[]>([])
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)

  async function onText(text: string) {
    if (!token) return
    setBusy(true); setError(null)
    try {
      const r = await api.extract(token, text, lang, profile)
      setHeard(h => [...h, text])
      setProfile(r.profile_draft)
      const open = Object.entries(r.questions ?? {}).filter(([f]) => !skipped.includes(f))
      setPending(open)
      setQuestion(open[0]?.[1] ?? t.isThisRight)
    } catch { setError(t.error) } finally { setBusy(false) }
  }

  // A change of district or business on a saved profile: she sees what changes, then confirms it.
  const [change, setChange] = useState<ProfileChange[] | null>(null)
  const final = { ...profile, sells_from_home: profile.sells_from_home ?? true }

  async function confirm() {
    if (!token) return
    setBusy(true); setError(null)
    try {
      const pre = await api.previewProfile(token, final, lang)
      if (pre.needs_confirm) { setChange(pre.changes); return }
      await api.saveProfile(token, final, lang)
      // Home shows one next step; the full rule list waits until she opens it.
      onDone(); nav('/')
    } catch { setError(t.error) } finally { setBusy(false) }
  }

  if (change) return <ConfirmChange changes={change} onCancel={() => setChange(null)}
    onConfirm={async proof => { if (!token) return; await api.saveProfile(token, final, lang, proof); onDone(); nav('/') }} />

  function skip() {
    const [f] = pending[0] ?? []
    if (!f) return
    const rest = pending.slice(1)
    setSkipped(x => [...x, f]); setPending(rest); setQuestion(rest[0]?.[1] ?? t.isThisRight)
  }

  const needed = [!profile.product_summary && t.product, !profile.sector && t.sectorLabel, !profile.district && t.district].filter(Boolean) as string[]
  const set = (k: keyof BusinessProfile, v: unknown) => setProfile(p => ({ ...p, [k]: v === '' ? null : v }))

  return (
    <main className="screen">
      <div className="card">
        <div className="card-head"><h2>{question}</h2><SpeakButton text={question} /></div>
        {heard.length === 0 && <p className="muted">{t.tellUsHint}</p>}
        {heard.map((h, i) => <p key={i} className="bubble">“{h}”</p>)}
        <VoiceInput onText={onText} busy={busy} />
        {pending.length > 0 && <button type="button" className="link" onClick={skip}>{t.notSure}</button>}
        {!profile.product_summary && <Link className="link" to={`/ask?q=${encodeURIComponent(t.noIdeaQuestion)}`}>{t.noIdea}</Link>}
      </div>

      <div className="card">
        <h2>{t.yourProfile}</h2>
        <label className="field">{t.product}
          <input placeholder={t.eg.product} value={profile.product_summary ?? ''} onChange={e => set('product_summary', e.target.value)} /></label>
        <label className="field">{t.sectorLabel}
          <select value={profile.sector ?? ''} onChange={e => set('sector', (e.target.value || null) as Sector | null)}>
            <option value="">-</option>
            {SECTORS.map(k => <option key={k} value={k}>{t.sectors[k]}</option>)}
          </select></label>
        <label className="field">{t.district}
          <select value={profile.district ?? ''} onChange={e => set('district', e.target.value)}>
            <option value="">-</option>
            {DISTRICTS.map(d => <option key={d} value={d}>{districtName(d, lang)}</option>)}
          </select></label>
        <p className="muted">{t.mhOnly} <Link to="/numbers">{t.numbers}</Link> · <Link to="/sell">{t.sell}</Link></p>
        {/* Day one asks only what she makes and where she lives. These help with schemes and
            loans, so they wait until she has saved once. Yearly sales is never asked: the
            rules work it out from her price and monthly pieces in Numbers. */}
        {initial?.product_summary && (
          <details className="more">
            <summary>{t.moreAboutYou}</summary>
            <label className="field">{t.age}
              <input inputMode="numeric" placeholder={t.eg.age} value={profile.age_years ?? ''} onChange={e => set('age_years', e.target.value ? Number(e.target.value.replace(/\D/g, '')) : null)} /></label>
            <label className="field">{t.selfFund}
              <input inputMode="numeric" placeholder={t.eg.ownMoney} value={profile.self_fund_inr ?? ''} onChange={e => set('self_fund_inr', e.target.value.replace(/[^\d.]/g, ''))} /></label>
            <label className="check"><input type="checkbox" checked={profile.sells_from_home ?? true} onChange={e => set('sells_from_home', e.target.checked)} /> {t.fromHome}</label>
            <fieldset className="lines"><legend>{t.channels}</legend>
              {CHANNELS.map(c => (
                <label key={c} className="check"><input type="checkbox" checked={profile.channels.includes(c)}
                  onChange={e => set('channels', e.target.checked ? [...profile.channels, c] : profile.channels.filter(x => x !== c))} /> {t.channelNames[c]}</label>
              ))}
            </fieldset>
          </details>
        )}
        {needed.length > 0 && <p className="note">{t.stillNeeded} {needed.join(', ')}</p>}
        {error && <p className="error">{error}</p>}
        <button className="primary" onClick={confirm} disabled={busy || !profile.product_summary || !profile.district || !profile.sector}>{t.confirm}</button>
      </div>
    </main>
  )
}

// Before a new district or business is saved: what changes for her, then proof it is her.
// With an SMS service: a code to her registered number. Without one, her PIN confirms it.
function ConfirmChange({ changes, onConfirm, onCancel }: {
  changes: ProfileChange[]; onConfirm: (proof: ChangeProof) => Promise<void>; onCancel: () => void
}) {
  const { token } = useSession()
  const t = useT()
  const [channel, setChannel] = useState<'sms' | 'none' | null>(null)
  const [phone, setPhone] = useState('')
  const [sent, setSent] = useState<OtpOut | null>(null)
  const [secret, setSecret] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    if (token) api.account(token).then(a => setChannel(a.otp_channel)).catch(() => setError(t.error))
  }, [token, t.error])

  async function send() {
    if (!token) return
    setBusy(true); setError(null)
    try { setSent(await api.changeCode(token, phone)) } catch (e) {
      const known: Record<string, string> = { NOT_YOUR_NUMBER: t.acct.errNotYours, TOO_MANY_CODES: t.acct.errTooMany, SMS_FAILED: t.acct.errSms }
      setError(e instanceof ApiError ? (known[e.code] ?? t.error) : t.error)
    } finally { setBusy(false) }
  }

  async function save() {
    setBusy(true); setError(null)
    try { await onConfirm(channel === 'none' ? { pin: secret } : { request_id: sent?.request_id, code: secret }) } catch (e) {
      setError(e instanceof ApiError && e.code === 'BAD_CODE' ? t.acct.errProof : t.error); setSecret('')
    } finally { setBusy(false) }
  }

  const status = (s: string | null) => (s ? t.status[s] ?? s : '-')
  return (
    <main className="screen">
      <div className="card">
        <h2>{t.acct.changeTitle}</h2>
        <p>{t.acct.changeWarn}</p>
        {changes.length === 0 ? <p className="muted">{t.acct.changeNone}</p> : (
          <ul className="changes">
            {changes.map(c => <li key={c.title}>{c.title}: {status(c.before)} &rarr; <strong>{status(c.after)}</strong></li>)}
          </ul>
        )}
        <p>{t.acct.changeAfter}</p>
      </div>
      {channel === 'none' && (
        <label className="field">{t.acct.byPin}
          <input className="pin" type="password" inputMode="numeric" maxLength={4} placeholder={t.eg.pin} value={secret} onChange={e => setSecret(e.target.value.replace(/\D/g, ''))} />
        </label>
      )}
      {channel === 'sms' && (
        <>
          <label className="field">{t.acct.byCode}
            <input inputMode="numeric" autoComplete="tel" maxLength={10} placeholder={t.eg.phone} value={phone} disabled={!!sent} onChange={e => setPhone(e.target.value.replace(/\D/g, ''))} />
          </label>
          {!sent && <button className="secondary" disabled={!/^[6-9]\d{9}$/.test(phone) || busy} onClick={send}>{t.acct.sendCode}</button>}
          {sent && (
            <label className="field">{t.acct.code}
              <input inputMode="numeric" autoComplete="one-time-code" maxLength={8} placeholder={t.eg.code} value={secret} onChange={e => setSecret(e.target.value.replace(/\D/g, ''))} />
            </label>
          )}
        </>
      )}
      {error && <p className="error">{error}</p>}
      <button className="primary" disabled={busy || (channel === 'none' ? secret.length !== 4 : !sent || secret.length < 4)} onClick={save}>{t.acct.confirmChange}</button>
      <button className="link" onClick={onCancel}>{t.back}</button>
    </main>
  )
}
