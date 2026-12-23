import React, { useEffect, useState } from 'react'
import { ArrowRight, CheckCircle2, Loader2 } from 'lucide-react'
import NumberInput from './NumberInput'
import { api } from '../lib/api'
import { Uploader } from './ProfileSetup'
import Steps from './Steps'
import { QUESTIONS, questionSteps } from './Domande'

const YESNO = [[true, 'Sì'], [false, 'No'], [null, 'Non lo so']]
const AGES = [['U35', 'Meno di 35 anni'], ['U40', 'Da 35 a 39 anni'], ['OVER40', '40 anni o più'], [null, 'Non lo so']]
const lastYear = new Date().getFullYear() - 1

/** Primo contatto: chi hai davanti e come si chiama. Poi le domande giuste per quel cliente. */
export function NewClient({ onCreated, onBack }) {
  const [fresh, setFresh] = useState(undefined)
  const [name, setName] = useState('')
  return (
    <Steps title="Nuovo cliente" counter={false} onBack={onBack} finishLabel="Continua" onFinish={async () => onCreated(await api.createClient(name.trim()), fresh)}
      steps={[
        { id: 'who', q: 'Chi hai davanti?', value: fresh, save: setFresh, options: [[false, 'Un’impresa che esiste già', 'Ha una partita IVA e almeno un anno di conti.'], [true, 'Una nuova impresa', 'Deve ancora aprire, o ha appena aperto.']] },
        { id: 'name', q: 'Come si chiama?', why: fresh ? 'Il nome del cliente o dell’idea.' : 'Il nome dell’azienda.', ok: name.trim().length >= 2, body: <input className="field !text-base !py-3" aria-label="Nome del cliente" placeholder={fresh ? 'es. Pizzeria di Marco' : 'es. Officina Rossi SRL'} maxLength={200} value={name} onChange={(e) => setName(e.target.value)} /> },
      ]} />
  )
}

/** Le domande su un'impresa che esiste, una per schermata. Quelle a cui risponde la visura si saltano. Con ``only`` se ne fa una sola. */
export function ExistingClient({ name, only, onDone, onFind, onBack }) {
  const [ov, setOv] = useState(null)
  const [v, setV] = useState({})
  const [skip, setSkip] = useState(new Set())
  const [error, setError] = useState(null)
  const [done, setDone] = useState(false)
  const [money, setMoney] = useState({ revenue_eur: '', personnel_eur: '' })
  const [more, setMore] = useState(null)                  // le domande in più che contano per questo cliente
  const [seen, setSeen] = useState({})

  const read = async () => {
    const o = await api.profile()
    const vals = Object.fromEntries(o.fields.map((f) => [f.key, f.value]))
    vals.company_type = vals.company_type || o.company_type
    setOv(o); setV((cur) => ({ ...cur, ...vals }))
    return [o, vals]
  }
  const known = (o, vals) => new Set([...Object.keys(vals).filter((k) => vals[k] != null), ...(o.last_year != null ? ['balance'] : []), ...(o.documents.total ? ['visura'] : [])])
  useEffect(() => { read().then(([o, vals]) => setSkip(known(o, vals))).catch((e) => setError(e.message)) }, []) // eslint-disable-line react-hooks/exhaustive-deps
  if (error) return <p className="text-sm text-red-700">{error}</p>
  if (!ov) return <p className="text-xs text-ink-2 flex items-center gap-2"><Loader2 className="w-3.5 h-3.5 animate-spin" />Carico…</p>

  const keep = (k) => async (x) => { setV((c) => ({ ...c, [k]: x })); await api.saveProfile({ [k]: x }) }
  const field = (k, props, clean = (x) => x) => ({
    value: v[k], save: () => api.saveProfile({ [k]: v[k] === '' || v[k] == null ? null : clean(v[k]) }),
    body: <input className="field !text-base !py-3" aria-label={props.label} {...props} value={v[k] ?? ''} onChange={(e) => setV({ ...v, [k]: e.target.value })} />,
  })
  const answer = { values: v, seen, set: (k, x) => { setV((c) => ({ ...c, [k]: x })); setSeen((c) => ({ ...c, [k]: true })) }, save: (k, x) => api.saveProfile({ [k]: x }), choices: ov.choices }
  const ask = async () => {                               // dopo le domande di base: solo quelle che cambiano l’esito di almeno una misura
    const r = await api.openQuestions()
    const keys = QUESTIONS.filter((k) => r.needed[k])
    if (keys.length) setMore({ keys, counts: r.needed })
    else setDone(true)
  }
  const solo = v.company_type === 'DITTA'
  const tax = solo || v.company_type === 'PERSONE'
  const all = [
    { id: 'company_type', q: 'Che tipo di impresa è?', value: v.company_type, save: keep('company_type'), options: [['DITTA', 'Ditta o professionista', 'Negozio, artigiano, autonomo'], ['PERSONE', 'Società di persone', 'SNC, SAS, società semplice'], ['CAPITALI', 'Società di capitali', 'SRL, SRLS, SPA']] },
    { id: 'visura', q: 'Hai la visura camerale?', why: 'Se la carichi, molte domande si saltano da sole.', next: ov.documents.total ? 'Avanti' : 'Non ce l’ho, continua',
      body: <Uploader auto fixedType="COMPANY_REGISTRY" hint="Visura in PDF" onUploaded={async () => { const [o, vals] = await read(); setSkip((cur) => new Set([...cur, ...[...known(o, vals)].filter((k) => k !== 'company_type' && k !== 'visura')])) }} /> },
    { id: 'founders_age', q: solo ? 'Quanti anni ha il titolare?' : 'Che età ha la maggioranza dei soci?', why: 'Ci sono agevolazioni per i giovani.', value: v.founders_age, save: keep('founders_age'), options: AGES },
    { id: 'women_majority', q: solo ? 'Il titolare è una donna?' : 'La maggioranza dei soci è di donne?', why: 'Ci sono agevolazioni per le imprese femminili.', value: v.women_majority, save: keep('women_majority'), options: YESNO },
    { id: 'founders_unemployed', q: solo ? 'Il titolare è senza lavoro?' : 'Un socio è senza lavoro?', why: 'Alcuni fondi sono per chi non ha un impiego.', value: v.founders_unemployed, save: keep('founders_unemployed'), options: YESNO },
    { id: 'region', q: 'In quale regione ha la sede?', ok: !!v.region, save: () => api.saveProfile({ region: v.region }),
      body: <select className="field !text-base !py-3" aria-label="Regione" value={v.region || ''} onChange={(e) => setV({ ...v, region: e.target.value })}><option value="">Scegli la regione</option>{ov.regions.map((r) => <option key={r}>{r}</option>)}</select> },
    { id: 'founded_year', q: 'In che anno ha aperto?', ...field('founded_year', { label: 'Anno di apertura', type: 'number', min: 1800, max: lastYear + 1, placeholder: 'es. 2015' }, Number) },
    { id: 'ateco_code', q: 'Qual è il codice ATECO?', why: 'Serve a togliere i bandi di altri settori. Se non lo sai, vai avanti.', ...field('ateco_code', { label: 'Codice ATECO', placeholder: 'es. 56.10' }) },
    { id: 'employees', q: 'Quanti dipendenti ha?', why: 'Se nessuno, scrivi 0.', ...field('employees', { label: 'Dipendenti', type: 'number', min: 0, placeholder: '0' }, Number) },
    { id: 'durc_regular', only: true, q: 'È in regola con contributi e imposte?', why: 'Quasi ogni agevolazione chiede il DURC regolare.', value: v.durc_regular, save: keep('durc_regular'), options: YESNO },
    ...(tax ? [] : [{ id: 'exports_10pct', only: true, q: 'Almeno il 10% del fatturato viene dall’estero?', why: 'Vale anche se vende a clienti che esportano. Serve per i fondi SIMEST.', value: v.exports_10pct, save: keep('exports_10pct'), options: YESNO }]),
    ...(tax || !(Number(v.founded_year) >= lastYear - 4) ? [] : [{ id: 'is_innovative_startup', q: 'È una start-up innovativa?', why: 'Solo se è iscritta alla sezione speciale del Registro delle imprese.', value: v.is_innovative_startup, save: keep('is_innovative_startup'), options: YESNO }]),
    tax ? { id: 'balance', only: true, q: 'Due numeri dall’ultima dichiarazione', why: `Dichiarazione dei redditi del ${lastYear}. Se non li hai, vai avanti.`,
      ok: !money.revenue_eur === !money.personnel_eur, save: () => (money.revenue_eur ? api.saveFinancials(lastYear, { revenue_eur: Number(money.revenue_eur), personnel_eur: Number(money.personnel_eur) }) : null),
      body: <>{[['revenue_eur', 'Ricavi o compensi (€)'], ['personnel_eur', 'Spese per il personale (€, 0 se nessuna)']].map(([k, l]) => <label key={k} className="block space-y-1"><span className="text-sm text-ink">{l}</span><NumberInput className="field !text-base !py-3" min="0" value={money[k]} onChange={(e) => setMoney({ ...money, [k]: e.target.value })} /></label>)}</> }
      : { id: 'balance', only: true, q: 'Carica l’ultimo bilancio', why: 'Da qui QUANTO legge ricavi, costi e personale.', next: ov.last_year == null ? 'Lo carico dopo' : 'Avanti', body: <Uploader auto fixedType="BALANCE_SHEET" hint="Bilancio in PDF" onUploaded={read} /> },
    ...questionSteps({ ...answer, keys: QUESTIONS }).map((s) => ({ ...s, only: true })),
  ]
  const steps = only ? all.filter((s) => s.id === only) : all.filter((s) => !s.only && !skip.has(s.id))
  if (more && !done) return <Steps key="more" title={name} steps={questionSteps({ ...answer, keys: more.keys, counts: more.counts })} onBack={() => setMore(null)} onFinish={async () => { await read(); setMore(null); setDone(true) }} />

  if (!done && !steps.length && !only) return <Ask run={ask} />
  if (done || !steps.length) {
    return (
      <div className="max-w-xl mx-auto pt-8 text-center space-y-6">
        <CheckCircle2 className="w-10 h-10 mx-auto text-ink" />
        <div className="space-y-2"><h2 className="text-2xl md:text-3xl font-semibold tracking-tight text-ink">{name} è pronta.</h2>
          <p className="text-sm text-ink-2">{ov.last_year == null && !money.revenue_eur ? `Per cercare basta questo. ${tax ? 'La dichiarazione dei redditi' : 'Il bilancio'} si aggiunge dopo, dalla scheda: serve solo a calcolare gli importi.` : 'Ora QUANTO cerca cosa le spetta.'}</p></div>
        <div className="flex flex-wrap justify-center gap-3"><button className="btn-primary !px-6" onClick={() => onFind(ov.last_year == null && !money.revenue_eur)}>Trova le agevolazioni<ArrowRight className="w-3.5 h-3.5" /></button><button className="btn" onClick={onDone}>Vedi la scheda</button></div>
      </div>
    )
  }
  return <Steps key={only || 'all'} title={name} steps={steps} finishLabel={only ? 'Salva' : 'Fine'} onBack={onBack} onFinish={async () => { if (only) onDone(); else { await read(); await ask() } }} />
}

/** Profilo già completo (per esempio dalla visura): si va diritti alle domande che contano, se ce ne sono. */
function Ask({ run }) {
  const [error, setError] = useState(null)
  useEffect(() => { run().catch((e) => setError(e.message)) }, []) // eslint-disable-line react-hooks/exhaustive-deps
  return error ? <p className="text-sm text-red-700">{error}</p> : <p className="text-xs text-ink-2 flex items-center gap-2"><Loader2 className="w-3.5 h-3.5 animate-spin" />Guardo cosa manca…</p>
}
