// Launch Plan and Family Brief. The PDF is built on the server from her saved numbers;
// on a phone that can share files it opens the share sheet (WhatsApp), otherwise it downloads.
import { useState } from 'react'
import { api, ApiError } from '../lib/api'
import { useT } from '../lib/i18n'
import { useSession } from '../lib/session'
import { Icon } from './Icon'

type Kind = 'launch_plan' | 'family_brief'
const FILE: Record<Kind, string> = { launch_plan: 'UdyamSaathi-Launch-Plan.pdf', family_brief: 'UdyamSaathi-Family-Brief.pdf' }

export function Documents() {
  const { token, lang } = useSession()
  const t = useT()
  const [busy, setBusy] = useState<Kind | null>(null)
  const [error, setError] = useState('')

  async function get(kind: Kind) {
    setBusy(kind); setError('')
    try {
      const blob = await api.document(token!, kind, lang)
      const file = new File([blob], FILE[kind], { type: 'application/pdf' })
      if (navigator.canShare?.({ files: [file] })) {
        try { await navigator.share({ files: [file], title: file.name }) } catch { /* she closed the share sheet */ }
      } else {
        const url = URL.createObjectURL(blob)
        const a = Object.assign(document.createElement('a'), { href: url, download: file.name })
        document.body.appendChild(a); a.click(); a.remove()
        setTimeout(() => URL.revokeObjectURL(url), 10_000)
      }
    } catch (e) {
      setError(e instanceof ApiError && e.status === 409 ? t.docs.needProfile : t.error)
    } finally {
      setBusy(null)
    }
  }

  return (
    <section className="card">
      <h3>{t.docs.title}</h3>
      <p className="muted">{t.docs.hint}</p>
      <div className="row-buttons">
        <button className="secondary" disabled={busy !== null} onClick={() => get('launch_plan')}>
          <Icon name="list" size={20} /> {busy === 'launch_plan' ? t.docs.making : t.docs.launch}
        </button>
        <button className="secondary" disabled={busy !== null} onClick={() => get('family_brief')}>
          <Icon name="people" size={20} /> {busy === 'family_brief' ? t.docs.making : t.docs.family}
        </button>
      </div>
      {error && <p className="error" role="alert">{error}</p>}
    </section>
  )
}
