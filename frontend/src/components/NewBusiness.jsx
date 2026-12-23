import React, { useEffect, useState } from 'react'
import { Download, ExternalLink, Loader2, PenLine, Pencil } from 'lucide-react'
import { api, download } from '../lib/api'
import { fmtTs, calmo, fmtEur, quanti } from '../lib/format'
import NumberInput from './NumberInput'
import { Fold } from './ui'
import Steps from './Steps'
import AdmissionCheck from './AdmissionCheck'
import { questionSteps } from './Domande'

const AGES = [['U35', 'Meno di 35 anni'], ['U40', 'Da 35 a 39 anni'], ['OVER40', '40 anni o più'], [null, 'Non lo so']]
const YESNO = [[true, 'Sì'], [false, 'No'], [null, 'Non lo so']]
const EMPTY = { company_type: null, company_status: null, founded_year: null, region: null, other_regions: null, ateco_code: '', founders_age: null, women_majority: null, founders_unemployed: null, innovative: null, employees: null, hires: null, spend: {} }
const EXTRA = ['town', 'de_minimis_received_eur', 'with_partners', 'ip_assets', 'hire_types']      // chieste solo se contano; non fatte, non si mandano
const FIELDS = [...Object.keys(EMPTY), ...EXTRA]

// Bandi (si presenta una domanda, con un budget) e agevolazioni (spettano senza un budget da approvare): si vedono insieme, ma divisi.
const SECTIONS = [
  ['BANDO', 'Bandi', 'Si presenta una domanda con un progetto e un budget.'],
  ['AGEVOLAZIONE', 'Agevolazioni', 'Sconti, garanzie e sgravi: non c’è un budget da approvare.'],
]
const GROUPS = [
  ['ADATTO', 'Adatti', 'L’ente scrive chi può chiederla e la tua impresa ci rientra. Ogni requisito letto è stato controllato.'],
  ['DA_VERIFICARE', 'Da confermare: non consigliati', 'Almeno un requisito non è provato. Finché non lo confermi non li consiglio: niente importo e niente budget.'],
  ['DA_STUDIARE', 'Requisiti provati, bando da studiare', 'Ogni requisito della scheda ufficiale è provato. Prima del budget va letto il bando intero.'],
]

/** Per chi è, quando scade e se vince chi arriva prima. Una misura la cui pagina ufficiale non si è potuta leggere non arriva qui. */
export function Timing({ x }) {
  const w = x.when
  return (
    <div className="space-y-1">
      <div className="flex flex-wrap gap-1.5 text-[11px] font-medium">
        {x.audience && <span className="tag bg-tint text-ink-2">{x.audience}</span>}
        {w && <span className={`tag ${w.urgent ? 'bg-amber-500/15 text-amber-800' : 'bg-tint text-ink-2'}`}>{w.text}</span>}
        {x.first_come && <span className="tag bg-ink text-white">Vince chi arriva prima</span>}
        {x.only_in && <span className="tag bg-ink/10 text-ink">Solo aprendo in: {x.only_in.slice(0, 3).join(', ')}{x.only_in.length > 3 ? ` e altre ${x.only_in.length - 3}` : ''}</span>}
      </div>
      {x.first_come && <p className="text-[11px] text-ink-2 leading-snug">Le domande si esaminano in ordine di arrivo finché ci sono fondi: conviene presentarla appena è pronta. Dalla pagina ufficiale: «{x.first_come}»</p>}
    </div>
  )
}

function Measure({ x, busy, picked, onPick, onBudget, onApply, onAnswered }) {
  const [verify, setVerify] = useState(false)            // la verifica dei requisiti per il cliente: prima del budget, per ogni misura non ancora adatta
  return (
    <li className="rounded-2xl bg-field p-5 space-y-3">
      <div className="flex items-start gap-3">
        <input type="checkbox" className="mt-1" checked={picked} onChange={onPick} aria-label={`Metti «${x.name}» nella pagina per il cliente`} />
        <div className="min-w-0 flex-1">
          <p className="text-sm font-semibold text-ink break-words">{x.name}</p>
          <p className="text-[11px] text-mute">{[x.issuer, x.kind].filter(Boolean).join(' · ')}</p>
        </div>
      </div>
      <Timing x={x} />
      {x.grant_eur > 0 && <p className="text-sm text-ink"><strong className="tabular-nums">{fmtEur(x.grant_eur)}</strong> stimati{x.kind ? ` (${x.kind.toLowerCase()})` : ''} · circa {fmtEur(x.own_eur)} a carico del cliente</p>}
      {!x.grant_eur && x.benefit_text && <p className="text-xs text-ink">Agevolazione indicata dall’ente: {x.benefit_text}</p>}
      {x.why.length > 0 && <p className="text-[13px] text-ink-2 leading-relaxed">{x.why.slice(0, 2).map(calmo).join(' · ')}</p>}
      {x.to_check.length > 0 && <p className="text-[13px] text-ink-2 leading-relaxed"><span className="font-medium text-amber-700">Da controllare.</span> {x.to_check.map((t) => `${t[0].toUpperCase()}${t.slice(1)}`).join(' ')}</p>}
      {verify && <AdmissionCheck bandoId={x.bando_id} compact onChanged={onAnswered} onContinue={x.budget ? () => onBudget(x) : undefined} continueLabel={x.studied ? 'Prepara il budget' : 'Studia e prepara il budget'} />}
      <div className="flex flex-wrap gap-2 pt-1">
        {x.budget && x.group === 'ADATTO' && <button className="btn !py-1" disabled={!!busy} onClick={() => onBudget(x)}>{busy === x.bando_id && <Loader2 className="w-3 h-3 animate-spin" />}Prepara il budget</button>}
        {x.group !== 'ADATTO' && <button className="btn !py-1" onClick={() => setVerify(!verify)}>{verify ? 'Chiudi la verifica' : 'Verifica i requisiti'}</button>}
        {x.budget && x.group === 'ADATTO' && <button className="btn !py-1" onClick={() => onApply(x.bando_id)}><PenLine className="w-3 h-3" />Candidatura</button>}
        {x.url && <a className="btn !py-1" href={x.url} target="_blank" rel="noreferrer"><ExternalLink className="w-3 h-3" />Scheda ufficiale</a>}
      </div>
    </li>
  )
}

/** Una misura esclusa per una risposta dello studio: la risposta si può rivedere. */
function Again({ id, onAnswered }) {
  const [open, setOpen] = useState(false)
  return (
    <div className="pt-1 space-y-2">
      <button className="link text-[11px]" onClick={() => setOpen(!open)}>{open ? 'Chiudi' : 'Rivedi la risposta'}</button>
      {open && <AdmissionCheck bandoId={id} compact onChanged={onAnswered} />}
    </div>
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
  const [show, setShow] = useState('ALL')
  const [outdated, setOutdated] = useState(false)         // ricerca fatta prima dell’esame d’ammissione: si rifà
  const [more, setMore] = useState(null)                  // le domande in più che contano con le risposte date
  useEffect(() => {
    api.newBusiness().then((o) => {
      setOpts(o)
      const known = o.saved?.answers || o.prefill || {}
      setA({ ...EMPTY, ...Object.fromEntries(Object.entries(known).filter(([k, v]) => FIELDS.includes(k) && v != null)) })
      if (o.saved?.result) setResult({ ...o.saved.result, at: o.saved.at })
      setOutdated(!!o.saved?.outdated)
    }).catch((e) => setError(e.message))
  }, [])
  const set = (k, v) => setA((s) => ({ ...s, [k]: v }))
  if (!opts) return error ? <p className="text-xs text-red-700">{error}</p> : <p className="text-xs text-mute flex items-center gap-2"><Loader2 className="w-3.5 h-3.5 animate-spin" />Carico…</p>

  const total = Object.values(a.spend).reduce((s, v) => s + (Number(v) || 0), 0)
  const solo = a.company_type === 'DITTA'
  const pickOne = (k) => (v) => { set(k, v); setSeen((s) => ({ ...s, [k]: true })) }
  const answer = (k, v) => pickOne(k)(v)
  const one = (k, q, why, options) => ({ id: k, q, why, options, value: seen[k] || a[k] != null ? a[k] : undefined, save: pickOne(k) })
  const input = (k, label, props) => <input className="field !text-base !py-3" aria-label={label} {...props} value={a[k] ?? ''} onChange={(e) => set(k, e.target.value)} />
  const steps = [
    one('company_status', 'A che punto è?', 'Alcuni fondi vogliono la domanda prima dell’apertura, altri solo dopo.', [['DA_COSTITUIRE', 'Deve ancora aprire'], ['COSTITUITA', 'È già aperta', 'Anche se non ha ancora un bilancio']]),
    ...(a.company_status === 'COSTITUITA' ? [{ id: 'founded_year', q: 'In che anno ha aperto?', ok: Number(a.founded_year) > 1900, body: input('founded_year', 'Anno di apertura', { type: 'number', min: 1900, max: new Date().getFullYear() }) }] : []),
    one('company_type', a.company_status === 'COSTITUITA' ? 'Che forma ha?' : 'Che forma avrà?', null, [['DITTA', 'Ditta o professionista', 'Negozio, artigiano, autonomo'], ['PERSONE', 'Società di persone', 'SNC, SAS'], ['CAPITALI', 'Società di capitali', 'SRL, SRLS, SPA'], [null, 'Non lo so ancora']]),
    one('founders_age', solo ? 'Quanti anni ha il titolare?' : 'Che età ha la maggioranza dei soci?', 'I giovani hanno fondi dedicati.', AGES),
    one('women_majority', solo ? 'Il titolare è una donna?' : 'La maggioranza dei soci è di donne?', 'Ci sono fondi per le imprese femminili.', YESNO),
    one('founders_unemployed', solo ? 'Oggi il titolare è senza lavoro?' : 'Uno dei soci è senza lavoro?', 'Alcuni fondi sono per chi non ha un impiego.', YESNO),
    { id: 'region', q: 'In quale regione apre?', why: 'Molti fondi valgono solo in alcune regioni.', ok: !!a.region,
      body: <select className="field !text-base !py-3" aria-label="Regione" value={a.region || ''} onChange={(e) => set('region', e.target.value || null)}><option value="">Scegli la regione</option>{opts.regions.map((r) => <option key={r}>{r}</option>)}</select> },
    ...(a.company_status === 'DA_COSTITUIRE' ? [one('other_regions', 'Sei disposto ad aprire anche in altre regioni?', 'Se sì, ti mostro a parte anche i fondi delle altre regioni, con dove bisogna aprire.', [[true, 'Sì'], [false, 'No, solo qui']])] : []),
    { id: 'ateco_code', q: 'Qual è il codice ATECO?', why: 'Toglie i fondi di altri settori. Se non lo sai, vai avanti.', body: input('ateco_code', 'Codice ATECO', { placeholder: 'es. 56.10' }) },
    ...(solo || a.company_type === 'PERSONE' ? [] : [one('innovative', 'È un progetto tecnologico?', 'Potrebbe diventare una start-up innovativa.', YESNO)]),
    ...(a.company_status === 'COSTITUITA' ? [{ id: 'employees', q: 'Quanti dipendenti ha oggi?', why: 'Molti fondi sono solo per le piccole imprese. Se nessuno, scrivi 0.', body: input('employees', 'Dipendenti oggi', { type: 'number', min: 0, max: 1000000, placeholder: '0' }) }] : []),
    { id: 'hires', q: a.company_status === 'COSTITUITA' ? 'Quante persone vuole assumere nel primo anno del progetto?' : 'Quante persone assumerà il primo anno?', why: 'Se nessuna, scrivi 0.', body: input('hires', 'Persone da assumere', { type: 'number', min: 0, max: 1000, placeholder: '0' }) },
    { id: 'spend', q: a.company_status === 'COSTITUITA' ? 'Quanto vuole spendere, e per cosa?' : 'Quanto serve per partire?', why: 'Bastano cifre indicative. Se non lo sai, vai avanti: cerco lo stesso, senza importi.', body: (
      <>
        {opts.spend.map((s) => (
          <label key={s.key} className="flex items-center gap-3 text-sm text-ink"><span className="flex-1">{s.label}</span>
            <NumberInput className="field !w-32 text-right tabular-nums" min="0" placeholder="0 €" aria-label={`${s.label}, in euro`} value={a.spend[s.key] ?? ''} onChange={(e) => set('spend', { ...a.spend, [s.key]: e.target.value })} /></label>
        ))}
        <p className="flex justify-between border-t border-line pt-3 text-base font-semibold text-ink"><span>Totale</span><span className="tabular-nums">{fmtEur(total)}</span></p>
      </>) },
  ]

  const payload = () => {
      const spend = Object.fromEntries(Object.entries(a.spend).filter(([, v]) => Number(v) > 0).map(([k, v]) => [k, Number(v)]))
      const innovative = solo || a.company_type === 'PERSONE' ? null : a.innovative
      const extra = Object.fromEntries(EXTRA.filter((k) => seen[k] || a[k] != null).map((k) => [k, a[k] === '' || (Array.isArray(a[k]) && !a[k].length) ? null : a[k]]))
      const base = Object.fromEntries(Object.entries(a).filter(([k]) => !EXTRA.includes(k) && k !== 'employees'))
      const now = a.company_status === 'COSTITUITA' && a.employees != null && a.employees !== '' ? { employees: Number(a.employees) } : {}
      return { ...base, ...now, ...extra, spend, innovative, hires: a.hires == null || a.hires === '' ? null : Number(a.hires), ateco_code: a.ateco_code?.trim() || null, founded_year: a.company_status === 'COSTITUITA' ? Number(a.founded_year) : null }
  }
  const search = async () => {
    const r = await api.newBusinessSearch(payload())
    setResult(r.result); setPicked([]); setMore(null); setError(null); onSearched?.()
  }
  // dopo le domande di base: se per qualche misura in gara manca una risposta, si chiede; altrimenti si cerca subito
  const askThenSearch = async () => {
    const q = await api.newBusinessQuestions(payload())
    const keys = EXTRA.filter((k) => q.needed[k] && a[k] == null && !seen[k])
    if (keys.length) setMore({ keys, choices: q.choices, counts: q.needed })
    else await search()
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
  // dopo un «Sì» o un «No» l’elenco si rilegge: la misura che il cliente non può chiedere esce subito
  const reload = () => api.newBusiness().then((o) => { if (o.saved?.result) setResult({ ...o.saved.result, at: o.saved.at }) }).catch((e) => setError(e.message))
  const pick = (id) => setPicked((p) => (p.includes(id) ? p.filter((x) => x !== id) : p.length < 4 ? [...p, id] : p))

  if (!result) return <>{outdated && <p className="card p-4 mb-4 text-sm text-ink-2">Ora QUANTO controlla parola per parola chi può chiedere ogni misura. La ricerca di prima non vale più: le tue risposte sono già qui, ti basta scorrerle e cercare di nuovo.</p>}{more
    ? <Steps key="more" title={client?.name} steps={questionSteps({ keys: more.keys, choices: more.choices, counts: more.counts, values: a, set: answer, seen })} finishLabel="Trova i finanziamenti" busyLabel="Leggo le misure e controllo chi può chiederle…" onBack={() => setMore(null)} onFinish={search} />
    : <Steps title={client?.name} steps={[...steps, ...questionSteps({ keys: EXTRA.filter((k) => a[k] != null && a[k] !== ''), choices: opts.choices, values: a, set: answer, seen })]} finishLabel="Trova i finanziamenti" busyLabel="Controllo se manca qualcosa…" onFinish={askThenSearch} />}</>

  return (
    <div className="space-y-6">
      <div className="card p-6 flex flex-wrap items-center gap-4">
        <div className="min-w-0 flex-1">
          <h3 className="text-lg font-semibold text-ink">{client?.name}</h3>
          <p className="text-sm text-ink-2">{result.searched.toLocaleString('it-IT', { useGrouping: 'always' })} misure controllate{result.total_eur ? ` per una spesa di ${fmtEur(result.total_eur).replace(',00', '')}` : ', senza importi'}.</p>
          {result.checked && <p className="text-xs text-ink-2 mt-1">{result.at ? `Ricerca del ${fmtTs(result.at)}` : 'Appena controllato'}: ho riaperto {result.checked.of === 1 && result.checked.pages === 1 ? 'la pagina ufficiale della misura proposta' : `le pagine ufficiali di ${quanti(result.checked.pages, 'misura', 'misure')} su ${result.checked.of}`}{result.checked.unread ? `; ${result.checked.unread === 1 ? 'una non si è potuta leggere e non è proposta' : `${result.checked.unread} non si sono potute leggere e non sono proposte`}` : ''}{result.checked.closed ? `; ${result.checked.closed === 1 ? 'una era chiusa ed è stata tolta' : `${result.checked.closed} erano chiuse e sono state tolte`}` : ''}.</p>}
        </div>
        <button className="btn" onClick={() => { setResult(null) }}><Pencil className="w-3.5 h-3.5" />Cambia le risposte</button>
        {result.items.length > 0 && <><button className="btn-primary" onClick={pdf} disabled={!!busy}>{busy === 'pdf' ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Download className="w-3.5 h-3.5" />}Pagina per il cliente</button>
        <p className="w-full text-xs text-ink-2">{picked.length ? `Nella pagina: ${picked.length} di 4.` : 'Spunta fino a 4 misure da mettere nella pagina. Senza scelta entrano le prime.'}</p></>}
      </div>
      {result.expired > 0 && <p className="text-sm text-ink-2">Dall’ultima ricerca {result.expired === 1 ? 'una misura è scaduta e non compare più' : `${result.expired} misure sono scadute e non compaiono più`}. Premi «Cambia le risposte» per rifarla.</p>}
      {error && <p className="text-xs text-red-700" role="alert">{error}</p>}
      {result.items.length === 0 && <p className="card p-6 text-sm text-ink-2">Oggi nessuna misura è adatta con queste risposte. Prova a controllare regione, ATECO e spese, oppure ripeti la ricerca più avanti.</p>}
      {result.items.length > 0 && (
        <div className="flex flex-wrap gap-2" role="tablist" aria-label="Bandi e agevolazioni">
          {[['ALL', 'Tutti', result.items.length + (result.automatic?.length || 0)], ...SECTIONS.map(([k, t]) => [k, t, result.items.filter((x) => (x.section || 'BANDO') === k).length + (k === 'AGEVOLAZIONE' ? result.automatic?.length || 0 : 0)])].map(([k, t, n]) => (
            <button key={k} role="tab" aria-selected={show === k} onClick={() => setShow(k)} className={`px-3.5 py-2 rounded-full text-xs font-medium transition ${show === k ? 'bg-ink text-white' : 'bg-tint text-ink-2 hover:text-ink'}`}>{t} · {n}</button>
          ))}
        </div>
      )}
      {SECTIONS.filter(([k]) => show === 'ALL' || show === k).map(([k, title, sub]) => {
        const mine = result.items.filter((x) => (x.section || 'BANDO') === k)
        const auto = k === 'AGEVOLAZIONE' ? result.automatic || [] : []
        if (!mine.length && !auto.length) return null
        return (
          <section key={k} className="card p-6 space-y-5" aria-label={title}>
            <div><h3 className="text-lg font-semibold tracking-tight text-ink">{title} <span className="text-mute font-normal">{mine.length + auto.length}</span></h3><p className="text-xs text-ink-2">{sub}</p></div>
            {GROUPS.map(([id, gtitle, gsub]) => {
              const list = mine.filter((x) => x.group === id)
              if (!list.length) return null
              return (
                <div key={id} className="space-y-2">
                  <div><h4 className="text-[15px] font-semibold text-ink">{gtitle} <span className="text-mute font-normal">{list.length}</span></h4><p className="text-xs text-ink-2">{gsub}</p></div>
                  <ul className="space-y-2">{list.map((x) => <Measure key={x.bando_id} x={x} busy={busy} picked={picked.includes(x.bando_id)} onPick={() => pick(x.bando_id)} onBudget={budget} onApply={onApply} onAnswered={reload} />)}</ul>
                </div>
              )
            })}
            {auto.length > 0 && (
              <div className="space-y-2">
                <div><h4 className="text-[15px] font-semibold text-ink">Per chi assume <span className="text-mute font-normal">{auto.length}</span></h4><p className="text-xs text-ink-2">Si chiedono all’INPS o in dichiarazione, senza bando.</p></div>
                <ul className="space-y-2">{auto.map((m) => (
                  <li key={m.id} className="rounded-2xl bg-field border border-line p-4 space-y-1">
                    <p className="text-sm font-semibold text-ink">{m.name}</p>
                    <p className="text-xs text-ink-2">{m.tagline}</p>
                    <div className="flex flex-wrap gap-1.5 text-[11px] font-medium">
                      {m.value && <span className="tag bg-emerald-500/15 text-emerald-800">{m.value} per assunzione, al massimo</span>}
                      {m.timer && <span className="tag bg-amber-500/15 text-amber-800">{m.timer}</span>}
                      {m.when && <span className="tag bg-tint text-ink-2">{m.when}</span>}
                    </div>
                    {m.to_check.length > 0 && <p className="text-xs text-amber-700">Da controllare: {m.to_check.join(' · ')}</p>}
                  </li>
                ))}</ul>
              </div>
            )}
          </section>
        )
      })}
      {result.elsewhere?.length > 0 && show !== 'AGEVOLAZIONE' && (
        <section className="card p-5 space-y-3" aria-label="Aprendo in un’altra regione">
          <div><h3 className="text-lg font-semibold tracking-tight text-ink">Aprendo in un’altra regione <span className="text-mute font-normal">{result.elsewhere.length}</span></h3>
            <p className="text-xs text-ink-2">Valgono solo se la sede è in una di queste regioni. Nessun importo finché la regione non è scelta.</p></div>
          <ul className="space-y-2">{result.elsewhere.map((x) => <Measure key={x.bando_id} x={x} busy={busy} picked={picked.includes(x.bando_id)} onPick={() => pick(x.bando_id)} onBudget={budget} onApply={onApply} onAnswered={reload} />)}</ul>
        </section>
      )}
      <Fold id="nuova-esclusi" title="Esclusi" summary={`${result.excluded_count.toLocaleString('it-IT', { useGrouping: 'always' })} misure non adatte${result.unread ? ` · ${result.unread.toLocaleString('it-IT', { useGrouping: 'always' })} schede ancora da leggere` : ''}`} open={open} onToggle={() => setOpen(!open)}>
        <ul className="space-y-2 pt-2">{result.excluded.map((x) => <li key={x.name} className="text-xs text-ink-2"><strong className="text-ink">{x.name}.</strong> {x.reason}{x.by_studio && <Again id={x.bando_id} onAnswered={reload} />}</li>)}</ul>
      </Fold>
    </div>
  )
}
