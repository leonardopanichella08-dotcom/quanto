import React, { useEffect, useRef, useState } from 'react'
import { ChevronDown, Loader2, PenLine, Plus, Split } from 'lucide-react'
import AdmissionCheck from './AdmissionCheck'
import NumberInput from './NumberInput'
import { api } from '../lib/api'
import { fmtEur, quanti } from '../lib/format'

const SOURCE = 'PREVISTO-DAL-CLIENTE'
const rest = (g) => `MOD-${g.key.toUpperCase()}`
const detail = (g, code) => `MOD-${g.key.toUpperCase()}-${code}`
const isPerson = (it) => String(it.item_id).startsWith('MOD-P') && it.category === 'PERSONNEL'
const restItem = (g, amount) => ({ item_id: rest(g), description: g.label, category: g.category, amount_eur: amount, source_c_ref: SOURCE })
const euro = (n) => fmtEur(n).replace(',00', '')

/** Le spese che il cliente ha già indicato, come voci del budget. Una categoria che il bando non finanzia resta fuori (lo dice il modello), e le persone si scrivono una per una. */
const planned = (ctx) => ctx.groups.filter((g) => g.allowed && g.planned_eur > 0 && g.category !== 'PERSONNEL').map((g) => restItem(g, Number(g.planned_eur)))

function Person({ n, item, ccnl, onChange }) {
  const set = (k, v) => onChange(n, k, v)
  const levels = item?.ccnl_code ? ccnl[item.ccnl_code] || [] : []
  const missing = item ? [!item.ccnl_code && 'contratto', !(item.ral_eur > 0) && 'retribuzione', !(item.fte_allocation > 0) && 'tempo', !(item.duration_months > 0) && 'mesi', item.ccnl_code && !item.employee_level && 'livello'].filter(Boolean) : []
  const label = 'block text-[11px] text-mute mb-1'
  return (
    <div className="rounded-2xl bg-field border border-line p-3 space-y-2">
      <div className="grid grid-cols-2 md:grid-cols-[minmax(0,1.6fr)_minmax(0,1fr)_minmax(0,1.2fr)_6rem_5rem_4.5rem] gap-2">
        <label><span className={label}>Persona {n}: che mansione</span><input className="field !py-1.5" value={item?.description === 'Persona da assumere' ? '' : item?.description || ''} placeholder="es. cuoco" onChange={(e) => set('description', e.target.value)} /></label>
        <label><span className={label}>Retribuzione lorda annua</span><NumberInput className="field !py-1.5 text-right tabular-nums" placeholder="€" value={item?.ral_eur ?? ''} onChange={(e) => set('ral_eur', e.target.value === '' ? undefined : Number(e.target.value))} /></label>
        <label><span className={label}>Contratto</span>
          <select className="field !py-1.5" value={item?.ccnl_code || ''} onChange={(e) => set('ccnl_code', e.target.value || undefined)}>
            <option value="">Scegli…</option>{Object.keys(ccnl).map((c) => <option key={c} value={c}>{c.replace(/_/g, ' ').toLowerCase()}</option>)}
          </select></label>
        <label><span className={label}>Livello</span>
          <select className="field !py-1.5" disabled={!levels.length} value={item?.employee_level || ''} onChange={(e) => set('employee_level', e.target.value || undefined)}>
            <option value="">—</option>{levels.map((l) => <option key={l}>{l}</option>)}
          </select></label>
        <label><span className={label}>Tempo %</span><NumberInput min="1" max="100" className="field !py-1.5 text-right" value={item?.fte_allocation != null ? Math.round(item.fte_allocation * 100) : ''} onChange={(e) => { const v = Number(e.target.value); set('fte_allocation', e.target.value === '' || !(v > 0) || v > 100 ? undefined : v / 100) }} /></label>
        <label><span className={label}>Mesi</span><NumberInput min="1" max="36" decimals={0} className="field !py-1.5 text-right" value={item?.duration_months ?? ''} onChange={(e) => { const v = Math.round(Number(e.target.value)); set('duration_months', e.target.value === '' || !(v > 0) || v > 36 ? undefined : v) }} /></label>
      </div>
      {missing.length > 0 && <p className="text-[11px] text-amber-700">Per contarla manca: {missing.join(', ')}.</p>}
    </div>
  )
}

/** Il modello di budget della domanda: i dati del cliente sono già in cima (non si riscrivono), sotto le voci tipiche da compilare. Ogni cifra scritta è subito una voce del budget. */
export default function BudgetForm({ bando, items, onItemsChange, onContext, onFix, onWrite, active = true }) {
  const [ctx, setCtx] = useState(null)
  const [open, setOpen] = useState(null)                 // null = decide il caso: aperto per chi parte dalle spese previste
  const [extra, setExtra] = useState(0)
  const [rates, setRates] = useState({})                 // aliquota di ammortamento scritta per gruppo, solo per i bandi che la chiedono
  const [writing, setWriting] = useState(false)
  const [error, setError] = useState(null)
  const [activity, setActivity] = useState('')           // tipo di attività per la divisione: quello che l'ATECO dice, o quello scelto
  const [proposal, setProposal] = useState(null)         // { notes, before } dopo una divisione: «before» serve ad annullarla
  const [splitting, setSplitting] = useState(false)
  const seeded = useRef(false)
  const now = useRef(items); now.current = items

  useEffect(() => {
    if (!active) return undefined
    let live = true
    api.budgetForm(bando.bando_id)
      .then((c) => {
        if (!live) return
        setCtx(c); setError(null); onContext?.(c); setActivity((a) => a || c.activity || '')
        // chi parte dalle spese previste le trova già scritte, una volta sola e solo in un budget vuoto
        if (c.mode === 'PLAN' && !c.blocked && !seeded.current && now.current.length === 0) {
          const first = planned(c)
          if (first.length) { seeded.current = true; onItemsChange(first) }
        }
      })
      .catch((e) => { if (live) { setError(e.message); onContext?.({ mode: 'ACCOUNTS', to_found: false }) } })
    return () => { live = false }
  }, [bando.bando_id, active])          // eslint-disable-line react-hooks/exhaustive-deps

  if (!ctx) return error ? <p className="text-xs text-red-700">{error}</p> : <p className="text-xs text-mute flex items-center gap-2"><Loader2 className="w-3.5 h-3.5 animate-spin" />Carico i dati del cliente…</p>

  const plan = ctx.mode === 'PLAN'
  const shown = open ?? plan
  const byId = Object.fromEntries(items.map((i) => [i.item_id, i]))
  // un bando che paga solo l'ammortamento vuole l'aliquota annua: si scrive una volta per gruppo e vale per tutte le sue righe
  const inGroup = (g, i) => i.item_id === rest(g) || String(i.item_id).startsWith(`${rest(g)}-`)
  const rateOf = (g) => rates[g.key] ?? items.find((i) => inGroup(g, i) && i.depreciation_rate_pct)?.depreciation_rate_pct
  const emit = (list, typed = {}) => onItemsChange(list.map((i) => {
    const g = ctx.groups.find((x) => x.needs_rate && inGroup(x, i))
    if (!g) return i
    const rate = g.key in typed ? typed[g.key] : rateOf(g)
    const { depreciation_rate_pct: _, ...clean } = i
    return rate ? { ...clean, depreciation_rate_pct: rate } : clean
  }))
  const writeRate = (g, value) => {
    const rate = Number(value) > 0 && Number(value) <= 100 ? Math.round(Number(value) * 100) / 10000 : null
    setRates((r) => ({ ...r, [g.key]: rate }))
    emit(items, { [g.key]: rate })
  }
  const put = (list, id, item) => {
    const i = list.findIndex((x) => x.item_id === id)
    if (!item) return i < 0 ? list : list.filter((x) => x.item_id !== id)
    return i < 0 ? [...list, item] : list.map((x, k) => (k === i ? { ...x, ...item } : x))
  }
  // una riga di dettaglio prende il suo importo dal «previsto, da dettagliare»: la stessa spesa non si conta due volte
  const writeDetail = (g, row, value) => {
    const id = detail(g, row.code); const amount = Number(value) > 0 ? Number(value) : 0
    const before = Number(byId[id]?.amount_eur || 0)
    let list = put(items, id, amount ? { item_id: id, description: row.label, category: g.category, expense_type: row.code, amount_eur: amount, source_c_ref: SOURCE,
      ...(row.asset_nature ? { asset_nature: row.asset_nature } : {}), ...(row.subtype ? { expense_subtype: row.subtype } : {}) } : null)
    if (g.planned_eur > 0 && g.category !== 'PERSONNEL') {
      const details = g.rows.reduce((s, r) => s + Number(list.find((x) => x.item_id === detail(g, r.code))?.amount_eur || 0), 0)
      const left = Math.round(Math.min(Math.max(0, Number(byId[rest(g)]?.amount_eur || 0) - (amount - before)), Math.max(0, g.planned_eur - details)) * 100) / 100
      list = put(list, rest(g), left > 0 ? restItem(g, left) : null)
    }
    emit(list)
  }
  const writeRest = (g, value) => emit(put(items, rest(g), Number(value) > 0 ? restItem(g, Number(value)) : null))

  const people = items.filter(isPerson)
  const numbers = people.map((p) => Number(p.item_id.slice(5)) || 0)
  const slots = Math.max(ctx.hires || 0, ...numbers, 0) + extra
  const writePerson = (n, key, value) => {
    const id = `MOD-P${n}`
    const next = { ...(byId[id] || { item_id: id, description: 'Persona da assumere', category: 'PERSONNEL', source_c_ref: SOURCE }), [key]: value }
    if (key === 'description') next.description = value || 'Persona da assumere'
    if (key === 'ccnl_code') delete next.employee_level                 // il livello di un altro contratto non vale
    for (const k of Object.keys(next)) if (next[k] === undefined) delete next[k]
    const empty = next.description === 'Persona da assumere' && !['ral_eur', 'ccnl_code', 'fte_allocation', 'duration_months'].some((k) => next[k] != null)
    const i = items.findIndex((x) => x.item_id === id)
    onItemsChange(empty ? items.filter((x) => x.item_id !== id) : i < 0 ? [...items, next] : items.map((x, k) => (k === i ? next : x)))
  }

  const mine = items.filter((i) => String(i.item_id).startsWith('MOD-'))
  const canSplit = ctx.groups.some((g) => g.allowed && (g.planned_eur > 0 || byId[rest(g)]?.amount_eur > 0))
  const divide = async () => {
    setSplitting(true); setError(null)
    try {
      const res = await api.budgetSplit({ bando_id: bando.bando_id, activity, items: mine })
      const others = now.current.filter((i) => !String(i.item_id).startsWith('MOD-'))
      setProposal((p) => ({ notes: res.notes, before: p?.before ?? mine }))
      emit([...others, ...res.items])
    } catch (e) { setError(e.message) } finally { setSplitting(false) }
  }
  const undo = () => { onItemsChange([...items.filter((i) => !String(i.item_id).startsWith('MOD-')), ...proposal.before]); setProposal(null) }
  const written = mine.reduce((s, i) => s + Number(i.amount_eur || 0), 0)
  const planNow = planned(ctx)
  const go = async () => { setWriting(true); setError(null); try { await onWrite() } catch (e) { setError(e.message) } finally { setWriting(false) } }

  return (
    <div className="card">
      <button onClick={() => setOpen(!shown)} aria-expanded={shown} className="w-full flex items-center gap-3 px-6 py-4 text-left">
        <span className="min-w-0 flex-1"><span className="block text-[15px] font-semibold tracking-tight">{plan ? 'Il budget della domanda' : 'Voci nuove del progetto'}</span>
          <span className="block text-sm text-ink-2 mt-0.5">{plan ? 'Compila le voci: i dati del cliente ci sono già' : 'Le spese che il progetto aggiunge, voce per voce'}</span></span>
        <ChevronDown className={`w-4 h-4 text-mute shrink-0 transition ${shown ? 'rotate-180' : ''}`} />
      </button>
      {shown && (
        <div className="px-6 pb-6 pt-4 space-y-5 border-t border-line">
          {plan && <AdmissionCheck bandoId={bando.bando_id} compact />}
          {ctx.facts.length > 0 && (
            <div className="space-y-1.5">
              <p className="text-xs text-ink-2">Presi dalla scheda del cliente, non li devi riscrivere. <button className="link" onClick={() => onFix(ctx.answered)}>Correggi</button></p>
              <div className="flex flex-wrap gap-1.5">{ctx.facts.map((f) => <span key={f.label} className="tag bg-tint text-ink-2">{f.label}: <strong className="text-ink font-medium">{f.value}</strong></span>)}</div>
            </div>
          )}
          {plan && !ctx.answered && <p className="text-xs text-ink-2">Il cliente non ha ancora indicato le spese previste: scrivile qui.</p>}
          {ctx.blocked ? <p className="text-sm text-red-700">{ctx.blocked} Il budget non si prepara.</p> : (
            <>
              {planNow.length > 0 && !mine.some((i) => planNow.some((p) => p.item_id === i.item_id)) && !mine.some((i) => i.expense_type) && (
                <button className="btn" onClick={() => emit([...items.filter((i) => !planNow.some((p) => p.item_id === i.item_id)), ...planNow])}>Riporta le spese previste dal cliente</button>
              )}
              {canSplit && (
                <div className="rounded-2xl border border-line bg-tint p-4 space-y-2">
                  <p className="text-sm font-semibold text-ink">Divisione ottimale prevista</p>
                  <p className="text-xs text-ink-2">Ripartisce le spese stimate dal cliente nelle righe che questo bando paga. Ciò che hai già scritto resta; il totale non cambia.</p>
                  <div className="flex flex-wrap items-center gap-2">
                    <label className="flex flex-col sm:flex-row sm:items-center gap-1 sm:gap-2 w-full sm:w-auto text-xs text-ink-2">Che attività è
                      <select className="field sm:!w-auto !py-1.5" value={activity} onChange={(e) => setActivity(e.target.value)}>
                        <option value="">Scegli…</option>{(ctx.activities || []).map((a) => <option key={a.key} value={a.key}>{a.label}</option>)}
                      </select></label>
                    <button className="btn flex items-center gap-1.5" disabled={splitting || !activity} onClick={divide}>{splitting ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Split className="w-3.5 h-3.5" />}Dividi le spese</button>
                    {proposal && <button className="link text-xs" onClick={undo}>Annulla la divisione</button>}
                  </div>
                  {proposal && <ul className="text-xs text-ink-2 space-y-1 list-disc pl-4" role="status">{proposal.notes.map((n) => <li key={n}>{n}</li>)}</ul>}
                </div>
              )}
              {ctx.groups.map((g) => {
                if (g.category === 'PERSONNEL') {
                  return (
                    <section key={g.key} className="space-y-2" aria-label={g.label}>
                      <div className="flex flex-wrap items-baseline justify-between gap-2"><h4 className="text-sm font-semibold text-ink">{g.label}</h4>
                        <span className="text-xs text-mute">{[ctx.hires ? quanti(ctx.hires, 'persona prevista', 'persone previste') : null, g.planned_eur ? `${euro(g.planned_eur)} nel primo anno` : null].filter(Boolean).join(' · ')}</span></div>
                      {!g.allowed ? <p className="text-xs text-ink-2">Questo bando non finanzia il personale: resta a carico del cliente.</p> : (
                        <>
                          {Array.from({ length: slots }, (_, k) => <Person key={k + 1} n={k + 1} item={byId[`MOD-P${k + 1}`]} ccnl={ctx.ccnl} onChange={writePerson} />)}
                          <button className="btn !py-1" onClick={() => setExtra((x) => (slots === 0 ? 1 : x + 1))}><Plus className="w-3 h-3" />Aggiungi una persona</button>
                        </>
                      )}
                    </section>
                  )
                }
                const left = byId[rest(g)]?.amount_eur
                return (
                  <section key={g.key} className="space-y-2" aria-label={g.label}>
                    <div className="flex flex-wrap items-baseline justify-between gap-2"><h4 className="text-sm font-semibold text-ink">{g.label}</h4>
                      {g.planned_eur > 0 && <span className="text-xs text-mute">il cliente prevede {euro(g.planned_eur)}</span>}</div>
                    {!g.allowed ? <p className="text-xs text-ink-2">Questo bando non finanzia questa voce{g.planned_eur > 0 ? ': resta a carico del cliente' : ''}.</p> : (
                      <div className="grid md:grid-cols-2 gap-x-6 gap-y-2">
                        {g.needs_rate && (
                          <label className="md:col-span-2 flex items-center gap-3 text-[13px] text-ink"><span className="flex-1">Ammortamento annuo dei beni (%)<span className="block text-[11px] text-amber-700">questo bando paga solo l’ammortamento: senza la percentuale queste righe non contano</span></span>
                            <NumberInput className="field !w-32 !py-1.5 text-right tabular-nums" placeholder="%" aria-label={`${g.label}: ammortamento annuo in percentuale`} value={rateOf(g) ? Math.round(rateOf(g) * 10000) / 100 : ''} onChange={(e) => writeRate(g, e.target.value)} /></label>
                        )}
                        {(g.planned_eur > 0 || left > 0) && (
                          <label className="md:col-span-2 flex items-center gap-3 text-[13px] text-ink"><span className="flex-1">Previsto, ancora da dettagliare<span className="block text-[11px] text-mute">scende da solo quando scrivi le righe sotto</span></span>
                            <NumberInput className="field !w-32 !py-1.5 text-right tabular-nums" placeholder="—" aria-label={`${g.label}: da dettagliare`} value={left ?? ''} onChange={(e) => writeRest(g, e.target.value)} /></label>
                        )}
                        {g.rows.map((r) => (
                          <label key={r.code} className="flex items-center gap-3 text-[13px] text-ink-2"><span className="flex-1">{r.label}{r.excluded && <span className="block text-[11px] text-amber-700">il bando non la paga</span>}</span>
                            <NumberInput className="field !w-32 !py-1.5 text-right tabular-nums" placeholder="€" disabled={r.excluded && !byId[detail(g, r.code)]} aria-label={`${r.label}, in euro`} value={byId[detail(g, r.code)]?.amount_eur ?? ''} onChange={(e) => writeDetail(g, r, e.target.value)} /></label>
                        ))}
                      </div>
                    )}
                  </section>
                )
              })}
              <div className="flex flex-wrap items-center gap-3 border-t border-line pt-4">
                <p className="text-sm text-ink mr-auto">Scritte: <strong className="tabular-nums">{euro(written)}</strong>{people.length > 0 && ` più ${quanti(people.length, 'persona', 'persone')}`}{ctx.planned_total_eur ? <span className="text-mute"> · il cliente prevede {euro(ctx.planned_total_eur)}</span> : null}</p>
                <button className="btn-primary flex items-center gap-1.5" disabled={writing || !items.length} onClick={go}>{writing ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <PenLine className="w-3.5 h-3.5" />}Controlla e scrivi il progetto</button>
              </div>
            </>
          )}
          {error && <p className="text-xs text-red-700" role="alert">{error}</p>}
        </div>
      )}
    </div>
  )
}
