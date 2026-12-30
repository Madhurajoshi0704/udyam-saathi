// Loan interview practice: the officer asks, she answers by voice or text, and each answer
// gets simple feedback. Always marked as practice. The conversation lives only on this
// screen; leaving it forgets everything she said.
import { useCallback, useEffect, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import { api, type InterviewAnswer, type InterviewStart, type InterviewSummary } from '../lib/api'
import { fill, useT } from '../lib/i18n'
import { useInterviewText } from '../lib/interviewText'
import { useSession } from '../lib/session'
import { TrustStamp } from '../components/CitationCard'
import { Icon } from '../components/Icon'
import { SpeakButton, speakWithBrowser } from '../components/SpeakButton'
import { VoiceInput } from '../components/VoiceInput'
import { Skeleton } from '../components/Skeleton'

interface Line { text: string; id: string | null }   // id: a fixed line whose audio is kept on the server
interface Turn { asked: string; said: string }
interface Result { question_id: string; covered: string[]; no_loan: boolean }

/** Plays the officer's lines, one at a time. */
function useOfficerVoice() {
  const { token, lang } = useSession()
  const audio = useRef<HTMLAudioElement | null>(null)
  const latest = useRef(0)
  const stop = useCallback(() => {
    latest.current++
    audio.current?.pause()
    window.speechSynthesis?.cancel()
  }, [])
  useEffect(() => stop, [stop, lang])
  const play = useCallback(async (line: Line) => {
    stop()
    const mine = latest.current
    try {
      const r = token ? await (line.id ? api.interviewVoice(token, line.id, lang) : api.speak(token, line.text, lang)) : null
      if (mine !== latest.current) return   // she moved on or started talking while it loaded
      if (r?.audio_b64 && r.mime) {
        audio.current = new Audio(`data:${r.mime};base64,${r.audio_b64}`)
        await audio.current.play()
        return
      }
    } catch { /* use the phone's own voice */ }
    if (mine === latest.current) speakWithBrowser(line.text, lang)
  }, [token, lang, stop])
  return { play, stop }
}

export function Interview() {
  const { token, lang } = useSession()
  const t = useT()
  const s = useInterviewText()
  const { play, stop } = useOfficerVoice()
  const [info, setInfo] = useState<InterviewStart | null>(null)
  const [index, setIndex] = useState(-1)             // -1: the first page
  const [line, setLine] = useState<Line | null>(null)
  const [turns, setTurns] = useState<Turn[]>([])     // this question only: at most two
  const [reply, setReply] = useState<InterviewAnswer | null>(null)
  const [results, setResults] = useState<Result[]>([])
  const [followUps, setFollowUps] = useState(0)
  const [summary, setSummary] = useState<InterviewSummary | null>(null)
  const [aloud, setAloud] = useState(true)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const now = useRef<HTMLElement | null>(null)

  const reset = useCallback(() => {
    stop()
    setIndex(-1); setLine(null); setTurns([]); setReply(null); setResults([]); setFollowUps(0); setSummary(null); setError(null)
  }, [stop])

  // A language change starts the practice again, so one conversation never mixes languages.
  useEffect(() => {
    reset()
    if (token) api.interview(token, lang).then(setInfo).catch(() => setError(t.error))
  }, [token, lang, reset, t.error])

  // Keep the newest thing the officer said, or the feedback, in view on a small phone.
  useEffect(() => { if (index >= 0) now.current?.scrollIntoView({ behavior: 'smooth', block: 'start' }) }, [index, line, reply, summary])

  function say(l: Line) {
    setLine(l)
    if (aloud) play(l)
  }

  function ask(i: number) {
    if (!info) return
    const q = info.questions[i]
    setIndex(i); setTurns([]); setReply(null); setError(null)
    say({ text: q.text, id: `ask.${q.id}` })
  }

  async function onAnswer(text: string) {
    if (!token || !info || !line) return
    stop()
    const q = info.questions[index]
    const first = turns[0]
    setBusy(true); setError(null)
    try {
      const r = await api.interviewAnswer(token, {
        lang, question_id: q.id, answer: text.slice(0, 1500), follow_ups_used: followUps,
        ...(first ? { first_answer: first.said, follow_up: line.text } : {}),
      })
      setTurns([...turns, { asked: line.text, said: text }])
      if (r.follow_up) {
        setFollowUps(n => n + 1)
        say({ text: r.follow_up, id: r.follow_up_line })
      } else {
        setReply(r)
        setResults(rs => [...rs, { question_id: q.id, covered: r.covered, no_loan: r.no_loan }])
      }
    } catch { setError(t.error) } finally { setBusy(false) }
  }

  async function next(done = results) {
    if (!info || !token) return
    stop()
    // She said she wants no loan: there is no instalment to ask about.
    const following = info.questions[index + 1]
    if (following && !(following.id === 'repay' && done.some(r => r.no_loan))) { ask(index + 1); return }
    setBusy(true); setError(null)
    try { setSummary(await api.interviewSummary(token, lang, done)) } catch { setError(t.error) } finally { setBusy(false) }
  }

  function skip() {
    if (!info) return
    const done = [...results, { question_id: info.questions[index].id, covered: [], no_loan: false }]
    setResults(done)
    next(done)
  }

  const badge = <p className="practice-badge"><Icon name="alert" size={18} /> {s.badge}</p>

  if (!info) return <main className="screen"><header className="band"><h2>{s.title}</h2></header>{error ? <p className="error">{error}</p> : <Skeleton cards={2} />}</main>
  const total = info.questions.length

  if (summary) {
    const spoken = [fill(s.score, { a: summary.covered, b: summary.total }), summary.verdict_text, summary.goal_note,
      ...summary.stronger.map(x => x.text), s.bankDecides].filter(Boolean).join(' ')
    return (
      <main className="screen" ref={now}>
        <header className="band"><h2>{s.done}</h2></header>
        {badge}
        <div className="card">
          <div className="card-head"><p className="big">{fill(s.score, { a: summary.covered, b: summary.total })}</p><SpeakButton text={spoken} small /></div>
          <div className="meter"><span style={{ width: `${Math.round((summary.covered / summary.total) * 100)}%` }} /></div>
        </div>
        <div className="card">
          <h3>{s.need}</h3>
          <p className="big">{summary.verdict_text}</p>
          {summary.goal_note && <p className="big">{summary.goal_note}</p>}
          <p className="muted">{s.bankDecides}</p>
        </div>
        {summary.stronger.length > 0 && (
          <div className="card">
            <h3>{s.stronger}</h3>
            <ol className="steps">{summary.stronger.map(x => <li key={x.text}>{x.text} <Link to={x.to}>{s.open}</Link></li>)}</ol>
          </div>
        )}
        {summary.practise_again.length > 0 && (
          <div className="card">
            <h3>{s.again}</h3>
            <ul className="steps">{summary.practise_again.map(q => <li key={q}>{q}</li>)}</ul>
          </div>
        )}
        {summary.papers && (
          <div className="card">
            <h3>{s.papers}</h3>
            <strong>{summary.papers.title}</strong>
            <p>{summary.papers.summary}</p>
            <TrustStamp c={summary.papers.citation} />
          </div>
        )}
        <button type="button" className="primary" onClick={reset}>{s.restart}</button>
        <p className="disclaimer">{t.disclaimer}</p>
      </main>
    )
  }

  if (index < 0) {
    const uses = info.has_costing ? (info.orders ? s.uses.both : s.uses.costs) : info.orders ? s.uses.orders : s.uses.none
    const intro = [fill(s.intro, { n: total }), fill(uses, { n: info.orders }), s.promise]
    return (
      <main className="screen">
        <header className="band"><h2>{s.title}</h2></header>
        {badge}
        <div className="card">
          <div className="card-head"><p className="big">{intro[0]}</p><SpeakButton text={intro.join(' ')} small /></div>
          <p>{intro[1]}</p>
          <p className="muted">{intro[2]}</p>
          <label className="check"><input type="checkbox" checked={aloud} onChange={e => setAloud(e.target.checked)} /> {s.aloud}</label>
          <button type="button" className="primary" onClick={() => ask(0)}>{s.start}</button>
        </div>
        {error && <p className="error">{error}</p>}
      </main>
    )
  }

  return (
    <main className="screen">
      {badge}
      <p className="muted">{fill(s.question, { i: index + 1, n: total })}</p>
      <div className="meter"><span style={{ width: `${Math.round((index / total) * 100)}%` }} /></div>
      {turns.map(turn => (
        <div key={turn.asked} className="talk">
          <p className="officer-line"><strong>{s.officer}</strong>{turn.asked}</p>
          <p className="bubble you-line"><strong>{s.you}</strong>{turn.said}</p>
        </div>
      ))}
      {!reply && line && (
        <section className="card officer" ref={now}>
          <div className="card-head">
            <p className="big"><strong className="who">{s.officer}</strong>{line.text}</p>
            <button type="button" className="icon-btn" aria-label={s.hear} onClick={() => play(line)}><Icon name="speaker" /></button>
          </div>
        </section>
      )}
      {!reply && (
        // Starting to talk stops the officer's voice, so the microphone hears only her.
        <div onPointerDownCapture={stop}>
          <VoiceInput key={`${index}-${turns.length}`} onText={onAnswer} busy={busy} placeholder={s.answerHere} />
        </div>
      )}
      {busy && <p className="muted" role="status">{s.thinking}</p>}
      {error && <p className="error">{error}</p>}
      {!reply && <button type="button" className="link" onClick={skip} disabled={busy}>{s.skip}</button>}
      {reply && (
        <section className="card" ref={now}>
          <div className="card-head">
            <h3>{reply.good.length ? s.good : s.nothingYet}</h3>
            <SpeakButton text={[...reply.good, ...(reply.next_time.length ? [`${s.nextTime}.`, ...reply.next_time] : [])].join(' ') || s.nothingYet} small />
          </div>
          {reply.good.map(g => <p key={g} className="ok-line"><Icon name="check" size={20} /> {g}</p>)}
          {reply.next_time.length > 0 && <><h3>{s.nextTime}</h3><ul className="steps">{reply.next_time.map(n => <li key={n}>{n}</li>)}</ul></>}
          <button type="button" className="primary" onClick={() => next()} disabled={busy}>{index + 1 < total ? s.nextQuestion : s.finish}</button>
        </section>
      )}
    </main>
  )
}
