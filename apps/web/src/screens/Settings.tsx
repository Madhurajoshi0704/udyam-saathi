// Step 16: lock, change language, delete everything (PIN re-checked by the server).
import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { api, ApiError, type BusinessProfile, type Lang } from '../lib/api'
import { districtName } from '../lib/districts'
import { LANG_LABEL, useT } from '../lib/i18n'
import { useSession } from '../lib/session'
import { Icon } from '../components/Icon'

export function Settings() {
  const { token, lang, setLang, lock, setPhone, setToken } = useSession()
  const t = useT()
  const [confirming, setConfirming] = useState(false)
  const [pin, setPin] = useState('')
  const [pin2, setPin2] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [business, setBusiness] = useState<BusinessProfile | null>(null)

  useEffect(() => {
    if (token) api.me(token, lang).then(m => setBusiness(m?.confirmed ? m.profile : null)).catch(() => setBusiness(null))
  }, [token, lang])

  async function del() {
    if (!token) return
    if (pin !== pin2) { setError(t.del.mismatch); setPin2(''); return }
    try { await api.deleteMe(token, pin); setPhone(null); setToken(null) } catch (e) {
      setError(e instanceof ApiError && e.status === 401 ? t.del.wrong : t.error); setPin(''); setPin2('')
    }
  }

  return (
    <main className="screen">
      <header className="band"><h2>{t.settings}</h2></header>
      <div className="stack">
        {(['mr', 'hi', 'en'] as Lang[]).map(l => (
          <button key={l} className={`lang-btn ${l === lang ? 'active' : ''}`} onClick={() => setLang(l)}>{LANG_LABEL[l]}</button>
        ))}
      </div>
      {business && (
        <div className="card">
          <h3>{t.acct.yourBusiness}</h3>
          <p>{business.product_summary}{business.sector ? ` (${t.sectors[business.sector] ?? business.sector})` : ''}</p>
          <p>{business.district ? districtName(business.district, lang) : ''}</p>
          <Link className="secondary button-link" to="/profile">{t.acct.edit}</Link>
        </div>
      )}
      <button className="secondary" onClick={lock}><Icon name="lock" /> {t.lockNow}</button>
      {!confirming ? (
        <button className="danger" onClick={() => setConfirming(true)}>{t.deleteAll}</button>
      ) : (
        <div className="card danger-card" role="alertdialog" aria-labelledby="del-title">
          <h3 id="del-title"><Icon name="alert" /> {t.del.title}</h3>
          <p>{t.del.what}</p>
          <label className="field">{t.del.pin}
            <input className="pin" type="password" inputMode="numeric" maxLength={4} placeholder={t.eg.pin} value={pin} onChange={e => { setPin(e.target.value.replace(/\D/g, '')); setError(null) }} />
          </label>
          <label className="field">{t.del.again}
            <input className="pin" type="password" inputMode="numeric" maxLength={4} placeholder={t.eg.pin} value={pin2} onChange={e => { setPin2(e.target.value.replace(/\D/g, '')); setError(null) }} />
          </label>
          {error && <p className="error">{error}</p>}
          <button className="danger solid" disabled={pin.length !== 4 || pin2.length !== 4} onClick={del}>{t.deleteAll}</button>
          <button className="secondary" onClick={() => { setConfirming(false); setPin(''); setPin2(''); setError(null) }}>{t.del.cancel}</button>
        </div>
      )}
      <p className="muted credits">{t.credits}</p>
    </main>
  )
}
