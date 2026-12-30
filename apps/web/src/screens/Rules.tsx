// Step 6 + 8: the deterministic checklist and scheme matches, each with a trust stamp.
import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { api, type ChecklistItem } from '../lib/api'
import { useT } from '../lib/i18n'
import { useSession } from '../lib/session'
import { SpeakButton } from '../components/SpeakButton'
import { TrustStamp } from '../components/CitationCard'
import { Skeleton } from '../components/Skeleton'

export const TONE: Record<string, string> = {
  required: 'red', optional: 'blue', not_needed: 'green', unknown: 'grey',
  possible: 'blue', not_needed_yet: 'green', not_yet: 'amber', not_suitable: 'grey',
}

function Item({ i }: { i: ChecklistItem }) {
  const t = useT()
  const label = t.status[i.status] ?? i.status
  const spoken = `${i.citation.title}. ${label}. ${i.reason ?? ''}`
  return (
    <li className="card">
      <div className="card-head">
        <h3>{i.citation.title}</h3>
        <SpeakButton text={spoken} small />
      </div>
      <span className={`badge ${TONE[i.status]}`}>{label}</span>
      {i.reason && <p>{i.reason}</p>}
      {i.missing_fields.length > 0 && i.missing_fields.every(f => /turnover|monthly/.test(f)) ? (
        // Yearly sales are never asked: they come from her price and pieces a month in Numbers.
        <p className="muted">{t.fromNumbers} <Link to="/numbers">{t.openNumbers}</Link></p>
      ) : i.missing_fields.length > 0 && (
        <p className="muted">
          {t.missing} {i.missing_fields.map(f => t.fields[f] ?? f).join(', ')} ·{' '}
          <Link to={i.missing_fields.some(f => /cash|loan|turnover|monthly/.test(f)) ? '/numbers' : '/profile'}>{t.edit}</Link>
        </p>
      )}
      <TrustStamp c={i.citation} />
    </li>
  )
}

export function Rules() {
  const { token, lang } = useSession()
  const t = useT()
  const [items, setItems] = useState<ChecklistItem[] | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    if (!token) return
    api.checklist(token, lang).then(r => setItems(r.checklist)).catch(() => setError(t.error))
  }, [token, lang, t.error])

  if (error) return <main className="screen"><p className="error">{error}</p></main>
  if (!items) return <main className="screen"><Skeleton /></main>
  // What she must do first, in the order she does it: get registered before the card that
  // says to display the certificate. Schemes wait behind one tap until she looks at loans.
  const STATUS_ORDER: Record<string, number> = { required: 0, unknown: 1, not_yet: 2, optional: 3 }
  const step = (k: string) => (/turnover_threshold|registration\.procedure|goods_threshold|services_threshold/.test(k) ? 0
    : /how_to_apply/.test(k) ? 1 : /display|validity/.test(k) ? 3 : 2)
  const rules = items.filter(i => i.kind !== 'scheme')
    .sort((a, b) => (STATUS_ORDER[a.status] ?? 4) - (STATUS_ORDER[b.status] ?? 4) || step(a.record_key) - step(b.record_key))
  const schemes = items.filter(i => i.kind === 'scheme')
  return (
    <main className="screen">
      <header className="band"><h2>{t.checklist}</h2><p>{t.rulesSub}</p></header>
      <ul className="list">{rules.map(i => <Item key={i.record_key} i={i} />)}</ul>
      {schemes.length > 0 && (
        <details className="more">
          <summary>{t.schemesFold} ({schemes.length})</summary>
          <ul className="list">{schemes.map(i => <Item key={i.record_key} i={i} />)}</ul>
        </details>
      )}
      <p className="disclaimer">{t.disclaimer}</p>
    </main>
  )
}
