// Proof-of-Demand, part 1: what she sells, and the pre-order page she shares on WhatsApp.
import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { api, ApiError, type Catalogue, type Product } from '../lib/api'
import { fill, useT } from '../lib/i18n'
import { useSession } from '../lib/session'
import { Icon } from '../components/Icon'
import { Skeleton } from '../components/Skeleton'

const money = (v: string) => v.replace(/[^\d.]/g, '')

function ProductRow({ p, onSaved }: { p: Product; onSaved: (p: Product) => void }) {
  const { token } = useSession()
  const t = useT()
  const [name, setName] = useState(p.name)
  const [price, setPrice] = useState(p.price_inr ?? '')
  const [available, setAvailable] = useState(p.is_available)
  const [busy, setBusy] = useState(false)
  const dirty = name !== p.name || price !== (p.price_inr ?? '') || available !== p.is_available

  async function save() {
    if (!token || !name.trim() || !Number(price)) return
    setBusy(true)
    try { onSaved(await api.updateProduct(token, p.id, { name, price_inr: price, is_available: available, description: p.description })) }
    finally { setBusy(false) }
  }

  return (
    <li className="product">
      <div className="product-fields">
        <label className="field">{t.shop.name}<input placeholder={t.eg.item} value={name} onChange={e => setName(e.target.value)} /></label>
        <label className="field">{t.shop.price}<input inputMode="decimal" placeholder={t.eg.itemPrice} value={price} onChange={e => setPrice(money(e.target.value))} /></label>
      </div>
      <label className="check"><input type="checkbox" checked={available} onChange={e => setAvailable(e.target.checked)} /> {t.shop.available}</label>
      {p.has_costing && <p className="note-plain"><Icon name="calc" size={18} /> {t.shop.priceFromNumbers}</p>}
      {dirty && <button className="secondary" onClick={save} disabled={busy}>{t.shop.save}</button>}
    </li>
  )
}

export function Sell() {
  const { token, lang } = useSession()
  const t = useT()
  const [cat, setCat] = useState<Catalogue | null>(null)
  const [newName, setNewName] = useState('')
  const [newPrice, setNewPrice] = useState('')
  const [title, setTitle] = useState('')
  const [fssaiOk, setFssaiOk] = useState(false)
  // FSSAI is for food. Until we know her kind of business, we ask, to be safe.
  const [food, setFood] = useState(true)
  const [copied, setCopied] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    if (!token) return
    api.catalogue(token).then(c => { setCat(c); setTitle(c.title ?? '') }).catch(() => setError(t.error))
    api.me(token, lang).then(m => setFood(!m?.profile.sector || m.profile.sector === 'home_food')).catch(() => undefined)
  }, [token, t.error])

  async function run(fn: () => Promise<void>) {
    setBusy(true); setError(null)
    try { await fn() } catch (e) { setError(e instanceof ApiError && e.code === 'NO_PRODUCTS' ? t.shop.needItem : t.error) }
    finally { setBusy(false) }
  }

  if (!cat) return <main className="screen">{error ? <p className="error">{error}</p> : <Skeleton cards={2} />}</main>

  const url = cat.slug ? `${window.location.origin}/c/${cat.slug}` : ''
  const waHref = `https://wa.me/?text=${encodeURIComponent(fill(t.shop.waText, { title: cat.title ?? '', url }))}`
  const replace = (p: Product) => setCat({ ...cat, products: cat.products.map(x => (x.id === p.id ? p : x)) })

  return (
    <main className="screen">
      <header className="band"><h2>{t.sell}</h2><p>{t.sellSub}</p></header>

      <section className="card">
        <h3>{t.shop.yourItems}</h3>
        <ul className="list">{cat.products.map(p => <ProductRow key={p.id} p={p} onSaved={replace} />)}</ul>
        <div className="product-fields">
          <label className="field">{t.shop.name}<input placeholder={t.eg.item} value={newName} onChange={e => setNewName(e.target.value)} /></label>
          <label className="field">{t.shop.price}<input inputMode="decimal" placeholder={t.eg.itemPrice} value={newPrice} onChange={e => setNewPrice(money(e.target.value))} /></label>
        </div>
        <button className="secondary" disabled={busy || !newName.trim() || !Number(newPrice)} onClick={() => run(async () => {
          const p = await api.addProduct(token!, { name: newName.trim(), price_inr: newPrice, is_available: true })
          setCat({ ...cat, products: [...cat.products, p] }); setNewName(''); setNewPrice('')
        })}>{t.shop.add}</button>
      </section>

      <section className="card">
        <h3>{t.shop.page}</h3>
        <label className="field">{t.shop.pageTitle}<input placeholder={t.eg.page} value={title} onChange={e => setTitle(e.target.value)} /></label>
        {!cat.is_published ? (
          <>
            {food && <p className="note">{t.shop.fssaiNote} <Link to="/rules">{t.rules}</Link></p>}
            {food && <label className="check"><input type="checkbox" checked={fssaiOk} onChange={e => setFssaiOk(e.target.checked)} /> {t.shop.fssaiAck}</label>}
            <button className="primary" disabled={busy || !title.trim() || (food && !fssaiOk)} onClick={() => run(async () => setCat(await api.publish(token!, title)))}>
              {t.shop.publish}
            </button>
          </>
        ) : (
          <>
            <p className="ok-line"><Icon name="check" size={20} /> {t.shop.published}</p>
            <a className="share-link" href={url} target="_blank" rel="noreferrer">{url}</a>
            {title.trim() !== cat.title && (
              <button className="secondary" disabled={busy || !title.trim()} onClick={() => run(async () => setCat(await api.publish(token!, title)))}>{t.shop.save}</button>
            )}
            <a className="primary button-link" href={waHref} target="_blank" rel="noreferrer">{t.shop.shareWa}</a>
            <button className="secondary" onClick={async () => {
              try { await navigator.clipboard.writeText(url); setCopied(true); window.setTimeout(() => setCopied(false), 2000) } catch { /* old browsers: the link is shown above */ }
            }}>{copied ? t.shop.copied : t.shop.copy}</button>
            <button className="link" disabled={busy} onClick={() => run(async () => setCat(await api.unpublish(token!)))}>{t.shop.stopOrders}</button>
          </>
        )}
        {error && <p className="error">{error}</p>}
      </section>

      <Link to="/orders" className="ask-bar"><Icon name="list" /> {t.shop.orders}</Link>
    </main>
  )
}
