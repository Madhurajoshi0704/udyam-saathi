// The home screen: big cards in the order of her weekly plan, and her goal on top once set.
import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { api, type ProfileOut, type Progress } from '../lib/api'
import { fill, inr, useT } from '../lib/i18n'
import { useInterviewText } from '../lib/interviewText'
import { useSession } from '../lib/session'
import { Icon } from '../components/Icon'
import { Documents } from '../components/Documents'
import { Rangoli } from '../components/Rangoli'
import { districtName } from '../lib/districts'

export function Home({ me }: { me?: ProfileOut | null }) {
  const { token, lang } = useSession()
  const t = useT()
  const interview = useInterviewText()
  // The last known progress shows at once (the server can take 3 to 4 seconds on a cold
  // start), then the fresh one replaces it. A new account starts at "work out your numbers".
  const [progress, setProgress] = useState<Progress | null>(() => {
    try { return JSON.parse(sessionStorage.getItem('progress') ?? 'null') } catch { return null }
  })
  useEffect(() => {
    if (!token) return
    api.progress(token).then(p => { setProgress(p); sessionStorage.setItem('progress', JSON.stringify(p)) }).catch(() => {})
  }, [token])

  const ordersSub = progress?.waiting_orders
    ? fill(t.shop.waitingShort, { n: progress.waiting_orders })
    : progress?.orders
      ? fill(t.shop.summary, { orders: progress.orders, pieces: progress.pieces, sales: inr(progress.sales_inr) })
      : t.shop.ordersSub
  const cards = [
    { to: '/rules', icon: 'list' as const, title: t.rules, sub: t.rulesSub, ready: true },
    { to: '/numbers', icon: 'calc' as const, title: t.numbers, sub: t.numbersSub, ready: true },
    { to: '/sell', icon: 'bag' as const, title: t.sell, sub: t.sellSub, ready: true },
    { to: '/orders', icon: 'check' as const, title: t.shop.orders, sub: ordersSub, ready: true },
    { to: '/network', icon: 'people' as const, title: t.network, sub: t.networkSub, ready: true },
    { to: '/interview', icon: 'mic' as const, title: interview.title, sub: interview.sub, ready: true },
  ]
  // One clear next step, worked out from what she has done, so she never has to guess.
  const next = !progress ? null
    : !progress.has_costing ? { to: '/numbers', text: t.nextStep.numbers }
    : !progress.published ? { to: '/sell', text: t.nextStep.sell }
    : progress.waiting_orders ? { to: '/orders', text: fill(t.nextStep.confirm, { n: progress.waiting_orders }) }
    : !progress.orders ? { to: '/sell', text: t.nextStep.share }
    : !progress.goal ? { to: '/orders', text: t.nextStep.goal }
    : { to: '/rules', text: t.nextStep.rules }
  const hour = new Date().getHours()
  const product = me?.profile?.product_summary
  const place = districtName(me?.profile?.district, lang)
  // The four parts of her plan, ticked from what she has done.
  const promises = [
    // Filling the first form is not getting registered, so this is never ticked for that alone.
    { to: '/rules', icon: 'list' as const, label: t.promise.rules, done: false },
    { to: '/numbers', icon: 'calc' as const, label: t.promise.numbers, done: !!progress?.has_costing },
    { to: '/orders', icon: 'bag' as const, label: t.promise.orders, done: !!progress?.orders },
    { to: '/network', icon: 'people' as const, label: t.promise.help, done: false },
  ]
  return (
    <main className="screen">
      <header className="hello">
        <Rangoli />
        <p className="greet">{t.greet[hour < 12 ? 0 : hour < 17 ? 1 : 2]}</p>
        <h1>{product || t.appName}</h1>
        <p>{t.helloSub}{place ? ` · ${place}` : ''}</p>
      </header>
      {next && (
        <Link to={next.to} className="card next-step">
          <span className="muted">{t.nextStep.label}</span>
          <strong>{next.text}</strong>
          <span className="go">{t.go}</span>
        </Link>
      )}
      <h2 className="section-title">{t.promise.title} <span className="done-of">{fill(t.doneOf, { n: promises.filter(p => p.done).length })}</span></h2>
      <nav className="promises">
        {promises.map(p => (
          <Link key={p.to} to={p.to} className={p.done ? 'done' : undefined}>
            <span className="dot"><Icon name={p.done ? 'check' : p.icon} size={24} /></span>{p.label}
          </Link>
        ))}
      </nav>
      {progress?.goal && (
        <Link to="/orders" className="card goal-strip">
          <strong>{t.shop.goal}: {progress.goal.label}</strong>
          <div className="meter"><span style={{ width: `${progress.goal_pct ?? 0}%` }} /></div>
          <span className="muted">{inr(progress.earned_inr ?? 0)} {t.shop.ofGoal} {inr(progress.goal.cost_inr)}</span>
        </Link>
      )}
      <h2 className="section-title">{t.more}</h2>
      <div className="grid">
        {cards.filter(c => !['/numbers', '/sell', '/orders'].includes(c.to)).map(c => (
          <Link key={c.to} to={c.to} className="home-card"><span className="home-icon"><Icon name={c.icon} size={28} /></span><strong>{c.title}</strong><span className="muted">{c.sub}</span></Link>
        ))}
      </div>
      <Documents />
    </main>
  )
}
