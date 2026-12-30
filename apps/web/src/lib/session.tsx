// Session state: language + token. The token lives in memory and sessionStorage only,
// and the app auto-locks after 5 idle minutes (shared family phones).
import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from 'react'
import type { Lang } from './api'

interface Session {
  lang: Lang
  setLang: (l: Lang) => void
  token: string | null
  setToken: (t: string | null) => void
  phone: string | null
  setPhone: (p: string | null) => void
  lock: () => void
}

const Ctx = createContext<Session | null>(null)
const IDLE_MS = 5 * 60 * 1000

function deviceLang(): Lang {
  const l = (navigator.languages?.[0] || navigator.language || '').toLowerCase()
  return l.startsWith('mr') ? 'mr' : l.startsWith('hi') ? 'hi' : 'en'
}

export function SessionProvider({ children }: { children: ReactNode }) {
  // A language she picked before wins; otherwise the phone's own (Marathi or Hindi), else English.
  const [lang, setLangState] = useState<Lang>(() => (localStorage.getItem('lang') as Lang) || deviceLang())
  const [token, setTokenState] = useState<string | null>(() => sessionStorage.getItem('token'))
  const [phone, setPhoneState] = useState<string | null>(() => localStorage.getItem('phone'))

  const setLang = useCallback((l: Lang) => { localStorage.setItem('lang', l); document.documentElement.lang = l; setLangState(l) }, [])
  const setToken = useCallback((t: string | null) => {
    sessionStorage.removeItem('progress')   // never show one person's progress to the next
    if (t) sessionStorage.setItem('token', t); else sessionStorage.removeItem('token')
    setTokenState(t)
  }, [])
  const setPhone = useCallback((p: string | null) => {
    if (p) localStorage.setItem('phone', p); else localStorage.removeItem('phone')
    setPhoneState(p)
  }, [])
  const lock = useCallback(() => setToken(null), [setToken])

  useEffect(() => {
    if (!token) return
    let timer = window.setTimeout(lock, IDLE_MS)
    const reset = () => { window.clearTimeout(timer); timer = window.setTimeout(lock, IDLE_MS) }
    const events = ['pointerdown', 'keydown']
    events.forEach(e => window.addEventListener(e, reset))
    return () => { window.clearTimeout(timer); events.forEach(e => window.removeEventListener(e, reset)) }
  }, [token, lock])

  const value = useMemo(() => ({ lang, setLang, token, setToken, phone, setPhone, lock }), [lang, setLang, token, setToken, phone, setPhone, lock])
  return <Ctx.Provider value={value}>{children}</Ctx.Provider>
}

export function useSession() {
  const s = useContext(Ctx)
  if (!s) throw new Error('useSession outside provider')
  return s
}
