import { useEffect, useState } from 'react'
import { Link, Navigate, Route, Routes, useLocation } from 'react-router-dom'
import { api, type ProfileOut } from './lib/api'
import { LANG_LABEL, useT } from './lib/i18n'
import type { Lang } from './lib/api'
import { useSession } from './lib/session'
import { Icon } from './components/Icon'
import { Ask } from './screens/Ask'
import { Home } from './screens/Home'
import { Interview } from './screens/Interview'
import { Numbers } from './screens/Numbers'
import { Orders } from './screens/Orders'
import { PublicShop } from './screens/PublicShop'
import { Onboarding } from './screens/Onboarding'
import { Network } from './screens/Network'
import { Rules } from './screens/Rules'
import { Sell } from './screens/Sell'
import { Settings } from './screens/Settings'
import { Skeleton } from './components/Skeleton'
import { Start } from './screens/Start'

const OPEN_BEFORE_PROFILE = ['/settings', '/numbers', '/sell', '/orders', '/ask', '/interview']

export default function App() {
  const { token, lang, lock, setLang } = useSession()
  const t = useT()
  const loc = useLocation()
  const [me, setMe] = useState<ProfileOut | null | undefined>(undefined)
  const [reload, setReload] = useState(0)

  useEffect(() => {
    if (!token) { setMe(undefined); return }
    api.me(token, lang).then(setMe).catch(() => lock())
  }, [token, lang, reload, lock])

  // Her customers' pre-order page needs no account.
  const shop = loc.pathname.match(/^\/c\/([a-z0-9]{8})\/?$/)
  if (shop) return <PublicShop slug={shop[1]} />
  if (!token) return <Start />
  if (me === undefined) return <main className="screen"><Skeleton /></main>
  const confirmed = !!me?.confirmed

  const tabs = [
    { to: '/', icon: 'home' as const, label: t.home },
    { to: '/numbers', icon: 'calc' as const, label: t.numbers },
    { to: '/sell', icon: 'bag' as const, label: t.sell },
    { to: '/orders', icon: 'check' as const, label: t.shop.orders },
    { to: '/ask', icon: 'chat' as const, label: t.ask },
  ]
  const showTabs = confirmed || OPEN_BEFORE_PROFILE.includes(loc.pathname)

  return (
    <div className={showTabs ? 'has-tabs' : undefined}>
      <header className="top">
        {loc.pathname !== '/' ? <Link to="/" className="icon-btn" aria-label={t.back}><Icon name="back" /></Link> : <span />}
        <strong>Udyam<span>Saathi</span></strong>
        <span className="top-right">
          {/* Her language, one tap away on every screen, not only in Settings. */}
          <select className="lang-pick" aria-label={t.language} value={lang} onChange={e => setLang(e.target.value as Lang)}>
            {(Object.keys(LANG_LABEL) as Lang[]).map(l => <option key={l} value={l}>{LANG_LABEL[l]}</option>)}
          </select>
          <Link to="/settings" className="icon-btn" aria-label={t.settings}><Icon name="settings" /></Link>
        </span>
      </header>
      {!confirmed && !OPEN_BEFORE_PROFILE.includes(loc.pathname) ? (
        // Until her profile is confirmed, most routes lead to onboarding. Settings (delete,
        // language, lock) and the money tools work without it, for example for a woman
        // outside Maharashtra whose district is not in our list.
        <Onboarding initial={me?.profile} onDone={() => setReload(x => x + 1)} />
      ) : (
      <div className="page" key={loc.pathname}>
      <Routes>
        <Route path="/profile" element={<Onboarding initial={me?.profile} onDone={() => setReload(x => x + 1)} />} />
        <Route path="/" element={<Home me={me} />} />
        <Route path="/rules" element={<Rules />} />
        <Route path="/ask" element={<Ask />} />
        <Route path="/numbers" element={<Numbers />} />
        <Route path="/sell" element={<Sell />} />
        <Route path="/orders" element={<Orders />} />
        <Route path="/interview" element={<Interview />} />
        <Route path="/network" element={<Network />} />
        <Route path="/settings" element={<Settings />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
      </div>
      )}
      {showTabs && (
        <nav className="tabs" aria-label={t.appName}>
          {tabs.map(x => (
            <Link key={x.to} to={x.to} className={loc.pathname === x.to ? 'on' : undefined} aria-current={loc.pathname === x.to ? 'page' : undefined}>
              <Icon name={x.icon} size={24} /><span>{x.label}</span>
            </Link>
          ))}
        </nav>
      )}
    </div>
  )
}
