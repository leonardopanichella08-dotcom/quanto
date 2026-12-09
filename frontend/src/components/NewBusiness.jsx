import React, { useEffect, useState } from 'react'
import { Download, ExternalLink, Loader2, PenLine, Pencil } from 'lucide-react'
import { api, download } from '../lib/api'
import { fmtEur } from '../lib/format'
import { Fold } from './ui'
import Steps from './Steps'

const AGES = [['U35', 'Meno di 35 anni'], ['U40', 'Da 35 a 39 anni'], ['OVER40', '40 anni o più'], [null, 'Non lo so']]
const YESNO = [[true, 'Sì'], [false, 'No'], [null, 'Non lo so']]
const EMPTY = { company_type: null, company_status: null, founded_year: null, region: null, ateco_code: '', founders_age: null, women_majority: null, founders_unemployed: null, innovative: null, hires: null, spend: {} }
const FIELDS = Object.keys(EMPTY)

const GROUPS = [
  ['ADATTO', 'Adatti', 'I controlli fatti sui testi ufficiali sono passati.'],
  ['DA_VERIFICARE', 'Da verificare', 'Manca una risposta o una frase del bando. Nessun importo finché non è chiaro.'],
  ['DA_STUDIARE', 'Da studiare', 'La scheda ufficiale è compatibile. Il bando va letto prima di proporlo.'],
]

function Measure({ x, busy, picked, onPick, onBudget, onApply }) {
  return (
    <li className="rounded-2xl bg-field border border-line p-4 space-y-2">
      <div className="flex items-start gap-3">
        <input type="checkbox" className="mt-1" checked={picked} onChange={onPick} aria-label={`Metti «${x.name}» nella pagina per il cliente`} />
        <div className="min-w-0 flex-1">
          <p className="text-sm font-semibold text-ink break-words">{x.name}</p>
          <p className="text-[11px] text-mute">{[x.issuer, x.kind, x.deadline && `scade il ${x.deadline.split('-').reverse().join('/')}`].filter(Boolean).join(' · ')}</p>
        </div>
      </div>
      {x.grant_eur > 0 && <p className="text-sm text-ink"><strong className="tabular-nums">{fmtEur(x.grant_eur)}</strong> stimati{x.kind ? ` (${x.kind.toLowerCase()})` : ''} · circa {fmtEur(x.own_eur)} a carico del cliente</p>}
      {!x.grant_eur && x.benefit_text && <p className="text-xs text-ink">Agevolazione indicata dall’ente: {x.benefit_text}</p>}
      {x.why.length > 0 && <p className="text-xs text-ink-2 leading-relaxed">{x.why.slice(0, 2).join(' · ')}</p>}
      {x.to_check.length > 0 && <p className="text-xs text-amber-700 leading-relaxed">Da controllare: {x.to_check.join(' · ')}</p>}
      <div className="flex flex-wrap gap-2 pt-1">
        {x.budget && <button className="btn !py-1" disabled={!!busy} onClick={() => onBudget(x)}>{busy === x.bando_id && <Loader2 className="w-3 h-3 animate-spin" />}{x.studied ? 'Prepara il budget' : 'Studia e prepara il budget'}</button>}
        {x.budget && <button className="btn !py-1" onClick={() => onApply(x.bando_id)}><PenLine className="w-3 h-3" />Candidatura</button>}
        {x.url && <a className="btn !py-1" href={x.url} target="_blank" rel="noreferrer"><ExternalLink className="w-3 h-3" />Scheda ufficiale</a>}
      </div>
    </li>
  )
}

/** Nuova impresa: una domanda per schermata, davanti al cliente, poi i finanziamenti. Nessun bilancio: le spese sono quelle previste. */
export default function NewBusiness({ client, onBudget, onApply, onSearched }) {
  const [opts, setOpts] = useState(null)
  const [a, setA] = useState(EMPTY)
  const [seen, setSeen] = useState({})                    // «Non lo so» vale null: serve sapere se è stato scelto
  const [result, setResult] = useState(null)
  const [busy, setBusy] = useState(null)
  const [error, setError] = useState(null)
  const [picked, setPicked] = useState([])
  const [open, setOpen] = useState(false)
  useEffect(() => {
    api.newBusiness().then((o) => {
      setOpts(o)
      if (o.saved) { setA({ ...EMPTY, ...Object.fromEntries(Object.entries(o.saved.answers).filter(([k, v]) => FIELDS.includes(k) && v != null)) }); setResult(o.saved.result) }
    }).catch((e) => setError(e.message))
  }, [])
  const set = (k, v) => setA((s) => ({ ...s, [k]: v }))
  if (!opts) return error ? <p className="text-xs text-red-700">{error}</p> : <p className="text-xs text-mute flex items-center gap-2"><Loader2 className="w-3.5 h-3.5 animate-spin" />Carico…</p>

  const total = Object.values(a.spend).reduce((s, v) => s + (Number(v) || 0), 0)
  const solo = a.company_type === 'DITTA'
  const pickOne = (k) => (v) => { set(k, v); setSeen((s) => ({ ...s, [k]: true })) }
  const one = (k, q, why, options) => ({ id: k, q, why, options, value: seen[k] || a[k] != null ? a[k] : undefined, save: pickOne(k) })
  const input = (k, label, props) => <input className="field !text-base !py-3" aria-label={label} {...props} value={a[k] ?? ''} onChange={(e) => set(k, e.target.value)} />
  const steps = [
    one('company_status', 'A che punto è?', 'Alcuni fondi vogliono la domanda prima dell’apertura, altri solo dopo.', [['DA_COSTITUIRE', 'Deve ancora aprire'], ['COSTITUITA', 'Ha appena aperto', 'Senza il primo anno di conti']]),
    ...(a.company_status === 'COSTITUITA' ? [{ id: 'founded_year', q: 'In che anno ha aperto?', ok: Number(a.founded_year) > 1900, body: input('founded_year', 'Anno di apertura', { type: 'number', min: 1900, max: new Date().getFullYear() }) }] : []),
    one('company_type', a.company_status === 'COSTITUITA' ? 'Che forma ha?' : 'Che forma avrà?', null, [['DITTA', 'Ditta o professionista', 'Negozio, artigiano, autonomo'], ['PERSONE', 'Società di persone', 'SNC, SAS'], ['CAPITALI', 'Società di capitali', 'SRL, SRLS, SPA'], [null, 'Non lo so ancora']]),
    one('founders_age', solo ? 'Quanti anni ha il titolare?' : 'Che età ha la maggioranza dei soci?', 'I giovani hanno fondi dedicati.', AGES),
    one('women_majority', solo ? 'Il titolare è una donna?' : 'La maggioranza dei soci è di donne?', 'Ci sono fondi per le imprese femminili.', YESNO),
    one('founders_unemployed', solo ? 'Oggi il titolare è senza lavoro?' : 'Uno dei soci è senza lavoro?', 'Alcuni fondi sono per chi non ha un impiego.', YESNO),
    { id: 'region', q: 'In quale regione apre?', why: 'Molti fondi valgono solo in alcune regioni.', ok: !!a.region,
      body: <select className="field !text-base !py-3" aria-label="Regione" value={a.region || ''} onChange={(e) => set('region', e.target.value || null)}><option value="">Scegli la regione</option>{opts.regions.map((r) => <option key={r}>{r}</option>)}</select> },
    { id: 'ateco_code', q: 'Qual è il codice ATECO?', why: 'Toglie i fondi di altri settori. Se non lo sai, vai avanti.', body: input('ateco_code', 'Codice ATECO', { placeholder: 'es. 56.10' }) },
    ...(solo || a.company_type === 'PERSONE' ? [] : [one('innovative', 'È un progetto tecnologico?', 'Potrebbe diventare una start-up innovativa.', YESNO)]),
    { id: 'hires', q: 'Quante persone assumerà il primo anno?', why: 'Se nessuna, scrivi 0.', body: input('hires', 'Persone da assumere', { type: 'number', min: 0, max: 1000, placeholder: '0' }) },
    { id: 'spend', q: 'Quanto serve per partire?', why: 'Bastano cifre indicative. Lascia vuoto quello che non serve.', ok: total > 0, body: (
      <>
        {opts.spend.map((s) => (
          <label key={s.key} className="flex items-center gap-3 text-sm text-ink"><span className="flex-1">{s.label}</span>
            <input className="field !w-32 text-right tabular-nums" type="number" min="0" placeholder="0 €" aria-label={`${s.label}, in euro`} value={a.spend[s.key] ?? ''} onChange={(e) => set('spend', { ...a.spend, [s.key]: e.target.value })} /></label>
        ))}
        <p className="flex justify-between border-t border-line pt-3 text-base font-semibold text-ink"><span>Totale</span><span className="tabular-nums">{fmtEur(total)}</span></p>
      </>) },
  ]

  const search = async () => {
      const spend = Object.fromEntries(Object.entries(a.spend).filter(([, v]) => Number(v) > 0).map(([k, v]) => [k, Number(v)]))
      const innovative = solo || a.company_type === 'PERSONE' ? null : a.innovative
      const r = await api.newBusinessSearch({ ...a, spend, innovative, hires: a.hires == null || a.hires === '' ? null : Number(a.hires), ateco_code: a.ateco_code?.trim() || null, founded_year: a.company_status === 'COSTITUITA' ? Number(a.founded_year) : null })
      setResult(r.result); setPicked([]); setError(null); onSearched?.()
  }
  const pdf = async () => {
    setBusy('pdf'); setError(null)
    try { download(await api.newBusinessPdf(picked), 'finanziamenti-nuova-impresa.pdf') } catch (e) { setError(e.message) } finally { setBusy(null) }
  }
  const budget = async (x) => {
    setBusy(x.bando_id); setError(null)
    try {
      const r = await onBudget(x.bando_id)
      if (!r.ok) setError(`«${x.name}»: il budget non si può ancora preparare. ${r.study?.verdict || ''}`)
    } catch (e) { setError(e.message) } finally { setBusy(null) }
  }
  const pick = (id) => setPicked((p) => (p.includes(id) ? p.filter((x) => x !== id) : p.length < 4 ? [...p, id] : p))

  if (!result) return <Steps title={client?.name} steps={steps} finishLabel="Trova i finanziamenti" busyLabel="Cerco in tutto il catalogo…" onFinish={search} />

  return (
    <div className="space-y-6">
      <div className="card p-6 flex flex-wrap items-center gap-4">
        <div className="min-w-0 flex-1">
          <h3 className="text-lg font-semibold text-ink">{client?.name}</h3>
          <p className="text-sm text-ink-2">{result.searched.toLocaleString('it-IT')} misure controllate per una spesa di {fmtEur(result.total_eur).replace(',00', '')}.</p>
        </div>
        <button className="btn" onClick={() => { setResult(null) }}><Pencil className="w-3.5 h-3.5" />Cambia le risposte</button>
        {result.items.length > 0 && <><button className="btn-primary" onClick={pdf} disabled={!!busy}>{busy === 'pdf' ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Download className="w-3.5 h-3.5" />}Pagina per il cliente</button>
        <p className="w-full text-xs text-ink-2">{picked.length ? `Nella pagina: ${picked.length} di 4.` : 'Spunta fino a 4 misure da mettere nella pagina. Senza scelta entrano le prime.'}</p></>}
      </div>
      {error && <p className="text-xs text-red-700" role="alert">{error}</p>}
      {result.items.length === 0 && <p className="card p-6 text-sm text-ink-2">Oggi nessuna misura è adatta con queste risposte. Prova a controllare regione, ATECO e spese, oppure ripeti la ricerca più avanti.</p>}
      {GROUPS.map(([id, title, sub]) => {
        const list = result.items.filter((x) => x.group === id)
        if (!list.length) return null
        return (
          <section key={id} className="space-y-3">
            <div><h4 className="text-[15px] font-semibold text-ink">{title} <span className="text-mute font-normal">{result.counts[id]}</span></h4><p className="text-xs text-ink-2">{sub}{result.counts[id] > list.length ? ` Qui i primi ${list.length}.` : ''}</p></div>
            <ul className="space-y-2">{list.map((x) => <Measure key={x.bando_id} x={x} busy={busy} picked={picked.includes(x.bando_id)} onPick={() => pick(x.bando_id)} onBudget={budget} onApply={onApply} />)}</ul>
          </section>
        )
      })}
      <Fold id="nuova-esclusi" title="Esclusi" summary={`${result.excluded_count.toLocaleString('it-IT')} misure non adatte${result.unread ? ` · ${result.unread.toLocaleString('it-IT')} schede ancora da leggere` : ''}`} open={open} onToggle={() => setOpen(!open)}>
        <ul className="space-y-2 pt-2">{result.excluded.map((x) => <li key={x.name} className="text-xs text-ink-2"><strong className="text-ink">{x.name}.</strong> {x.reason}</li>)}</ul>
      </Fold>
    </div>
  )
}
