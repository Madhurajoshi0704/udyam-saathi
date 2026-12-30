// Step 1 of the journey: log in or sign up with phone + PIN. The language switch sits in
// the corner (there is no separate choose-language screen).
// Sign up shows the consent text first; Forgot PIN resets it with a one-time code.
// All of it sits in one frame (Gate): the welcome on the left on a laptop, above on a phone.
import { useRef, useState, type ReactNode } from 'react'
import { useNavigate } from 'react-router-dom'
import { api, ApiError, type Lang, type OtpOut } from '../lib/api'
import { LANG_LABEL, STRINGS, useT } from '../lib/i18n'
import { useSession } from '../lib/session'
import { SpeakButton, speakWithBrowser } from '../components/SpeakButton'

const PHONE = /^[6-9]\d{9}$/

export function Start() {
  const { lang, setToken, phone: savedPhone, setPhone } = useSession()
  const t = useT()
  const nav = useNavigate()
  const [step, setStep] = useState<'consent' | 'auth' | 'forgot'>('auth')
  const [mode, setMode] = useState<'new' | 'existing'>(savedPhone ? 'existing' : 'new')
  const [phone, setPhoneInput] = useState(savedPhone ?? '')
  const [pin, setPin] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)

  function switchMode(m: 'new' | 'existing') { setMode(m); setError(null); setPin('') }

  async function submit() {
    if (mode === 'new' && step === 'auth') { setStep('consent'); return }
    setBusy(true); setError(null)
    try {
      const r = mode === 'new' ? await api.register(phone, pin, lang) : await api.unlock(phone, pin)
      setPhone(phone); setToken(r.token)
      nav('/')
    } catch (e) {
      // Server messages are English; she sees the same thing in her own language.
      const known: Record<string, string> = { BAD_CREDENTIALS: t.errPin, LOCKED: t.errLocked, PHONE_EXISTS: t.errExists }
      setError(e instanceof ApiError ? (known[e.code] ?? t.error) : t.error)
      setPin(''); setStep('auth')
    } finally { setBusy(false) }
  }

  if (step === 'consent') {
    return (
      <Gate>
        <div className="gate-head"><h2 className="gate-title">{t.consentTitle}</h2><SpeakButton text={t.consentBody} small /></div>
        <p className="gate-consent">{t.consentBody}</p>
        {error && <p className="gate-error">{error}</p>}
        <button className="gate-btn" disabled={busy} onClick={submit}>{t.agree}</button>
        <button className="gate-link" onClick={() => setStep('auth')}>{t.back}</button>
      </Gate>
    )
  }

  if (step === 'forgot') {
    return (
      <Gate>
        <ForgotPin phone={phone} onDone={tok => { setPhone(phone); setToken(tok); nav('/') }} onBack={() => setStep('auth')} />
      </Gate>
    )
  }

  const valid = PHONE.test(phone) && /^\d{4}$/.test(pin)
  return (
    <Gate>
      <h2 className="gate-welcome">{mode === 'new' ? t.gate.newTitle : t.gate.back}</h2>
      <p>{mode === 'new' ? t.gate.newSub : t.gate.backSub}</p>
      <div className="gate-tabs" role="tablist">
        <button role="tab" aria-selected={mode === 'existing'} className={mode === 'existing' ? 'on' : ''} onClick={() => switchMode('existing')}>{t.acct.logIn}</button>
        <button role="tab" aria-selected={mode === 'new'} className={mode === 'new' ? 'on' : ''} onClick={() => switchMode('new')}>{t.acct.signUp}</button>
      </div>
      <PhoneField value={phone} onChange={setPhoneInput} />
      <PinBoxes label={mode === 'new' ? t.pin : t.pinEnter} value={pin} onChange={setPin} onDone={() => valid && !busy && submit()} />
      {mode === 'new' && <p className="gate-muted">{t.pinNote}</p>}
      {error && <p className="gate-error">{error}</p>}
      <button className="gate-btn" disabled={!valid || busy} onClick={submit}>{mode === 'new' ? t.gate.next : t.acct.logIn}</button>
      <div className="gate-links">
        {mode === 'existing'
          ? <button className="gate-link" onClick={() => { setError(null); setStep('forgot') }}>{t.acct.forgotPin}</button>
          : <span />}
        <button className="gate-link" onClick={() => switchMode(mode === 'new' ? 'existing' : 'new')}>{mode === 'new' ? t.haveAccount : t.newAccount}</button>
      </div>
    </Gate>
  )
}

// The frame: rangoli line pattern, the app's name, the welcome, and the card.
function Gate({ children }: { children: ReactNode }) {
  const { lang, setLang } = useSession()
  const t = useT()
  return (
    <div className="gate">
      <svg className="gate-pattern" aria-hidden="true" width="100%" height="100%">
        <defs>
          <pattern id="gate-r" width="120" height="120" patternUnits="userSpaceOnUse">
            <g transform="translate(60 60)" fill="none" stroke="#f5b323" strokeWidth="1.2">
              <circle r="6" /><circle r="22" />
              {[0, 45, 90, 135, 180, 225, 270, 315].map(a => (
                <path key={a} d="M0-22 C10-34 10-46 0-54 C-10-46 -10-34 0-22Z" transform={`rotate(${a})`} />
              ))}
            </g>
          </pattern>
        </defs>
        <rect width="100%" height="100%" fill="url(#gate-r)" />
      </svg>
      <div className="gate-wrap">
        <header className="gate-top">
          <div className="gate-logo">Udyam<span>Saathi</span></div>
          {/* Three plain buttons, each in its own script, so she can find hers without reading English. */}
          <div className="gate-langs-mini" role="group" aria-label={t.language}>
            {(['mr', 'hi', 'en'] as Lang[]).map(l => (
              <button key={l} className={l === lang ? 'on' : ''} aria-pressed={l === lang} onClick={() => { setLang(l); speakWithBrowser(STRINGS[l].chooseLang, l) }}>{LANG_LABEL[l]}</button>
            ))}
          </div>
        </header>
        <section className="gate-hero">
          <p className="gate-hello">{t.gate.hello}</p>
          <h1>{t.gate.title} <em>{t.gate.titleEm}</em></h1>
          <p className="gate-lede">{t.gate.lede}</p>
          <div className="gate-chips">
            {[t.promise.rules, t.promise.numbers, t.promise.orders, t.promise.help].map(c => <span key={c}>{c}</span>)}
          </div>
        </section>
        <section className="gate-card">
          {children}
          <p className="gate-safe">{t.gate.safe}</p>
          <p className="gate-safe credits">{t.credits}</p>
        </section>
      </div>
    </div>
  )
}

function PhoneField({ value, onChange, disabled }: { value: string; onChange: (v: string) => void; disabled?: boolean }) {
  const t = useT()
  return (
    <label className="gate-field">
      <span>{t.phone}</span>
      <div className="gate-phone">
        <b>+91</b>
        <input inputMode="numeric" autoComplete="tel-national" maxLength={10} placeholder={t.eg.phone} value={value} disabled={disabled}
          onChange={e => onChange(e.target.value.replace(/\D/g, ''))} />
      </div>
    </label>
  )
}

// Four boxes over one real input, so the phone's number pad, paste and screen readers all
// work as with a normal field. The digits are shown as dots.
function PinBoxes({ label, value, onChange, onDone }: { label: string; value: string; onChange: (v: string) => void; onDone?: () => void }) {
  const ref = useRef<HTMLInputElement>(null)
  const [focused, setFocused] = useState(false)
  return (
    <label className="gate-field">
      <span>{label}</span>
      <div className="gate-pins" onClick={() => ref.current?.focus()}>
        <input ref={ref} className="gate-pin-input" type="password" inputMode="numeric" autoComplete="off" maxLength={4} value={value} aria-label={label}
          onFocus={() => setFocused(true)} onBlur={() => setFocused(false)}
          onKeyDown={e => e.key === 'Enter' && onDone?.()}
          onChange={e => onChange(e.target.value.replace(/\D/g, '').slice(0, 4))} />
        {[0, 1, 2, 3].map(i => (
          <div key={i} className={focused && i === Math.min(value.length, 3) ? 'f' : ''} aria-hidden="true">{i < value.length ? '\u2022' : ''}</div>
        ))}
      </div>
    </label>
  )
}

// Forgot PIN: a code by SMS, then a new PIN. The server answers the same way for any number,
// so this screen never tells anyone whether a number uses the app.
function ForgotPin({ phone: start, onDone, onBack }: { phone: string; onDone: (token: string) => void; onBack: () => void }) {
  const t = useT()
  const [phone, setPhone] = useState(start)
  const [sent, setSent] = useState<OtpOut | null>(null)
  const [code, setCode] = useState('')
  const [pin, setPin] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)

  async function send() {
    setBusy(true); setError(null)
    try { setSent(await api.forgotCode(phone)) } catch (e) {
      setError(e instanceof ApiError ? ({ TOO_MANY_CODES: t.acct.errTooMany, SMS_FAILED: t.acct.errSms } as Record<string, string>)[e.code] ?? t.error : t.error)
    } finally { setBusy(false) }
  }

  async function reset() {
    if (!sent) return
    setBusy(true); setError(null)
    try { onDone((await api.resetPin(sent.request_id, code, pin)).token) } catch (e) {
      setError(e instanceof ApiError ? ({ BAD_CODE: t.acct.errCode, SMS_FAILED: t.acct.errSms } as Record<string, string>)[e.code] ?? t.error : t.error); setCode('')
    } finally { setBusy(false) }
  }

  return (
    <>
      <h2 className="gate-title">{t.acct.forgotPin}</h2>
      <PhoneField value={phone} onChange={setPhone} disabled={!!sent} />
      {!sent && <button className="gate-btn" disabled={!PHONE.test(phone) || busy} onClick={send}>{t.acct.sendCode}</button>}
      {sent?.channel === 'none' && <p className="gate-note">{t.acct.noSms}</p>}
      {sent && sent.channel !== 'none' && (
        <>
          <p className="gate-muted">{t.acct.sentIfRegistered}</p>
          <label className="gate-field"><span>{t.acct.code}</span>
            <input className="gate-input" inputMode="numeric" autoComplete="one-time-code" maxLength={8} placeholder={t.eg.code} value={code}
              onChange={e => setCode(e.target.value.replace(/\D/g, ''))} />
          </label>
          <PinBoxes label={t.acct.newPin} value={pin} onChange={setPin} />
          <button className="gate-btn" disabled={code.length < 4 || pin.length !== 4 || busy} onClick={reset}>{t.acct.setPin}</button>
        </>
      )}
      {error && <p className="gate-error">{error}</p>}
      <button className="gate-link" onClick={onBack}>{t.back}</button>
    </>
  )
}
