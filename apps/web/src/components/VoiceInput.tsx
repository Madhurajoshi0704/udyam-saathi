// Tap to talk, tap again to stop, with a 25-second cap (Sarvam's limit is 30 s), plus a
// typed fallback. Tap rather than hold: on phones a long press fights the browser's own
// gestures, and the first press opens the microphone permission prompt, which ends the hold.
// The transcript is always shown for her to confirm or edit: our guard against speech errors.
import { useRef, useState } from 'react'
import { api, ApiError } from '../lib/api'
import { useT } from '../lib/i18n'
import { useSession } from '../lib/session'
import { Icon } from './Icon'

const MAX_MS = 25_000

function pickMime() {
  for (const m of ['audio/webm;codecs=opus', 'audio/webm', 'audio/mp4', 'audio/ogg']) {
    if (typeof MediaRecorder !== 'undefined' && MediaRecorder.isTypeSupported(m)) return m
  }
  return ''
}

export function VoiceInput({ onText, placeholder, busy }: { onText: (text: string) => void; placeholder?: string; busy?: boolean }) {
  const { token, lang } = useSession()
  const t = useT()
  const [recording, setRecording] = useState(false)
  const [draft, setDraft] = useState('')
  const [isSample, setIsSample] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [transcribing, setTranscribing] = useState(false)
  const [starting, setStarting] = useState(false)
  const rec = useRef<MediaRecorder | null>(null)
  const chunks = useRef<Blob[]>([])
  const timer = useRef<number | undefined>(undefined)

  async function start() {
    setError(null)
    setStarting(true)
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true })
      const mime = pickMime()
      const r = new MediaRecorder(stream, mime ? { mimeType: mime } : undefined)
      chunks.current = []
      r.ondataavailable = e => e.data.size && chunks.current.push(e.data)
      r.onstop = async () => {
        stream.getTracks().forEach(tr => tr.stop())
        const blob = new Blob(chunks.current, { type: (r.mimeType || 'audio/webm').split(';')[0] })
        if (!token || blob.size === 0) return
        setTranscribing(true)
        try {
          const out = await api.transcribe(token, blob, lang)
          setDraft(out.text)
          setIsSample(out.is_sample)
        } catch (e) {
          setError(e instanceof ApiError ? e.message : t.error)
        } finally {
          setTranscribing(false)
        }
      }
      r.start()
      rec.current = r
      setRecording(true)
      timer.current = window.setTimeout(stop, MAX_MS)
    } catch {
      setError(t.micBlocked)
    } finally {
      setStarting(false)
    }
  }

  function stop() {
    window.clearTimeout(timer.current)
    if (rec.current?.state === 'recording') rec.current.stop()
    setRecording(false)
  }

  // Some phones deliver a second click for one tap; ignore taps closer than 400 ms.
  const lastTap = useRef(0)
  function toggle() {
    const now = Date.now()
    if (now - lastTap.current < 400) return
    lastTap.current = now
    if (recording) stop()
    else start()
  }

  function submit() {
    if (!draft.trim()) return
    onText(draft.trim())
    setDraft('')
    setIsSample(false)
  }

  return (
    <div className="voice">
      <button
        type="button"
        className={`mic ${recording ? 'mic-on' : ''}`}
        onClick={toggle}
        disabled={busy || transcribing || starting}
        aria-pressed={recording}
      >
        <Icon name="mic" size={28} />
        <span>{recording ? t.recording : transcribing || starting ? '…' : t.holdToTalk}</span>
      </button>
      <label className="sr-only" htmlFor="voice-text">{t.orType}</label>
      <textarea
        id="voice-text"
        value={draft}
        onChange={e => { setDraft(e.target.value); setIsSample(false) }}
        placeholder={placeholder ?? t.orType}
        rows={3}
      />
      {isSample && <p className="note"><Icon name="alert" size={18} /> {t.sampleNote}</p>}
      {error && <p className="error">{error}</p>}
      <button type="button" className="primary" onClick={submit} disabled={!draft.trim() || busy}>
        {busy ? '…' : t.send}
      </button>
    </div>
  )
}
