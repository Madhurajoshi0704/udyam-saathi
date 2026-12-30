// Proof-of-Demand, part 2: her goal, the orders that come in, and what she spends.
// Every number here comes from the server (Number Guard and SQL sums), not from AI.
import { useCallback, useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { api, type Expense, type ExpenseCategory, type Order, type OrderStatus, type Progress } from '../lib/api'
import { fill, inr, isoDay, showDate, useT } from '../lib/i18n'
import { useSession } from '../lib/session'
import { Icon } from '../components/Icon'
import { Skeleton } from '../components/Skeleton'

const CATS: ExpenseCategory[] = ['ingredients', 'packaging', 'equipment', 'fuel', 'other']
const today = () => isoDay(0)
const money = (v: string) => v.replace(/[^\d.]/g, '')

function GoalCard({ p, onSaved }: { p: Progress; onSaved: (p: Progress) => void }) {
  const { token } = useSession()
  const t = useT()
  const [label, setLabel] = useState(p.goal?.label ?? '')
  const [cost, setCost] = useState(p.goal?.cost_inr ?? '')
  const [editing, setEditing] = useState(!p.goal)
  const [busy, setBusy] = useState(false)

  async function save() {
    if (!token) return
    setBusy(true)
    try { onSaved(await api.setGoal(token, { label: label.trim(), cost_inr: cost })); setEditing(false) } finally { setBusy(false) }
  }

  return (
    <section className="card">
      <div className="card-head">
        <h3>{t.shop.goal}{p.goal && !editing ? `: ${p.goal.label}` : ''}</h3>
        {p.goal && !editing && <button className="link" onClick={() => setEditing(true)}>{t.edit}</button>}
      </div>
      {editing ? (
        <>
          <p className="muted">{t.shop.goalHint}</p>
          <label className="field">{t.shop.goalLabel}<input placeholder={t.eg.goal} value={label} onChange={e => setLabel(e.target.value)} /></label>
          <label className="field">{t.shop.goalCost}<input inputMode="decimal" placeholder={t.eg.goalCost} value={cost} onChange={e => setCost(money(e.target.value))} /></label>
          <button className="primary" disabled={busy || !label.trim() || !Number(cost)} onClick={save}>{t.shop.setGoal}</button>
        </>
      ) : p.goal && (
        <>
          <div className="meter" role="progressbar" aria-valuemin={0} aria-valuemax={100} aria-valuenow={p.goal_pct ?? 0}>
            <span style={{ width: `${p.goal_pct ?? 0}%` }} />
          </div>
          <p className="big">
            {t.shop.earned}: <strong>{inr(p.earned_inr ?? 0)}</strong> {t.shop.ofGoal} {inr(p.goal.cost_inr)}
          </p>
          {p.unlocked ? <p className="ok-line"><Icon name="check" size={20} /> {t.shop.unlocked}</p>
            : p.earned_inr === null && p.pieces_to_goal === null ? <p className="note">{t.shop.doNumbers} <Link to="/numbers">{t.numbers}</Link></p>
            : p.pieces_to_goal === null ? <p className="note">{t.shop.loss}</p>
            : <p>{fill(t.shop.piecesToGo, { n: p.pieces_to_goal })}</p>}
          {p.uncosted_orders > 0 && <p className="muted">{fill(t.shop.uncosted, { n: p.uncosted_orders })}</p>}
        </>
      )}
    </section>
  )
}

function OrderItem({ o, onStatus }: { o: Order; onStatus: (s: OrderStatus) => void }) {
  const t = useT()
  const { lang } = useSession()
  const tone = { new: 'blue', confirmed: 'amber', fulfilled: 'green', cancelled: 'grey' }[o.status]
  return (
    <li className="card">
      <div className="card-head">
        <h3>{o.quantity} x {o.product}{o.ref ? <span className="muted ref"> {o.ref}</span> : null}</h3>
        <span className={`badge ${tone}`}>{t.shop.status[o.status]}</span>
      </div>
      <p className="big"><strong>{inr(o.amount_inr)}</strong> · {o.customer_name}</p>
      <p className="muted">{t.shop.pickup}: {showDate(o.pickup_date, lang)}</p>
      {o.note && <p className="bubble">{o.note}</p>}
      {o.customer_phone && (
        <div className="row">
          <a className="secondary button-link" href={`tel:+91${o.customer_phone}`}>{t.shop.call}</a>
          <a className="secondary button-link" href={`https://wa.me/91${o.customer_phone}`} target="_blank" rel="noreferrer">{t.shop.message}</a>
        </div>
      )}
      <div className="row">
        {o.status === 'new' && <button className="primary" onClick={() => onStatus('confirmed')}>{t.shop.confirmOrder}</button>}
        {o.status === 'confirmed' && <button className="primary" onClick={() => onStatus('fulfilled')}>{t.shop.markDone}</button>}
        {(o.status === 'new' || o.status === 'confirmed') && <button className="link" onClick={() => onStatus('cancelled')}>{t.shop.cancel}</button>}
      </div>
    </li>
  )
}

function Expenses({ items, onAdd, onRemove }: { items: Expense[]; onAdd: (e: Omit<Expense, 'id'>) => Promise<void>; onRemove: (id: string) => void }) {
  const t = useT()
  const { lang } = useSession()
  const [amount, setAmount] = useState('')
  const [category, setCategory] = useState<ExpenseCategory>('ingredients')
  const [date, setDate] = useState(today())
  const [note, setNote] = useState('')
  const [busy, setBusy] = useState(false)

  async function add() {
    setBusy(true)
    try { await onAdd({ spent_on: date, category, amount_inr: amount, note: note.trim() || null }); setAmount(''); setNote('') }
    finally { setBusy(false) }
  }

  return (
    <section className="card">
      <h3>{t.shop.expenses}</h3>
      <div className="product-fields">
        <label className="field">{t.shop.amount}<input inputMode="decimal" placeholder={t.eg.amount} value={amount} onChange={e => setAmount(money(e.target.value))} /></label>
        <label className="field">{t.shop.category}
          <select value={category} onChange={e => setCategory(e.target.value as ExpenseCategory)}>
            {CATS.map(c => <option key={c} value={c}>{t.shop.cats[c]}</option>)}
          </select>
        </label>
      </div>
      <label className="field">{t.shop.date}<input type="date" value={date} max={today()} onChange={e => setDate(e.target.value)} /></label>
      <label className="field">{t.shop.note}<input placeholder={t.eg.expenseNote} value={note} onChange={e => setNote(e.target.value)} /></label>
      <button className="secondary" disabled={busy || !Number(amount) || !date} onClick={add}>{t.shop.addExpense}</button>
      {items.length === 0 ? <p className="muted">{t.shop.noExpenses}</p> : (
        <ul className="list">
          {items.map(e => (
            <li key={e.id} className="expense">
              <span><strong>{inr(e.amount_inr)}</strong> · {t.shop.cats[e.category]}{e.note ? ` · ${e.note}` : ''}<br />
                <span className="muted">{showDate(e.spent_on, lang)}</span></span>
              <button className="icon-btn" aria-label={t.shop.remove} onClick={() => onRemove(e.id)}><Icon name="close" /></button>
            </li>
          ))}
        </ul>
      )}
    </section>
  )
}

export function Orders() {
  const { token } = useSession()
  const t = useT()
  const [progress, setProgress] = useState<Progress | null>(null)
  const [orders, setOrders] = useState<Order[]>([])
  const [expenses, setExpenses] = useState<Expense[]>([])
  const [error, setError] = useState<string | null>(null)

  const load = useCallback(async () => {
    if (!token) return
    try {
      const [p, o, e] = await Promise.all([api.progress(token), api.orders(token), api.expenses(token)])
      setProgress(p); setOrders(o); setExpenses(e)
    } catch { setError(t.error) }
  }, [token, t.error])

  useEffect(() => { load() }, [load])

  if (!progress) return <main className="screen">{error ? <p className="error">{error}</p> : <Skeleton />}</main>

  return (
    <main className="screen">
      <header className="band"><h2>{t.shop.orders}</h2><p>{t.shop.ordersSub}</p></header>
      {/* Orders first. With none yet, the one useful thing is to share her page; the goal
          and the spending list wait until orders come in. */}
      {orders.length === 0 ? (
        <section className="card">
          <p className="big">{t.shop.noOrders}</p>
          <Link className="primary button-link" to="/sell">{t.nextStep.share}</Link>
        </section>
      ) : (
        <>
          <h3>{t.shop.inbox}</h3>
          <ul className="list">
            {orders.map(o => <OrderItem key={o.id} o={o} onStatus={async s => { await api.setOrderStatus(token!, o.id, s); load() }} />)}
          </ul>
          <section className="card">
            <p className="big">{fill(t.shop.summary, { orders: progress.orders, pieces: progress.pieces, sales: inr(progress.sales_inr) })}</p>
            {progress.waiting_orders > 0 && <p className="note">{fill(t.shop.waiting, { n: progress.waiting_orders, pieces: progress.waiting_pieces })}</p>}
            <p className="muted">{t.shop.spent}: {inr(progress.expenses_inr)}</p>
          </section>
        </>
      )}

      {orders.length === 0 && !progress.goal ? (
        <details className="more">
          <summary>{t.shop.goalLater}</summary>
          <GoalCard p={progress} onSaved={setProgress} />
        </details>
      ) : <GoalCard p={progress} onSaved={setProgress} />}

      <Expenses
        items={expenses}
        onAdd={async e => { await api.addExpense(token!, e); load() }}
        onRemove={async id => { await api.deleteExpense(token!, id); load() }}
      />
      {error && <p className="error">{error}</p>}
    </main>
  )
}
