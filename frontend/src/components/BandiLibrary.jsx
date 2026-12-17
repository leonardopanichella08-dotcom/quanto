import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { AlertTriangle, CheckCircle2, Clock, ExternalLink, Loader2, Scale } from 'lucide-react'
import { api } from '../lib/api'
import { BANDO_STATUS_STYLE, KIND_STYLE, fmtTs, su, quanti } from '../lib/format'
import { ruleLabel } from '../data/ruleLabels'
import { ChromeCard, Fold, Info } from './ui'
import PipelineButton, { StudyResult } from './PipelineButton'
import Guide from './Guide'
import ResearchPanel from './ResearchPanel'
import TutorialVideo from './TutorialVideo'
import CatalogBrowser from './CatalogBrowser'
import SourcesPanel from './SourcesPanel'
import ApplicationDocs from './ApplicationDocs'
import { Hint, Term } from './Help'

const COV_STYLE = {
  REGOLA_DEL_BANDO: 'bg-ink text-white', SOLO_DATI: 'bg-sky-500/60 text-ink', NON_ATTIVO: 'bg-tint-2 text-mute border border-line-strong',
}
const CONF_STYLE = {
  PRIMARIA: 'text-emerald-700 border-emerald-500/30', SECONDARIA: 'text-amber-700 border-amber-500/30', INTERPRETAZIONE: 'text-sky-700 border-sky-500/30',
  PARSING: 'text-fuchsia-700 border-fuchsia-500/30',
}
const KIND_LABEL = { OBBLIGO: 'obbligo', DIVIETO: 'divieto', LIMITE: 'limite', INFO: 'informazione', DA_REVISIONARE: 'da rivedere' }

function Value({ v }) {
  if (v == null) return <span className="text-amber-700">da decidere</span>
  if (Array.isArray(v)) return <span>{v.join(', ') || '—'}</span>
  if (typeof v === 'boolean') return <span>{v ? 'Sì' : 'No'}</span>
  return <span>{String(v)}</span>
}

function CoverageGrid({ coverage }) {
  return (
    <div className="space-y-3">
      <div className="grid gap-1" style={{ gridTemplateColumns: 'repeat(15, minmax(0, 1fr))' }}>
        {coverage.map((c) => (
          <div key={c.criterion} title={`#${c.criterion} ${c.title}${c.via.length ? ` — regola: ${c.via.join(', ')}` : ''}`}
            className={`aspect-square rounded text-[10px] font-mono flex items-center justify-center ${COV_STYLE[c.status]}`}>{c.criterion}</div>
        ))}
      </div>
      <div className="flex flex-wrap gap-4 text-xs text-ink-2">
        <span><span className="inline-block w-2.5 h-2.5 rounded bg-ink mr-1.5" />attivato da una regola del bando</span>
        <span><span className="inline-block w-2.5 h-2.5 rounded bg-sky-500/60 mr-1.5" />si fa solo sui dati della voce</span>
        <span><span className="inline-block w-2.5 h-2.5 rounded bg-tint-2 border border-line-strong mr-1.5" />spento: il bando non dà la regola</span>
      </div>
    </div>
  )
}

const TIER_STYLE = { UFFICIALE: 'text-emerald-700 border-emerald-500/30', SECONDARIA: 'text-amber-700 border-amber-500/30' }

/** Testo integrale salvato in memoria: senza ricerca mostra l'inizio, con la ricerca mostra i passaggi che contengono le parole cercate. */
function Sources({ bando }) {
  const list = bando.usage.uploaded_sources
  if (!list.length) return <p className="text-xs text-mute">Nessun documento in memoria: cerca il bando sul web oppure aggiungi un documento a mano.</p>
  return (
    <div className="space-y-2">
      <span className="label inline-flex items-center gap-1.5">Documenti da cui derivano le regole ({list.length}) <Hint id="bando_fonti_scaricate" /></span>
      <ul className="space-y-1.5">
        {list.map((s) => (
          <li key={s.sha256} className="space-y-1.5">
            <div className="flex flex-wrap items-center gap-2">
              {s.tier ? <span className={`px-1.5 py-0.5 rounded border text-[11px] font-medium ${TIER_STYLE[s.tier]}`}>{s.tier === 'UFFICIALE' ? 'ufficiale' : 'secondaria'}</span>
                : <span className="px-1.5 py-0.5 rounded border border-line-strong text-[11px] text-ink-2">caricato a mano</span>}
              {s.url ? <a href={s.url} target="_blank" rel="noreferrer" className="text-sky-700 hover:underline inline-flex items-center gap-1 truncate max-w-[60vw] md:max-w-md">{s.name}<ExternalLink className="w-3 h-3 shrink-0" /></a>
                : <span className="text-ink truncate max-w-[60vw] md:max-w-md">{s.name}</span>}
              <span className="text-mute">{s.pages ? `${s.pages} pag. · ` : ''}{s.chars.toLocaleString('it-IT', { useGrouping: 'always' })} caratteri · {fmtTs(s.ts)}</span>
            </div>
          </li>
        ))}
      </ul>
    </div>
  )
}

const itDate = (d) => (d && /^\d{4}-\d{2}-\d{2}$/.test(d) ? d.split('-').reverse().join('/') : null)
// «dal 27/07/2026 al 31/12/2026», «dal …», «fino al …»: una data che non c'è non si scrive («null»)
const periodText = (p) => { const a = itDate(p?.from), b = itDate(p?.to); return a && b ? ` · dal ${a} al ${b}` : a ? ` · dal ${a}` : b ? ` · fino al ${b}` : '' }

const fmtFigure = (f) => {
  const v = f.kind === 'EUR' ? `${Number(f.value).toLocaleString('it-IT', { useGrouping: 'always' })} €` : f.kind === 'PERCENT' ? `${String(f.value).replace('.', ',')} %` : `${f.value} ${f.unit}`
  return `${f.bound === 'MAX' ? 'max ' : f.bound === 'MIN' ? 'min ' : ''}${v}`
}

function Requirements({ items }) {
  const [onlyFigures, setOnlyFigures] = useState(false)
  const [topic, setTopic] = useState('')
  const [q, setQ] = useState('')
  const [limit, setLimit] = useState(40)
  const topics = useMemo(() => {
    const m = {}
    items.forEach((r) => r.topic.split(' / ').forEach((t) => { m[t] = (m[t] || 0) + 1 }))
    return Object.entries(m).sort((a, b) => b[1] - a[1])
  }, [items])
  const withFigures = items.filter((r) => r.figures?.length).length
  const rows = items.filter((r) => (!onlyFigures || r.figures?.length) && (!topic || r.topic.split(' / ').includes(topic)) && (!q.trim() || `${r.text} ${r.topic}`.toLowerCase().includes(q.trim().toLowerCase())))
  const link = (ref) => { const m = ref && ref.match(/^(.*?) — (https?:\/\/\S+)/); return m ? { label: m[1], url: m[2] } : null }
  return (
    <div className="space-y-3">
      <input value={q} onChange={(e) => { setQ(e.target.value); setLimit(40) }} placeholder="Cerca nei requisiti (es. età, fondo perduto, CUP)" aria-label="Cerca nei requisiti" className="field" />
      <div className="flex flex-wrap gap-1.5">
        <button onClick={() => { setTopic(''); setLimit(40) }} className={`px-2 py-1 rounded-lg border text-[11px] ${!topic ? 'border-brand text-ink' : 'border-line-strong text-ink-2 hover:text-ink'}`}>Tutti ({items.length})</button>
        <button onClick={() => { setOnlyFigures(!onlyFigures); setLimit(40) }} className={`px-2 py-1 rounded-lg border text-[11px] ${onlyFigures ? 'border-brand text-ink' : 'border-line-strong text-ink-2 hover:text-ink'}`}>Tetti e soglie ({withFigures})</button>
        {topics.slice(0, 14).map(([t, n]) => (
          <button key={t} onClick={() => { setTopic(t === topic ? '' : t); setLimit(40) }} className={`px-2 py-1 rounded-lg border text-[11px] ${topic === t ? 'border-brand text-ink' : 'border-line-strong text-ink-2 hover:text-ink'}`}>{t} ({n})</button>
        ))}
      </div>
      <p className="text-[11px] text-mute">{rows.length} di {quanti(items.length, 'requisito', 'requisiti')}</p>
      {rows.slice(0, limit).map((r) => {
        const l = link(r.source_ref)
        return (
          <div key={r.seq} className="p-3 bg-field border border-line rounded-xl text-xs space-y-1.5">
            <div className="flex flex-wrap items-center gap-2">
              <span className={`px-1.5 py-0.5 rounded border text-[11px] font-medium ${KIND_STYLE[r.kind]}`}>{KIND_LABEL[r.kind] || r.kind}</span>
              <span className="font-medium text-ink">{r.topic}</span>
              {r.criteria.map((c) => <span key={c} className="font-mono text-[11px] text-brand-ink">#{c}</span>)}
            </div>
            <p className="text-ink-2 leading-relaxed">{r.text}</p>
            {r.figures?.length > 0 && <div className="flex flex-wrap gap-1.5">{r.figures.map((f, i) => <span key={i} className="px-1.5 py-0.5 rounded border border-brand/40 text-[11px] font-mono text-brand-ink">{fmtFigure(f)}</span>)}</div>}
            {l ? <p className="text-[11px] text-mute truncate">Fonte: <a href={l.url} target="_blank" rel="noreferrer" className="hover:underline text-sky-700">{l.label}</a></p>
              : r.source_ref && <p className="text-[11px] text-mute">{r.source_ref}</p>}
          </div>
        )
      })}
      {rows.length > limit && <button onClick={() => setLimit(limit + 40)} className="btn">Mostra altri {Math.min(40, rows.length - limit)}</button>}
      {rows.length === 0 && <p className="text-xs text-mute">Nessun requisito con questi filtri.</p>}
    </div>
  )
}

const TAB_HINT = { rules: 'bando_scheda_regole', reqs: 'bando_scheda_req', spese: 'bando_scheda_req', cov: 'bando_scheda_cov', src: 'bando_scheda_fonti' }

function Detail({ bando, onUse, using, onStudied }) {
  const [tab, setTab] = useState('rules')
  const rules = bando.rules.filter((r) => r.status === 'PUBLISHED')        // le regole in disaccordo le vede solo il Quartier Generale
  const requirements = bando.requirements.filter((r) => r.kind !== 'DA_REVISIONARE')
  const scope = bando.expense_scope || { excluded: [], eligible: [] }
  const study = bando.study || {}
  const noBudget = bando.access?.budget === false
  const tabs = [['rules', `Regole (${rules.length})`], ['reqs', `Requisiti (${requirements.length})`], ['spese', `Progetti e voci di spesa (${(bando.project_types || []).length + scope.excluded.length + scope.eligible.length})`], ['cov', 'Controlli attivati'], ['dom', 'Per fare la domanda'], ['src', 'Fonti']]
  return (
    <ChromeCard label={`quanto.app/bandi/${bando.bando_id}`} bodyClassName="p-5 space-y-4">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0">
          <h3 className="font-display font-bold tracking-tight text-lg">{bando.name}</h3>
          <p className="text-xs text-ink-2">{bando.issuer}{periodText(bando.period)}</p>
          <span className={`inline-block mt-2 px-2 py-0.5 text-[11px] font-medium rounded border ${BANDO_STATUS_STYLE(bando.status || '')}`}>{bando.status || bando.extraction_status}</span>
        </div>
        <div className="space-y-1 max-w-xs">
          {noBudget
            ? <p className="text-xs text-sky-800 rounded-xl bg-sky-500/5 border border-sky-500/20 p-2.5 leading-snug">È un’agevolazione: non si fa un budget di spese{bando.access?.base ? `. Si calcola ${su(bando.access.base)}` : ''}.</p>
            : study.budget_ready && (
              <button onClick={() => onUse(bando.bando_id)} disabled={using} className="btn-primary flex items-center gap-2">
                {using && <Loader2 className="w-3.5 h-3.5 animate-spin" />}Fai il budget per questo bando
              </button>
            )}
        </div>
      </div>

      {bando.benefit && (
        <div className="p-3 rounded-xl bg-field border border-line text-xs text-ink-2 leading-relaxed">
          <span className="label block mb-1">Che tipo di aiuto è: {bando.benefit.type}</span>{bando.benefit.summary}
        </div>
      )}
      {!bando.curated && study.studied && <StudyResult study={study} />}
      {!bando.curated && (!study.studied || study.retry) && <PipelineButton key={`${bando.bando_id}-${study.last_read || 'mai'}`} bandoId={bando.bando_id} onDone={onStudied} label={study.studied ? 'Riprova la lettura' : 'Studia il bando'} hint="Cerca e rilegge le fonti ufficiali, poi aggiorna regole e requisiti. Non cambia i tuoi budget." />}
      {bando.status?.startsWith('CHIUSO') && <p className="text-xs text-amber-700 flex gap-2"><AlertTriangle className="w-4 h-4 shrink-0" />Bando chiuso: utile per progetti in corso o per fare confronti.</p>}

      <div className="flex items-center gap-3">
        <div className="flex flex-wrap gap-x-5 gap-y-1 border-b border-line flex-1">
          {tabs.map(([id, label]) => (
            <button key={id} onClick={() => setTab(id)} className={`pb-2 text-xs -mb-px border-b-2 ${tab === id ? 'border-brand text-ink font-medium' : 'border-transparent text-ink-2 hover:text-ink'}`}>{label}</button>
          ))}
        </div>
        <Hint id={TAB_HINT[tab]} />
      </div>

      {tab === 'rules' && (
        <div className="space-y-2">
          {rules.map((r) => (
            <div key={r.key} className="p-3 bg-field border border-line rounded-xl text-xs space-y-1">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="font-medium text-ink" title={r.key}>{ruleLabel(r.key)}</span>
                <span className="font-mono font-semibold text-brand-ink"><Value v={r.value} /></span>
              </div>
              <div className="flex flex-wrap items-center gap-2 text-xs text-ink-2">
                <span className={`px-1.5 py-0.5 rounded border font-medium ${CONF_STYLE[r.confidence] || 'text-ink-2 border-line-strong'}`}>{r.confidence}</span>
                {r.criteria.length > 0 && <span>controlli: {r.criteria.map((c) => `#${c}`).join(' ')}</span>}
              </div>
              {r.source_ref && <p className="text-xs text-mute leading-relaxed">{r.source_ref}</p>}
            </div>
          ))}
          {rules.length === 0 && <p className="text-xs text-mute">Nessuna regola numerica pubblicata.</p>}
          <p className="text-xs text-mute pt-1">Che cosa significano PRIMARIA, SECONDARIA…? Clicca <Term id="confidenza">affidabilità di una regola</Term>.</p>
        </div>
      )}

      {tab === 'reqs' && <Requirements items={requirements} />}
      {tab === 'spese' && (
        <div className="space-y-4 text-xs">
          <div className="space-y-2">
            <p className="font-medium text-ink">Come si accede · non tutti i bandi chiedono un progetto</p>
            {(bando.funding_modes?.modes || []).length === 0 && <p className="text-mute">Dai testi letti non si capisce con che modalità si accede: non la indovino.</p>}
            {(bando.funding_modes?.modes || []).slice(0, 3).map((m, i) => (
              <div key={m.code} className="p-3 bg-field border border-line rounded-xl space-y-1">
                <div className="flex flex-wrap items-center gap-2"><span className="font-medium text-ink">{m.label}</span>{i === 0 && <span className="px-1.5 py-0.5 rounded border text-[10px] border-brand/50 text-brand-ink">principale</span>}<span className="text-mute">{m.needs_project ? 'chiede un progetto' : 'non chiede un progetto'}</span></div>
                <p className="text-ink-2">Si calcola {su(m.base)}.</p>
                <p className="text-mute">Esempio: {m.example}</p>
                {m.evidence.map((e, j) => <p key={j} className="text-mute leading-relaxed">«{e}»</p>)}
              </div>
            ))}
          </div>
          <div className="space-y-2">
            <p className="font-medium text-ink">Che tipo di progetto finanzia · {(bando.project_types || []).length}</p>
            {(bando.project_types || []).length === 0 && <p className="text-mute">Nei testi letti non compaiono tipologie di progetto riconoscibili: non le indovino.</p>}
            {(bando.project_types || []).map((t) => (
              <div key={t.code} className="p-3 bg-field border border-line rounded-xl space-y-1">
                <div className="flex flex-wrap items-center gap-2"><span className="font-medium text-ink">{t.label}</span><span className="text-mute">{t.mentions} {t.mentions === 1 ? 'frase' : 'frasi'}</span></div>
                {t.evidence.map((e, i) => <p key={i} className="text-mute leading-relaxed">«{e}»</p>)}
              </div>
            ))}
          </div>
          <Info label="Come funziona">Le voci di spesa che il testo del bando nomina, oltre alle cinque categorie: quelle escluse non entrano nel budget né nel contributo stimato. Ogni voce porta la frase del bando che la riguarda; se un bando non le nomina non le invento.</Info>
          {[['excluded', 'Escluse per nome', 'text-red-700 border-red-500/30'], ['eligible', 'Nominate come ammesse', 'text-emerald-700 border-emerald-500/30']].map(([k, title, tone]) => (
            <div key={k} className="space-y-2">
              <p className="font-medium text-ink">{title} · {scope[k].length}</p>
              {scope[k].length === 0 && <p className="text-mute">Nessuna voce nominata in questo senso nei testi letti.</p>}
              {scope[k].map((v) => (
                <div key={v.code} className="p-3 bg-field border border-line rounded-xl space-y-1">
                  <div className="flex flex-wrap items-center gap-2"><span className="font-medium text-ink">{v.label}</span><span className={`px-1.5 py-0.5 rounded border text-[10px] ${tone}`}>{k === 'excluded' ? 'non ammessa' : 'ammessa'}</span></div>
                  {v.evidence.map((e, i) => <p key={i} className="text-mute leading-relaxed">«{e}»</p>)}
                </div>
              ))}
            </div>
          ))}
        </div>
      )}

      {tab === 'dom' && <ApplicationDocs bandoId={bando.bando_id} auto />}

      {tab === 'cov' && (
        <div className="space-y-3">
          <p className="text-xs text-ink-2 leading-relaxed">Dei 60 controlli: <strong className="text-brand-ink">{bando.coverage_summary.REGOLA_DEL_BANDO}</strong> sono attivati da regole di questo bando, <strong className="text-sky-700">{bando.coverage_summary.SOLO_DATI}</strong> si fanno solo sui dati che inserisci nelle voci, <strong className="text-ink-2">{bando.coverage_summary.NON_ATTIVO}</strong> restano spenti perché il bando non dà la regola. Passa il mouse su un quadratino per leggere il nome del controllo.</p>
          <CoverageGrid coverage={bando.coverage} />
        </div>
      )}

      {tab === 'src' && (
        <div className="space-y-5 text-xs">
          <Sources bando={bando} />
          {bando.legal_refs?.length > 0 && <div><span className="label">Atti di legge citati nei documenti</span><ul className="mt-1 space-y-1 text-ink-2 list-disc pl-4">{bando.legal_refs.map((l) => <li key={l}>{l}</li>)}</ul></div>}
          {bando.sources?.length > 0 && (
            <div><span className="label">Fonti consultate</span>
              <ul className="mt-1 space-y-1.5">{bando.sources.map((s) => (
                <li key={s.url} className="flex flex-wrap items-center gap-2">
                  <span className={`px-1.5 py-0.5 rounded border text-[11px] font-medium ${CONF_STYLE[s.confidence]}`}>{s.confidence}</span>
                  <a href={s.url} target="_blank" rel="noreferrer" className="text-sky-700 hover:underline inline-flex items-center gap-1">{s.title}<ExternalLink className="w-3 h-3" /></a>
                  <span className="text-mute">letta il {s.accessed}</span>
                </li>))}</ul></div>
          )}
          {bando.usage.uploaded_sources.length > 0 && (
            <div><span className="label">Testi caricati</span>
              {bando.usage.uploaded_sources.map((s) => <p key={s.sha256} className="font-mono text-[11px] text-ink-2">{s.name} · {s.chars.toLocaleString('it-IT', { useGrouping: 'always' })} car. · {fmtTs(s.ts)} · {s.sha256.slice(0, 12)}…</p>)}</div>
          )}
          <p className="text-xs text-mute">Queste schede non sostituiscono il bando: verifica le regole sul testo ufficiale prima di presentare la domanda.</p>
        </div>
      )}
    </ChromeCard>
  )
}

export default function BandiLibrary({ bandi, selectedId, onSelect, onReload }) {
  const [detail, setDetail] = useState(null)
  const [openId, setOpenId] = useState(selectedId || null)
  const [using, setUsing] = useState(false)
  const [error, setError] = useState(null)
  const [refs, setRefs] = useState([])
  const [catalogPick, setCatalogPick] = useState(null)
  const [picking, setPicking] = useState(null)
  const researchRef = useRef(null)
  const [researchOpen, setResearchOpen] = useState(false)        // chiuso di base: si apre scegliendo un bando dal catalogo o toccandolo

  const load = useCallback(async (id) => {
    setOpenId(id); setError(null)
    try { setDetail(await api.bandoDetail(id)) } catch (e) { setError(e.message) }
  }, [])

  // Ricarica il dettaglio quando il bando selezionato cambia da fuori (non solo al primo montaggio):
  // "load" imposta anche openId, quindi un clic nella lista non fa ripartire questo effetto in loop.
  useEffect(() => { if (selectedId && selectedId !== openId) load(selectedId) }, [selectedId]) // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => { api.bandoReferences().then(setRefs).catch(() => {}) }, [])

  const use = async (id) => {
    setUsing(true); setError(null)
    try { await onSelect(id) } catch (e) { setError(e.message) } finally { setUsing(false) }
  }

  return (
    <div className="space-y-6">
      <Guide page="bandi" />
      <TutorialVideo id="T03" />
      {error && <div className="p-3 rounded-xl border border-red-500/30 text-red-700 text-xs">{error}</div>}

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6 items-start">
        <div className="space-y-3 min-w-0">
          <p className="text-[11px] text-mute leading-relaxed px-1">
            «N/60» è quanti criteri <em>questo</em> bando attiva, non un punteggio di completezza. <Hint id="bando_controlli_attivi" />
          </p>
          {bandi.map((b) => (
            <button key={b.bando_id} onClick={() => load(b.bando_id)}
              className={`w-full text-left card p-4 space-y-2 transition hover:border-line-strong ${openId === b.bando_id ? '!border-brand' : ''}`}>
              <div className="flex items-start justify-between gap-2">
                <span className="font-semibold text-sm leading-snug min-w-0 break-words">{b.name}</span>
                {selectedId === b.bando_id && <CheckCircle2 className="w-4 h-4 text-brand-ink shrink-0" aria-label="In uso" />}
              </div>
              <div className="flex flex-wrap items-center gap-2">
                <span className={`px-2 py-0.5 text-[11px] font-medium rounded border ${BANDO_STATUS_STYLE(b.status || '')}`}>{(b.status || '').split(' (')[0] || b.extraction_status}</span>
                <span className="text-xs text-mute min-w-0 break-words">{b.issuer}</span>
                {b.last_activity_ts && <span className="text-[11px] text-mute inline-flex items-center gap-1 ml-auto"><Clock className="w-3 h-3" />visto {fmtTs(b.last_activity_ts)}</span>}
              </div>
              {(b.when || b.first_come || b.budget === false) && <div className="flex flex-wrap gap-1.5 text-[11px] font-medium">
                <span className={`px-2 py-0.5 rounded-full ${b.budget === false ? 'bg-sky-500/15 text-sky-800' : 'bg-tint text-ink-2'}`}>{b.budget === false ? 'Agevolazione' : 'Bando'}</span>
                {b.when && <span className={`px-2 py-0.5 rounded-full ${b.when.urgent ? 'bg-amber-500/15 text-amber-800' : 'bg-tint text-ink-2'}`}>{b.when.text}</span>}
                {b.first_come && <span className="px-2 py-0.5 rounded-full bg-ink text-white" title={b.first_come}>Vince chi arriva prima</span>}
              </div>}
              <div className="grid grid-cols-3 gap-2 text-[11px] text-ink-2 font-mono">
                <span>{quanti(b.rules_count, 'regola', 'regole')}</span><span>{quanti(b.requirements_count, 'requisito', 'requisiti')}</span><span>{b.coverage.REGOLA_DEL_BANDO}/60 controlli</span>
              </div>
            </button>
          ))}
          {refs.map((r) => (
            <div key={r.id} className="card p-4 space-y-1.5">
              <div className="flex items-center gap-2"><Scale className="w-4 h-4 text-ink-2" /><span className="font-semibold text-xs">{r.title}</span></div>
              <p className="text-xs text-ink-2 leading-relaxed">{r.summary}</p>
              <p className="text-[11px] text-amber-700">{r.note}</p>
              <a href={r.url} target="_blank" rel="noreferrer" className="text-xs text-sky-700 hover:underline inline-flex items-center gap-1">EUR-Lex<ExternalLink className="w-3 h-3" /></a>
            </div>
          ))}
        </div>

        <div className="lg:col-span-2 space-y-6 min-w-0">
          {detail ? <Detail bando={detail} onUse={use} using={using} onStudied={async () => { await onReload(); await load(detail.bando_id) }} /> : (
            <div className="card p-10 text-center text-sm text-mute">Scegli un bando dall’elenco per vederne regole, requisiti e fonti.</div>
          )}
          <SourcesPanel />
          <CatalogBrowser picking={picking} onPick={(item) => {
            setPicking(item.bando_id); setCatalogPick(item); setResearchOpen(true)
            researchRef.current?.scrollIntoView({ behavior: 'smooth', block: 'start' })
            setTimeout(() => setPicking((p) => (p === item.bando_id ? null : p)), 20000)   // rete di sicurezza: non resta bloccato se qualcosa fallisce prima di "onDone"
          }} />
          <div ref={researchRef}>
            <Fold id="fold-ricerca" title="Cerca e studia un bando sul web" summary="Scrivi il nome: QUANTO lo cerca, scarica le fonti ufficiali e le legge" open={researchOpen} onToggle={() => setResearchOpen(!researchOpen)}>
              <ResearchPanel bare pick={catalogPick} onUse={use} onDone={async (id) => { setPicking(null); await onReload(); await load(id) }} />
            </Fold>
          </div>
        </div>
      </div>
    </div>
  )
}
