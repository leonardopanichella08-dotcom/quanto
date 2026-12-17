import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { Fold, Info } from './ui'
import TutorialVideo from './TutorialVideo'
import { AlertTriangle, CheckCircle2, Loader2, Trash2 } from 'lucide-react'
import { api } from '../lib/api'
import { fmtEur, fmtNum, quanti } from '../lib/format'
import NumberInput from './NumberInput'
import { fmtTok } from './Tokens'
import { flashTo, takePublishRequest } from '../lib/nav'
import Guide from './Guide'
import AgentBar from './AgentBar'

const COLORS = ['#38bdf8', '#34d399', '#a78bfa', '#f472b6', '#fbbf24', '#fb7185', '#94a3b8', '#d4d4d8']
const BY_CATEGORY = { PERSONNEL: 'personnel_pct', CAPITAL_ASSETS: 'assets_pct', CONSULTING: 'consulting_pct', OVERHEAD: 'overhead_pct', TRAINING: 'training_pct' }
const CONF = { ALTA: 'bg-emerald-500/15 text-emerald-700 border-emerald-500/30', MEDIA: 'bg-sky-500/15 text-sky-700 border-sky-500/30', BASSA: 'bg-amber-500/15 text-amber-700 border-amber-500/30' }
const pct = (v) => `${fmtNum((v || 0) * 100, 1)}%`

function ShareBar({ shares, meta, height = 'h-5' }) {
  return (
    <div className={`flex ${height} rounded overflow-hidden bg-tint-2`} role="img" aria-label={meta.map((m) => `${m.label} ${pct(shares[m.key])}`).join(', ')}>
      {meta.map((m, i) => shares[m.key] > 0 && <div key={m.key} title={`${m.label}: ${pct(shares[m.key])}`} style={{ width: `${shares[m.key] * 100}%`, background: COLORS[i % COLORS.length] }} />)}
    </div>
  )
}

/** Il budget (consigliato o tuo) contro le regole di quota del bando: categorie ammesse, tetto sulle consulenze, forfait. Se sfora, la versione già dentro i tetti. */
function RulesCheck({ check, meta, who, onUse }) {
  if (!check) return null
  if (!check.available) return <p className="text-[11px] text-mute leading-relaxed">{check.message}</p>
  const bad = check.checks.filter((c) => !c.ok)
  if (check.outcome === 'CONFORME') return <p className="text-xs text-emerald-700 flex gap-1.5"><CheckCircle2 className="w-3.5 h-3.5 mt-0.5 shrink-0" />{who} rispetta le regole di quota del bando.</p>
  return (
    <div className="p-3 rounded-xl border border-amber-500/30 bg-amber-500/5 text-xs text-ink-2 space-y-1.5">
      <p className="font-medium text-amber-700 inline-flex items-center gap-1.5"><AlertTriangle className="w-3.5 h-3.5" />{who} non rispetta tutte le regole del bando</p>
      {bad.map((c) => <p key={c.rule}><span className="font-medium text-ink">{c.rule}:</span> {c.detail}.</p>)}
      {check.fitted && (
        <div className="space-y-1.5 pt-1">
          <p>Versione che le rispetta: {meta.filter((m) => Math.abs((check.fitted[m.key] || 0) * 100 - 0) > 0.05).map((m) => `${m.label.toLowerCase()} ${pct(check.fitted[m.key])}`).join(' · ')}.</p>
          {onUse && <button className="btn !py-1" onClick={() => onUse(check.fitted)}>Parti da questa versione</button>}
        </div>
      )}
    </div>
  )
}

function Legend({ meta }) {
  return <div className="flex flex-wrap gap-x-3 gap-y-1 text-[11px] text-ink-2">{meta.map((m, i) => <span key={m.key} className="inline-flex items-center gap-1.5"><i className="w-2.5 h-2.5 rounded-sm" style={{ background: COLORS[i % COLORS.length] }} />{m.label}</span>)}</div>
}

/** Quote del budget che hai già controllato nel Budget, per categoria (importi ammessi dal server): servono come punto di partenza, non sono un calcolo nuovo. */
function sharesOfValidation(validation) {
  if (!validation?.items?.length) return null
  const tot = {}
  validation.items.forEach((i) => { const k = BY_CATEGORY[i.category]; if (k) tot[k] = (tot[k] || 0) + i.computed_cost_eur })
  const sum = Object.values(tot).reduce((a, b) => a + b, 0)
  return sum ? { shares: Object.fromEntries(Object.entries(tot).map(([k, v]) => [k, Math.round((v / sum) * 1000) / 10])), total: Math.round(sum) } : null
}

const bonus = 0.5

export default function Confronto({ validation, client, bando }) {
  const [meta, setMeta] = useState(null)
  const [bandi, setBandi] = useState([])
  const [affini, setAffini] = useState(null)             // bandi affini al lavoro: {options, note}
  const [searchQ, setSearchQ] = useState('')
  const [searchRes, setSearchRes] = useState([])
  const [extra, setExtra] = useState([])                 // bandi cercati per nome e scelti a mano
  const [engine, setEngine] = useState('COLLETTIVO')
  const [restored, setRestored] = useState(false)
  const [mine, setMine] = useState([])
  const [niches, setNiches] = useState([])
  const [learning, setLearning] = useState(null)
  const [ateco, setAteco] = useState('')
  const [bandoId, setBandoId] = useState('')
  const [size, setSize] = useState('')
  const [region, setRegion] = useState('')
  const [rec, setRec] = useState(null)
  const [recError, setRecError] = useState(null)
  const [form, setForm] = useState({ shares: {}, total: '', outcome: 'BOZZA', score: '', note: '', shared: false })                   // lo standard è lo studio: si pubblica per tutti solo se lo si sceglie
  const [saving, setSaving] = useState(false)
  const [msg, setMsg] = useState(null)
  const [error, setError] = useState(null)
  const seq = useRef(0)
  const [fold, setFold] = useState({})                // le sezioni di consultazione restano chiuse finché non servono
  const toggleFold = (k) => setFold((f) => ({ ...f, [k]: !f[k] }))
  const fromBudget = useMemo(() => sharesOfValidation(validation), [validation])
  const published = useRef(false)                     // arrivo dal Budget: bando e quote del budget controllato non devono essere sovrascritti dalle scelte salvate prima

  // «Pubblica questo budget» dal Budget: le quote del budget controllato si compilano da sole e si arriva al riquadro in alto
  useEffect(() => {
    if (!restored) return undefined
    const go = () => {
      if (!takePublishRequest()) return
      published.current = true
      if (bando?.bando_id) {                           // il bando del budget che si sta confrontando, anche se non è tra gli affini
        setBandoId(bando.bando_id)
        setExtra((e) => (e.some((x) => x.bando_id === bando.bando_id) ? e : [...e, { bando_id: bando.bando_id, name: bando.name, tag: 'dal Budget' }]))
      }
      if (fromBudget) setForm((f) => ({ ...f, shares: fromBudget.shares, total: String(fromBudget.total), shared: true }))          // dal Budget si è premuto «Pubblica per tutti»: la scelta è già fatta
      flashTo('pubblica')
    }
    go()
    window.addEventListener('quanto-publish-goto', go)
    return () => window.removeEventListener('quanto-publish-goto', go)
  }, [restored, fromBudget, bando])

  const refresh = useCallback(async () => {
    const [m, n, l] = await Promise.all([api.templatesMine(), api.templateNiches(engine), api.templateLearning(engine)])
    setMine(m); setNiches(n); setLearning(l)
  }, [engine])

  useEffect(() => {
    (async () => {
      try {
        const [mt, bl, ov, st] = await Promise.all([api.templateMeta(), api.bandi(), api.profile().catch(() => null), api.clientState('confronto').catch(() => ({ value: null }))])
        setMeta(mt); setBandi(bl.filter((b) => b.curated || b.rules_count || b.requirements_count).sort((a, b) => a.name.localeCompare(b.name)))
        const f = ov?.fields || []
        const get = (k) => f.find((x) => x.key === k)?.value
        const v = st?.value
        setAteco(v?.ateco || (get('ateco_code') ? String(get('ateco_code')) : client?.ateco_code || ''))
        setRegion(v?.region || (get('region') ? String(get('region')) : ''))
        setSize(v?.size || ov?.size?.code || '')
        if (v?.engine) setEngine(v.engine)
        if (!published.current) {                     // le scelte salvate valgono solo se non si è appena arrivati dal Budget con un budget da confrontare
          if (v?.bandoId) setBandoId(v.bandoId)
          if (v?.extra) setExtra(v.extra)
          if (v?.form) setForm(v.form)
        }
        setRestored(true)
      } catch (e) { setError(e.message); setRestored(true) }
    })()
  }, [client?.id])        // eslint-disable-line react-hooks/exhaustive-deps
  // i bandi affini al lavoro (stessa logica dell'Allocazione): solo quelli che l'azienda può davvero fare, per evitare errori di scelta
  useEffect(() => {
    if (!restored) return
    api.profileMatch(new Date().getFullYear() + 1, {}).then((r) => {
      const studied = r.matching.results.filter((x) => x.fit !== 'NON_ADATTO').map((x) => ({ bando_id: x.bando_id, name: x.name, tag: x.fit === 'ADATTO' ? 'adatto' : 'da verificare' }))
      const cat = (r.matching.catalog?.items || []).filter((x) => x.affinity !== 'BASSA').slice(0, 40).map((x) => ({ bando_id: x.bando_id, name: x.name, tag: `catalogo · ${x.affinity === 'ALTA' ? 'molto affine' : 'affine'}` }))
      setAffini({ options: [...studied, ...cat], note: null })
    }).catch(() => setAffini({ options: null, note: 'Per vedere solo i bandi affini servono i bilanci del lavoro: completa il profilo. Intanto sono elencati i bandi già studiati.' }))
  }, [restored])
  // scelte e consigli per lavoro: salvati da soli
  useEffect(() => {
    if (!restored) return undefined
    const t = setTimeout(() => { api.saveClientState('confronto', { ateco, region, size, bandoId, engine, extra, form }).catch(() => {}) }, 800)
    return () => clearTimeout(t)
  }, [restored, ateco, region, size, bandoId, engine, extra, form])
  useEffect(() => { if (restored) refresh().catch((e) => setError(e.message)) }, [restored, engine, refresh])
  // ricerca di un altro bando per nome (se il cliente ha partecipato a un bando non tra gli affini)
  useEffect(() => {
    if (searchQ.trim().length < 3) { setSearchRes([]); return undefined }
    const t = setTimeout(() => { api.bandiSearch(searchQ.trim()).then((r) => setSearchRes((r.matches || []).slice(0, 8))).catch(() => setSearchRes([])) }, 350)
    return () => clearTimeout(t)
  }, [searchQ])

  const ask = useCallback(async (draft) => {
    if (!ateco && !bandoId) { setRec(null); return }
    const id = ++seq.current
    setRecError(null)
    try {
      const r = await api.templateRecommend({ ateco_code: ateco || undefined, bando_id: bandoId || undefined, engine, ...(draft ? { draft } : {}) })
      if (id === seq.current) setRec(r)
    } catch (e) { if (id === seq.current) { setRec(null); setRecError(e.message) } }
  }, [ateco, bandoId, engine])
  useEffect(() => { if (!restored) return undefined; const t = setTimeout(() => ask(), 350); return () => clearTimeout(t) }, [ask, mine.length, restored])

  const draftPct = useMemo(() => Object.fromEntries(Object.entries(form.shares).filter(([, v]) => v !== '' && !Number.isNaN(Number(v))).map(([k, v]) => [k, Number(v) / 100])), [form.shares])
  const sum = Object.values(draftPct).reduce((a, b) => a + b, 0)
  const setShare = (k, v) => setForm((f) => ({ ...f, shares: { ...f.shares, [k]: v } }))

  const save = async () => {
    setSaving(true); setError(null); setMsg(null)
    try {
      const shared = form.shared !== false
      const body = { ateco_code: ateco, bando_id: bandoId, shares: draftPct, outcome: form.outcome, note: form.note, shared,
        ...(form.total ? { total_eur: Number(form.total) } : {}), ...(form.score !== '' ? { score: Number(form.score) } : {}), ...(size ? { company_size: size } : {}), ...(region ? { region } : {}) }
      const t = await api.createTemplate(body)
      const gain = t.bonus?.granted ? ` Hai messo da parte +${fmtTok(t.bonus.granted)} token per il futuro.` : (shared && t.bonus?.reason ? ` ${t.bonus.reason}` : '')
      setMsg(`${shared ? `Pubblicato (${t.niche}): ora allena il motore collettivo, in forma anonima.` : `Salvato nello studio (${t.niche}): allena solo il tuo motore interno.`}${gain}${t.distance != null ? ` Questo budget distava il ${fmtNum(t.distance * 100, 1)}% dal consiglio di prima.` : ''}`)
      window.dispatchEvent(new Event('quanto-tokens-changed'))
      await refresh(); await ask()
    } catch (e) { setError(e.message) } finally { setSaving(false) }
  }
  const togglePublish = async (t) => {
    try {
      const r = await api.patchTemplate(t.id, { shared: !t.shared })
      setMsg(!t.shared ? (r.bonus?.granted ? `Pubblicato per tutti. Hai messo da parte +${fmtTok(r.bonus.granted)} token per il futuro.` : `Pubblicato per tutti.${r.bonus?.reason ? ` ${r.bonus.reason}` : ''}`) : 'Ora resta solo nello studio.')
      window.dispatchEvent(new Event('quanto-tokens-changed'))
      await refresh(); await ask()
    } catch (e) { setError(e.message) }
  }
  const setOutcome = async (t, outcome) => { try { await api.patchTemplate(t.id, { outcome }); await refresh(); await ask() } catch (e) { setError(e.message) } }
  const remove = async (t) => { if (!window.confirm('Eliminare questo template?')) return; try { await api.deleteTemplate(t.id); await refresh(); await ask() } catch (e) { setError(e.message) } }

  const bandoOptions = useMemo(() => {
    const base = affini?.options || bandi.map((b) => ({ bando_id: b.bando_id, name: b.name, tag: '' }))
    const seen = new Set(base.map((o) => o.bando_id))
    return [...base, ...extra.filter((e) => !seen.has(e.bando_id))]
  }, [affini, bandi, extra])
  if (!meta) return <div className="space-y-6"><Guide page="pattern" />{error ? <p className="text-xs text-red-700">{error}</p> : <p className="text-xs text-mute flex items-center gap-2"><Loader2 className="w-3.5 h-3.5 animate-spin" />Carico…</p>}</div>
  const shareMeta = meta.shares
  const bandoName = (id) => bandoOptions.find((b) => b.bando_id === id)?.name || bandi.find((b) => b.bando_id === id)?.name || id

  const okShares = sum > 0 && Math.abs(sum - 1) <= 0.0205
  const waiting = mine.filter((t) => t.outcome === 'PRESENTATO').length
  const needs = [
    (!ateco || !bandoId) && 'Indica il codice ATECO e il bando nel riquadro «Salva il tuo budget».',
    ateco && bandoId && !okShares && 'Compila le quote del tuo budget (devono fare 100%) per vedere quanto ti discosti dal consiglio e per pubblicarlo.',
    waiting > 0 && `${waiting === 1 ? '1 budget presentato aspetta' : `${waiting} budget presentati aspettano`} l’esito: quando il bando risponde, indicalo in «I template del tuo studio» e il consiglio migliora.`,
  ].filter(Boolean)
  const verdict = rec?.status === 'OK' && rec.rules_check?.available ? (rec.rules_check.outcome === 'CONFORME' ? ' Il consiglio rispetta le regole di quota del bando.' : (rec.rules_check.fitted ? ' Il consiglio non rispetta tutte le regole del bando: ho preparato la versione che le rispetta.' : ' Il consiglio non rispetta tutte le regole del bando.')) : ''
  const agent = (
    <AgentBar current="pattern"
      did={rec?.status === 'OK' ? `Ho cercato budget simili al tuo: ${quanti(rec.real_templates, 'reale', 'reali')}${rec.example_templates ? ` e ${quanti(rec.example_templates, 'esempio', 'esempi')}` : ''} (${rec.basis_label}).` : (rec?.status === 'NO_DATA' ? 'Ho cercato budget simili al tuo ma ce ne sono ancora pochi.' : null)}
      found={rec?.status === 'OK' ? `Fiducia ${rec.confidence.toLowerCase()}.${rec.comparison ? ` Il tuo budget dista il ${fmtNum(rec.comparison.distance * 100, 1)}% dal consiglio.` : ''}${verdict}` : (rec?.status === 'NO_DATA' ? 'Servono almeno 3 budget simili per dare un consiglio: ogni budget che pubblichi lo avvicina.' : null)}
      need={needs.length ? <span className="space-y-1 block">{needs.map((n) => <span key={n} className="block">{n}</span>)}</span> : null}
      busy={saving}
      next={{ label: ateco && bandoId && okShares ? (form.shared !== false ? 'Pubblica per tutti' : 'Salva nello studio') : 'Vai al riquadro per salvare', onClick: () => (ateco && bandoId && okShares ? save() : flashTo('pubblica')) }} />
  )

  return (
    <div className="space-y-6">
      {agent}
      <Guide page="pattern" />
      {error && <div className="p-3 rounded-xl border border-red-500/30 text-red-700 text-xs">{error}</div>}

      <section id="pubblica" className="rounded-3xl border border-emerald-500/40 bg-emerald-500/[0.04] ring-1 ring-emerald-500/20 p-6 space-y-5 scroll-mt-20">
        <div className="flex flex-wrap items-start gap-3">
          <div className="min-w-0 flex-1">
            <h3 className="text-lg font-semibold tracking-tight">Salva il tuo budget</h3>
            <p className="text-sm text-ink-2 mt-1 max-w-xl">Di base resta nel tuo studio. Se lo pubblichi per tutti, in forma anonima, allena il motore di QUANTO e ti mette da parte {fmtTok(bonus)} token.</p>
          </div>
        </div>
        <div className="grid sm:grid-cols-2 gap-3" role="radiogroup" aria-label="Chi vede questo budget">
          {[[false, 'Solo nel mio studio', 'Lo standard. Resta tuo e allena solo il motore interno dello studio.', null],
            [true, 'Per tutti', 'Anonimo: niente ragione sociale né partita IVA. Allena il motore collettivo. Oggi i token sono illimitati: il premio si mette da parte e varrà in futuro.', `+${fmtTok(bonus)} token`]].map(([val, title, text, tag]) => (
            <button key={String(val)} type="button" role="radio" aria-checked={(form.shared !== false) === val} onClick={() => setForm({ ...form, shared: val })}
              className={`text-left rounded-2xl p-4 transition space-y-1 ${(form.shared !== false) === val ? 'bg-white border-2 border-ink shadow-sm' : 'bg-white/50 border border-line hover:border-line-strong'}`}>
              <span className="flex items-center gap-2 text-sm font-semibold text-ink"><span className={`w-4 h-4 rounded-full border-2 inline-flex items-center justify-center ${(form.shared !== false) === val ? 'border-ink' : 'border-line-strong'}`}>{(form.shared !== false) === val && <span className="w-2 h-2 rounded-full bg-ink" />}</span>{title}
                {tag && <span className="ml-auto px-2 py-0.5 rounded-full bg-emerald-600 text-white text-[11px] font-semibold whitespace-nowrap">{tag}</span>}</span>
              <span className="block text-xs text-ink-2 leading-relaxed pl-6">{text}</span>
            </button>
          ))}
        </div>
        <Info label="Perché pubblicare e cosa si condivide">
          <p>Il motore collettivo è ciò che rende QUANTO più utile di un foglio di calcolo: impara da tanti budget e dice come li hanno composti le aziende simili. Più studi pubblicano, più il consiglio è preciso, anche per i tuoi clienti.</p>
          <p><strong className="text-ink">Si condivide solo</strong>: nicchia (codice ATECO), bando, Regione, dimensione, ripartizione in percentuali ed esito. Mai ragione sociale, partita IVA, importi di una persona né la nota. Dei budget degli altri studi si usano solo gruppi di almeno 3.</p>
          <p><strong className="text-ink">Il premio</strong> è di {fmtTok(bonus)} token, una volta per cliente e bando e al massimo 10 al mese. Per averlo il budget deve essere di un lavoro (un cliente). «Solo nel mio studio» è lo standard e non dà premi: alimenta soltanto il motore interno. Puoi pubblicarlo dopo dall’elenco in fondo e il premio arriva allora. Finché QUANTO è gratuito i token premio si mettono da parte: li vedi nel Profilo, alla voce Token.</p>
        </Info>
        <div className="rounded-2xl bg-white/70 p-4 space-y-3">
          <div className="grid sm:grid-cols-4 gap-3">
            <label className="space-y-1"><span className="label">Codice ATECO del lavoro</span><input className="field" value={ateco} onChange={(e) => setAteco(e.target.value)} placeholder="es. 01.11 o 62.01" /></label>
            <label className="space-y-1 sm:col-span-2"><span className="label">Bando scelto (solo quelli affini a questa azienda)</span>
              <select className="field" value={bandoId} onChange={(e) => setBandoId(e.target.value)}>
                <option value="">— scegli il bando —</option>
                {bandoId && !bandoOptions.some((o) => o.bando_id === bandoId) && <option value={bandoId}>{bandoName(bandoId)}</option>}
                {bandoOptions.map((o) => <option key={o.bando_id} value={o.bando_id}>{o.name}{o.tag ? ` — ${o.tag}` : ''}</option>)}
              </select></label>
            <label className="space-y-1"><span className="label">Dimensione</span>
              <select className="field" value={size} onChange={(e) => setSize(e.target.value)}><option value="">—</option><option value="MICRO">Microimpresa</option><option value="SMALL">Piccola</option><option value="MEDIUM">Media</option><option value="LARGE">Grande</option></select></label>
          </div>
          {affini?.note && <p className="text-[11px] text-amber-700">{affini.note}</p>}
          <div className="space-y-1.5">
            <label className="space-y-1 block"><span className="label">Il cliente ha partecipato a un altro bando? Cercalo per nome</span>
              <input className="field" value={searchQ} onChange={(e) => setSearchQ(e.target.value)} placeholder="es. Resto al Sud, Voucher digitalizzazione, Transizione 5.0…" /></label>
            {searchRes.length > 0 && (
              <ul className="rounded-xl border border-line bg-field divide-y divide-line text-xs">
                {searchRes.map((m) => (
                  <li key={m.bando_id}><button className="w-full text-left px-3 py-2 hover:bg-white/60 flex flex-wrap items-center gap-2" onClick={() => { setExtra((e) => (e.some((x) => x.bando_id === m.bando_id) ? e : [...e, { bando_id: m.bando_id, name: m.name, tag: 'scelto a mano' }])); setBandoId(m.bando_id); setSearchQ(''); setSearchRes([]) }}>
                    <span className="text-ink-2 min-w-0 flex-1 break-words">{m.name}</span><span className="text-[10px] text-mute">{m.issuer || ''}</span></button></li>
                ))}
              </ul>
            )}
          </div>
        </div>
        <div className="space-y-4">
        <div className="flex flex-wrap gap-2">
          {fromBudget && <button className="btn" onClick={() => setForm((f) => ({ ...f, shares: fromBudget.shares, total: String(fromBudget.total) }))}>Parti dal budget che hai controllato</button>}
          {rec?.status === 'OK' && <button className="btn" onClick={() => setForm((f) => ({ ...f, shares: Object.fromEntries(Object.entries(rec.recommended).map(([k, v]) => [k, Math.round(v * 1000) / 10])) }))}>Parti dal consiglio</button>}
          {sum > 0 && Math.abs(sum - 1) > 0.0005 && <button className="btn" onClick={() => setForm((f) => ({ ...f, shares: Object.fromEntries(Object.entries(draftPct).map(([k, v]) => [k, Math.round((v / sum) * 1000) / 10])) }))}>Porta a 100%</button>}
        </div>
        <div className="grid sm:grid-cols-4 gap-3">
          {shareMeta.map((m) => <label key={m.key} className="space-y-1"><span className="label">{m.label} %</span><NumberInput min="0" max="100" value={form.shares[m.key] ?? ''} onChange={(e) => setShare(m.key, e.target.value)} /></label>)}
        </div>
        {sum > 0 && <div className="space-y-1.5"><ShareBar shares={draftPct} meta={shareMeta} /><p className={`text-[11px] ${Math.abs(sum - 1) <= 0.0205 ? 'text-ink-2' : 'text-amber-700'}`}>Totale {pct(sum)}{Math.abs(sum - 1) > 0.0205 ? ' — deve fare 100%' : ''}</p></div>}
        {rec?.status === 'OK' && sum > 0 && Math.abs(sum - 1) <= 0.0205 && (
          <button className="text-xs underline text-ink-2 text-left" onClick={() => ask(draftPct)}>Confronta con il consiglio</button>
        )}
        {rec?.comparison && <p className="text-xs text-ink-2 leading-relaxed p-3 rounded-xl bg-field border border-line">{rec.comparison.message}</p>}
        {rec?.comparison?.rules_check?.available && <RulesCheck check={rec.comparison.rules_check} meta={shareMeta} who="Il tuo budget" onUse={(f) => setForm((x) => ({ ...x, shares: Object.fromEntries(Object.entries(f).map(([k, v]) => [k, Math.round(v * 1000) / 10])) }))} />}
        <label className="space-y-1 block sm:max-w-xs"><span className="label">Esito</span><select className="field" value={form.outcome} onChange={(e) => setForm({ ...form, outcome: e.target.value })}>{meta.outcomes.map((o) => <option key={o.key} value={o.key}>{o.label}</option>)}</select></label>
        <div>
          <button type="button" className="text-xs underline text-ink-2" onClick={() => toggleFold('altri')} aria-expanded={!!fold.altri}>{fold.altri ? 'Nascondi gli altri dati' : 'Aggiungi altri dati (facoltativi: importo, punteggio, regione, nota)'}</button>
          <div className={fold.altri ? 'mt-3 space-y-3' : 'hidden'}>
            <div className="grid sm:grid-cols-3 gap-3">
              <label className="space-y-1"><span className="label">Importo del budget (€)</span><NumberInput min="0" value={form.total} onChange={(e) => setForm({ ...form, total: e.target.value })} /></label>
              <label className="space-y-1"><span className="label">Punteggio</span><NumberInput min="0" value={form.score} onChange={(e) => setForm({ ...form, score: e.target.value })} /></label>
              <label className="space-y-1"><span className="label">Regione</span><input className="field" value={region} onChange={(e) => setRegion(e.target.value)} /></label>
            </div>
            <label className="space-y-1 block"><span className="label">Nota (resta tua)</span><input className="field" maxLength={500} value={form.note} onChange={(e) => setForm({ ...form, note: e.target.value })} placeholder="Per esempio: progetto di meccanizzazione, cofinanziamento 40%" /></label>
          </div>
        </div>
        </div>
        <div className="flex flex-wrap items-center gap-3">
          <button className="btn-primary" disabled={saving || !ateco || !bandoId || Math.abs(sum - 1) > 0.0205} onClick={save}>{saving && <Loader2 className="w-3.5 h-3.5 animate-spin" />}{form.shared !== false ? `Pubblica per tutti · +${fmtTok(bonus)} token` : 'Salva solo nello studio'}</button>
          {(!ateco || !bandoId) && <span className="text-xs text-mute">Indica il codice ATECO e il bando.</span>}
        </div>
        {msg && <p className="text-xs text-emerald-700 leading-relaxed">{msg}</p>}
      </section>

      <TutorialVideo id="T15" />

      <div className="card p-5 space-y-3">
        <div className="flex flex-wrap items-center gap-3">
          <div className="min-w-0 flex-1"><span className="label">Con quale motore ti confronti</span>
            <Info label="Come funziona">Il collettivo lavora sui budget pubblicati per tutti, in forma anonima. L’interno lavora solo sui template del tuo studio, anche quelli non pubblicati.</Info></div>
          <div className="inline-flex rounded-xl border border-line overflow-hidden" role="group" aria-label="Motore di confronto">
            {[['COLLETTIVO', 'Collettivo'], ['INTERNO', 'Interno dello studio']].map(([k, l]) => (
              <button key={k} aria-pressed={engine === k} onClick={() => setEngine(k)} className={`px-3.5 py-2 text-xs font-medium transition ${engine === k ? 'bg-liquid text-ink' : 'text-ink-2 hover:bg-field'}`}>{l}</button>
            ))}
          </div>
        </div>
      </div>

      {learning && (
        <Fold id="fold-learning" title="Come sta imparando l’algoritmo" summary={`${engine === 'INTERNO' ? 'Motore interno' : 'Motore collettivo'} · ${quanti(learning.templates_pool, 'template reale', 'template reali')} · ${learning.niches} nicchie · ${quanti(learning.bandi, 'bando', 'bandi')}${engine !== 'INTERNO' && learning.examples?.count ? ` · ${quanti(learning.examples.count, 'esempio', 'esempi')}` : ''}`}
          open={!!fold.learning} onToggle={() => toggleFold('learning')}>
          <div className="flex flex-wrap gap-x-8 gap-y-2 pt-3">
            {[['Template tuoi', learning.templates_mine], [engine === 'INTERNO' ? 'Nel motore' : 'Nel campione', learning.templates_pool], ['Nicchie', learning.niches], ['Bandi', learning.bandi], ['Ammessi', learning.outcomes.AMMESSO], ...(engine === 'INTERNO' ? [] : [['Esempi', learning.examples?.count || 0]])].map(([l, v]) => (
              <div key={l}><span className="label">{l}</span><div className="text-xl font-display font-semibold tabular-nums">{v}</div></div>
            ))}
          </div>
          <p className="text-[11px] text-ink-2 leading-relaxed">{learning.feedback.message} Più template e più esiti inserisci, più il consiglio diventa preciso: si ricalcola da solo a ogni salvataggio.</p>
          {engine !== 'INTERNO' && learning.examples?.count > 0 && (
            <Info label="Cosa sono gli esempi">{learning.examples.count} budget costruiti sulle regole di {quanti(learning.examples.bandi, 'bando', 'bandi')} e verificati con esse ({learning.examples.conformi} conformi, {learning.examples.con_riduzioni} con riduzioni, {learning.examples.non_conformi} non conformi). Non sono budget di aziende reali e non hanno un esito di bando: servono a far partire il consiglio. Pesano la metà e escono dal calcolo quando in un gruppo ci sono {quanti(learning.examples.fade_at, 'template reale', 'template reali')}.</Info>
          )}
        </Fold>
      )}

      <Fold id="consiglio" title="Il budget consigliato" open={!!fold.consiglio} onToggle={() => toggleFold('consiglio')}
        summary={rec?.status === 'OK' ? `Fiducia ${rec.confidence.toLowerCase()} · ${quanti(rec.real_templates, 'reale', 'reali')}${rec.example_templates ? ` + ${quanti(rec.example_templates, 'esempio', 'esempi')}` : ''} · ${rec.basis_label}` : rec?.status === 'NO_DATA' ? 'Ancora pochi dati' : (ateco || bandoId ? 'Calcolo…' : 'Scegli nicchia e bando nel riquadro in alto')}>
        <div className="space-y-4 pt-3">
        <div>
          <p className="text-xs text-ink-2 mt-1">{ateco || bandoId ? <>Per ATECO <span className="font-medium text-ink">{ateco || '—'}</span> e il bando <span className="font-medium text-ink">{bandoId ? bandoName(bandoId) : '—'}</span>.</> : 'Indica il codice ATECO e il bando nel riquadro «Salva il tuo budget» qui sopra.'}</p>
          <Info label="Come funziona">Ti mostro come hanno ripartito il budget le aziende simili che hanno scelto quel bando, contando di più quelle ammesse. Cambia nicchia e bando nel riquadro in alto.</Info></div>
        {recError && <p className="text-xs text-red-700">{recError}</p>}
        {rec && rec.status === 'NO_DATA' && (
          <div className="p-3 rounded-xl border border-amber-500/30 bg-amber-500/5 text-xs text-ink-2 leading-relaxed"><p className="font-medium text-amber-700 inline-flex items-center gap-1.5"><AlertTriangle className="w-3.5 h-3.5" />Ancora pochi dati</p><p className="mt-1">{rec.message}</p></div>
        )}
        {rec && rec.status === 'OK' && (
          <div className="space-y-3">
            <div className="flex flex-wrap items-center gap-2">
              <span className={`px-2 py-0.5 text-[11px] font-medium rounded border ${CONF[rec.confidence]}`}>Fiducia {rec.confidence.toLowerCase()}</span>
              <span className="text-xs text-ink-2">{quanti(rec.real_templates, 'reale', 'reali')}{rec.example_templates ? ` + ${quanti(rec.example_templates, 'esempio', 'esempi')}` : ''} · {rec.basis_label}{rec.wins ? ` · ${rec.wins} ammessi` : ''}{rec.average_total_eur ? ` · budget medio ${fmtEur(rec.average_total_eur)}` : ''}</span>
            </div>
            <ShareBar shares={rec.recommended} meta={shareMeta} height="h-7" />
            <Legend meta={shareMeta} />
            <RulesCheck check={rec.rules_check} meta={shareMeta} who="Il consiglio" onUse={(f) => setForm((x) => ({ ...x, shares: Object.fromEntries(Object.entries(f).map(([k, v]) => [k, Math.round(v * 1000) / 10])) }))} />
            <table className="w-full text-xs"><thead><tr className="text-left text-mute"><th className="py-1 font-medium">Voce</th><th className="font-medium text-right">Consigliata</th><th className="font-medium text-right">Di solito tra</th></tr></thead>
              <tbody>{shareMeta.map((m) => <tr key={m.key} className="border-t border-line"><td className="py-1.5 text-ink-2">{m.label}</td><td className="text-right font-semibold tabular-nums">{pct(rec.recommended[m.key])}</td><td className="text-right text-mute tabular-nums">{pct(rec.range[m.key].low)} – {pct(rec.range[m.key].high)}</td></tr>)}</tbody></table>
            <ul className="text-xs text-ink-2 space-y-1">{rec.explanation.map((t, i) => <li key={i} className="flex gap-1.5"><CheckCircle2 className="w-3.5 h-3.5 mt-0.5 text-emerald-600 shrink-0" />{t}</li>)}</ul>
            {rec.styles?.length > 0 && (
              <div className="space-y-2"><span className="label">Stili di budget trovati</span>
                {rec.styles.map((s, i) => (
                  <div key={`${s.name}-${i}`} className="p-3 rounded-xl border border-line bg-field space-y-1.5"><div className="flex justify-between text-xs"><span className="font-medium text-ink">{s.name}</span><span className="text-mute">{s.templates} template · {s.wins} ammessi</span></div><ShareBar shares={s.shares} meta={shareMeta} height="h-3" /></div>
                ))}
              </div>
            )}
            <p className="text-[11px] text-mute">Livelli cercati: {rec.tier_counts.map((t) => `${t.label} ${t.templates}`).join(' · ')}. Il consiglio è una statistica sui template, non una previsione di esito: stessi template, stesso consiglio (impronta {rec.pool_hash}).</p>
          </div>
        )}
        </div>
      </Fold>

      <Fold id="fold-mappa" title="Mappa: quali nicchie partecipano a quali bandi" open={!!fold.mappa} onToggle={() => toggleFold('mappa')}
        summary={niches.length ? `${niches.length} nicchie · ${quanti(niches.reduce((a, n) => a + n.bandi.length, 0), 'bando', 'bandi')}` : 'Nessun template ancora'}>
        <div className="space-y-3 pt-3">
        <Info label="Come funziona">Per ogni nicchia, i bandi scelti con la ripartizione media del budget e quanti sono stati ammessi. Clicca un bando per vedere il consiglio.</Info>
        {niches.length === 0 && <p className="text-xs text-mute">Nessun template ancora: salvane uno qui sopra e la mappa si costruisce.</p>}
        {niches.map((n) => (
          <div key={n.division} className="rounded-2xl border border-line bg-field p-4 space-y-2">
            <div className="flex flex-wrap justify-between gap-2 text-sm"><span className="font-semibold text-ink">{n.niche}</span><span className="text-xs text-mute">{n.templates} template{n.examples ? ` + ${quanti(n.examples, 'esempio', 'esempi')}` : ''} · {n.wins} ammessi</span></div>
            {n.bandi.map((b) => (
              <button key={b.bando_id} className="w-full text-left space-y-1 hover:bg-white/60 rounded-lg p-1.5" onClick={() => { setAteco(n.division); setBandoId(b.bando_id); setFold((f) => ({ ...f, consiglio: true })); setTimeout(() => document.getElementById('consiglio')?.scrollIntoView({ behavior: 'smooth', block: 'start' }), 120) }}>
                <div className="flex flex-wrap justify-between gap-2 text-xs"><span className="text-ink-2 min-w-0 break-words">{b.bando_name}</span><span className="text-mute">{b.templates} template{b.examples ? ` + ${quanti(b.examples, 'esempio', 'esempi')}` : ''} · {b.submitted} presentati · {b.wins} ammessi{b.regions.length ? ` · ${b.regions.join(', ')}` : ''}</span></div>
                <ShareBar shares={b.shares} meta={shareMeta} height="h-3" />
              </button>
            ))}
            <Legend meta={shareMeta} />
          </div>
        ))}
        </div>
      </Fold>

      <Fold id="fold-miei" title={`I template del tuo studio (${mine.length})`} open={!!fold.miei} onToggle={() => toggleFold('miei')}
        summary={mine.length ? `${mine.filter((t) => t.shared).length} pubblicati per tutti · ${mine.filter((t) => !t.shared).length} solo nello studio` : 'Nessun template salvato'}>
        <div className="space-y-3 pt-3">
          <Info label="Come funziona">Tutti i budget che hai salvato, con il cliente da cui vengono e chi li vede (per tutti o solo lo studio). Quando il bando risponde, aggiorna l’esito: i budget ammessi pesano di più e il consiglio si ricalcola da solo.</Info>
        {mine.length === 0 && <p className="text-xs text-mute">Nessun template salvato.</p>}
        {mine.length > 0 && (
          <div className="overflow-x-auto">
            <table className="w-full text-xs"><thead><tr className="text-left text-mute"><th className="py-1.5 font-medium">Cliente · nicchia</th><th className="font-medium">Bando</th><th className="font-medium w-48">Ripartizione</th><th className="font-medium">Esito</th><th className="font-medium">Visibile a</th><th /></tr></thead>
              <tbody>{mine.map((t) => (
                <tr key={t.id} className="border-t border-line align-top">
                  <td className="py-2 pr-2 text-ink-2">{t.client_name && <span className="block font-medium text-ink">{t.client_name}</span>}{t.niche}{t.total_eur ? <span className="block text-[10px] text-mute">{fmtEur(t.total_eur)}</span> : null}</td>
                  <td className="pr-2 text-ink-2 max-w-[14rem] break-words">{t.bando_name || bandoName(t.bando_id)}</td>
                  <td className="pr-2"><ShareBar shares={t.shares} meta={shareMeta} height="h-3" /></td>
                  <td><select className="field !py-1 !w-auto" value={t.outcome} onChange={(e) => setOutcome(t, e.target.value)}>{meta.outcomes.map((o) => <option key={o.key} value={o.key}>{o.label}</option>)}</select></td>
                  <td className="pr-2"><button onClick={() => togglePublish(t)} className={`px-2.5 py-1 rounded-full text-[11px] font-medium border transition ${t.shared ? 'border-emerald-500/40 text-emerald-700 bg-emerald-500/10' : 'border-line text-ink-2 hover:border-line-strong'}`} title={t.shared ? 'Pubblicato per tutti: tocca per tenerlo solo nello studio' : `Solo nello studio: tocca per pubblicarlo per tutti (+${fmtTok(bonus)} token)`}>{t.shared ? 'Per tutti' : `Solo studio · pubblica +${fmtTok(bonus)}`}</button></td>
                  <td className="text-right"><button className="text-mute hover:text-red-700" onClick={() => remove(t)} aria-label="Elimina"><Trash2 className="w-3.5 h-3.5" /></button></td>
                </tr>
              ))}</tbody></table>
          </div>
        )}
        </div>
      </Fold>
    </div>
  )
}
