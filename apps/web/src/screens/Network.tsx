// Didi Network: official help (from the Rule Ledger) and women she can learn from.
// Every person shown today is an example profile and is labelled so on her card.
import { useEffect, useState } from 'react'
import { api, ApiError, type NetworkPerson, type Network as Dir } from '../lib/api'
import { useT } from '../lib/i18n'
import { useSession } from '../lib/session'
import { TrustStamp } from '../components/CitationCard'
import { Icon } from '../components/Icon'

const ASKS = ['pricing', 'fssai', 'first_customers', 'packaging', 'loans'] as const

function Person({ p }: { p: NetworkPerson }) {
  const { token, lang } = useSession()
  const t = useT()
  const [open, setOpen] = useState(false)
  const [intro, setIntro] = useState<{ text: string; can_send: boolean } | null>(null)
  const [error, setError] = useState('')

  async function draft(ask: string) {
    setError('')
    try { setIntro(await api.intro(token!, p.id, ask, lang)) }
    catch (e) { setError(e instanceof ApiError && e.status === 409 ? t.docs.needProfile : t.error) }
  }

  return (
    <section className="card person">
      <div className="card-head">
        <h3>{p.name}</h3>
        {p.is_demo && <span className="badge amber">{t.net.example}</span>}
      </div>
      <p className="muted">{t.net.kind[p.kind]}{p.district ? ` · ${p.district}` : ''}</p>
      <p>{p.bio}</p>
      {p.match.length > 0 && <p className="muted">{p.match.map(m => t.net.match[m]).join(' · ')}</p>}
      {!open ? (
        <button className="secondary" onClick={() => setOpen(true)}>{t.net.askHelp}</button>
      ) : (
        <>
          <p>{t.net.what}</p>
          <div className="chips">
            {ASKS.filter(a => p.helps_with.includes(a)).map(a => <button key={a} className="chip" onClick={() => draft(a)}>{t.net.asks[a]}</button>)}
          </div>
        </>
      )}
      {intro && (
        <div className="intro">
          <p className="bubble">{intro.text}</p>
          {intro.can_send
            ? <a className="primary" href={`https://wa.me/?text=${encodeURIComponent(intro.text)}`} target="_blank" rel="noopener noreferrer">{t.net.send}</a>
            : <p className="note"><Icon name="lock" size={16} /> {t.net.exampleNote}</p>}
        </div>
      )}
      {error && <p className="error" role="alert">{error}</p>}
    </section>
  )
}

export function Network() {
  const { token, lang } = useSession()
  const t = useT()
  const [dir, setDir] = useState<Dir | null>(null)
  const [error, setError] = useState(false)
  useEffect(() => { if (token) api.network(token, lang).then(setDir).catch(() => setError(true)) }, [token, lang])

  return (
    <main className="screen">
      <header className="band"><h2>{t.network}</h2><p>{t.networkSub}</p></header>
      {error && <p className="error">{t.error}</p>}
      {dir && (
        <>
          <h3>{t.net.offices}</h3>
          {dir.offices.map(o => (
            <section key={o.source_url} className="card">
              <strong>{o.title}</strong>
              <p>{o.summary}</p>
              <TrustStamp c={o.citation} />
            </section>
          ))}
          <h3>{t.net.people}</h3>
          <p className="note">{t.net.demoBanner}</p>
          {dir.people.map(p => <Person key={p.id} p={p} />)}
        </>
      )}
    </main>
  )
}
