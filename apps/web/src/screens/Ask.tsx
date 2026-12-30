// Ask works like a chat: her question, then one reply, then the next question below it.
// A reply can hold several parts (checked rule, official document, AI advice), each with
// its own label, but it is one answer to one question.
import { Fragment, useEffect, useRef, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { api, type AskOut, type Lang } from '../lib/api'
import { LANG_LABEL, useT } from '../lib/i18n'
import { useSession } from '../lib/session'
import { SpeakButton } from '../components/SpeakButton'
import { TrustStamp } from '../components/CitationCard'
import { Icon } from '../components/Icon'
import { VoiceInput } from '../components/VoiceInput'
import { TONE } from './Rules'

type Turn = { q: string; out: AskOut | null; error?: boolean }

// What the speaker button reads: the plain answer, not sources or labels.
function spoken(out: AskOut): string {
  const main = out.kind === 'start'
    ? [out.intro, ...(out.items ?? []).map(i => `${i.title}. ${i.summary}`)]
    : [...out.for_you.map(f => f.reason), out.for_you.length ? null : out.answer,
       out.from_document?.answer, out.partial_note, ...(out.partial ?? []).map(p => p.summary)]
  const parts = [...main, ...(out.advice ?? [])]
  if (!parts.some(Boolean)) parts.push(out.message)
  return parts.filter(Boolean).join(' ')
}

export function Ask() {
  const { token, lang, setLang } = useSession()
  const t = useT()
  const [turns, setTurns] = useState<Turn[]>([])
  const [starters, setStarters] = useState<string[]>([])
  const end = useRef<HTMLDivElement | null>(null)
  const busy = turns.length > 0 && turns[turns.length - 1].out === null && !turns[turns.length - 1].error

  // A first-time founder often does not know what to ask, so the screen offers questions first.
  useEffect(() => {
    if (token) api.starters(token, lang).then(setStarters).catch(() => setStarters([]))
  }, [token, lang])

  // Keep the newest question or answer in view, as a chat does.
  useEffect(() => { end.current?.scrollIntoView({ behavior: 'smooth', block: 'end' }) }, [turns])

  // The last few questions and what she was shown, so a follow-up makes sense.
  function history(upTo: number) {
    return turns.slice(0, upTo).filter(x => x.out).slice(-3)
      .map(x => ({ q: x.q, a: spoken(x.out as AskOut).slice(0, 1500) }))
  }

  async function onText(text: string) {
    if (!token || busy) return
    const n = turns.length
    setTurns(ts => [...ts, { q: text, out: null }])
    try {
      const a = await api.ask(token, text, lang, history(n))
      setTurns(ts => ts.map((x, i) => i === n ? { ...x, out: a } : x))
    } catch {
      setTurns(ts => ts.map((x, i) => i === n ? { ...x, error: true } : x))
    }
  }

  // The same answer in another language. The app switches to that language, and the
  // answer comes back with the same rules (the picks are reused, the model is not asked
  // again); advice she already read is translated.
  async function readIn(i: number, l: Lang) {
    const turn = turns[i]
    if (!token || !turn.out) return
    setLang(l)
    setTurns(ts => ts.map((x, k) => k === i ? { ...x, out: null, error: false } : x))
    try {
      const a = await api.ask(token, turn.q, l, history(i), turn.out.replay)
      setTurns(ts => ts.map((x, k) => k === i ? { ...x, out: a } : x))
    } catch {
      setTurns(ts => ts.map((x, k) => k === i ? { ...x, out: turn.out } : x))
    }
  }

  // Another screen can open Ask with her question already asked (for example "I don't
  // know what to make yet" on the first screen).
  const [params] = useSearchParams()
  const asked = useRef(false)
  useEffect(() => {
    const pre = params.get('q')
    if (pre && token && !asked.current) { asked.current = true; onText(pre) }
  }, [params, token])

  const last = turns[turns.length - 1]
  return (
    <main className="screen">
      <header className="band"><h2>{t.ask}</h2><p>{t.askSub}</p></header>
      {turns.length === 0 && starters.length > 0 && <Chips label={t.tryAsking} items={starters} onPick={onText} />}
      <div className="chat">
        {turns.map((turn, i) => (
          <Fragment key={i}>
            <p className="bubble me">{turn.q}</p>
            {turn.out ? (
              <Reply out={turn.out} lang={lang} latest={i === turns.length - 1} onReadIn={l => readIn(i, l)} onRetry={() => onText(turn.q)} />
            ) : turn.error ? (
              <p className="error">{t.error}</p>
            ) : (
              <p className="bubble thinking" aria-live="polite">{t.thinking}</p>
            )}
          </Fragment>
        ))}
      </div>
      {last?.out && !!last.out.suggestions?.length && <Chips label={t.askNext} items={last.out.suggestions} onPick={onText} />}
      <VoiceInput onText={onText} busy={busy} placeholder={turns.length ? t.askMore : t.askPlaceholder} />
      <p className="muted">{t.typeHint}</p>
      <p className="disclaimer">{t.disclaimer}</p>
      <div ref={end} />
    </main>
  )
}

function Reply({ out, lang, latest, onReadIn, onRetry }: { out: AskOut; lang: Lang; latest: boolean; onReadIn: (l: Lang) => void; onRetry: () => void }) {
  const t = useT()
  const said = spoken(out)
  const nothing = !out.answered && !out.partial?.length && !out.advice?.length && !out.from_document
  return (
    <article className="card reply">
      <div className="reply-head">
        <span className="muted">{t.appName}</span>
        {said && <SpeakButton text={said} small />}
      </div>

      {out.kind === 'start' && (
        <section className="part">
          <p className="big">{out.intro}</p>
          {out.items?.map(i => {
            const f = out.for_you.find(x => x.record_key === i.citation.record_key)
            return (
              <div key={i.citation.record_id} className="start-item">
                <h3>{i.title}</h3>
                {f && <p><span className={`badge ${TONE[f.status] ?? 'grey'}`}>{t.forYou}: {t.status[f.status as keyof typeof t.status] ?? f.status}</span> {f.reason}</p>}
                <p>{i.summary}</p>
                <TrustStamp c={i.citation} />
              </div>
            )
          })}
          {out.note && <p className="note">{out.note}</p>}
          {!!out.ask_back?.length && (
            <div className="ask-back">
              <h3>{t.tellMe}</h3>
              <ul>{out.ask_back.map(a => <li key={a}>{a}</li>)}</ul>
              <Link className="secondary" to="/profile">{t.answerInProfile}</Link>
            </div>
          )}
          <h3>{t.nextSteps}</h3>
          <ol className="steps">{out.steps?.map(st => <li key={st}>{st}</li>)}</ol>
        </section>
      )}

      {out.answered && out.kind !== 'start' && out.answer && (
        // Her verdict first when we have her profile, the full rule and its source underneath.
        <section className="part">
          {out.for_you.length > 0 ? (
            <>
              {out.for_you.map(f => (
                <div key={f.record_key} className="for-you">
                  <span className={`badge ${TONE[f.status] ?? 'grey'}`}>{t.forYou}: {t.status[f.status as keyof typeof t.status] ?? f.status}</span>
                  <p className="big">{f.reason}</p>
                </div>
              ))}
              <details className="full-rule">
                <summary>{t.fullRule}</summary>
                <p>{out.answer}</p>
                {out.citations.map(c => <TrustStamp key={c.record_id} c={c} />)}
              </details>
            </>
          ) : (
            <>
              <p className="big">{out.answer}</p>
              {out.citations.map(c => <TrustStamp key={c.record_id} c={c} />)}
            </>
          )}
        </section>
      )}

      {out.from_document && (
        <section className="part from-doc">
          <span className="badge amber">{t.docLabel}</span>
          <p className="big">{out.from_document.answer}</p>
          <blockquote>{out.from_document.quote}</blockquote>
          <p className="muted">
            {out.from_document.title}, {out.from_document.issuer}{out.from_document.page ? `, ${t.page} ${out.from_document.page}` : ''}.{' '}
            <a href={out.from_document.source_url} target="_blank" rel="noopener noreferrer">{t.source} <Icon name="external" size={14} /></a>
          </p>
          <p className="muted">{t.docNote}</p>
        </section>
      )}

      {!!out.partial?.length && (
        <section className="part">
          <p className="big">{out.partial_note}</p>
          {out.partial.map(p => (
            <div key={p.citation.record_id} className="start-item">
              <h3>{p.title}</h3><p>{p.summary}</p><TrustStamp c={p.citation} />
            </div>
          ))}
        </section>
      )}

      {!!out.advice?.length && (
        <section className="part advice">
          <span className="badge grey">{t.adviceLabel}</span>
          <ul>{out.advice.map(a => <li key={a}>{a}</li>)}</ul>
          <p className="muted">{t.adviceNote}</p>
        </section>
      )}

      {nothing && (
        <section className="part"><p className="big">{out.message}</p>
          {out.busy && latest && <button className="secondary" onClick={onRetry}>{t.shop.retry}</button>}</section>
      )}

      {/* Who to ask, when the answer is not complete. */}
      {(nothing || out.from_document || !!out.partial?.length) && out.handoff.length > 0 && (
        <section className="part">
          <h3>{t.noAnswer}</h3>
          {out.handoff.map(h => (
            <div key={h.source_url} className="handoff">
              <strong>{h.title}</strong><p>{h.summary}</p>
              <a href={h.source_url} target="_blank" rel="noopener noreferrer">{t.source} <Icon name="external" size={14} /></a>
            </div>
          ))}
        </section>
      )}

      {latest && (
        <div className="read-in">
          <span className="muted">{t.readIn}</span>
          {(Object.keys(LANG_LABEL) as Lang[]).filter(l => l !== lang).map(l => (
            <button key={l} type="button" className="chip" onClick={() => onReadIn(l)}>{LANG_LABEL[l]}</button>
          ))}
        </div>
      )}
    </article>
  )
}

function Chips({ label, items, onPick }: { label: string; items: string[]; onPick: (q: string) => void }) {
  return (
    <div className="chips">
      <p className="chips-label">{label}</p>
      {items.map(q => <button key={q} type="button" className="chip" onClick={() => onPick(q)}>{q}</button>)}
    </div>
  )
}
