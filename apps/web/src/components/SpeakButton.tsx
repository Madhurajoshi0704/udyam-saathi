// Read-aloud on every card. Uses the server voice (Sarvam Bulbul) when configured,
// otherwise the phone's own built-in voice.
import { useEffect, useRef, useState } from 'react'
import { api } from '../lib/api'
import { useT } from '../lib/i18n'
import { useSession } from '../lib/session'
import { Icon } from './Icon'

const BCP47 = { mr: 'mr-IN', hi: 'hi-IN', en: 'en-IN' } as const

export function speakWithBrowser(text: string, lang: keyof typeof BCP47) {
  if (!('speechSynthesis' in window)) return
  window.speechSynthesis.cancel()
  const u = new SpeechSynthesisUtterance(text)
  u.lang = BCP47[lang]
  u.rate = 0.95
  window.speechSynthesis.speak(u)
}

// The server voice takes 3 to 7 seconds for a long answer, so each clip is kept for the
// session: the second tap plays at once.
const clips = new Map<string, string>()

export function SpeakButton({ text, small }: { text: string; small?: boolean }) {
  const { token, lang } = useSession()
  const t = useT()
  const [playing, setPlaying] = useState(false)
  const [loading, setLoading] = useState(false)
  const audio = useRef<HTMLAudioElement | null>(null)

  useEffect(() => () => { audio.current?.pause(); window.speechSynthesis?.cancel() }, [])

  async function toggle() {
    if (playing) {
      audio.current?.pause(); window.speechSynthesis?.cancel(); setPlaying(false); return
    }
    setPlaying(true)
    const key = `${lang}:${text}`
    try {
      let src = clips.get(key)
      if (!src && token) {
        setLoading(true)
        const r = await api.speak(token, text.slice(0, 1000), lang)
        if (r.audio_b64 && r.mime) { src = `data:${r.mime};base64,${r.audio_b64}`; clips.set(key, src) }
      }
      if (src) {
        audio.current = new Audio(src)
        audio.current.onended = () => setPlaying(false)
        await audio.current.play()
        return
      }
    } catch { /* fall back to the browser voice */ } finally { setLoading(false) }
    speakWithBrowser(text, lang)
    const poll = window.setInterval(() => {
      if (!window.speechSynthesis.speaking) { setPlaying(false); window.clearInterval(poll) }
    }, 300)
  }

  return (
    <button type="button" className={`${small ? 'icon-btn' : 'speak-btn'}${loading ? ' loading' : ''}`} onClick={toggle}
      aria-label={loading ? t.loadingVoice : playing ? t.stop : t.readAloud} aria-busy={loading}>
      <Icon name={playing && !loading ? 'stop' : 'speaker'} />
      {!small && <span>{loading ? t.loadingVoice : playing ? t.stop : t.readAloud}</span>}
    </button>
  )
}
