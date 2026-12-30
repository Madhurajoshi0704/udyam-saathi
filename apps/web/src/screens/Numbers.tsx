// Step 9: Number Guard. Code calculates; the AI explanation only uses code's values.
import { Fragment, useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { api, type CostLine, type CostingOut, type Lang } from '../lib/api'
import { inr, useT } from '../lib/i18n'
import { useSession } from '../lib/session'
import { Icon } from '../components/Icon'
import { SpeakButton } from '../components/SpeakButton'
import { VoiceInput } from '../components/VoiceInput'
import { Skeleton } from '../components/Skeleton'

function Lines({ label, lines, hint, onChange }: { label: string; lines: CostLine[]; hint: [string, string][]; onChange: (l: CostLine[]) => void }) {
  const t = useT()
  return (
    <fieldset className="lines">
      <legend>{label}</legend>
      {lines.map((l, i) => (
        <div key={i} className="line">
          <input aria-label="name" value={l.name} placeholder={hint[i]?.[0]} onChange={e => onChange(lines.map((x, j) => j === i ? { ...x, name: e.target.value } : x))} />
          <input aria-label="₹" inputMode="decimal" value={l.amount_inr} placeholder={hint[i]?.[1]} onChange={e => onChange(lines.map((x, j) => j === i ? { ...x, amount_inr: e.target.value.replace(/[^\d.]/g, '') } : x))} />
          <button type="button" className="icon-btn" aria-label="remove" onClick={() => onChange(lines.filter((_, j) => j !== i))}><Icon name="close" /></button>
        </div>
      ))}
      <button type="button" className="link" onClick={() => onChange([...lines, { name: '', amount_inr: '' }])}>{t.addLine}</button>
    </fieldset>
  )
}

// A worked example for her kind of business, in her language, so the form is never blank;
// she replaces it with her own. Numbers are the same in every language.
type Ex = { product: string; ing: [string, string][]; once: [string, string]; fuel: string; pieces: string; pack: string; price: string; volume: string; hours: string; say: string }
type Kind = 'home_food' | 'clothing' | 'beauty' | 'crafts'
const EXAMPLES: Record<Kind, Record<Lang, Ex>> = {
  home_food: {
    en: { product: 'modak', ing: [['rice flour', '60'], ['coconut and jaggery', '180']], once: ['steamer', '1800'], fuel: '20', pieces: '21', pack: '2', price: '25', volume: '200', hours: '2.5',
      say: 'Rice flour 60, coconut and jaggery 180, gas 20, 21 pieces in a batch, packing 2, steamer 1800, I sell one for 25, 200 a month, 2.5 hours a batch' },
    mr: { product: 'उकडीचे मोदक', ing: [['तांदळाचे पीठ', '60'], ['नारळ आणि गूळ', '180']], once: ['मोदक पात्र', '1800'], fuel: '20', pieces: '21', pack: '2', price: '25', volume: '200', hours: '2.5',
      say: 'तांदळाचे पीठ 60, नारळ आणि गूळ 180, गॅस 20, एका घाण्यात 21 मोदक, पॅकिंग 2, मोदक पात्र 1800, एक मोदक 25 ला विकते, महिन्याला 200, एका घाण्याला 2.5 तास' },
    hi: { product: 'मोदक', ing: [['चावल का आटा', '60'], ['नारियल और गुड़', '180']], once: ['स्टीमर', '1800'], fuel: '20', pieces: '21', pack: '2', price: '25', volume: '200', hours: '2.5',
      say: 'चावल का आटा 60, नारियल गुड़ 180, गैस 20, एक बार में 21 मोदक, पैकिंग 2, बर्तन 1800, एक मोदक 25 में बेचती हूँ, महीने में 200, एक बैच में 2.5 घंटे' },
  },
  clothing: {
    en: { product: 'blouse stitching', ing: [['lining cloth', '80'], ['thread and buttons', '20']], once: ['sewing machine', '8000'], fuel: '5', pieces: '1', pack: '5', price: '450', volume: '40', hours: '2',
      say: 'Lining cloth 80, thread and buttons 20, electricity 5, 1 piece at a time, packing 5, sewing machine 8000, I charge 450 for one, 40 a month, 2 hours each' },
    mr: { product: 'ब्लाउज शिलाई', ing: [['अस्तराचे कापड', '80'], ['धागा आणि बटणे', '20']], once: ['शिलाई मशीन', '8000'], fuel: '5', pieces: '1', pack: '5', price: '450', volume: '40', hours: '2',
      say: 'अस्तराचे कापड 80, धागा आणि बटणे 20, वीज 5, एका वेळी 1 ब्लाउज, पॅकिंग 5, शिलाई मशीन 8000, एका ब्लाउजचे 450 घेते, महिन्याला 40, एका ब्लाउजला 2 तास' },
    hi: { product: 'ब्लाउज़ सिलाई', ing: [['अस्तर का कपड़ा', '80'], ['धागा और बटन', '20']], once: ['सिलाई मशीन', '8000'], fuel: '5', pieces: '1', pack: '5', price: '450', volume: '40', hours: '2',
      say: 'अस्तर का कपड़ा 80, धागा और बटन 20, बिजली 5, एक बार में 1 ब्लाउज़, पैकिंग 5, सिलाई मशीन 8000, एक ब्लाउज़ के 450 लेती हूँ, महीने में 40, एक ब्लाउज़ में 2 घंटे' },
  },
  beauty: {
    en: { product: 'mehendi for one hand', ing: [['henna cones', '30'], ['oil and cotton', '10']], once: ['design book', '500'], fuel: '0', pieces: '1', pack: '0', price: '300', volume: '30', hours: '1',
      say: 'Henna cones 30, oil and cotton 10, design book 500 once, I charge 300 for one hand, 30 a month, 1 hour each' },
    mr: { product: 'एका हाताची मेहंदी', ing: [['मेहंदी कोन', '30'], ['तेल आणि कापूस', '10']], once: ['डिझाइनचे पुस्तक', '500'], fuel: '0', pieces: '1', pack: '0', price: '300', volume: '30', hours: '1',
      say: 'मेहंदी कोन 30, तेल आणि कापूस 10, डिझाइनचे पुस्तक एकदाच 500, एका हाताचे 300 घेते, महिन्याला 30, एका हाताला 1 तास' },
    hi: { product: 'एक हाथ की मेहंदी', ing: [['मेहंदी कोन', '30'], ['तेल और रुई', '10']], once: ['डिज़ाइन की किताब', '500'], fuel: '0', pieces: '1', pack: '0', price: '300', volume: '30', hours: '1',
      say: 'मेहंदी कोन 30, तेल और रुई 10, डिज़ाइन की किताब एक बार का 500, एक हाथ के 300 लेती हूँ, महीने में 30, एक हाथ में 1 घंटा' },
  },
  crafts: {
    en: { product: 'candles', ing: [['wax', '200'], ['wicks and colour', '50']], once: ['moulds', '1500'], fuel: '15', pieces: '20', pack: '5', price: '40', volume: '150', hours: '3',
      say: 'Wax 200, wicks and colour 50, gas 15, 20 candles in a batch, packing 5, moulds 1500 once, I sell one for 40, 150 a month, 3 hours a batch' },
    mr: { product: 'मेणबत्त्या', ing: [['मेण', '200'], ['वात आणि रंग', '50']], once: ['साचे', '1500'], fuel: '15', pieces: '20', pack: '5', price: '40', volume: '150', hours: '3',
      say: 'मेण 200, वात आणि रंग 50, गॅस 15, एका वेळी 20 मेणबत्त्या, पॅकिंग 5, साचे एकदाच 1500, एक मेणबत्ती 40 ला विकते, महिन्याला 150, एका वेळेला 3 तास' },
    hi: { product: 'मोमबत्तियाँ', ing: [['मोम', '200'], ['बत्ती और रंग', '50']], once: ['साँचे', '1500'], fuel: '15', pieces: '20', pack: '5', price: '40', volume: '150', hours: '3',
      say: 'मोम 200, बत्ती और रंग 50, गैस 15, एक बार में 20 मोमबत्ती, पैकिंग 5, साँचे एक बार का 1500, एक मोमबत्ती 40 में बेचती हूँ, महीने में 150, एक बार में 3 घंटे' },
  },
}
const kindOf = (s?: string | null): Kind => (s === 'clothing' || s === 'beauty' || s === 'crafts' ? s : s === 'other' ? 'crafts' : 'home_food')

export function Numbers() {
  const { token, lang } = useSession()
  const t = useT()
  // The form starts empty. Examples are grey hints only, so a figure she never said can
  // never reach the result or her PDFs. Product and monthly quantity come from her profile.
  const [kind, setKind] = useState<Kind>('home_food')
  const [service, setService] = useState(false)
  // She buys ready pieces (sarees, jewellery) and sells them on: a "batch" is one buying trip.
  const [resell, setResell] = useState(false)
  const [ready, setReady] = useState(false)
  const ex = EXAMPLES[kind][lang]
  const [product, setProduct] = useState('')
  const [ingredients, setIngredients] = useState<CostLine[]>([{ name: '', amount_inr: '' }])
  const [oneTime, setOneTime] = useState<CostLine[]>([{ name: '', amount_inr: '' }])
  const [fuel, setFuel] = useState('')
  const [pieces, setPieces] = useState('')
  const [packaging, setPackaging] = useState('')
  const [price, setPrice] = useState('')
  const [volume, setVolume] = useState('')
  const [hours, setHours] = useState('')
  const [heard, setHeard] = useState(false)
  const [out, setOut] = useState<CostingOut | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    if (!token) return
    api.me(token, lang).then(m => {
      const p = m?.profile
      setKind(kindOf(p?.sector)); setService(p?.sector === 'beauty')
      if (p?.product_summary) setProduct(p.product_summary)
      if (p?.expected_monthly_units) setVolume(String(p.expected_monthly_units))
    }).catch(() => undefined).finally(() => setReady(true))
  }, [token, lang])

  // Services: the "batch" is the customers one pack of materials lasts; she gives her
  // hours for one customer, and we send hours for the whole batch.
  const L = service ? { ...t, ingredients: t.svc.materials, pieces: t.svc.customers, price: t.svc.price, volume: t.svc.volume, oneTime: t.svc.oneTime, fuel: t.svc.electricity, hours: t.svc.hours }
    : resell ? { ...t, ingredients: t.resell.bought, pieces: t.resell.pieces, fuel: t.resell.travel, hours: t.resell.hours } : t

  // She says her costs; the server places each number in a field; she checks the form.
  // Anything she did not say is left empty for her to fill, never kept from before.
  async function onSaid(text: string) {
    if (!token) return
    setBusy(true); setError(null)
    try {
      const d = await api.extractCosts(token, text, lang, service)
      setIngredients(d.ingredients.length ? d.ingredients : [{ name: '', amount_inr: '' }])
      setOneTime(d.one_time_costs.length ? d.one_time_costs : [{ name: '', amount_inr: '' }])
      setFuel(d.fuel_per_batch_inr ?? '')
      setPieces(d.pieces_per_batch ? String(d.pieces_per_batch) : '')
      setPackaging(d.packaging_per_piece_inr ?? '')
      setPrice(d.price_per_piece_inr ?? '')
      if (d.monthly_volume) setVolume(String(d.monthly_volume))
      setHours(d.hours_per_batch ?? '')
      setOut(null); setHeard(true)
    } catch { setError(t.error) } finally { setBusy(false) }
  }

  const missing = [!product.trim() && t.product, !price && L.price, !pieces && L.pieces, !volume && L.volume].filter(Boolean) as string[]

  async function calc() {
    if (!token || missing.length) return
    setBusy(true); setError(null)
    const batchHours = Number(hours) > 0 ? (service ? String(Number(hours) * Number(pieces)) : hours) : null
    try {
      setOut(await api.costing(token, product, {
        ingredients: ingredients.filter(l => l.name && l.amount_inr),
        one_time_costs: oneTime.filter(l => l.name && l.amount_inr),
        fuel_per_batch_inr: fuel || '0', pieces_per_batch: Number(pieces), packaging_per_piece_inr: service ? '0' : packaging || '0',
        price_per_piece_inr: price, monthly_volume: Number(volume || 0),
        ...(batchHours ? { hours_per_batch: batchHours } : {}),
      }, lang, service))
    } catch { setError(t.error) } finally { setBusy(false) }
  }

  const r = out?.result
  // Services use little material, so a high margin is normal there (tailor 92% in review).
  const odd = r && (Number(r.margin_pct) < 0 || Number(r.margin_pct) > (service ? 98 : 85))
  const blanks = [!fuel && L.fuel, !service && !packaging && t.packaging].filter(Boolean) as string[]
  const noOneTime = r && Number(r.one_time_total_inr) <= 0
  if (!ready) return <main className="screen"><header className="band"><h2>{t.numbers}</h2><p>{t.numbersSub}</p></header><Skeleton cards={2} /></main>
  return (
    <main className="screen">
      <header className="band"><h2>{t.numbers}</h2><p>{t.numbersSub}</p></header>
      <div className="card">
        <p className="muted">{t.sayCosts}</p>
        <VoiceInput onText={onSaid} busy={busy} placeholder={ex.say} />
        {heard && <p className="note">{t.checkCosts}</p>}
      </div>
      <div className="card">
        <p className="muted">{t.examplesGrey}</p>
        <label className="check"><input type="checkbox" checked={service} onChange={e => { setService(e.target.checked); setResell(false); setOut(null) }} /> {t.svc.toggle}</label>
        <label className="check"><input type="checkbox" checked={resell} onChange={e => { setResell(e.target.checked); setService(false); setOut(null) }} /> {t.resell.toggle}</label>
        <label className="field">{t.product}<input value={product} placeholder={ex.product} onChange={e => setProduct(e.target.value)} /></label>
        <Lines label={L.ingredients} lines={ingredients} hint={ex.ing} onChange={setIngredients} />
        <label className="field">{L.fuel}<input inputMode="decimal" value={fuel} placeholder={ex.fuel} onChange={e => setFuel(e.target.value.replace(/[^\d.]/g, ''))} /></label>
        <label className="field">{L.pieces}<input inputMode="numeric" value={pieces} placeholder={ex.pieces} onChange={e => setPieces(e.target.value.replace(/\D/g, ''))} /></label>
        {!service && <label className="field">{t.packaging}<input inputMode="decimal" value={packaging} placeholder={ex.pack} onChange={e => setPackaging(e.target.value.replace(/[^\d.]/g, ''))} /></label>}
        <Lines label={L.oneTime} lines={oneTime} hint={[ex.once]} onChange={setOneTime} />
        <label className="field">{L.price}<input inputMode="decimal" value={price} placeholder={ex.price} onChange={e => setPrice(e.target.value.replace(/[^\d.]/g, ''))} /></label>
        <label className="field">{L.volume}<input inputMode="numeric" value={volume} placeholder={ex.volume} onChange={e => setVolume(e.target.value.replace(/\D/g, ''))} /></label>
        <label className="field">{L.hours}<input inputMode="decimal" value={hours} placeholder={ex.hours} onChange={e => setHours(e.target.value.replace(/[^\d.]/g, ''))} /></label>
        {missing.length > 0 && <p className="note">{t.fillFirst} {missing.join(', ')}</p>}
        {error && <p className="error">{error}</p>}
        <button className="primary" onClick={calc} disabled={busy || missing.length > 0}>{t.calculate}</button>
      </div>

      {r && (
        <div className="card">
          {odd && <p className="error">{t.checkOdd}</p>}
          {blanks.length > 0 && <p className="note">{t.blankZero} {blanks.join(', ')}</p>}
          {out?.explanation && (
            <div className="card-head"><p className="big">{out.explanation}</p><SpeakButton text={out.explanation} small /></div>
          )}
          <dl className="nums">
            <dt>{service ? t.svc.costPer : t.costPerPiece}</dt><dd>{inr(r.variable_cost_per_piece_inr)}</dd>
            <dt>{service ? t.svc.keepPer : t.keepPerPiece}</dt><dd>{inr(r.contribution_per_piece_inr)}</dd>
            <dt>{t.margin}</dt><dd>{r.margin_pct}%</dd>
            {!noOneTime && <><dt>{service ? t.svc.breakeven : t.breakeven}</dt><dd>{r.breakeven_units ?? '-'}</dd></>}
            <dt>{t.monthlyProfit}</dt><dd>{inr(r.monthly_profit_inr)}</dd>
            <dt>{t.cashNeeded}</dt><dd>{inr(r.cash_needed_inr)}</dd>
            {r.earning_per_hour_inr !== null && <>
              <dt>{t.hoursMonth}</dt><dd>{r.hours_per_month}</dd>
              <dt>{t.perHour}</dt><dd>{inr(r.earning_per_hour_inr)}</dd>
            </>}
          </dl>
          {r.earning_per_hour_inr !== null && <p className="muted">{t.perHourNote}</p>}
          <h3>{t.whatIf}</h3>
          <dl className="nums">
            {r.scenarios.map(s => <Fragment key={s.key}><dt>{t.scen[s.key]}</dt><dd>{inr(s.monthly_profit_inr)}</dd></Fragment>)}
          </dl>
          <p className="note-plain"><Icon name="lock" size={16} /> {t.verifiedMaths}</p>
          <Link className="primary button-link" to="/sell">{t.nextSell}</Link>
        </div>
      )}
    </main>
  )
}
