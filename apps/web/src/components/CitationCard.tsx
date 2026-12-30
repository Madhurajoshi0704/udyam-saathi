import type { Citation } from '../lib/api'
import { useT } from '../lib/i18n'
import { Icon } from './Icon'

export function TrustStamp({ c }: { c: Citation }) {
  const t = useT()
  return (
    <div className={`stamp ${c.trust_stamp.verified ? 'stamp-ok' : 'stamp-draft'}`}>
      <Icon name={c.trust_stamp.verified ? 'check' : 'clock'} size={18} />
      <span>{c.trust_stamp.text}</span>
      <a href={c.source_url} target="_blank" rel="noopener noreferrer">{t.source} <Icon name="external" size={14} /></a>
    </div>
  )
}
