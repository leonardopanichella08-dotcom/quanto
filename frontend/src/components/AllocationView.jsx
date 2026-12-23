import React, { useCallback, useEffect, useRef, useState } from 'react'
import AdmissionCheck from './AdmissionCheck'
import { api } from '../lib/api'
import { fmtEur, fmtNum, su, CATEGORY_LABEL, STATUS_LABEL, STATUS_STYLE, quanti } from '../lib/format'
import { leggiNumero } from '../lib/numero'
import { nextStep } from '../lib/profileSteps'
import { AlertTriangle, CheckCircle2, ChevronDown, ChevronRight, CircleHelp, ExternalLink, FolderOpen, Loader2, XCircle } from 'lucide-react'
import { CostConfirm, fmtTok } from './Tokens'
import { Fold, HScroll, Info, Note } from './ui'
import HowItWorks from './HowItWorks'
import TutorialVideo from './TutorialVideo'
import { flashTo, takeAllocationTarget, useNav } from '../lib/nav'
import { WordsContext, docWords } from '../lib/words'
import Guide from './Guide'
import PipelineButton, { StudyResult } from './PipelineButton'
import ApplicationDocs from './ApplicationDocs'
import { MeasuresPanel, TotalPanel } from './Composition'
import { loadChoice, saveChoice, withChoice, withoutChoice } from '../lib/measureChoice'
import { Hint } from './Help'
import ForecastStep from './ForecastStep'
import AgentBar from './AgentBar'
import { Timing } from './NewBusiness'
import PotentialStep from './PotentialStep'
import ProjectIdeas from './ProjectIdeas'
import { BandiChart, ForecastChart, PlanChart, PotentialChart, ProfileChart } from './StepCharts'

const PALETTE = ['#2f3b45', '#3f8f78', '#c8a24a', '#8a9aa6', '#b86b4b', '#6f7d4f', '#a9b8b0', '#7a5c61', '#d3b98a', '#4f6d7a', '#b0a8b9', '#94a3b8']

/** Flusso delle spese verso i fondi: lo spessore è proporzionale all'importo coperto (dati del solver, nessun calcolo qui). */
function Sankey({ plan }) {
  const items = plan.allocation_plan
  const allFunds = plan.fund_usage.map((f) => f.fund_id)
  const funds = plan.fund_usage.filter((f) => f.used_eur > 0)
  const gross = items.reduce((s, i) => s + i.gross_amount_eur, 0) || 1
  const W = 760, H = Math.max(240, items.length * 30), gap = 6, X0 = 200, X1 = W - 170
  const scale = (H - gap * Math.max(items.length, funds.length + 1)) / gross
  const leftY = {}
  let y = 0
  items.forEach((i) => { leftY[i.item_id] = y; y += i.gross_amount_eur * scale + gap })
  const rightNodes = [...funds.map((f) => ({ id: f.fund_id, total: f.used_eur, color: PALETTE[allFunds.indexOf(f.fund_id) % PALETTE.length] })),
    { id: 'CARICO ENTE', total: plan.net_cost_to_entity_eur, color: '#f59e0b' }]
  const rightY = {}
  y = 0
  rightNodes.forEach((n) => { rightY[n.id] = y; y += n.total * scale + gap })
  const offL = {}, offR = {}
  const links = []
  items.forEach((i) => {
    const parts = [...i.coverage.map((c) => ({ to: c.fund_id, amount: c.covered_amount_eur })), { to: 'CARICO ENTE', amount: i.net_cost_to_entity_eur }].filter((p) => p.amount > 0)
    parts.forEach((p) => {
      const h = p.amount * scale
      const y0 = leftY[i.item_id] + (offL[i.item_id] || 0), y1 = rightY[p.to] + (offR[p.to] || 0)
      offL[i.item_id] = (offL[i.item_id] || 0) + h; offR[p.to] = (offR[p.to] || 0) + h
      const node = rightNodes.find((n) => n.id === p.to)
      links.push(<path key={`${i.item_id}-${p.to}`} d={`M${X0},${y0 + h / 2} C${(X0 + X1) / 2},${y0 + h / 2} ${(X0 + X1) / 2},${y1 + h / 2} ${X1},${y1 + h / 2}`} stroke={node?.color || '#a3a39a'} strokeOpacity="0.45" strokeWidth={Math.max(1, h)} fill="none"><title>{`${i.label || i.item_id} → ${p.to}: ${fmtEur(p.amount)}`}</title></path>)
    })
  })
  return (
    <div className="overflow-x-auto"><svg width={W} height={H + 10} role="img" aria-label="Flusso delle spese verso i fondi">
      {links}
      {items.map((i) => <g key={i.item_id}><rect x={X0 - 6} y={leftY[i.item_id]} width="6" height={Math.max(2, i.gross_amount_eur * scale)} fill="#8a8a80" /><text x={X0 - 12} y={leftY[i.item_id] + Math.max(2, i.gross_amount_eur * scale) / 2 + 3} fontSize="11" fontFamily="Now, Outfit, sans-serif" textAnchor="end" fill="#45453d">{(i.label || i.item_id).length > 24 ? `${(i.label || i.item_id).slice(0, 23)}…` : (i.label || i.item_id)}</text></g>)}
      {rightNodes.map((n) => <g key={n.id}><rect x={X1} y={rightY[n.id]} width="6" height={Math.max(2, n.total * scale)} fill={n.color} /><text x={X1 + 12} y={rightY[n.id] + Math.max(2, n.total * scale) / 2 + 3} fontSize="11" fontFamily="Now, Outfit, sans-serif" fill="#45453d">{n.id.length > 22 ? `${n.id.slice(0, 21)}…` : n.id}</text></g>)}
    </svg></div>
  )
}

const TARGETS = [
  ['MINIMIZE_NET_COST', 'Pagare il meno possibile di tasca propria'],
  ['MAXIMIZE_COVERED_ITEMS', 'Coprire più spese possibile'],
  ['MINIMIZE_FUNDS_INVOLVED', 'Usare meno fondi possibile'],
]

const FIT = {
  ADATTO: ['Adatto', 'bg-emerald-500/15 text-emerald-700 border-emerald-500/30'],
  DA_VERIFICARE: ['Da confermare', 'bg-amber-500/15 text-amber-700 border-amber-500/30'],
  NON_ADATTO: ['Non adatto', 'bg-red-500/10 text-red-700 border-red-500/30'],
}
const CHECK_ICON = { OK: [CheckCircle2, 'text-emerald-700'], FAIL: [XCircle, 'text-red-700'], UNKNOWN: [CircleHelp, 'text-amber-700'] }
const MISSING_LABEL = { region: 'la regione della sede', province: 'la provincia della sede', employees: 'il numero di dipendenti', ateco_code: 'il codice ATECO', is_innovative_startup: 'se sei una start-up innovativa', founded_year: 'l’anno di costituzione', founders_age: 'l’età del socio più giovane', women_majority: 'se l’impresa è a prevalenza femminile', founders_unemployed: 'se chi guida l’impresa è senza lavoro', town: 'il comune della sede operativa', project_value_eur: 'il valore del progetto', de_minimis_received_eur: 'gli aiuti de minimis già ricevuti', with_partners: 'se il progetto ha dei partner', ip_assets: 'brevetti, marchi e certificazioni', hire_types: 'chi vuole assumere', exports_10pct: 'se almeno il 10% del fatturato viene dall’estero' }

// I bandi da studiare, divisi per affinità e ognuno nel suo ordine (il numero è la posizione su tutto il catalogo).
const CAT_GROUPS = [['ALTA', 'Molto affini', (x) => x.affinity === 'ALTA'], ['MEDIA', 'Affini', (x) => x.affinity === 'MEDIA'], ['BASSA', 'Poco affini', (x) => x.affinity === 'BASSA' && !x.unread], ['UNREAD', 'Scheda da leggere', (x) => !!x.unread]]
const AFFINITY = { ALTA: ['Molto affine', 'bg-emerald-500/15 text-emerald-700 border-emerald-500/30'], MEDIA: ['Affine', 'bg-ink/10 text-ink border-ink/30'], BASSA: ['Poco affine', 'bg-ink/10 text-ink-2 border-line-strong'] }

/** Voce del catalogo non ancora studiata: descrizione ufficiale e motivi dell'affinità; se serve, la si studia con il processo standard. */
function CatalogCard({ it, onStudied, onRecheck }) {
  const [label, tone] = it.unread ? ['Scheda da leggere', 'bg-tint text-ink-2 border-line-strong'] : AFFINITY[it.affinity]
  const [docs, setDocs] = useState(false)
  const [verify, setVerify] = useState(false)
  const pending = it.admission === 'DA_CONFERMARE'                // un requisito non provato: la scheda non si consiglia
  return (
    <div className="rounded-2xl border border-line bg-field p-4 space-y-2.5">
      <div className="flex flex-wrap items-start gap-2">
        <div className="min-w-0 flex-1">
          <p className="text-sm font-semibold text-ink break-words">{it.rank ? <span className="text-mute tabular-nums mr-1">{it.rank}.</span> : null}{it.name}</p>
          <p className="text-[11px] text-mute">{it.issuer || 'Ente non indicato'}{!it.when && it.deadline && it.deadline !== 'non indicata' ? ` · scade il ${it.deadline.split('-').reverse().join('/')}` : ''}{!it.when && it.state === 'IN_ARRIVO' && it.opens ? ` · apre il ${it.opens.split('-').reverse().join('/')}` : ''}</p>
        </div>
        <span className={`tag ${tone}`}>{label}</span>
        {pending && <span className="tag bg-amber-500/15 text-amber-700">Da confermare: non consigliato</span>}
        {it.budget === false && <span className="tag border-ink/30 bg-ink/10 text-ink">Agevolazione · niente budget</span>}
      </div>
      <Timing x={{ ...it, url: it.source_url }} />
      {it.summary && <p className="text-xs text-ink-2 leading-relaxed">{it.summary}</p>}
      <div className="flex flex-wrap gap-1.5 text-[11px]">
        {(it.form || []).map((f) => <span key={f} className="tag border-line-strong text-ink-2">{f}</span>)}
        {(it.benefit_text || it.benefit_range) && <span className={`tag ${pending ? 'border-line-strong text-ink-2' : 'border-emerald-500/30 text-emerald-700'}`}>Agevolazione dichiarata dall’ente: {it.benefit_text || it.benefit_range}</span>}
      </div>
      {it.provisional && (
        <div className="rounded-xl bg-white border border-amber-500/30 px-3 py-2 text-xs text-ink-2 leading-relaxed">
          <p><span className="font-semibold text-ink">Fino a {fmtEur(it.provisional.ceiling_eur)}</span> per la tua azienda <span className="text-amber-700">· tetto provvisorio</span></p>
          <p className="text-[11px] text-mute">Dalla scheda: {it.provisional.how}, applicato alle tue spese ammesse ({fmtEur(it.provisional.covered_base_eur)}). Non è una stima: non conosce graduatoria, de minimis né requisiti. Studialo per avere l’importo vero.</p>
        </div>
      )}
      {it.reasons.length > 0 && <ul className="text-xs text-ink-2 space-y-0.5">{it.reasons.map((r) => <li key={r} className="flex gap-1.5"><CheckCircle2 className="w-3.5 h-3.5 mt-0.5 text-emerald-600 shrink-0" />{r}</li>)}</ul>}
      {it.to_check.length > 0 && <p className="text-[11px] text-amber-700">Da confermare prima di consigliarlo: {it.to_check.join(', ')}.</p>}
      {verify && <AdmissionCheck bandoId={it.bando_id} compact onChanged={() => onRecheck?.()} />}
      <div className="flex flex-wrap items-start gap-3 pt-1">
        {!it.unread && <button className="text-xs link pt-2" onClick={() => setVerify(!verify)}>{verify ? 'Chiudi la verifica' : 'Verifica i requisiti'}</button>}
        <PipelineButton bandoId={it.bando_id} label="Studia questo bando" onDone={(r) => onStudied(it, r)} />
        {it.source_url && <a href={it.source_url} target="_blank" rel="noreferrer" className="text-xs link inline-flex items-center gap-1 pt-2"><ExternalLink className="w-3 h-3" />Scheda ufficiale</a>}
        <button className="text-xs link pt-2" aria-expanded={docs} onClick={() => setDocs(!docs)}>{docs ? 'Chiudi i documenti' : 'Documenti per la domanda'}</button>
      </div>
      {docs && <ApplicationDocs bandoId={it.bando_id} />}
    </div>
  )
}

/** Bandi del catalogo (letti in breve) la cui scheda ammette le spese del progetto scelto: non hanno ancora un importo, si studiano a fondo per portarli nel piano. */
function ProjectCandidates({ items, onStudied }) {
  if (!items.length) return null
  return (
    <div className="rounded-2xl bg-tint p-4 space-y-3">
      <div>
        <p className="text-sm font-semibold text-ink">Altri bandi che potrebbero finanziarlo</p>
        <p className="text-xs text-ink-2 mt-0.5 leading-relaxed">Dal catalogo: la scheda ufficiale ammette le spese di questo progetto. Non sono ancora studiati, quindi non hanno un importo: studiali per portarli nel piano.</p>
      </div>
      <ul className="space-y-2">
        {items.map((it) => (
          <li key={it.bando_id} className="rounded-xl bg-white p-3 space-y-2">
            <div className="flex flex-wrap items-start gap-2"><p className="text-sm font-medium text-ink flex-1 min-w-0 break-words">{it.name}</p><span className={`tag ${AFFINITY[it.affinity][1]}`}>{AFFINITY[it.affinity][0]}</span></div>
            {it.benefit_range && <p className="text-[11px] text-emerald-700">Agevolazione: {it.benefit_range}</p>}
            <PipelineButton bandoId={it.bando_id} label="Studia" onDone={(r) => onStudied(it, r)} />
          </li>
        ))}
      </ul>
    </div>
  )
}

/** Un passo dell'allocazione: titolo e una riga di riassunto; il resto si apre a richiesta. La spiegazione sta dietro la «i». */
function Step({ id, title, info, summary, chart, chartNote, alert, children, done, open, onToggle }) {
  return (
    <section id={id} className="card overflow-hidden scroll-mt-20">
      <button type="button" onClick={onToggle} aria-expanded={!!open} className="w-full flex items-center gap-3 px-6 py-4 text-left">
        <span className={`w-2 h-2 rounded-full shrink-0 ${done ? 'bg-emerald-500' : 'bg-line-strong'}`} aria-hidden="true" />
        <span className="min-w-0 flex-1">
          <span className="block text-[15px] font-semibold tracking-tight text-ink">{title}</span>
          {summary && <span className="block text-sm text-ink-2 mt-0.5 leading-snug">{summary}</span>}
        </span>
        <ChevronDown className={`w-4 h-4 text-mute shrink-0 transition ${open ? 'rotate-180' : ''}`} />
      </button>
      <div className={open ? 'px-6 pb-6 pt-4 space-y-4 border-t border-line' : 'hidden'}>
        {alert && <div className="p-3 rounded-xl border border-red-500/30 text-red-700 text-xs">{alert}</div>}
        {info && <Info>{info}</Info>}
        {chart && <div className="max-w-xl space-y-2">{chartNote && <Note>{chartNote}</Note>}{chart}</div>}
        {children}
      </div>
    </section>
  )
}


const DEPT_ORDER = [['COMMERCIALE', 'Marketing e vendite'], ['TECNICO', 'Tecnici e ingegneri'], ['PRODUZIONE', 'Produzione e operai'], ['MAGAZZINO', 'Magazzino e logistica'], ['AMMINISTRAZIONE', 'Amministrazione'], ['IT', 'Informatica e digitale']]

/** La barra in alto: le quattro parti dell'allocazione, una alla volta. Ognuna dice in una riga a che punto è.
 *  Mentre l'azienda si carica (profilo, previsione, giudizio dei bandi) una linea sottile si riempie sotto il suo riquadro: quando è piena si passa ai bandi adatti. */
function SectionNav({ items, current, onGo, loading }) {
  return (
    <nav aria-label="Parti dell’allocazione" className="sticky top-2 z-30">
      <ol className="grid grid-cols-2 lg:grid-cols-4 gap-2 rounded-3xl bg-white/95 backdrop-blur border border-line p-2 shadow-sm">
        {items.map((x, i) => {
          const filling = loading && loading.id === x.id
          const dark = current === x.id && !filling
          const wait = !!loading && !filling && x.off
          const body = (on) => (
            <>
              <span className="flex items-center gap-1.5 text-[13px] font-semibold">
                <span className={`w-4 h-4 rounded-full inline-flex items-center justify-center text-[11px] shrink-0 ${on ? 'bg-white text-ink' : x.done ? 'bg-emerald-500 text-white' : 'bg-tint-2 text-ink-2'}`}>{x.done && !on ? '✓' : i + 1}</span>{x.title}
              </span>
              <span className={`block text-[11px] mt-1 leading-snug ${on ? 'text-white/80' : 'text-ink-2'}`}>{x.line}</span>
            </>
          )
          return (
            <li key={x.id}>
              <button type="button" onClick={() => onGo(x.id)} disabled={wait} title={wait ? 'Si apre appena finisco di caricare l’azienda' : undefined}
                aria-current={current === x.id ? 'page' : undefined} aria-busy={filling || undefined}
                className={`relative overflow-hidden w-full h-full text-left rounded-2xl px-3 py-2.5 transition ${dark ? 'bg-ink text-white' : x.off ? 'text-mute hover:bg-tint/60' : 'hover:bg-tint'} ${wait ? 'cursor-wait opacity-60' : ''}`}>
                {body(dark)}
                {filling && (
                  <span aria-hidden="true" className="absolute left-0 bottom-0 h-[3px] bg-ink transition-[width] duration-500 ease-out" style={{ width: `${loading.pct}%` }} />
                )}
              </button>
            </li>
          )
        })}
      </ol>
    </nav>
  )
}

/** «Tutti insieme» non fa sparire niente: ogni bando visto tra gli adatti o con un importo, che qui non si somma, compare con il motivo e con il pulsante che lo risolve. */
const OUT_TONE = { VERIFY: 'bg-amber-500/15 text-amber-700', PROJECT: 'bg-ink/10 text-ink', REMOVED: 'bg-ink/10 text-ink-2' }
function OutsideSum({ items, more, onMore }) {
  if (!items.length && !more) return null
  return (
    <div className="space-y-2">
      <p className="label">Fuori da questa somma, e perché</p>
      <ul className="space-y-2">
        {items.map((x) => (
          <li key={x.id} className="rounded-2xl border border-line p-3 space-y-1">
            <div className="flex flex-wrap items-start gap-2">
              <p className="text-sm font-medium text-ink min-w-0 flex-1 break-words">{x.name}</p>
              <span className={`tag ${OUT_TONE[x.kind]}`}>{x.tag}</span>
            </div>
            <p className="text-xs text-ink-2 leading-relaxed">{x.why}</p>
            {x.action && <button className="btn !py-1 !text-xs" onClick={x.action[1]}>{x.action[0]}</button>}
          </li>
        ))}
      </ul>
      {more > 0 && <button className="text-xs underline text-ink-2" onClick={onMore}>{more === 1 ? 'Un altro bando è da confermare' : `Altri ${quanti(more, 'bando', 'bandi')} sono da confermare`}: nessuno ha un importo calcolato, vedili nei bandi</button>}
    </div>
  )
}

const CROSS = { PASS: [CheckCircle2, 'text-emerald-700'], FAIL: [XCircle, 'text-red-700'], WARN: [AlertTriangle, 'text-amber-700'] }

/** Dall'allocazione ai budget: un budget per ogni bando che copre una parte delle spese, controllato con i 60 criteri del suo bando e verificato insieme agli altri. */
const lastAutoBudget = { n: 0 }                 // la richiesta «prepara i budget» della barra dell'agente si esegue una volta sola, anche se la sezione si richiude e si riapre
function BudgetsFromPlan({ plan, lines, onOpen, auto = 0 }) {
  const [res, setRes] = useState(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState(null)
  useEffect(() => { setRes(null); setError(null) }, [plan])
  const build = async (openAfter = false) => {
    setBusy(true); setError(null)
    try {
      const r = await api.allocationBudgets({ allocation: plan, fiscal_year: plan.fiscal_year, funding_lines: lines })
      setRes(r)
      if (openAfter && r.ok && r.budgets.length) onOpen(r, r.budgets[0].fund_id)          // tutto a posto: si apre subito il Budget; se c'è un conflitto si resta qui a leggerlo
    } catch (e) { setError(e.message); setRes(null) } finally { setBusy(false) }
  }
  useEffect(() => { if (auto && auto !== lastAutoBudget.n) { lastAutoBudget.n = auto; build(true) } }, [auto])        // eslint-disable-line react-hooks/exhaustive-deps
  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center gap-3">
        <button className="btn-primary" disabled={busy} onClick={() => build(false)}>{busy ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <FolderOpen className="w-3.5 h-3.5" />}{res ? 'Ricrea i budget' : 'Crea i budget dei bandi'}</button>
        {res && res.budgets.length > 0 && <button className="btn" onClick={() => onOpen(res, res.budgets[0].fund_id)}>Apri i budget nella pagina Budget</button>}
      </div>
      {error && <p className="text-xs text-red-700">{error}</p>}
      {res && res.no_budget?.length > 0 && (
        <div className="rounded-xl bg-ink/5 border border-ink/20 p-3 text-xs text-ink-2 space-y-1">
          <p className="font-medium text-ink">Nel piano, ma senza budget: sono agevolazioni</p>
          {res.no_budget.map((n) => <p key={n.fund_id}>• {n.name}{n.base ? `: si calcola ${su(n.base)}` : ''}.</p>)}
        </div>
      )}
      {res && res.budgets.length === 0 && <p className="text-xs text-ink-2">Nessun budget da preparare: i fondi del piano sono tutti agevolazioni senza budget.</p>}
      {res && res.budgets.length > 0 && (
        <>
          <div className="space-y-2">
            <p className="text-sm font-medium text-ink">{res.ok ? 'I budget stanno bene insieme.' : 'Attenzione: ci sono incompatibilità tra i budget.'}</p>
            <ul className="space-y-1.5">
              {res.cross_checks.map((c) => { const [Icon, color] = CROSS[c.status] || CROSS.WARN; return <li key={c.key} className="flex gap-2 text-xs"><Icon className={`w-3.5 h-3.5 mt-0.5 shrink-0 ${color}`} /><span className="text-ink-2"><span className="font-medium text-ink">{c.label}.</span> {c.detail}</span></li> })}
            </ul>
          </div>
          <div className="grid lg:grid-cols-2 gap-4">
            {res.budgets.map((b) => {
              const v = b.validation
              const people = b.cost_items.filter((i) => i.category === 'PERSONNEL').length
              return (
                <div key={b.fund_id} className="rounded-2xl border border-line bg-field p-4 space-y-2.5 text-xs">
                  <div className="flex items-start gap-2"><div className="min-w-0 flex-1"><p className="text-sm font-semibold text-ink break-words">{b.name}</p><p className="text-[11px] text-mute">{b.bando_id} · intensità {fmtNum(b.rate_pct, 1)}%</p></div></div>
                  <div className="flex flex-wrap gap-x-6 gap-y-1.5">
                    <div><span className="label">Contributo previsto</span><div className="text-base font-semibold text-emerald-700 tabular-nums">{fmtEur(b.contribution_planned_eur)}</div></div>
                    <div><span className="label">Costi nel budget</span><div className="text-sm font-semibold tabular-nums">{fmtEur(v?.requested_eur ?? b.cost_items.reduce((s, i) => s + (i.amount_eur || 0), 0))}</div></div>
                    {v && !v.error && <div><span className="label">Ammessi dal motore</span><div className="text-sm font-semibold tabular-nums">{fmtEur(v.approved_eur)}</div></div>}
                  </div>
                  <p className="text-ink-2">{quanti(b.cost_items.length, 'voce', 'voci')}{people ? `, di cui ${quanti(people, 'persona', 'persone')} con il loro tempo` : ''}.</p>
                  {v?.error && <p className="text-amber-700">{v.error}</p>}
                  {v && !v.error && <div className="flex flex-wrap gap-1.5">{Object.entries(v.by_status).map(([k, n]) => <span key={k} className={`tag ${STATUS_STYLE[k]}`}>{n} {STATUS_LABEL[k]?.toLowerCase()}</span>)}</div>}
                  {v && !v.error && v.problems.length > 0 && (
                    <ul className="text-[11px] text-amber-700 space-y-0.5">{v.problems.slice(0, 3).map((p) => <li key={p.item_id}>• {p.description.slice(0, 60)}: {p.reason || STATUS_LABEL[p.status]}</li>)}{v.problems.length > 3 && <li className="text-mute">…e altre {v.problems.length - 3}: aprile nella pagina Budget.</li>}</ul>
                  )}
                  <button className="btn !py-1" onClick={() => onOpen(res, b.fund_id)}><FolderOpen className="w-3 h-3" />Apri questo budget</button>
                </div>
              )
            })}
          </div>
        </>
      )}
    </div>
  )
}

const REALITY_FIELDS = [['probability_pct', 'Probabilità di successo (%)', 'es. 60'], ['admin_cost_eur', 'Costo di istruttoria (€)', 'ore interne e spese'], ['fee_pct', 'Consulente: % sul concesso', 'anche 0'],
  ['reimbursement_lag_months', 'Mesi per il rimborso', 'dal bando'], ['advance_pct', 'Anticipo (%)', 'dal bando']]

/** Dall'allocazione alla realtà: quanto si può contare sul contributo, quanto costa ottenerlo, quando entrano i soldi e cosa si somma ad altri aiuti. Le ipotesi le scrive chi conosce il caso: nulla è inventato. */
function RealityPanel({ plan, lines, measures, ateco }) {
  const [assume, setAssume] = useState({})
  const [rates, setRates] = useState({})                          // dal Confronto: quanti budget di quel bando sono stati ammessi (solo se almeno 3 esiti)
  const [res, setRes] = useState(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState(null)
  const run = useCallback(async (a) => {
    setBusy(true); setError(null)
    try {
      const clean = {}
      Object.entries(a).forEach(([f, v]) => { clean[f] = {}; Object.entries(v).forEach(([k, x]) => { const n = leggiNumero(x); if (n !== null) { if (Number.isNaN(n)) throw new Error(`«${x}» non è un numero: scrivi per esempio 1.500 oppure 12,5.`); clean[f][k] = n } }) })
      setRes(await api.allocationReality({ allocation: plan, fiscal_year: plan.fiscal_year, assumptions: clean, funding_lines: lines }))
    } catch (e) { setError(e.message); setRes(null) } finally { setBusy(false) }
  }, [plan, lines])
  useEffect(() => { setAssume({}); setRes(null); run({}) }, [plan, run])
  useEffect(() => {
    let live = true
    const ids = [...new Set((lines || []).map((l) => l.bando_id).filter(Boolean))]
    Promise.all(ids.map((id) => api.templateWinRate(id, ateco).then((r) => [id, r.win_rate]).catch(() => [id, null]))).then((x) => { if (live) setRates(Object.fromEntries(x.filter(([, v]) => v))) })
    return () => { live = false }
  }, [lines, ateco])
  const bandoOf = (fid) => (lines || []).find((l) => l.fund_id === fid)?.bando_id
  useEffect(() => {      // i valori che arrivano dal bando riempiono i campi, senza sovrascrivere ciò che l'utente ha scritto
    if (!res) return
    setAssume((cur) => { const n = { ...cur }; res.funds.forEach((f) => { n[f.fund_id] = { ...Object.fromEntries(Object.entries(f.assumptions).filter(([k, v]) => v != null && f.origin[k] === 'dal bando')), ...(cur[f.fund_id] || {}) } }); return n })
  }, [res])
  const set = (fid, k, v) => setAssume((a) => ({ ...a, [fid]: { ...(a[fid] || {}), [k]: v } }))
  const t = res?.totals
  const cash = res?.cash
  const maxCum = cash ? Math.max(1, ...cash.rows.map((r) => Math.abs(r.cumulative_eur))) : 1
  return (
    <div className="space-y-4">
      {error && <p className="text-xs text-red-700">{error}</p>}
      {measures?.counted > 0 && <p className="text-xs text-ink-2 leading-relaxed rounded-xl bg-tint p-3">Le agevolazioni sul lavoro scelte (fino a {fmtEur(measures.total_max_eur)}) non entrano in questo calcolo: si applicano in busta paga, senza graduatoria né istruttoria di un bando. Qui vedi solo i bandi del piano.</p>}
      {res && (
        <>
          <div className="space-y-3">
            {res.funds.map((f) => (
              <div key={f.fund_id} className="rounded-2xl border border-line bg-field p-4 space-y-2.5 text-xs">
                <div className="flex flex-wrap items-baseline gap-2"><p className="text-sm font-semibold text-ink">{f.name}</p><span className="text-mute">contributo previsto {fmtEur(f.covered_eur)}</span></div>
                <div className="grid sm:grid-cols-3 lg:grid-cols-5 gap-2">
                  {REALITY_FIELDS.map(([k, label, ph]) => (
                    <label key={k} className="space-y-1"><span className="label">{label}</span>
                      <input className="field !py-1" inputMode="decimal" placeholder={ph} value={assume[f.fund_id]?.[k] ?? ''} onChange={(e) => set(f.fund_id, k, e.target.value)} />
                      {f.origin[k] === 'dal bando' && String(assume[f.fund_id]?.[k]) === String(f.assumptions[k]) && <span className="text-[11px] text-mute">letto dal bando</span>}
                      {k === 'probability_pct' && rates[bandoOf(f.fund_id)] && (assume[f.fund_id]?.[k] ?? '') === '' && (
                        <button type="button" className="block text-[11px] text-ink-2 underline text-left" onClick={() => set(f.fund_id, k, String(rates[bandoOf(f.fund_id)].rate_pct))}>Dal Confronto: {rates[bandoOf(f.fund_id)].text} Usa {rates[bandoOf(f.fund_id)].rate_pct}%</button>)}</label>
                  ))}
                </div>
                <p className={f.worth_it === false ? 'text-amber-700' : 'text-ink-2'}>{f.message}</p>
                {f.break_even_probability_pct != null && <p className="text-[11px] text-mute">Conviene se la probabilità di successo supera il {fmtNum(f.break_even_probability_pct, 1)}%.</p>}
              </div>
            ))}
            <button className="btn-primary" disabled={busy} onClick={() => run(assume)}>{busy ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : null}Calcola con queste ipotesi</button>
          </div>
          {t && (
            <div className="flex flex-wrap gap-x-8 gap-y-2">
              <div><span className="label">Contributi nominali</span><div className="text-base font-semibold tabular-nums">{fmtEur(t.nominal_eur)}</div></div>
              <div><span className="label">Valore atteso</span><div className="text-base font-semibold tabular-nums text-emerald-700">{t.expected_eur == null ? '—' : fmtEur(t.expected_eur)}</div></div>
              <div><span className="label">Netto di consulente e istruttoria</span><div className="text-base font-semibold tabular-nums">{t.net_expected_eur == null ? '—' : fmtEur(t.net_expected_eur)}</div></div>
              {!t.complete && <p className="text-[11px] text-mute max-w-sm">I totali realistici compaiono quando tutte le ipotesi di tutti i bandi sono compilate: {t.funds_rated} su {t.funds} pronti.</p>}
            </div>
          )}
          {cash && cash.rows.length > 0 && (
            <div className="space-y-2">
              <p className="text-sm font-medium text-ink">Quando entrano i soldi</p>
              <p className="text-xs text-ink-2 leading-relaxed">{cash.message} <span className="text-mute">{cash.assumption}</span></p>
              <Note>Ogni colonna è un mese: in verde i contributi incassati superano le spese pagate, in arancio devi ancora anticipare tu i soldi.</Note>
              <div className="flex items-end gap-1 h-24" role="img" aria-label="Cassa cumulata mese per mese">
                {cash.rows.map((r) => (
                  <div key={r.month} className="flex-1 flex flex-col justify-end h-full min-w-0" title={`Mese ${r.month}: speso ${fmtEur(r.spent_eur)}, incassato ${fmtEur(r.received_eur)}, posizione ${fmtEur(r.cumulative_eur)}`}>
                    <div className={`${r.cumulative_eur < 0 ? 'bg-amber-500/70' : 'bg-emerald-500/70'} rounded-sm`} style={{ height: `${Math.max(2, Math.abs(r.cumulative_eur) / maxCum * 100)}%` }} />
                  </div>
                ))}
              </div>
              <div className="flex justify-between text-[11px] text-mute"><span>mese 1</span><span>mese {cash.rows.length}</span></div>
            </div>
          )}
          {res.cumulation.length > 0 && (
            <div className="space-y-1.5">
              <p className="text-sm font-medium text-ink">Altri aiuti da sommare</p>
              {res.cumulation.map((c, i) => <p key={i} className="text-xs text-ink-2 flex gap-1.5"><AlertTriangle className="w-3.5 h-3.5 mt-0.5 shrink-0 text-amber-600" />{c.text}</p>)}
            </div>
          )}
        </>
      )}
      {!res && !error && <p className="text-xs text-mute flex items-center gap-2"><Loader2 className="w-3.5 h-3.5 animate-spin" />Calcolo…</p>}
    </div>
  )
}

function BandoCard({ r, picked, onToggle, onBudget, includeLabel = 'Includi', scenario = 'ANNUAL', linked = [], onPickProject, onRecheck }) {
  const [open, setOpen] = useState(false)
  const [verify, setVerify] = useState(false)                    // la verifica dei requisiti, requisito per requisito, con le risposte dello studio
  const [signaled, setSignaled] = useState(null)
  const [budgetNo, setBudgetNo] = useState(null)                 // il budget non si può fare: il motivo resta sulla scheda
  const [budgetBusy, setBudgetBusy] = useState(false)
  const noBudget = r.mode?.budget === false
  const canBudget = !noBudget && r.rules_count > 0
  const toBudget = async () => {
    setBudgetBusy(true)
    try { const res = await onBudget(r.bando_id); if (res && !res.ok) setBudgetNo(res.study) } finally { setBudgetBusy(false) }
  }
  const [fit, tone] = FIT[r.fit]
  const e = r.estimate
  const projectOnly = !!r.mode?.needs_project
  const blocked = projectOnly && scenario === 'ANNUAL'                            // un bando a progetto non finanzia le spese annuali: nel piano dell'anno non entra
  return (
    <div id={`bando-${r.bando_id}`} className={`rounded-2xl p-4 space-y-3 scroll-mt-24 ${picked ? 'bg-brand/5 ring-1 ring-brand/40' : 'bg-tint'} ${blocked ? 'opacity-95' : ''}`}>
      <div className="space-y-1.5">
        <div className="flex flex-wrap gap-1.5">
          {r.mode && <span title={`Si calcola ${su(r.mode.base)}`} className={`tag ${noBudget ? 'bg-ink/10 text-ink' : 'bg-white text-ink-2'}`}>{projectOnly ? 'Bando per un progetto' : noBudget ? `Agevolazione · ${r.mode.label.toLowerCase()}` : r.mode.label}</span>}
          {r.de_minimis?.applies && <span title={r.de_minimis.evidence[0]?.text} className="tag bg-ink/10 text-ink">De minimis</span>}
          <span className={`tag ${tone}`}>{fit}</span>
        </div>
        <p className="text-sm font-semibold text-ink break-words leading-snug">{r.name}</p>
        <p className="text-[11px] text-mute">{r.issuer || 'Ente non indicato'}</p>
        {r.fit !== 'NON_ADATTO' && <Timing x={r} />}
      </div>

      {blocked ? (
        <div className="space-y-2">
          <p className="text-sm text-ink-2 leading-snug">Finanzia le spese nuove di un progetto{e ? <>, fino al <span className="font-semibold text-ink tabular-nums">{fmtNum(e.rate_pct, 0)}%</span></> : ''}: non le spese annuali. L’importo si calcola quando scegli un progetto.</p>
          {linked.length > 0
            ? <div className="flex flex-wrap items-center gap-1.5"><span className="text-[11px] text-mute">Progetti possibili:</span>{linked.map((i) => <button key={i.id} className="btn !py-0.5 !text-[11px]" onClick={() => onPickProject(i)}>{i.title}</button>)}</div>
            : <p className="text-[11px] text-mute">Nessuno dei tuoi documenti suggerisce un progetto adatto a questo bando.</p>}
        </div>
      ) : projectOnly && scenario === 'PROJECT' ? (
        <p className="text-sm text-ink-2 leading-snug">{e ? <>Contributo fino al <span className="font-semibold text-ink tabular-nums">{fmtNum(e.rate_pct, 0)}%</span> delle spese del progetto.</> : 'Contributo sulle spese del progetto.'}</p>
      ) : r.fit === 'DA_VERIFICARE' ? (
        <p className="text-sm text-ink-2 leading-snug">Non lo consiglio finché tutti i requisiti non sono provati: niente importo, niente budget, niente piano.</p>
      ) : e ? (
        <div className="flex flex-wrap items-end gap-x-6 gap-y-1">
          {r.fit === 'ADATTO'
            ? <div><span className="label">{e.kind_label || 'Contributo stimato'}</span><div className="text-lg font-display font-semibold text-emerald-700 tabular-nums">{fmtEur(e.covered_eur)}{e.covered_high_eur > e.covered_eur + 0.5 && <span className="text-sm text-emerald-700/80"> – {fmtEur(e.covered_high_eur)}</span>}</div></div>
            : <div><span className="label">Da solo varrebbe · non conta</span><div className="text-lg font-display font-semibold text-mute tabular-nums">{fmtEur(e.covered_eur)}</div></div>}
          <div><span className="label">Sulle tue spese</span><div className="text-sm font-semibold tabular-nums">{fmtNum(e.covered_pct_of_total, 1)}%</div></div>
        </div>
      ) : r.guarantee ? (
        <div><span className="label">Importo garantibile</span><div className="text-lg font-display font-semibold text-ink tabular-nums">{fmtEur(r.guarantee.guaranteed_low_eur)} – {fmtEur(r.guarantee.guaranteed_high_eur)}</div></div>
      ) : <p className="text-xs text-amber-700">I documenti ufficiali letti non scrivono una percentuale di agevolazione: il valore in euro non si calcola e non entra nel totale.</p>}
      {e && !projectOnly && e.adjustments.length > 0 && <p className="text-[11px] text-amber-700 inline-flex items-center gap-1.5"><AlertTriangle className="w-3.5 h-3.5" />Alcune voci vanno ridotte per rientrare nei tetti (dettagli)</p>}
      {r.fit === 'NON_ADATTO' && <p className="text-xs text-red-700 leading-snug"><span className="font-medium">Perché non è adatto:</span> {(r.checks.find((c) => c.result === 'FAIL') || {}).detail || 'non rientra nei requisiti.'}</p>}
      {r.fit === 'DA_VERIFICARE' && <button className="btn !py-1 !text-xs" onClick={() => setVerify(!verify)}>{verify ? 'Chiudi la verifica' : 'Verifica i requisiti'}</button>}
      {verify && <AdmissionCheck bandoId={r.bando_id} compact onChanged={() => onRecheck?.()} />}
      {r.fit === 'DA_VERIFICARE' && <p className="text-xs text-amber-700 leading-snug"><span className="font-medium">Cosa manca per deciderlo:</span> {(r.checks.find((c) => c.result === 'UNKNOWN' && c.decisive) || {}).detail || 'i documenti ufficiali non scrivono una percentuale che si possa calcolare.'} Non entra nei calcoli finché non è chiarito.</p>}

      <div className="flex flex-wrap items-center gap-2">
        {r.fund && r.fit === 'ADATTO' && !blocked && <label className="inline-flex items-center gap-2 text-xs font-medium cursor-pointer"><input type="checkbox" checked={picked} onChange={onToggle} />{includeLabel}</label>}
        <button className="btn !py-1 ml-auto" onClick={() => setOpen(!open)}>{open ? <ChevronDown className="w-3 h-3" /> : <ChevronRight className="w-3 h-3" />}Dettagli</button>
      </div>

      {open && (
        <div className="space-y-3 text-xs pt-2 border-t border-line">
          {e && (e.assumptions?.length > 0 || e.evidence?.length > 0) && (
            <div className="text-[11px] text-ink-2 space-y-1 leading-relaxed">
              {e.assumptions.map((a, i) => <p key={i}>• {a}</p>)}
              {e.evidence.slice(0, 2).map((x, i) => <p key={`ev${i}`} className="text-mute">Dal testo ufficiale: «{x.text}»{x.url && <> · <a href={x.url} target="_blank" rel="noreferrer" className="underline">fonte</a></>}</p>)}
            </div>
          )}
          {!e && r.guarantee && r.guarantee_info && <div className="text-[11px] text-ink-2 space-y-1">{r.guarantee_info.assumptions.map((a, i) => <p key={i}>• {a}</p>)}</div>}
          {e && e.adjustments.length > 0 && (
            <div className="p-3 rounded-xl border border-amber-500/30 bg-amber-500/5 space-y-1">
              <p className="font-medium text-amber-700">Per rientrare nei tetti del bando</p>
              {e.adjustments.map((a) => <p key={a.category} className="text-ink-2 leading-relaxed">{a.reason}: dei tuoi {fmtEur(a.forecast_eur)} di {a.label.toLowerCase()} ne sono ammissibili {fmtEur(a.eligible_eur)}.</p>)}
            </div>
          )}
          <ul className="space-y-1.5">
            {r.checks.map((c) => { const [Icon, color] = CHECK_ICON[c.result]; return <li key={c.id} className="flex gap-2"><Icon className={`w-3.5 h-3.5 mt-0.5 shrink-0 ${color}`} /><span className="text-ink-2"><span className="font-medium text-ink">{c.label}:</span> {c.detail}</span></li> })}
          </ul>
          {e && (
            <div className="overflow-x-auto"><table className="w-full min-w-[320px]"><thead><tr className="text-left text-mute"><th className="font-medium py-1">Spesa</th><th className="font-medium text-right">Prevista</th><th className="font-medium text-right">Ammissibile</th><th className="font-medium text-right">{noBudget ? 'Valore' : 'Contributo'}</th></tr></thead>
              <tbody>{e.by_category.map((c) => (
                <tr key={c.category} className="border-t border-line"><td className="py-1 text-ink-2">{c.label}{c.note ? <span className="block text-[11px] text-mute">{c.note}</span> : null}</td>
                  <td className="text-right tabular-nums">{fmtEur(c.forecast_eur)}</td><td className="text-right tabular-nums">{fmtEur(c.eligible_eur)}</td><td className="text-right tabular-nums text-emerald-700">{fmtEur(c.covered_eur)}</td></tr>))}</tbody></table></div>
          )}
          {r.de_minimis?.applies && <p className="text-ink-2"><span className="font-medium text-ink">De minimis:</span> conta nel tetto degli aiuti «piccoli» in tre anni: 300.000 € per quasi tutte le imprese, meno per agricoltura e pesca.</p>}
          {!r.de_minimis?.applies && r.de_minimis?.mentioned && <p className="text-mute">Il testo cita il de minimis ma dice che questo aiuto non rientra: «{r.de_minimis.evidence[0]?.text}»</p>}
          {r.notes.filter((n) => !n.startsWith('Il bando non dichiara')).map((n) => <p key={n} className="text-mute">• {n}</p>)}
          {r.missing_profile.length > 0 && <p className="text-amber-700">Per decidere servono ancora: {r.missing_profile.map((m) => MISSING_LABEL[m] || m).join(', ')}.</p>}
          {noBudget && <p className="text-ink-2 rounded-xl bg-ink/5 border border-ink/20 p-2.5">È un’agevolazione: non si fa un budget di spese{r.mode?.base ? `. Si calcola ${su(r.mode.base)}` : ''}. Nel piano conta già.</p>}
          {budgetNo && <StudyResult study={budgetNo} />}
          <div className="flex flex-wrap items-center gap-3 pt-1">
            {canBudget && !budgetNo && r.fit === 'ADATTO' && <button className="btn !py-1" disabled={budgetBusy} onClick={toBudget}>{budgetBusy && <Loader2 className="w-3 h-3 animate-spin" />}Prepara il budget di questo bando</button>}
            {!noBudget && r.rules_count === 0 && <span className="text-[11px] text-amber-700">Il budget non si può controllare: i documenti ufficiali non scrivono regole numeriche.</span>}
            <span className="text-[11px] text-mute">{quanti(r.rules_count, 'regola', 'regole')} · {quanti(r.requirements_count, 'requisito', 'requisiti')}</span>
          </div>
          <div className="text-[11px] text-mute">
            {signaled
              ? <span>{signaled === 'NOT_FOR_ME' ? 'Segnalato: lo uso per migliorare il giudizio, in forma anonima.' : 'Segnalato: lo valuterà il Quartier Generale. Nel piano non entra finché il giudizio non cambia.'} <button type="button" className="underline hover:text-ink ml-1" onClick={() => { const was = signaled; api.relevanceSignalUndo(r.bando_id).then(() => { setSignaled(null); if (was === 'NOT_FOR_ME' && r.fund && r.fit === 'ADATTO' && !picked) onToggle() }).catch(() => {}) }}>Annulla</button></span>
              : <button type="button" className="underline hover:text-ink" onClick={() => { const sig = r.fit === 'NON_ADATTO' ? 'FOR_ME' : 'NOT_FOR_ME'; api.relevanceSignal(r.bando_id, sig, r.fit).then(() => { setSignaled(sig); if (sig === 'NOT_FOR_ME' && picked) onToggle() }).catch(() => {}) }}>{r.fit === 'NON_ADATTO' ? 'Il giudizio sbaglia: invece è per questa azienda' : 'Il giudizio sbaglia: non è per questa azienda'}</button>}
          </div>
        </div>
      )}
    </div>
  )
}

export default function AllocationView({ onGoProfile, onBudgetFrom, onOpenBudgets }) {
  const goTab = useNav().go
  const [ov, setOv] = useState(null)
  const [year, setYear] = useState(new Date().getFullYear() + 1)
  const [growth, setGrowth] = useState({})                 // percentuali che l'utente ha scritto a mano in questa schermata (le altre arrivano dal modello o dai bilanci)
  const [match, setMatch] = useState(null)                 // {forecast, matching}
  const [matching, setMatching] = useState(false)
  const [kind, setKind] = useState('ALL')                          // bandi e agevolazioni: si vedono insieme, ma si possono dividere
  const kindOf = (x) => x.section || (x.mode?.budget === false || x.budget === false ? 'AGEVOLAZIONE' : 'BANDO')
  const inKind = (x) => kind === 'ALL' || kindOf(x) === kind
  const [openFolds, setOpenFolds] = useState({ ADATTO: true })      // gruppi di bandi aperti nella sezione «Bandi adatti»
  const setTab = (k) => setOpenFolds((o) => ({ ...o, [k]: true }))
  const [section, setSection] = useState(null)                    // azienda · bandi · insieme · progetti (null = la prima sensata)
  const [picked, setPicked] = useState([])                         // bandi del «Piano dell'anno»
  const [projectPicked, setProjectPicked] = useState([])             // bandi del «Progetto»: le due scelte restano separate
  const [openSteps, setOpenSteps] = useState({ risultato: true, progetti: true, totale: true, misure: true })
  const [studied, setStudied] = useState(null)
  const [studyingMore, setStudyingMore] = useState(false)
  const [studyNote, setStudyNote] = useState(null)
  const [catShown, setCatShown] = useState({})                       // per gruppo di affinità: quanti bandi da studiare si vedono
  const auto = useRef(false)
  const pending = useRef(null)                           // bandi inclusi nel piano al momento dell'ultimo salvataggio
  const allMode = useRef(true)                           // vero finché il piano include TUTTI i bandi adatti: quelli nuovi entrano da soli
  const [restored, setRestored] = useState(false)
  const [target, setTarget] = useState('MINIMIZE_NET_COST')
  const [dmOverride, setDmOverride] = useState('')                    // vuoto = vale la stima di QUANTO (dagli aiuti dichiarati nei bilanci); pieno = il valore scritto dall'utente
  const [plan, setPlan] = useState(null)
  const [planHigh, setPlanHigh] = useState(null)
  const [ideas, setIdeas] = useState(null)                       // le idee di progetto: servono sia alla sezione «Progetti» sia alle schede dei bandi a progetto
  const [ideasError, setIdeasError] = useState(null)
  const [ideasLoading, setIdeasLoading] = useState(false)
  const [deptSplit, setDeptSplit] = useState({})                // reparti dove servono persone, se lo studio li ha scelti (altrimenti si propone la composizione di oggi)
  const [ideasTick, setIdeasTick] = useState(0)
  const splitKey = Object.entries(deptSplit).filter(([, v]) => v > 0).map(([k, v]) => `${k}:${v}`).join(',') || undefined                   // cresce dopo lo studio di un bando: le idee e i bandi che le finanziano si rifanno
  const [includeCurrent, setIncludeCurrent] = useState(false)       // nel progetto scelto: includere anche le spese correnti (dove i bandi scelti le ammettono)
  const [project, setProject] = useState(null)                    // il progetto scelto: nello scenario «Progetto» il piano si calcola sulle sue spese nuove
  const [chosen, setChosen] = useState([])                       // agevolazioni sul lavoro scelte per questo lavoro: [{ id, hires }]
  const [chosenLoaded, setChosenLoaded] = useState(false)
  const [sel, setSel] = useState(null)                           // risposta del server: condizioni, importo massimo e quali entrano nel totale
  const [budgetAuto, setBudgetAuto] = useState(0)          // la barra dell'agente chiede di creare e aprire i budget in un clic
  const runMatchRef = useRef(null)
  const focusBandoRef = useRef(() => {})
  const [news, setNews] = useState(null)                     // cosa è cambiato dall'ultima volta: bandi diventati adatti o non più adatti
  const seenDone = useRef(false)
  const [shadow, setShadow] = useState(null)                     // il piano dell'altro scenario (anno / progetto): serve al totale generale
  const [planLines, setPlanLines] = useState([])                      // le linee di finanziamento con cui è stato calcolato il piano (servono per i budget)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState(null)
  const [planError, setPlanError] = useState(null)
  const [confirm, setConfirm] = useState(null)                         // il piano costa token: si mostra il costo e si aspetta la conferma
  const confirmRef = useRef(false)
  const seq = useRef(0)
  const [loadPct, setLoadPct] = useState(4)                          // riempimento nero del riquadro «L'azienda» mentre si carica
  const [bootDone, setBootDone] = useState(false)
  const loadStart = useRef(Date.now())
  const [readNote, setReadNote] = useState(null)                     // lettura delle schede del catalogo che mancano: { busy, read, left }
  const readingAll = useRef(false)

  useEffect(() => { api.profile().then(setOv).catch((e) => setError(e.message)) }, [])
  // scelte salvate per questo lavoro: anno, percentuali scritte a mano, bandi inclusi, obiettivo, de minimis
  useEffect(() => {
    api.clientState('allocation').then((st) => {
      const v = st.value
      if (v) { if (v.year) setYear(v.year); setGrowth(v.growth || {}); if (v.target) setTarget(v.target); setDmOverride(v.dmOverride == null || v.dmOverride === '' ? '' : String(v.dmOverride)); allMode.current = v.allMode ?? false; pending.current = v.allMode ? null : (v.picked || []); if (v.deptSplit) setDeptSplit(v.deptSplit) }
    }).catch(() => {}).finally(() => setRestored(true))
  }, [])
  useEffect(() => {
    if (!restored) return undefined
    const t = setTimeout(() => { api.saveClientState('allocation', { year, growth, picked, target, dmOverride, allMode: allMode.current, deptSplit }).catch(() => {}) }, 800)
    return () => clearTimeout(t)
  }, [restored, year, growth, picked, target, dmOverride, deptSplit])

  const reloadChoice = useCallback(() => loadChoice().then((x) => { setChosen(x); setChosenLoaded(true) }), [])
  useEffect(() => { reloadChoice() }, [reloadChoice])
  useEffect(() => { if (chosenLoaded) saveChoice(chosen) }, [chosen, chosenLoaded])
  const growthBody = useCallback(() => Object.fromEntries(Object.entries(growth).filter(([, v]) => v !== undefined && v !== '' && !Number.isNaN(Number(v))).map(([k, v]) => [k, Number(v) / 100])), [growth])
  const setOverride = (key, v) => setGrowth((g) => { const n = { ...g }; if (v === undefined) delete n[key]; else n[key] = v; return n })

  const runMatch = async () => {
    const sent = growthBody()
    const res = await api.profileMatch(Number(year), sent)
    const full = { ...res, growthSent: sent }
    setMatch(full)
    return full
  }
  const estimate = async () => {
    setMatching(true); setError(null); setPlan(null); setStudied(null)
    try {
      const res = await runMatch()
      const valid = new Set(res.matching.results.filter((r) => r.fund).map((r) => r.bando_id))
      const annualOk = (r) => !r.mode?.needs_project                                       // un bando a progetto non finanzia le spese annuali
      const sure = res.matching.results.filter((r) => r.fit === 'ADATTO' && r.fund && annualOk(r)).map((r) => r.bando_id)
      const annualIds = new Set(res.matching.results.filter((r) => r.fund && annualOk(r)).map((r) => r.bando_id))
      const keep = (allMode.current ? sure : (pending.current ?? picked)).filter((id) => annualIds.has(id))   // piano «tutti i bandi adatti»: segue i bandi nuovi; altrimenti le scelte restano (se ancora valide)
      pending.current = null
      setPicked(keep.filter((id) => valid.has(id)))
      setTab(res.matching.summary.ADATTO ? 'ADATTO' : res.matching.summary.DA_VERIFICARE ? 'DA_VERIFICARE' : 'NON_ADATTO')
    } catch (e) { setError(e.message); setMatch(null) } finally { setMatching(false) }
  }
  // Il modello è cambiato (salvato o eliminato): le percentuali scritte a mano prima non valgono più, si riparte dal modello.
  const templateChanged = async () => { setGrowth({}); setMatching(true); setError(null); setPlan(null); setPicked([]); try { const res = await api.profileMatch(Number(year), {}); setMatch({ ...res, growthSent: {} }) } catch (e) { setError(e.message) } finally { setMatching(false) } }
  // La stima parte da sola appena c'è un bilancio: le percentuali arrivano già compilate, l'utente non deve rifarle.
  useEffect(() => {
    if (ov && ov.last_year != null && restored && !auto.current) { auto.current = true; estimate() }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [ov, restored])
  // Porta in vista la scheda di un bando: apre il gruppo giusto (adatti, a progetto, da verificare, non adatti) e la evidenzia. Nessuno deve scorrere o cercare.
  const focusBando = (found) => {
    const key = found.fit === 'ADATTO' && found.mode?.needs_project ? 'PROGETTO' : found.fit
    setSection('bandi'); setOpenFolds((o) => ({ ...o, [key]: true }))
    setTimeout(() => flashTo(`bando-${found.bando_id}`), 350)
  }
  // Dopo lo studio di un bando del catalogo: si ricalcola, si porta l'utente alla scheda dove il bando è finito e si mostra com'è andata la lettura.
  const afterStudy = async (it, r) => {
    try {
      const res = await runMatch()
      setIdeasTick((t) => t + 1)
      const found = res.matching.results.find((x) => x.bando_id === it.bando_id)
      setStudied({ id: it.bando_id, name: found?.name || it.name, report: r?.report, study: r?.study, fit: found?.fit, estimate: found?.estimate, mode: found?.mode })
      if (found) focusBando(found)
    } catch (e) { setError(e.message) }
  }

  runMatchRef.current = runMatch
  focusBandoRef.current = focusBando
  // Studio a fondo in fila: i 5 più affini, oppure tutti i molto affini e affini (fino a 60). Uno alla volta, con avanzamento; si può fermare. Alla fine si rifà la stima.
  const studyAbort = useRef(false)
  const studyMore = async (all = false) => {
    const cat = match?.matching.catalog
    const byId = Object.fromEntries((cat?.items || []).map((x) => [x.bando_id, x]))
    const todo = (all ? (cat?.study_queue || []) : (cat?.items || []).slice(0, 5).map((x) => x.bando_id)).map((id) => byId[id]).filter(Boolean)
    if (!todo.length) { setStudyNote('Nessuna scheda del catalogo da studiare ora.'); return }
    setStudyingMore(true); setStudyNote(null); studyAbort.current = false
    const done = []
    try {
      for (let i = 0; i < todo.length; i += 1) {
        if (studyAbort.current) { done.push(`interrotto prima di ${todo[i].name}`); break }
        setStudyNote(`Studio ${i + 1} di ${todo.length}: ${todo[i].name}`)
        try { const r = await api.researchRun({ bando_id: todo[i].bando_id }); done.push(`${todo[i].name} (${r.study?.budget === false ? 'agevolazione, niente budget' : r.study?.has_rate ? 'percentuale trovata: entra nel calcolo' : r.study?.official_docs ? 'i documenti non scrivono una percentuale' : 'documenti ufficiali non raggiungibili'})`) } catch (e) { done.push(`${todo[i].name} (non riuscito: ${e.message})`) }
        if ((i + 1) % 8 === 0) await runMatch()                  // ogni tanto la stima si aggiorna, così gli importi veri compaiono man mano
      }
      await runMatch()
      setIdeasTick((t) => t + 1)
      setStudyNote(`Ho studiato ${quanti(done.filter((d) => !d.startsWith('interrotto')).length, 'bando', 'bandi')}: ${done.join('; ')}. Stima e bandi aggiornati.`)
    } catch (e) { setError(e.message) } finally { setStudyingMore(false) }
  }

  // Caricamento dell'azienda: il riquadro si riempie man mano (profilo, poi previsione e bandi); finito, si passa da soli ai bandi adatti.
  const booting = !error && (!ov || (ov.last_year != null && !match))
  useEffect(() => {
    if (!booting) { setLoadPct(100); const t = setTimeout(() => setBootDone(true), 550); return () => clearTimeout(t) }
    const t = setInterval(() => {
      const s = (Date.now() - loadStart.current) / 1000
      const [floor, cap, tau] = ov ? [35, 94, 5] : [4, 32, 1.5]
      setLoadPct((p) => Math.max(p, Math.min(cap, floor + (cap - floor) * (1 - Math.exp(-s / tau)))))
    }, 200)
    return () => clearInterval(t)
  }, [booting, !!ov])        // eslint-disable-line react-hooks/exhaustive-deps
  // La ricerca vale su TUTTO il catalogo: se ci sono schede non ancora lette, si leggono adesso, a lotti, e alla fine si rifà il giudizio.
  useEffect(() => {
    const s0 = match?.matching.catalog?.stats
    if (!s0 || !(s0.unread > 0) || readingAll.current) return
    readingAll.current = true
    ;(async () => {
      let total = 0
      setReadNote({ busy: true, read: 0, left: s0.unread })
      for (let i = 0; i < 40; i += 1) {
        let r
        try { r = await api.catalogReadMore() } catch { break }
        total += r.read || 0
        setReadNote({ busy: true, read: total, left: Math.max(0, s0.unread - total) })
        if (!r.read || !r.remaining) break
      }
      let after = null
      try { after = (await runMatchRef.current?.())?.matching.catalog?.stats } catch { /* il giudizio resta quello di prima */ }
      setReadNote({ busy: false, read: total, left: after ? after.unread : Math.max(0, s0.unread - total) })
    })()
  }, [match])        // eslint-disable-line react-hooks/exhaustive-deps

  const sec = section ?? (ov && ov.last_year != null && match && bootDone ? 'bandi' : 'azienda')
  const inProject = sec === 'progetti' && !!project              // nella sezione Progetti il piano è quello del progetto; altrove è quello delle spese dell'anno
  const active = inProject ? projectPicked : picked
  const pickedRows = (match?.matching.results || []).filter((r) => active.includes(r.bando_id) && r.fund)
  const needsDeMinimis = pickedRows.some((r) => r.fund.de_minimis)
  const dmEstimate = match?.de_minimis || null
  const overrideOk = leggiNumero(dmOverride) !== null && leggiNumero(dmOverride) >= 0         // un valore scritto non valido (vuoto, negativo, non numerico) non blocca il piano: vale la stima
  const deMinimis = overrideOk ? String(leggiNumero(dmOverride)) : String(dmEstimate ? (dmEstimate.basis === 'RNA' ? dmEstimate.residual_eur : (dmEstimate.safe_residual_eur ?? dmEstimate.residual_eur)) : 270000)  // il valore che usa il piano: se non è verificato sul registro, la stima ridotta del margine di sicurezza; salvo correzione dell'utente

  // Il corpo della richiesta di un piano, per le spese dell'anno o per il progetto scelto: lo stesso per lo scenario in vista e per l'altro (che serve al totale generale).
  const planBody = (kind, rows, high) => {
    const applied = Object.fromEntries(match.forecast.categories.map((c) => [c.category, c.growth_applied]))                // le stesse percentuali della tabella: il piano parte dalla stessa stima
    // Due contributi a fondo perduto non si sommano sulla stessa spesa (doppio finanziamento, criterio 47): per prudenza ogni voce ne riceve uno solo, il migliore.
    const grants = rows.filter((r) => r.estimate?.kind === 'FONDO_PERDUTO').map((r) => r.fund.fund_id)
    const line = (r) => {
      const f = high && r.estimate?.rate_high_pct > r.estimate?.rate_pct
        ? { ...r.fund, coverage_pct: r.estimate.rate_high_pct / 100, max_total_eur: r.estimate.cap_high_eur ?? r.fund.max_total_eur } : r.fund
      return grants.includes(f.fund_id) ? { ...f, excludes: [...new Set([...(f.excludes || []), ...grants.filter((id) => id !== f.fund_id)])] } : f
    }
    const projectLines = kind === 'PROJECT' ? project.lines.filter((l) => (l.nature === 'NUOVA' || (includeCurrent && l.nature === 'ORDINARIA')) && l.amount_eur > 0).map((l) => ({ item_id: l.item_id, category: l.category, amount_eur: l.amount_eur, expense_type: l.expense_type || undefined, label: l.label })) : null
    const base = projectLines ? { historical_expenses: projectLines } : { use_profile_forecast: true, growth_pct: applied }
    return { fiscal_year: match.forecast.fiscal_year, ...base, optimization_target: target, available_funding_lines: rows.map(line), ...(rows.some((r) => r.fund.de_minimis) ? { de_minimis_residual_eur: Number(deMinimis) } : {}) }
  }
  const rowsOf = (kind) => (match?.matching.results || []).filter((r) => (kind === 'PROJECT' ? projectPicked : picked).includes(r.bando_id) && r.fund)

  // Il piano si ricalcola da solo a ogni scelta (bandi inclusi, obiettivo, de minimis): il calcolo è sul server.
  const run = useCallback(async () => {
    if (!match || pickedRows.length === 0) { setPlan(null); setPlanHigh(null); setPlanError(null); return }
    const mine = ++seq.current
    setLoading(true); setPlanError(null)
    const sent = (b) => ({ ...b, ...(confirmRef.current ? { confirm_tokens: true } : {}) })
    try {
      const kind = inProject ? 'PROJECT' : 'ANNUAL'
      const res = await api.optimizeAllocation(sent(planBody(kind, pickedRows, false)))
      const hasRange = pickedRows.some((r) => r.estimate?.rate_high_pct > r.estimate?.rate_pct)
      const resHigh = hasRange ? await api.optimizeAllocation(sent(planBody(kind, pickedRows, true))).catch((e) => { if (e.status === 409) throw e; return null }) : null          // il valore massimo è un di più: se non arriva, il piano resta
      if (mine === seq.current) { setConfirm(null); setPlan(res); setPlanHigh(resHigh); setPlanLines(planBody(kind, pickedRows, false).available_funding_lines) }
    } catch (e) {
      if (mine === seq.current) {
        if (e.status === 409 && e.detail?.code === 'TOKENS_CONFIRM') { setConfirm(e.detail); setPlan(null); setPlanHigh(null) } else { setConfirm(null); setPlanError(e.message); setPlan(null); setPlanHigh(null) }
      }
    } finally { confirmRef.current = false; if (mine === seq.current) setLoading(false) }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [match, picked, projectPicked, inProject, target, deMinimis, project, includeCurrent])
  // L'altro scenario si calcola in silenzio: senza conferme né errori in vista, perché serve solo a comporre il totale generale (anno + progetto + agevolazioni).
  useEffect(() => {
    const kind = inProject ? 'ANNUAL' : 'PROJECT'
    const rows = rowsOf(kind)
    if (!match || rows.length === 0 || (kind === 'PROJECT' && !project)) { setShadow(null); return undefined }
    let live = true
    api.optimizeAllocation(planBody(kind, rows, false)).then((res) => { if (live) setShadow({ kind, plan: res, rows }) }).catch(() => { if (live) setShadow(null) })
    return () => { live = false }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [match, picked, projectPicked, inProject, target, deMinimis, project, includeCurrent])
  useEffect(() => { run() }, [run])
  const declareAid = () => window.dispatchEvent(new CustomEvent('quanto-assistant', { detail: { task: 'deminimis', year: Number(year) } }))
  // L'assistente chiede di ricalcolare (dopo aver salvato dati nel profilo) e aspetta il risultato: lo si comunica quando il piano è pronto.
  const estimateRef = useRef(null)
  estimateRef.current = estimate
  const recalc = useRef({ wanted: false, done: false })
  useEffect(() => {
    const on = (e) => {
      const d = e.detail || {}
      if (d.year) setYear(Number(d.year))
      if (d.allMode) allMode.current = true
      recalc.current = { wanted: true, done: false }
      api.profile().then(setOv).catch(() => {})
      estimateRef.current().finally(() => { recalc.current.done = true; setTick((t) => t + 1) })
    }
    window.addEventListener('quanto-recalc', on)
    return () => window.removeEventListener('quanto-recalc', on)
  }, [])
  const [tick, setTick] = useState(0)
  useEffect(() => {
    const r = recalc.current
    if (!r.wanted || !r.done || matching || loading || !match) return
    if (pickedRows.length > 0 && !plan && !planError && !confirm) return
    r.wanted = false
    window.dispatchEvent(new CustomEvent('quanto-allocation-result', { detail: {
      adatti: match.matching.summary.ADATTO, picked: pickedRows.length, usesDeMinimis: needsDeMinimis, needsTokens: confirm ? confirm.due : 0,
      covered: plan?.covered_by_public_funds_eur ?? 0, coveredHigh: planHigh?.covered_by_public_funds_eur ?? plan?.covered_by_public_funds_eur ?? 0,
      expense: plan?.total_gross_expense_eur ?? 0, net: plan?.net_cost_to_entity_eur ?? 0, coveragePct: plan?.overall_coverage_percentage ?? 0,
      deMinimis: dmEstimate ? { ...dmEstimate, residual_eur: Number(deMinimis), needed_eur: plan?.de_minimis_used_eur ?? 0 } : null } }))
  }, [tick, plan, planHigh, planError, confirm, loading, matching, match])         // eslint-disable-line react-hooks/exhaustive-deps

  const hasData = ov && ov.last_year != null
  const results = match?.matching.results || []
  useEffect(() => {
    if (!hasData) return undefined
    let live = true
    setIdeasLoading(true); setIdeasError(null)
    api.profileIdeas(year ? Number(year) : undefined, splitKey).then((d) => { if (live) setIdeas(d) }).catch((e) => { if (live) { setIdeasError(e.message); setIdeas(null) } }).finally(() => { if (live) setIdeasLoading(false) })
    return () => { live = false }
  }, [year, hasData, match === null, ideasTick, splitKey])        // eslint-disable-line react-hooks/exhaustive-deps
  const needs = ideas?.needs || null
  const setDept = (id, n) => {                                 // un tocco su − o +: parte dai reparti proposti e cambia solo quello
    const base = Object.keys(deptSplit).length ? { ...deptSplit } : Object.fromEntries((needs?.people?.departments || []).map((d) => [d.id, d.count]))
    const next = { ...base, [id]: Math.max(0, Math.min(50, n)) }
    setDeptSplit(Object.fromEntries(Object.entries(next).filter(([, v]) => v > 0)))
  }
  const growthIdea = (ideas?.ideas || []).find((i) => i.id === 'crescita') || null
  const defaultHires = Math.max(1, needs?.people?.total || 1)                        // se non si sceglie, tante assunzioni quante ne servono alla crescita prevista
  useEffect(() => {
    if (!chosenLoaded) return undefined
    if (chosen.length === 0) { setSel(null); return undefined }
    let live = true
    api.measuresSelection(chosen.map((x) => ({ id: x.id, hires: x.hires ?? defaultHires, ...(x.assigned ? { assigned: true, months: x.months, caps: x.caps } : {}) }))).then((r) => { if (live) setSel(r) }).catch(() => { if (live) setSel(null) })
    return () => { live = false }
  }, [chosen, chosenLoaded, defaultHires, match])        // eslint-disable-line react-hooks/exhaustive-deps
  const setHires = (id, n) => setChosen((c) => c.map((x) => (x.id === id ? { ...x, hires: Math.max(1, Math.min(50, n)) } : x)))
  const addMeasure = (id) => setChosen((c) => withChoice(c, id))
  const removeMeasure = (id) => setChosen((c) => withoutChoice(c, id))
  const needsSummary = needs ? (needs.needs.length ? `${needs.needs.map((n) => n.label).join(' e ')} · circa ${fmtEur(needs.total_eur)} l’anno` : (needs.missing.length ? 'Mancano dati per dirlo' : 'Nessun bisogno in più con la crescita prevista')) : (ideasLoading ? 'Calcolo…' : 'Da bilancio e previsione')
  const st = match?.matching.catalog?.stats || null
  // Novità dall'ultima volta che l'agente ha guardato: si confrontano i bandi adatti di adesso con quelli salvati (una volta per apertura, per lavoro).
  useEffect(() => {
    if (!match || seenDone.current) return
    seenDone.current = true
    const today = new Date().toISOString().slice(0, 10)
    const fit = Object.fromEntries(match.matching.results.filter((r) => r.fit === 'ADATTO').map((r) => [r.bando_id, r.name]))
    api.clientState('agent_seen').catch(() => ({ value: null })).then((cur) => {
      const old = cur?.value || {}
      const v = old.allocation
      let n = v?.news || null
      if (v?.fit) {
        const added = Object.keys(fit).filter((id) => !(id in v.fit)).map((id) => fit[id])
        const removed = Object.keys(v.fit).filter((id) => !(id in fit)).map((id) => v.fit[id])
        if (added.length || removed.length) n = { added, removed, at: today }
      }
      setNews(n)
      api.saveClientState('agent_seen', { ...old, allocation: { fit, news: n, at: today } }).catch(() => {})
    })
  }, [match])        // eslint-disable-line react-hooks/exhaustive-deps
  const dismissNews = () => {
    setNews(null)
    api.clientState('agent_seen').catch(() => ({ value: null })).then((cur) => api.saveClientState('agent_seen', { ...(cur?.value || {}), allocation: { ...(cur?.value?.allocation || {}), news: null } })).catch(() => {})
  }
  useEffect(() => {
    if (!project || !ideas) return
    const fresh = ideas.ideas.find((i) => i.id === project.id)
    if (!fresh || fresh.bandi.length === project.bandi.length) return
    const known = new Set(project.bandi.map((b) => b.bando_id))
    setProject(fresh)
    const added = fresh.bandi.map((b) => b.bando_id).filter((id) => !known.has(id) && (match?.matching.results || []).some((r) => r.bando_id === id && r.fund && r.fit === 'ADATTO'))
    if (added.length) setProjectPicked((p) => [...new Set([...p, ...added])])
  }, [ideas])        // eslint-disable-line react-hooks/exhaustive-deps
  const ideasByBando = {}
  ;(ideas?.ideas || []).forEach((i) => i.bandi.forEach((b) => { (ideasByBando[b.bando_id] = ideasByBando[b.bando_id] || []).push(i) }))
  const projectBandi = results.filter((r) => r.fund && r.fit === 'ADATTO' && r.mode?.needs_project)
  const orphans = projectBandi.filter((r) => !(ideasByBando[r.bando_id] || []).length).map((r) => r.name)
  const isCandidate = (r) => (inProject ? (project?.bandi || []).some((b) => b.bando_id === r.bando_id) : !r.mode?.needs_project)
  const openStep = (id, on = true) => setOpenSteps((o) => ({ ...o, [id]: on }))
  const toggleStep = (id) => setOpenSteps((o) => ({ ...o, [id]: !o[id] }))
  const sectionOf = (id) => ({ dati: 'azienda', stima: 'azienda', bisogni: 'azienda', bandi: 'bandi', progetti: 'progetti', totale: 'insieme', misure: 'insieme' }[id] || (inProject ? 'progetti' : 'insieme'))
  const goStep = (id) => { setSection(sectionOf(id)); openStep(id); setTimeout(() => flashTo(`al-${id}`), 250) }
  useEffect(() => {                                       // un pulsante di un'altra pagina (Agevolazioni) porta a un passo preciso
    const on = () => {
      reloadChoice()
      const t = takeAllocationTarget()
      if (!t) return
      if (typeof t === 'object' && t.bando) {                 // arrivo con un bando appena studiato: si rifà la stima e si apre la sua scheda
        runMatchRef.current?.().then((res) => { const found = res?.matching.results.find((x) => x.bando_id === t.bando); if (found) focusBandoRef.current(found); else setSection('bandi') }).catch(() => setSection('bandi'))
        return
      }
      setTimeout(() => goStep(typeof t === 'object' ? t.step : t), 500)
    }
    window.addEventListener('quanto-allocation-goto', on)
    on()
    return () => window.removeEventListener('quanto-allocation-goto', on)
  }, [])        // eslint-disable-line react-hooks/exhaustive-deps
  // «Usa questo progetto»: si passa allo scenario «Progetto» con i bandi che lo finanziano; il piano dell'anno e le sue scelte restano com'erano.
  const chooseProject = (idea) => {
    setProject(idea)
    const ids = new Set(idea.bandi.map((b) => b.bando_id))
    setProjectPicked((match?.matching.results || []).filter((r) => r.fund && r.fit === 'ADATTO' && ids.has(r.bando_id)).map((r) => r.bando_id))   // solo i bandi adatti: quelli da verificare non entrano da soli
    setSection('progetti'); openStep('risultato')
    setTimeout(() => flashTo('al-risultato'), 250)
  }
  const toggle = (id) => {
    if (inProject) setProjectPicked((p) => (p.includes(id) ? p.filter((x) => x !== id) : [...p, id]))
    else { allMode.current = false; setPicked((p) => (p.includes(id) ? p.filter((x) => x !== id) : [...p, id])) }
  }
  const pick = (ids, all) => { if (inProject) setProjectPicked(ids); else { allMode.current = !!all; setPicked(ids) } }
  const maxMonth = plan ? Math.max(...plan.monthly_plan.map((m) => m.gross_eur), 1) : 1

  const nPlanFunds = plan ? plan.fund_usage.filter((u) => u.used_eur > 0).length : 0

  const byFit = (fit, needsProject) => results.filter((r) => r.fit === fit && (needsProject === undefined || !!r.mode?.needs_project === needsProject))
  const annualFit = (fit) => byFit(fit, false).filter(inKind)
  const projectFit = (fit) => byFit(fit, true)
  const toggleAnnual = (id) => { allMode.current = false; setPicked((p) => (p.includes(id) ? p.filter((x) => x !== id) : [...p, id])) }
  const card = (r, scenario) => (
    <BandoCard key={r.bando_id} r={r} picked={(scenario === 'PROJECT' ? projectPicked : picked).includes(r.bando_id)} includeLabel={scenario === 'PROJECT' ? 'Includi nel progetto' : 'Includi nel piano'} scenario={scenario}
      linked={ideasByBando[r.bando_id] || []} onPickProject={chooseProject} onRecheck={() => runMatchRef.current?.()} onToggle={() => (scenario === 'PROJECT' ? setProjectPicked((p) => (p.includes(r.bando_id) ? p.filter((x) => x !== r.bando_id) : [...p, r.bando_id])) : toggleAnnual(r.bando_id))} onBudget={onBudgetFrom} />
  )
  const annualSide = inProject ? (shadow?.kind === 'ANNUAL' ? { plan: shadow.plan, rows: shadow.rows } : null) : (plan && pickedRows.length ? { plan, rows: pickedRows } : null)
  const projectSide = project ? (inProject ? (plan && pickedRows.length ? { plan, rows: pickedRows, title: project.title } : null) : (shadow?.kind === 'PROJECT' ? { plan: shadow.plan, rows: shadow.rows, title: project.title } : null)) : null
  const grandTotal = (annualSide?.plan?.covered_by_public_funds_eur || 0) + (includeCurrent ? 0 : (projectSide?.plan?.covered_by_public_funds_eur || 0)) + (sel?.total_max_eur || 0)
  // Ciò che si è visto tra i bandi ma non entra nel totale, con il motivo: da verificare (con importo), a progetto, tolto a mano.
  const whyUnknown = (r) => r.checks.find((c) => c.result === 'UNKNOWN' && c.decisive)?.detail || (!r.estimate ? 'Il bando non dichiara una percentuale: il contributo non si calcola.' : 'Manca un dato per decidere.')
  const outsideAll = [
    ...results.filter((r) => r.fit === 'ADATTO' && r.fund && !r.mode?.needs_project && !picked.includes(r.bando_id))
      .map((r) => ({ id: `rm-${r.bando_id}`, kind: 'REMOVED', name: r.name, tag: 'Tolto dal piano', why: `L’hai tolto tu dal piano con «Includi nel piano»${r.estimate ? `: da solo varrebbe ${fmtEur(r.estimate.covered_eur)}` : ''}.`, action: ['Rimetti nel piano', () => toggleAnnual(r.bando_id)] })),
    ...results.filter((r) => r.fit === 'ADATTO' && r.mode?.needs_project && !(projectSide && projectPicked.includes(r.bando_id)))
      .map((r) => ({ id: `pj-${r.bando_id}`, kind: 'PROJECT', name: r.name, tag: 'A progetto', why: `Finanzia le spese nuove di un progetto, non le spese correnti dell’anno: per questo non si somma qui${r.estimate ? ` (da solo varrebbe ${fmtEur(r.estimate.covered_eur)})` : ''}. Si calcola nella sezione Progetti, sul progetto che scegli.`, action: ['Vai ai progetti', () => goSection('progetti')] })),
    ...results.filter((r) => r.fit === 'ADATTO' && !r.fund && !r.mode?.needs_project)
      .map((r) => ({ id: `ng-${r.bando_id}`, kind: 'REMOVED', name: r.name, tag: r.guarantee ? 'Garanzia' : 'Senza importo', why: r.guarantee
        ? `È adatto, ma è una garanzia: non è denaro che arriva all’azienda, copre una parte di un prestito (importo garantibile ${fmtEur(r.guarantee.guaranteed_low_eur)} – ${fmtEur(r.guarantee.guaranteed_high_eur)}). Per questo non si somma ai contributi.`
        : 'È adatto, ma i documenti ufficiali non scrivono una percentuale: il valore in euro non si calcola e quindi non si somma.' })),
    ...results.filter((r) => r.fit === 'DA_VERIFICARE' && r.estimate)
      .map((r) => ({ id: `dv-${r.bando_id}`, kind: 'VERIFY', name: r.name, tag: 'Da confermare', why: `Non lo consiglio e non si somma finché tutti i requisiti non sono provati: ${whyUnknown(r).replace(/\.$/, '')}.`, action: ['Apri la scheda del bando', () => focusBando(r)] })),
  ]
  const outsideMore = results.filter((r) => r.fit === 'DA_VERIFICARE' && !r.estimate).length
  const outside = <OutsideSum items={outsideAll} more={outsideMore} onMore={() => { setSection('bandi'); setTab('DA_VERIFICARE'); setTimeout(() => flashTo('al-fold-verificare'), 300) }} />
  const totalStep = (
    <Step id="al-totale" title="Il totale e da dove viene" done={grandTotal > 0} open={openSteps.totale !== false} onToggle={() => setOpenSteps((o) => ({ ...o, totale: o.totale === false }))}
      summary={grandTotal > 0 ? `${fmtEur(grandTotal)} tra bandi dell’anno${projectSide?.plan?.covered_by_public_funds_eur > 0 && !includeCurrent ? ', progetto' : ''}${sel?.counted ? ' e agevolazioni sul lavoro' : ''}` : 'Bandi dell’anno, progetto e agevolazioni, tutti insieme'}
      info="Somma i contributi massimi delle tre fonti: bandi sulle spese dell’anno (dal piano), bandi a progetto (dal progetto scelto) e agevolazioni sul lavoro scelte. Un bando da verificare o un’agevolazione con un dato mancante non si somma mai. È un massimo teorico: non considera la probabilità di vincere.">
      <TotalPanel annual={annualSide} project={projectSide} sel={sel} year={year} projectSummable={!includeCurrent} />
      {outside}
    </Step>
  )
  const misureStep = (
    <Step id="al-misure" title="Agevolazioni sul lavoro scelte" done={!!sel?.counted} open={openSteps.misure !== false} onToggle={() => setOpenSteps((o) => ({ ...o, misure: o.misure === false }))}
      summary={sel?.items?.length ? `${sel.items.length} ${sel.items.length === 1 ? 'scelta' : 'scelte'} · ${sel.counted} nel totale · fino a ${fmtEur(sel.total_max_eur)}` : 'Nessuna scelta: dalla pagina Agevolazioni'}
      info="Gli esoneri e gli incentivi alle assunzioni non sono bandi: non hanno un budget e si applicano in busta paga. Qui vedi per ognuno quante assunzioni li usano, quanto valgono al massimo, le condizioni e le dichiarazioni da rendere, il cumulo con altri aiuti e la norma.">
      <MeasuresPanel sel={sel} onHires={setHires} onRemove={removeMeasure} onAdd={addMeasure} onGoAgevolazioni={() => goTab('agevolazioni')} defaultHires={defaultHires}
        suggestions={chosen.some((x) => x.assigned) ? [] : (needs?.without_project || []).filter((m) => !chosen.some((x) => x.id === m.id)).slice(0, 3)} />
    </Step>
  )
  const nAdatti = annualFit('ADATTO').length
  const nProgetto = projectFit('ADATTO').length
  const sections = [
    { id: 'azienda', title: 'L’azienda', done: !!hasData && !!match, off: !hasData, line: !ov ? 'Carico il profilo…' : (hasData && !match ? `Profilo al ${ov.completeness_pct}% · calcolo la previsione e giudico i bandi…` : `Profilo al ${ov.completeness_pct}% · spese ${year}: ${match ? fmtEur(match.forecast.total_forecast_eur) : '…'}`) },
    { id: 'bandi', title: 'Bandi adatti', done: nAdatti > 0, off: !match, line: match ? `${quanti(nAdatti + nProgetto, 'adatto', 'adatti')}: ${nAdatti} per le spese dell’anno${nProgetto ? `, ${nProgetto} a progetto` : ''} · ${match.matching.summary.DA_VERIFICARE} da confermare${st ? ` · ${quanti((st.high || 0) + (st.medium || 0), 'affine', 'affini')} da studiare` : ''}` : 'uno per uno' },
    { id: 'insieme', title: 'Tutti insieme', done: grandTotal > 0 && !inProject, off: !match, line: grandTotal > 0 ? `${fmtEur(grandTotal)} in totale · ${picked.length} ${picked.length === 1 ? 'bando' : 'bandi'}${sel?.counted ? ` + ${sel.counted} agevolaz.` : ''}` : 'somma, piano e budget' },
    { id: 'progetti', title: 'Progetti', done: !!project, off: !match, line: project ? `«${project.title}»${plan && inProject ? ` · ${fmtEur(plan.covered_by_public_funds_eur)} coperti` : ''}` : (nProgetto ? `${quanti(nProgetto, 'bando adatto', 'bandi adatti')} a progetto` : 'bisogni, progetti e budget') },
  ]
  const goSection = (id) => { setSection(id); window.scrollTo?.({ top: 0, behavior: 'smooth' }) }
  const intro = (title, text) => <div className="space-y-1 px-1"><h2 className="font-display text-lg font-semibold tracking-tight text-ink">{title}</h2><Note>{text}</Note></div>

  const resultSteps = (
    <>
      {match && (
        <Step id="al-risultato" title="Quanto coprono i bandi" done={active.length > 0 && !!plan} open={!!openSteps.risultato} onToggle={() => toggleStep('risultato')} alert={planError}
          summary={confirm ? `Calcolare il piano costa ${fmtTok(confirm.due)} token: conferma per continuare` : plan ? `${fmtEur(plan.covered_by_public_funds_eur)}${planHigh && planHigh.covered_by_public_funds_eur > plan.covered_by_public_funds_eur + 0.5 ? ` – ${fmtEur(planHigh.covered_by_public_funds_eur)}` : ''} coperti su ${fmtEur(plan.total_gross_expense_eur)} · ${fmtNum(plan.overall_coverage_percentage, 1)}% · ${inProject ? `progetto «${project.title}»` : 'spese dell’anno'}` : (active.length === 0 ? (inProject ? 'Nessun bando adatto cita questo tipo di progetto: includi tu i bandi da usare' : 'Scegli i bandi da includere') : planError ? 'Calcolo interrotto' : 'Calcolo…')}
          info={<><p><strong className="text-ink">Spese dell’anno</strong>: le spese che l’azienda sosterrà comunque nel {year} (personale, affitti, licenze…), coperte dai bandi che non chiedono un progetto: crediti d’imposta, spese commerciali, incentivi alle assunzioni.</p><p><strong className="text-ink">Un progetto</strong>: spese nuove e straordinarie (un investimento, una ricerca), coperte dai bandi che finanziano progetti. Un bando a progetto non paga le spese correnti: per questo non compare tra le spese dell’anno.</p><p>«Includi nel piano» e «Includi nel progetto» decidono quali bandi adatti entrano nel calcolo; le due scelte restano separate. I bandi «da verificare» non entrano mai da soli, e le agevolazioni sul lavoro non passano da qui: si sommano nel riquadro «Il totale e da dove viene».</p><p>Le spese vengono dal budget dell’azienda e dal piano degli investimenti, se li hai caricati; altrimenti dalla stima dell’anno.</p><p>È un massimo teorico: non considera la probabilità di vincere né i tempi (vedi «Valore reale e incassi»).</p></>}
          >
          {confirm && <CostConfirm c={confirm} busy={loading} onConfirm={() => { confirmRef.current = true; run() }} />}
          {planError && <button className="btn" disabled={loading} onClick={run}>Riprova</button>}
          {plan?.status === 'BEST_FOUND_TIME_LIMIT' && <Note>Il piano rispetta tutti i limiti dei bandi. Le combinazioni sono tantissime: potrebbe esisterne una un po’ migliore.</Note>}
          <TutorialVideo id="T08" />
          {inProject && <ProjectCandidates items={(match.matching.catalog?.items || []).filter((it) => (it.cost_categories || []).some((c) => project.lines.some((l) => l.nature === 'NUOVA' && l.category === c))).slice(0, 6)} onStudied={afterStudy} />}
          <div className="max-w-xl space-y-2"><Note>Quanto delle spese {inProject ? `del progetto «${project.title}»` : `del ${year}`} pagherebbero i bandi inclusi (verde) e quanto resterebbe a tuo carico (arancio). Sotto: quanto serve di ogni bando e, se c’è, quanto del tetto de minimis.</Note><PotentialChart plan={plan} nameOf={(id) => results.find((r) => r.fund?.fund_id === id)?.name || id} dm={{ estimate: dmEstimate }} /></div>
          <PotentialStep newNames={news?.added || []} results={results} picked={active} onPick={pick} scenario={inProject ? 'PROJECT' : 'ANNUAL'} isCandidate={isCandidate} dm={{ estimate: dmEstimate, override: overrideOk ? dmOverride : '', invalid: dmOverride !== '' && !overrideOk, setOverride: (v) => setDmOverride(String(v).replace(/[^0-9.,]/g, '').replace(',', '.')), value: Number(deMinimis), onDeclare: declareAid, onVerify: () => onGoProfile({ to: 'aiuti' }) }} plan={plan} planHigh={planHigh} loading={loading} planError={planError} />
        </Step>
      )}

      {match && active.length > 0 && plan && (
        <Step id="al-piano" title="Piano voce per voce" done open={!!openSteps.piano} onToggle={() => toggleStep('piano')} alert={planError}
          summary={`${quanti(plan.allocation_plan.length, 'voce', 'voci')} · ${fmtEur(plan.covered_by_public_funds_eur)} coperti · ${fmtEur(plan.net_cost_to_entity_eur)} a tuo carico`}
          info="Con i bandi inclusi, il programma sceglie la combinazione migliore rispettando tetti dei fondi, limiti per categoria, fondi non cumulabili e de minimis."
          chartNote="Le spese mese per mese: in verde la parte pagata dai bandi, in arancio quella a tuo carico. Sotto, le tre categorie di spesa più grandi."
          chart={<PlanChart plan={plan} />}>
          <div className="flex flex-wrap items-end gap-3">
            <label className="flex items-center gap-2 text-xs text-ink-2">Obiettivo <Hint id="alloc_obiettivo" />
              <select value={target} onChange={(e) => setTarget(e.target.value)} className="field !w-full md:!w-auto min-w-0">{TARGETS.map(([v, l]) => <option key={v} value={v}>{l}</option>)}</select></label>
          </div>
          <div className={`grid grid-cols-2 md:grid-cols-4 gap-4 transition ${loading ? 'opacity-50' : ''}`}>
            {[['Spesa totale', fmtEur(plan.total_gross_expense_eur), 'text-ink'],
              ['Coperta dai fondi', fmtEur(plan.covered_by_public_funds_eur), 'text-emerald-700'],
              ['A tuo carico', fmtEur(plan.net_cost_to_entity_eur), 'text-amber-700'],
              ['Quota coperta', `${fmtNum(plan.overall_coverage_percentage, 1)}%`, 'text-brand-ink']].map(([l, v, tone]) => (
              <div key={l} className="rounded-2xl border border-line bg-field p-4 min-w-0"><span className="label">{l}</span><div className={`text-lg font-semibold mt-1 whitespace-nowrap tabular-nums tracking-tight ${tone}`}>{v}</div></div>
            ))}
          </div>
          <div className="space-y-2"><span className="label inline-flex items-center gap-1.5">Da dove arrivano i soldi <Hint id="alloc_flusso" /></span><Note>A sinistra le voci di spesa, a destra chi le paga: ogni bando (un colore) o l’azienda. Più è spesso il filo, più è alto l’importo. Si scorre di lato.</Note><Sankey plan={plan} /></div>
          <div className="grid lg:grid-cols-3 gap-6">
            <details className="lg:col-span-2 rounded-xl border border-line" open>
              <summary className="cursor-pointer select-none px-3 py-2 text-sm font-medium text-ink">Voce per voce · {plan.allocation_plan.length}<span className="ml-2 text-xs font-normal text-mute">chi paga ogni spesa (si chiude)</span></summary>
              <div className="space-y-2 p-3 max-h-[28rem] overflow-y-auto">
              {plan.allocation_plan.map((l) => (
                <div key={l.item_id} className="p-3 bg-field border border-line rounded-xl text-xs space-y-1.5">
                  <div className="flex justify-between gap-3"><span className="font-medium text-sm min-w-0 break-words">{l.label || CATEGORY_LABEL[l.category] || l.category}</span><span className="font-mono shrink-0">{fmtEur(l.gross_amount_eur)}</span></div>
                  {l.coverage.length ? l.coverage.map((c) => (
                    <div key={c.fund_id} className="flex justify-between gap-3 text-emerald-700 font-mono"><span className="min-w-0 break-words">{c.fund_id}</span><span className="shrink-0">{fmtEur(c.covered_amount_eur)} ({fmtNum(c.coverage_percentage, 1)}%)</span></div>
                  )) : <div className="text-mute">Nessun bando adatto: la paga l’azienda</div>}
                  <div className="flex justify-between text-amber-700 font-mono border-t border-line pt-1.5"><span>A tuo carico</span><span>{fmtEur(l.net_cost_to_entity_eur)}</span></div>
                </div>
              ))}
              </div>
            </details>
            <div className="space-y-4">
              <div className="space-y-2">
                <span className="label inline-flex items-center gap-1.5">Quanto si usa di ogni bando <Hint id="alloc_uso" /></span><Note>Per ogni bando: quanto il piano ne usa e quanto ne sarebbe disponibile.</Note>
                {plan.fund_usage.map((u) => (
                  <div key={u.fund_id} className="text-xs font-mono space-y-0.5">
                    <div className="flex justify-between gap-3"><span className="text-ink-2 min-w-0 break-words">{u.fund_id}</span><span>{fmtEur(u.used_eur)}</span></div>
                    <div className="text-mute">{u.cap_eur != null ? `disponibili ${fmtEur(u.cap_eur)}` : 'nessun limite di importo'}</div>
                  </div>
                ))}
                {plan.de_minimis_residual_eur != null && <div className="text-xs font-mono pt-2 border-t border-line text-ink-2">De minimis usato {fmtEur(plan.de_minimis_used_eur)} · disponibile {fmtEur(plan.de_minimis_residual_eur)}</div>}
              </div>
              <div className="space-y-2">
                <span className="label inline-flex items-center gap-1.5">Mese per mese <Hint id="alloc_mesi" /></span><Note>Ogni colonna è un mese: la parte verde è coperta dai bandi, quella arancio è a tuo carico.</Note>
                <div className="flex items-end gap-1 h-24">
                  {plan.monthly_plan.map((m) => (
                    <div key={m.month} className="flex-1 flex flex-col justify-end h-full" title={`Mese ${m.month}: totale ${fmtEur(m.gross_eur)}, coperto ${fmtEur(m.covered_eur)}`}>
                      <div className="bg-amber-400/70" style={{ height: `${(m.net_eur / maxMonth) * 100}%` }} />
                      <div className="bg-emerald-400/70" style={{ height: `${(m.covered_eur / maxMonth) * 100}%` }} />
                    </div>
                  ))}
                </div>
                <p className="text-[11px] text-mute"><span className="text-emerald-700">■</span> coperto <span className="text-amber-700 ml-2">■</span> a tuo carico</p>
              </div>
            </div>
          </div>
        </Step>
      )}

      {plan && onOpenBudgets && (
        <Step id="al-budget" title="Budget dei bandi" open={!!openSteps.budget} onToggle={() => toggleStep('budget')}
          summary={`Un budget per ognuno dei ${nPlanFunds} ${nPlanFunds === 1 ? 'bando usato' : 'bandi usati'}, già controllato con i suoi 60 criteri`}
          info="Ogni bando riceve solo le spese che finanzia. Il personale è diviso tra i progetti senza sovrapporsi, le spese pagate da due bandi dichiarano l’altro contributo, e i bandi non cumulabili non si toccano. Ogni budget si apre e si modifica nella pagina Budget.">
          <TutorialVideo id="T13" />
          <BudgetsFromPlan plan={plan} lines={planLines} onOpen={onOpenBudgets} auto={budgetAuto} />
        </Step>
      )}

      {plan && (
        <Step id="al-incassi" title="Valore reale e incassi" open={!!openSteps.incassi} onToggle={() => toggleStep('incassi')}
          summary="Quanto conti davvero di ottenere, e quando entrano i soldi"
          info="Un contributo non è un incasso: si vince o no, ottenerlo costa lavoro, e il rimborso arriva dopo che hai pagato. Scrivi per ogni bando probabilità di successo, costo di istruttoria e percentuale del consulente (anche zero): QUANTO non li inventa, senza mostra solo il nominale.">
          <TutorialVideo id="T10" />
          <RealityPanel plan={plan} lines={planLines} measures={sel} ateco={ov?.fields?.find((x) => x.key === 'ateco_code')?.value} />
        </Step>
      )}
    </>
  )

  const cat = match?.matching.catalog || { items: [] }
  const bandiSection = match && (
    <div className="space-y-4">
      {intro('Bandi adatti, uno per uno', 'Ogni bando studiato, preso da solo: quanto darebbe all’azienda se fosse l’unico. Un bando compare tra gli adatti solo se il territorio, il settore (ATECO) e il tipo di soggetto lo permettono; se no finisce in «Non adatti», con il motivo scritto. Quelli che finanziano un progetto stanno nella sezione Progetti.')}
      <Step id="al-bandi" title="Il quadro" done={nAdatti > 0} open={openSteps.bandi !== false} onToggle={() => setOpenSteps((o) => ({ ...o, bandi: o.bandi === false }))}
        summary={`${quanti(match.matching.summary.ADATTO, 'adatto', 'adatti')}${nProgetto ? ` (${nAdatti} per le spese dell’anno, ${nProgetto} a progetto)` : ''} · ${match.matching.summary.DA_VERIFICARE} da confermare · ${match.matching.summary.NON_ADATTO} non adatti`}
        info="Per ogni bando studiato: se puoi partecipare, quanto potrebbe coprire sulle tue spese e come rientrare nei tetti. Per scegliere quali bandi sommare vai su «Tutti insieme»."
        chartNote="La barra divide i bandi studiati in adatti (verde: sia quelli per le spese dell’anno sia quelli a progetto), da confermare (arancio) e non adatti (rosso). Sotto, gli adatti che da soli coprirebbero di più. Un bando da verificare non ha barra: finché manca un dato non conta in nessuna somma."
        chart={<BandiChart match={match} />}>
        <div className="flex flex-wrap gap-x-5 gap-y-2"><TutorialVideo id="T07" /><TutorialVideo id="T05" /></div>
        {st && (
          <div className="rounded-2xl bg-tint p-4 space-y-1.5">
            <p className="text-sm text-ink-2 leading-relaxed"><span className="font-medium text-ink">Cerco tra tutti i bandi aperti del catalogo ({fmtNum(st.open_total, 0)}), non solo tra quelli studiati.</span> Ho letto in breve la scheda di {fmtNum(st.read_total ?? st.read, 0)}: <span className="font-medium text-ink">{st.high} molto affini e {quanti(st.medium, 'affine', 'affini')}</span> ancora da studiare, in ordine nella sezione «Affini da studiare». {st.studied} sono già studiati a fondo e fanno il piano con importi veri. Gli affini hanno un tetto provvisorio ricavato dalla scheda; «Studia» (uno, i 5 più affini o tutti) li porta nel piano con l’importo vero.</p>
            {readNote?.busy && <p className="text-xs text-ink-2 flex items-center gap-2"><Loader2 className="w-3.5 h-3.5 animate-spin shrink-0" />Leggo adesso le schede che mancano: {fmtNum(readNote.read, 0)} lette, ne restano circa {fmtNum(readNote.left, 0)}. Il giudizio si aggiorna da solo alla fine.</p>}
            {readNote && !readNote.busy && <p className="text-xs text-ink-2">{readNote.read > 0 ? `Ho letto altre ${fmtNum(readNote.read, 0)} schede e rifatto il giudizio.` : ''}{readNote.left > 0 ? ` ${fmtNum(readNote.left, 0)} schede ufficiali non si sono aperte all’ultimo tentativo: le riprovo più tardi. Intanto quelle che nel nome non hanno nulla che le escluda restano in «Da studiare» con «Scheda da leggere»: nessuna è scartata senza motivo.` : ' Tutte le schede aperte sono lette.'}</p>}
            {!readNote && st.unread > 0 && <p className="text-xs text-ink-2">{fmtNum(st.unread, 0)} schede non sono ancora lette: le leggo adesso.</p>}
            <Info label="Come lavora">Due letture. La prima è veloce e riguarda tutti i bandi: la scheda ufficiale dice chi può partecipare, che spese ammette e di quale regione è, e serve a scegliere quelli che somigliano all’azienda. La seconda è lo studio a fondo, solo per i bandi che servono: cerca e legge regole e requisiti, ed è ciò che permette di calcolare gli importi e di fare il budget.</Info>
          </div>
        )}
        {studied && (
          <div className="p-3 rounded-xl border border-emerald-500/30 bg-emerald-500/5 text-xs text-ink-2 space-y-1">
            <p className="font-medium text-emerald-700 inline-flex items-center gap-1.5"><CheckCircle2 className="w-4 h-4" />Studiato: {studied.name}</p>
            <p>{studied.fit ? `Ora è in «${FIT[studied.fit][0]}»${studied.estimate ? `, contributo stimato ${fmtEur(studied.estimate.covered_eur)}` : ''}.` : 'Non risulta ancora valutabile.'}</p>
            {studied.study && <StudyResult study={studied.study} report={studied.report} />}
            <div className="flex flex-wrap items-center gap-3 pt-0.5">{studied.fit === 'ADATTO' && studied.study?.budget_ready && studied.mode?.budget !== false && <button className="btn !py-1" onClick={() => onBudgetFrom(studied.id)}>Prepara il budget di questo bando</button>}<button className="underline" onClick={() => setStudied(null)}>chiudi</button></div>
          </div>
        )}
        {match.matching.missing_profile.length > 0 && <p className="text-xs text-amber-700">Per valutare meglio indica nel profilo: {match.matching.missing_profile.map((m) => MISSING_LABEL[m] || m).join(', ')}.</p>}
      </Step>

      <div className="flex flex-wrap items-center gap-2 px-1" role="tablist" aria-label="Bandi e agevolazioni">
        {[['ALL', 'Tutti'], ['BANDO', 'Bandi'], ['AGEVOLAZIONE', 'Agevolazioni']].map(([k, t]) => {
          const n = results.filter((r) => r.fit !== 'NON_ADATTO' && (k === 'ALL' || kindOf(r) === k)).length + cat.items.filter((x) => k === 'ALL' || kindOf(x) === k).length
          return <button key={k} role="tab" aria-selected={kind === k} onClick={() => setKind(k)} className={`px-3.5 py-2 rounded-full text-xs font-medium transition ${kind === k ? 'bg-ink text-white' : 'bg-tint text-ink-2 hover:text-ink'}`}>{t} · {n}</button>
        })}
        <span className="text-[11px] text-ink-2">Bandi: si presenta una domanda con un budget. Agevolazioni: sconti, garanzie e sgravi, senza un budget da approvare.</span>
      </div>
      <Fold id="al-fold-adatti" title="Adatti alle spese dell’anno" badge={String(nAdatti)} tone={nAdatti ? 'ok' : 'neutral'} open={!!openFolds.ADATTO} onToggle={() => setOpenFolds((o) => ({ ...o, ADATTO: !o.ADATTO }))}
        summary="Puoi partecipare e hanno un importo calcolato sulle tue spese">
        <Note>Scorri di lato per vederli tutti. «Includi nel piano» decide quali bandi sommare nella sezione «Tutti insieme».</Note>
        {nAdatti === 0 ? <p className="text-xs text-mute">Nessun bando studiato è adatto alle spese dell’anno di questa azienda. Studia altri bandi dal catalogo qui sotto.</p> : <HScroll>{annualFit('ADATTO').map((r) => card(r, 'ANNUAL'))}</HScroll>}
      </Fold>
      <Fold id="al-fold-adatti-progetto" title="Adatti a un progetto" badge={String(nProgetto)} open={!!openFolds.PROGETTO} onToggle={() => setOpenFolds((o) => ({ ...o, PROGETTO: !o.PROGETTO }))}
        summary="Finanziano le spese nuove di un progetto, non le spese correnti">
        <Note>Questi bandi non pagano i costi di ogni giorno ma un progetto (un investimento, una ricerca, nuove assunzioni). Si calcolano nella sezione Progetti, dove scegli il progetto che finanzia i bisogni dell’azienda.</Note>
        {nProgetto === 0 ? <p className="text-xs text-mute">Nessun bando a progetto è adatto a questa azienda.</p> : <ul className="space-y-1 text-xs text-ink-2">{projectFit('ADATTO').map((r) => <li key={r.bando_id}>• {r.name}</li>)}</ul>}
        {nProgetto > 0 && <button className="btn-primary" onClick={() => goSection('progetti')}>Vai ai progetti</button>}
      </Fold>
      <Fold id="al-fold-verificare" title="Da confermare: non consigliati" badge={String(match.matching.summary.DA_VERIFICARE)} tone={match.matching.summary.DA_VERIFICARE ? 'warn' : 'neutral'} open={!!openFolds.DA_VERIFICARE} onToggle={() => setOpenFolds((o) => ({ ...o, DA_VERIFICARE: !o.DA_VERIFICARE }))}
        summary="Nulla li esclude, ma manca un dato: non entrano mai nei calcoli">
        <Note>Qui ci sono solo bandi compatibili con la tua azienda per territorio, settore e soggetti, ma di cui un dato non è chiaro (apertura, percentuale, un requisito). Ogni scheda dice che cosa manca. Non vengono sommati né inclusi nel piano finché non sono chiariti.</Note>
        {match.matching.summary.DA_VERIFICARE === 0 ? <p className="text-xs text-mute">Nessun bando da confermare.</p> : <HScroll>{byFit('DA_VERIFICARE').filter(inKind).map((r) => card(r, 'ANNUAL'))}</HScroll>}
      </Fold>
      <Fold id="al-fold-non-adatti" title="Non adatti" badge={String(match.matching.summary.NON_ADATTO)} open={!!openFolds.NON_ADATTO} onToggle={() => setOpenFolds((o) => ({ ...o, NON_ADATTO: !o.NON_ADATTO }))}
        summary="Esclusi, ognuno con il motivo">
        <Note>Un bando è escluso se è di un’altra regione o provincia, se è rivolto a un altro settore rispetto al tuo codice ATECO, se è riservato a enti pubblici o famiglie, o se un requisito è smentito dai tuoi dati. Il motivo è scritto in ogni scheda.</Note>
        {match.matching.summary.NON_ADATTO === 0 ? <p className="text-xs text-mute">Nessun bando escluso.</p> : <HScroll>{byFit('NON_ADATTO').filter(inKind).map((r) => card(r, 'ANNUAL'))}</HScroll>}
      </Fold>
      <Fold id="al-fold-catalogo" title="Affini da studiare · tutto il catalogo" badge={String((cat.high || 0) + (cat.medium || 0))} tone={(cat.high || 0) + (cat.medium || 0) ? 'ok' : 'neutral'} open={!!openFolds.CATALOG} onToggle={() => setOpenFolds((o) => ({ ...o, CATALOG: !o.CATALOG }))}
        summary={`${cat.high || 0} molto affini · ${quanti(cat.medium || 0, 'affine', 'affini')} · ${cat.low || 0} poco affini, su ${fmtNum(st?.open_total || 0, 0)} bandi aperti del catalogo`}>
        <Note>Tutti i bandi aperti del catalogo che possono riguardare l’azienda (territorio, settore e soggetti compatibili) e che QUANTO non ha ancora studiato, in ordine di affinità: prima quelli le cui spese ammesse coprono di più le spese dell’azienda. Lo studio legge i documenti ufficiali: solo dopo compare l’importo vero e il bando entra nei calcoli. Fino ad allora vedi un tetto provvisorio ricavato dalla scheda.</Note>
        <div className="grid grid-cols-2 sm:grid-cols-4 gap-2">
          {[['Molto affini', cat.high || 0, 'text-emerald-700'], ['Affini', cat.medium || 0, 'text-ink'], ['Poco affini', Math.max(0, (cat.low || 0) - (cat.unread_candidates || 0)), 'text-ink-2'], ['Scheda da leggere', cat.unread_candidates || 0, 'text-mute']].map(([l, n, tone]) => (
            <div key={l} className="rounded-2xl bg-tint px-3 py-2"><span className="label">{l}</span><div className={`text-lg font-semibold tabular-nums ${tone}`}>{n}</div></div>
          ))}
        </div>
        {cat.items.length === 0 && <p className="text-xs text-mute">Nessun bando del catalogo da studiare per questa azienda.</p>}
        {CAT_GROUPS.map(([key, title, test]) => {
          const list = cat.items.filter(test).filter(inKind)
          if (!list.length) return null
          const shown = catShown[key] || 12
          return (
            <div key={key} className="space-y-2">
              <p className="text-sm font-semibold text-ink">{title} <span className="text-mute font-normal">· {list.length}{key === 'BASSA' && (cat.low || 0) - (cat.unread_candidates || 0) > list.length ? ` mostrati su ${(cat.low || 0) - (cat.unread_candidates || 0)}` : ''}</span></p>
              <HScroll>{list.slice(0, shown).map((it) => <CatalogCard key={it.bando_id} it={it} onStudied={afterStudy} onRecheck={() => runMatchRef.current?.()} />)}</HScroll>
              {list.length > shown && <button className="btn" onClick={() => setCatShown((m) => ({ ...m, [key]: shown + 24 }))}>Mostra altri {Math.min(24, list.length - shown)}</button>}
            </div>
          )
        })}
        <div className="flex flex-wrap items-center gap-3">
          <button className="btn" disabled={studyingMore} onClick={() => studyMore(false)}>{studyingMore ? 'Studio in corso…' : 'Studia i 5 più affini'}</button>
          {!studyingMore && (cat.study_queue || []).length > 5 && <button className="btn-primary" onClick={() => studyMore(true)}>Studia tutti i molto affini e affini ({cat.study_queue.length})</button>}
          {studyingMore && <button className="btn" onClick={() => { studyAbort.current = true }}>Ferma dopo questo bando</button>}
        </div>
        {studyNote && <p className="text-[11px] text-ink-2 leading-relaxed">{studyNote}</p>}
      </Fold>
    </div>
  )

  const insiemeSection = match && (
    <div className="space-y-4">
      {intro('Tutti insieme: la somma dei bandi adatti', 'Qui i bandi adatti alle spese dell’anno si sommano senza contare due volte la stessa spesa: il programma sceglie la combinazione migliore rispettando tetti, fondi non cumulabili e de minimis. Sotto trovi il piano voce per voce, i budget da creare e il valore reale.')}
      {nAdatti === 0 && <div className="rounded-2xl bg-tint p-4 text-sm text-ink-2">Non c’è nessun bando adatto alle spese dell’anno da sommare. <button className="underline text-ink" onClick={() => goSection('bandi')}>Guarda i bandi</button> oppure <button className="underline text-ink" onClick={() => goSection('progetti')}>i progetti</button>.</div>}
      {totalStep}
      {misureStep}
      {resultSteps}
    </div>
  )

  const needsCard = (
    <div className="rounded-2xl bg-tint p-4 space-y-2">
      <p className="text-sm font-semibold text-ink">Di che cosa ha bisogno l’azienda</p>
      <Note>I progetti qui sotto nascono dai documenti dell’azienda e dai suoi bisogni di crescita (persone e strumenti in più). Un bando finanzia un progetto: scegline uno e vedi quali bandi lo pagano e quanto.</Note>
      <p className="text-sm text-ink">{needsSummary}</p>
      <div className="flex flex-wrap items-center gap-3">
        {growthIdea && <button className="btn-primary" onClick={() => chooseProject(growthIdea)}>Calcola il progetto «Crescita prevista»</button>}
        <button className="btn" onClick={() => goStep('bisogni')}>Vedi i bisogni nel dettaglio</button>
      </div>
    </div>
  )

  const progettiSection = match && (
    <div className="space-y-4">
      {intro('Progetti: i bandi che finanziano le necessità dell’azienda', 'Un bando a progetto non paga i costi correnti ma le spese nuove di un progetto. Qui parti da ciò che serve all’azienda, scegli il progetto e vedi i bandi a progetto adatti, il piano e il budget di ogni bando.')}
      {needsCard}
      {match && (
        <Step id="al-progetti" title="I progetti possibili" done={!!project} open={!!openSteps.progetti} onToggle={() => toggleStep('progetti')}
          summary={project ? `Scelto: «${project.title}»${inProject ? ' · in uso' : ''}` : (ideas ? `${ideas.ideas.length} idee dai tuoi documenti · ${projectBandi.length === 1 ? 'per il bando che finanzia' : `per i ${projectBandi.length} bandi che finanziano`} progetti` : 'Per i bandi che finanziano progetti')}
          info="I bandi a progetto (ricerca, investimenti) finanziano le spese nuove di un progetto, non i costi correnti. Le idee qui sotto nascono dai documenti dell’azienda e ognuna elenca i bandi che finanziano quel tipo di progetto. Se un bando a progetto non ha un’idea collegata, i tuoi documenti non ne suggeriscono una adatta: non ne invento. Crediti d’imposta, garanzie, assunzioni e spese commerciali non chiedono un progetto.">
          <TutorialVideo id="T09" />
          <ProjectIdeas data={ideas} error={ideasError} loading={ideasLoading} orphans={orphans} active={project} onAllocate={chooseProject} onClear={() => setProject(null)} includeCurrent={includeCurrent} setIncludeCurrent={setIncludeCurrent} />
        </Step>
      )}
      <Fold id="al-fold-prog-adatti" title="Bandi a progetto adatti" badge={String(nProgetto)} tone={nProgetto ? 'ok' : 'neutral'} open={!!openFolds.PROG_ADATTI} onToggle={() => setOpenFolds((o) => ({ ...o, PROG_ADATTI: !o.PROG_ADATTI }))}
        summary="Territorio, settore e soggetti compatibili: ognuno dice quali progetti può finanziare">
        <Note>Ogni scheda indica i progetti, tra quelli proposti sopra, che quel bando può finanziare: toccane uno per calcolarlo.</Note>
        {nProgetto === 0 ? <p className="text-xs text-mute">Nessun bando a progetto adatto a questa azienda tra quelli studiati.</p> : <HScroll>{projectFit('ADATTO').map((r) => card(r, 'ANNUAL'))}</HScroll>}
      </Fold>
      <Fold id="al-fold-prog-verificare" title="Bandi a progetto da confermare" badge={String(projectFit('DA_VERIFICARE').length)} open={!!openFolds.PROG_VERIFICARE} onToggle={() => setOpenFolds((o) => ({ ...o, PROG_VERIFICARE: !o.PROG_VERIFICARE }))}
        summary="Compatibili ma con un dato mancante: non entrano nei progetti">
        {projectFit('DA_VERIFICARE').length === 0 ? <p className="text-xs text-mute">Nessuno.</p> : <HScroll>{projectFit('DA_VERIFICARE').map((r) => card(r, 'ANNUAL'))}</HScroll>}
      </Fold>
      {inProject ? (
        <>
          <div className="rounded-2xl border border-brand/50 bg-brand/5 p-4 text-sm text-ink-2">Progetto in uso: <span className="font-medium text-ink">«{project.title}»</span>. Le sue spese nuove, con i bandi a progetto adatti che lo finanziano. <button className="underline text-ink" onClick={() => goStep('progetti')}>Cambia progetto</button></div>
          {totalStep}
          {resultSteps}
        </>
      ) : <p className="text-xs text-mute px-1">Scegli un progetto per vedere il piano e i budget dei bandi che lo finanziano.</p>}
    </div>
  )

  const nStudied = st ? st.studied : 0
  const nVerify = match?.matching.summary.DA_VERIFICARE || 0
  const itDay = (iso) => (iso ? iso.split('-').reverse().join('/') : '')
  const newsLine = news && (news.added.length || news.removed.length) ? (
    <span className="block">
      {news.added.length > 0 && <span className="block text-emerald-700">Novità dal {itDay(news.at)}: {news.added.length === 1 ? '1 bando diventato adatto' : `${news.added.length} bandi diventati adatti`} ({news.added.slice(0, 2).join('; ')}{news.added.length > 2 ? `; e altri ${news.added.length - 2}` : ''}).</span>}
      {news.removed.length > 0 && <span className="block text-amber-700">{news.removed.length === 1 ? '1 bando non è più adatto' : `${news.removed.length} bandi non sono più adatti`} ({news.removed.slice(0, 2).join('; ')}{news.removed.length > 2 ? `; e altri ${news.removed.length - 2}` : ''}).</span>}
      <button type="button" className="text-[11px] underline text-mute hover:text-ink" onClick={dismissNews}>Ho visto</button>
    </span>
  ) : null
  // prima ciò che serve ai calcoli (bilancio, regione, ATECO…): ragione sociale e partita IVA non cambiano quali bandi spettano
  const blocking = (ov?.missing || []).filter((m) => !['legal_name', 'vat_number', 'legal_form'].includes(m.key)).sort((a, b) => (a.scope === 'financial' ? 0 : 1) - (b.scope === 'financial' ? 0 : 1))
  const needLines = [
    blocking.length > 0 && `Per i calcoli manca: ${blocking.slice(0, 3).map((m) => (m.year ? `${m.label} (${m.year})` : m.label)).join(', ')}${blocking.length > 3 ? '…' : ''}.`,
    nVerify > 0 && `${nVerify === 1 ? '1 bando è da confermare' : `${nVerify} bandi sono da confermare`}: un requisito non è provato, e finché non lo è non si consiglia e non si somma.`,
  ].filter(Boolean)
  const agent = (
    <AgentBar current="allocation"
      did={match ? `Ho cercato in tutto il catalogo: ${quanti(st ? st.open_total : results.length, 'bando aperto', 'bandi aperti')} (schede lette: ${st ? fmtNum(st.read_total ?? st.read, 0) : '…'}), ne ho studiati ${nStudied} e ho giudicato quali sono per l’impresa.${readNote?.busy ? ' Sto leggendo le schede che mancano.' : ''}` : (matching ? 'Sto leggendo i bandi e le spese dell’impresa…' : null)}
      found={match ? <span className="block space-y-1"><span className="block">{nAdatti} {nAdatti === 1 ? 'bando adatto' : 'bandi adatti'} alle spese dell’anno{nProgetto ? `, ${nProgetto} a progetto` : ''}.{grandTotal > 0 ? ` Nel totale: ${fmtEur(grandTotal)} al massimo.` : ''}</span>{st && <span className="block">Da studiare nel catalogo: {st.high} molto affini e {quanti(st.medium, 'affine', 'affini')}, in ordine di affinità.</span>}{newsLine}</span> : null}
      need={needLines.length ? <span className="space-y-1 block">{needLines.map((l) => <span key={l} className="block">{l}</span>)}</span> : null}
      next={plan && pickedRows.length ? { label: 'Prepara e apri i budget dei bandi', onClick: () => { setSection('insieme'); openStep('budget'); setBudgetAuto((t) => t + 1); setTimeout(() => flashTo('al-budget'), 250) } }
        : match ? { label: 'Vai ai bandi adatti', onClick: () => { setSection('bandi'); setTab(nAdatti ? 'ADATTO' : 'DA_VERIFICARE'); window.scrollTo?.({ top: 0, behavior: 'smooth' }) } } : null} />
  )

  return (
    <WordsContext.Provider value={docWords(ov)}>
    <div className="space-y-4">
      {agent}
      <Guide page="allocation" />
      <HowItWorks kind="allocation" />
      <SectionNav items={sections} current={sec} onGo={goSection} loading={bootDone ? null : { id: 'azienda', pct: loadPct }} />
      {error && <div className="p-3 rounded-xl border border-red-500/30 text-red-700 text-xs">{error}</div>}
      {sec === 'azienda' && (
        <div className="space-y-4">
          {intro('L’azienda: da dove si parte', 'I dati del profilo, la stima delle spese dell’anno e ciò che serve per crescere. Da qui nascono sia la somma dei bandi sia i progetti.')}
      <Step id="al-dati" title="Azienda" done={!!hasData && ov?.missing.length === 0} open={!!openSteps.dati} onToggle={() => toggleStep('dati')}
        summary={ov ? `Profilo al ${ov.completeness_pct}%${ov.last_year != null ? ` · ${docWords(ov).doc} ${ov.last_year}` : ` · nessuna ${docWords(ov).doc}`}` : null}
        info={`Si parte dai dati del Profilo (${docWords(ov).docs} e documenti). Quello che manca si completa lì: QUANTO non inventa dati.`}
        chartNote="Mostra quanta parte dei dati che servono alla stima è già nel profilo. Più è completo, più la stima delle spese è affidabile."
        chart={<ProfileChart ov={ov} />}>
        {!ov && !error && <p className="text-xs text-mute flex items-center gap-2"><Loader2 className="w-3.5 h-3.5 animate-spin" />Carico…</p>}
        {ov && (
          <div className="flex flex-wrap items-center gap-x-8 gap-y-3">
            <div><span className="label">Dimensione</span><div className="text-sm font-semibold">{ov.size ? ov.size.label : 'da indicare'}</div></div>
            <div><span className="label">Documenti</span><div className="text-sm font-semibold">{ov.documents.total}{ov.documents.to_review ? ` · ${ov.documents.to_review} da verificare` : ''}</div></div>
            <div className="ml-auto flex flex-wrap gap-2">
              {(ov.missing.length > 0 || !hasData) && <button className="btn" onClick={() => window.dispatchEvent(new CustomEvent('quanto-assistant', { detail: { task: 'profilo' } }))}>Assistente</button>}
              <button className="btn-primary" onClick={() => { const n = nextStep(ov, Array.from({ length: ov.documents.total }, () => ({}))); onGoProfile(n && !n.done ? n.t : { to: 'azienda' }) }}>{ov.missing.length || ov.documents.to_review ? 'Completa il profilo' : 'Apri il profilo'}</button>
            </div>
          </div>
        )}
        {ov && ov.missing.length > 0 && <p className="text-xs text-amber-700">Manca: {ov.missing.map((m) => (m.year ? `${m.label} (${m.year})` : m.label)).join(' · ')}</p>}
        {ov && !hasData && <p className="text-xs text-ink-2">Senza {docWords(ov).the} non si può stimare l’anno successivo.</p>}
      </Step>

      {hasData && (
        <Step id="al-stima" title={`Stima del ${year}`} done={!!match} open={!!openSteps.stima} onToggle={() => toggleStep('stima')}
          summary={match ? `Spese previste ${fmtEur(match.forecast.total_forecast_eur)} · nel ${match.forecast.base_year} ${fmtEur(match.forecast.total_baseline_eur)}` : (matching ? 'Calcolo…' : null)}
          info={`Parte dall’${docWords(ov).last}: costi e ricavi variano di una percentuale annua. Se hai un modello di previsione uso quello; per le voci senza modello calcolo la variazione dalle due ultime ${docWords(ov).docs}, con la spiegazione.`}
          chartNote={`Per ogni tipo di spesa: la barra grigia è l’ultimo anno chiuso, quella arancione la stima per il ${year}.`}
          chart={<ForecastChart forecast={match?.forecast} />}>
          <TutorialVideo id="T06" />
          <ForecastStep forecast={match?.forecast} overrides={growth} setOverride={setOverride} year={year} setYear={setYear} matching={matching} onEstimate={estimate} onTemplateChanged={templateChanged} />
        </Step>
      )}

      {hasData && (
        <Step id="al-bisogni" title="Cosa serve per crescere" done={!!needs} open={!!openSteps.bisogni} onToggle={() => toggleStep('bisogni')} summary={needsSummary}
          info={`${docWords(ov).fromThe[0].toUpperCase()}${docWords(ov).fromThe.slice(1)} e dalla previsione dei ricavi: se l’azienda cresce come previsto, quante persone e quanti strumenti servono in più, a parità di produttività. È un’ipotesi da confermare con l’imprenditore, non una previsione: ogni numero mostra i dati da cui viene, e se un dato manca lo dice.`}>
          {ideasLoading && !needs && <p className="text-xs text-mute flex items-center gap-2"><Loader2 className="w-3.5 h-3.5 animate-spin" />Calcolo…</p>}
          {needs && (
            <div className="space-y-5">
              <div className="rounded-2xl bg-tint p-4"><p className="text-[15px] text-ink leading-relaxed">{needs.summary}</p></div>

              {needs.people && (
                <div className="space-y-2">
                  <p className="text-sm font-medium text-ink">In quali reparti servono le persone?</p>
                  <p className="text-xs text-ink-2 leading-relaxed">{needs.people.ask_departments ? 'Indica i reparti: i ruoli già presenti non bastano a proporli.' : needs.people.departments_basis === 'MIX_ATTUALE' ? 'Proposta dalla composizione di oggi (i ruoli del registro del personale). Toccane uno per cambiarla.' : 'Scelti dallo studio.'}</p>
                  <div className="grid sm:grid-cols-3 gap-2">
                    {DEPT_ORDER.map(([id, label]) => {
                      const n = (Object.keys(deptSplit).length ? deptSplit : Object.fromEntries(needs.people.departments.map((d) => [d.id, d.count])))[id] || 0
                      return (
                        <div key={id} className={`rounded-2xl px-3 py-2 flex items-center gap-2 ${n ? 'bg-white border-2 border-ink' : 'bg-tint border border-transparent'}`}>
                          <span className="text-xs text-ink flex-1 min-w-0 leading-tight">{label}</span>
                          <button className="btn !px-2 !py-0.5" aria-label={`Meno ${label}`} disabled={n <= 0} onClick={() => setDept(id, n - 1)}>−</button>
                          <span className="w-5 text-center text-sm tabular-nums">{n}</span>
                          <button className="btn !px-2 !py-0.5" aria-label={`Più ${label}`} onClick={() => setDept(id, n + 1)}>+</button>
                        </div>
                      )
                    })}
                  </div>
                </div>
              )}

              {needs.needs.map((n) => (
                <div key={n.kind} className="rounded-2xl bg-tint p-4 space-y-1.5">
                  <div className="flex flex-wrap items-baseline justify-between gap-2"><span className="text-sm font-semibold text-ink">{n.label}</span><span className="text-sm tabular-nums text-ink">{fmtEur(n.amount_eur)} l’anno</span></div>
                  <p className="text-xs text-ink-2 leading-relaxed">{n.basis}</p>
                </div>
              ))}
              {needs.people_message && <p className="text-xs text-ink-2 leading-relaxed">{needs.people_message}</p>}
              {needs.assets_message && <p className="text-xs text-ink-2 leading-relaxed">{needs.assets_message}</p>}
              {needs.missing.map((m) => <p key={m} className="text-xs text-amber-700">{m}</p>)}

              {needs.without_project?.length > 0 && (
                <div className="space-y-2">
                  <p className="text-sm font-medium text-ink">Senza scrivere nessun progetto</p>
                  <p className="text-xs text-ink-2 leading-relaxed">Esoneri INPS per chi assume. Non si sommano: per ogni assunzione conta il più ricco.</p>
                  <ul className="space-y-2">
                    {needs.without_project.slice(0, 3).map((m) => (
                      <li key={m.id} className="rounded-2xl bg-tint p-3 space-y-0.5">
                        <div className="flex flex-wrap items-baseline justify-between gap-2"><span className="text-sm font-medium text-ink">{m.name}</span><span className="text-sm tabular-nums text-emerald-700">fino a {fmtEur(m.total_max_eur)}</span></div>
                        <div className="flex flex-wrap items-center gap-2"><button className="btn !py-0.5 !text-[11px]" onClick={() => (chosen.some((x) => x.id === m.id) ? goStep('misure') : addMeasure(m.id))}>{chosen.some((x) => x.id === m.id) ? 'Scelta: vedila nel totale' : 'Usa nel totale'}</button></div>
                        <p className="text-xs text-ink-2">{m.value.text} a persona. Chi assumere: {m.who[0].replace(/\.$/, '').toLowerCase()}.{m.status === 'DA_VERIFICARE' && m.to_check[0] ? ` Da verificare: ${m.to_check[0].label}` : ''}</p>
                      </li>
                    ))}
                  </ul>
                  <button className="text-xs underline text-ink-2" onClick={() => goTab('agevolazioni')}>Tutte le agevolazioni: tirocini, apprendistato, incentivi regionali…</button>
                </div>
              )}

              {needs.with_project?.length > 0 && (
                <div className="space-y-2">
                  <p className="text-sm font-medium text-ink">Con un nuovo progetto</p>
                  <p className="text-xs text-ink-2 leading-relaxed">Un bando finanzia un progetto, non un’assunzione. Questi sono i tipi di progetto che puoi scrivere per far finanziare quelle persone:</p>
                  <ul className="space-y-1.5">{(needs.project_examples || []).map((e) => <li key={e.department} className="text-xs text-ink-2 leading-relaxed"><span className="font-medium text-ink">{e.department}.</span> {e.example}</li>)}</ul>
                  <p className="text-[11px] text-mute">Tipi: {needs.with_project.map((t) => t.label).join(' · ')}.</p>
                </div>
              )}

              {needs.needs.length > 0 && <p className="text-[11px] text-mute">{needs.assumption}</p>}
              {growthIdea && (
                <div className="flex flex-wrap items-center gap-3 pt-1">
                  <button className="btn-primary" onClick={() => chooseProject(growthIdea)}>Cerca i bandi che lo finanziano</button>
                  <span className="text-xs text-ink-2">Lo trasformo in un progetto e calcolo quanto coprono i bandi adatti. Il budget con le persone per reparto lo costruisce per ogni bando.</span>
                </div>
              )}
            </div>
          )}
        </Step>
      )}
        </div>
      )}
      {sec === 'bandi' && bandiSection}
      {sec === 'insieme' && insiemeSection}
      {sec === 'progetti' && progettiSection}
    </div>
    </WordsContext.Provider>
  )
}
