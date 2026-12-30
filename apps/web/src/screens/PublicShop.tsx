// The page her customers open from WhatsApp. No login, no payment: a pre-order is a
// promise to buy, which is exactly the demand signal she needs before spending.
import { useEffect, useState } from 'react'
import { api, ApiError, type Lang, type PreorderReceipt, type PublicCatalogue } from '../lib/api'
import { STRINGS, fill, inr, isoDay, showDate } from '../lib/i18n'
import { districtName } from '../lib/districts'
import { Rangoli } from '../components/Rangoli'
import { Skeleton } from '../components/Skeleton'

export function PublicShop({ slug }: { slug: string }) {
  const [page, setPage] = useState<PublicCatalogue | null>(null)
  const [missing, setMissing] = useState(false)
  const [offline, setOffline] = useState(false)
  const [website, setWebsite] = useState('')   // hidden; only bots fill it
  const [lang, setLang] = useState<Lang>('mr')
  const [productId, setProductId] = useState('')
  const [qty, setQty] = useState(1)
  const [name, setName] = useState('')
  const [phone, setPhone] = useState('')
  const [pickup, setPickup] = useState(isoDay(1))
  const [note, setNote] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [receipt, setReceipt] = useState<PreorderReceipt | null>(null)
  const t = STRINGS[lang]

  const load = () => {
    setOffline(false)
    api.publicCatalogue(slug).then(p => {
      setPage(p); setLang(p.lang); setProductId(p.products[0]?.id ?? '')
      document.title = p.title
    }).catch(e => (e instanceof ApiError && e.status === 404 ? setMissing(true) : setOffline(true)))
  }
  useEffect(load, [slug])

  useEffect(() => { document.documentElement.lang = lang }, [lang])

  if (missing) return <main className="screen center"><p className="big">{t.shop.notAvailable}</p></main>
  if (offline) return (
    <main className="screen center">
      <p className="big">{t.shop.loadFailed}</p>
      <button className="primary" onClick={load}>{t.shop.retry}</button>
    </main>
  )
  if (!page) return <main className="screen"><Skeleton cards={2} /></main>

  const product = page.products.find(p => p.id === productId)
  const total = product ? Number(product.price_inr) * qty : 0
  const valid = product && name.trim() && /^[6-9]\d{9}$/.test(phone) && pickup

  async function submit() {
    if (!valid) return
    setBusy(true); setError(null)
    try {
      setReceipt(await api.preorder(slug, { product_id: productId, quantity: qty, customer_name: name.trim(), customer_phone: phone, pickup_date: pickup, note: note.trim() || undefined, website: website || undefined }))
    } catch (e) {
      // Tell her what to do next, not just that it failed. A repeated tap is safe:
      // the server returns the first order instead of making a copy.
      const code = e instanceof ApiError ? e.code : ''
      setError(
        code === 'NETWORK' ? t.shop.errNetwork
          : code === 'TOO_MANY_PHONE' ? t.shop.errPhone
          : code === 'TOO_MANY' ? t.shop.errBusy
          : code === 'BAD_DATE' ? t.shop.errDate
          : code === 'NOT_FOUND' ? t.shop.errGone
          : t.error)
    } finally { setBusy(false) }
  }

  return (
    <>
      <header className="top">
        <strong>UdyamSaathi</strong>
        <select className="lang-pick" aria-label="Language" value={lang} onChange={e => setLang(e.target.value as Lang)}>
          <option value="mr">मराठी</option><option value="hi">हिंदी</option><option value="en">English</option>
        </select>
      </header>
      <main className="screen">
        <div className="band shop-band">
          <Rangoli />
          <div>
            <h2>{page.title}</h2>
            {(page.seller || page.district) && <p>{[page.seller, districtName(page.district, lang)].filter(Boolean).join(' · ')}</p>}
          </div>
        </div>

        {receipt ? (
          <section className="card">
            <h2>{t.shop.thanks}</h2>
            <p className="big">{t.shop.refLine} <strong className="ref">{receipt.ref}</strong></p>
            <p className="big">{fill(t.shop.thanksBody, {
              qty: receipt.quantity, product: receipt.product, amount: inr(receipt.amount_inr),
              date: showDate(receipt.pickup_date, lang),
            })}</p>
            <button className="secondary" onClick={() => { setReceipt(null); setQty(1); setNote('') }}>{t.shop.another}</button>
          </section>
        ) : (
          <>
            <ul className="list" role="radiogroup" aria-label={t.shop.preorder}>
              {page.products.map(p => (
                <li key={p.id}>
                  <button type="button" role="radio" aria-checked={p.id === productId}
                    className={`pick ${p.id === productId ? 'active' : ''}`} onClick={() => setProductId(p.id)}>
                    <span>{p.name}{p.description ? <><br /><span className="muted">{p.description}</span></> : null}</span>
                    <strong>{inr(p.price_inr)}</strong>
                  </button>
                </li>
              ))}
            </ul>

            <section className="card">
              <div className="field">{t.shop.qty}
                <div className="stepper">
                  <button type="button" className="secondary" aria-label="-" onClick={() => setQty(q => Math.max(1, q - 1))}>-</button>
                  <input inputMode="numeric" value={qty} onChange={e => setQty(Math.min(500, Math.max(1, Number(e.target.value.replace(/\D/g, '')) || 1)))} />
                  <button type="button" className="secondary" aria-label="+" onClick={() => setQty(q => Math.min(500, q + 1))}>+</button>
                </div>
              </div>
              <label className="field">{t.shop.yourName}<input autoComplete="name" maxLength={60} placeholder={t.eg.name} value={name} onChange={e => setName(e.target.value)} /></label>
              <label className="field">{t.shop.yourPhone}<input type="tel" inputMode="numeric" maxLength={10} placeholder={t.eg.phone} autoComplete="tel-national" value={phone} onChange={e => setPhone(e.target.value.replace(/\D/g, ''))} /></label>
              <label className="field">{t.shop.pickupDate}<input type="date" min={isoDay(0)} max={isoDay(60)} value={pickup} onChange={e => setPickup(e.target.value)} /></label>
              <label className="field">{t.shop.note}<input maxLength={200} placeholder={t.eg.note} value={note} onChange={e => setNote(e.target.value)} /></label>
              <label className="hp" aria-hidden="true">Website<input tabIndex={-1} autoComplete="off" value={website} onChange={e => setWebsite(e.target.value)} /></label>
              <p className="big">{t.shop.total}: <strong>{inr(total)}</strong></p>
              <p className="muted">{t.shop.payLater}</p>
              <p className="muted">{fill(t.shop.privacy, { seller: page.seller || t.shop.theSeller })}</p>
              <button className="primary" disabled={!valid || busy} onClick={submit}>{busy ? '…' : t.shop.placeOrder}</button>
              {error && <p className="error">{error}</p>}
            </section>
          </>
        )}
      </main>
    </>
  )
}
