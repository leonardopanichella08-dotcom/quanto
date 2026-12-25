import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import Agevolazioni from './components/Agevolazioni'
import RegistrationModal from './components/RegistrationModal'
import Profile from './components/Profile'
import { ExistingClient, NewClient } from './components/ClientWizard'
import { lazyPage } from './components/LazyPage'
import Sidebar, { MobileBar } from './components/Sidebar'
import { NeedClient } from './components/Clients'
import { ArrowLeft, BookOpen, Calculator, GitCompare, HandCoins, Library, PenLine, ShieldCheck, Split, Sprout, User } from 'lucide-react'
import { PageHead, Wordmark } from './components/ui'
import { addressFor, canOpen, tabFrom } from './lib/address'
import { NavContext, profileGo, restoreScroll, scrollTop } from './lib/nav'
import { refreshNotice } from './lib/refreshNotice'
import { api, download, fileToBase64, session, workspace } from './lib/api'
import { PasswordModal } from './components/Login'
import Tutorial from './components/Tutorial'
import { TokensModal } from './components/Tokens'
import { AssistantProvider, useAssistant } from './assistant/AssistantContext'

// Pagine scaricate solo quando si aprono: chi lavora non scarica la homepage, chi visita non scarica il Quartier Generale
const HQ = lazyPage(() => import('./components/hq/HQ'))
const Landing = lazyPage(() => import('./components/Landing'))
const Vision = lazyPage(() => import('./components/Vision'))
const AgentPage = lazyPage(() => import('./components/AgentPage'))
const SupplyPage = lazyPage(() => import('./components/SupplyPage'))
const AllocationView = lazyPage(() => import('./components/AllocationView'))
const BudgetCanvas = lazyPage(() => import('./components/BudgetCanvas'))
const Confronto = lazyPage(() => import('./components/Confronto'))
const Application = lazyPage(() => import('./components/Application'))
const AlgorithmLab = lazyPage(() => import('./components/AlgorithmLab'))
const AuditorPortal = lazyPage(() => import('./components/AuditorPortal'))
const Guida = lazyPage(() => import('./components/Guida'))
const NewBusiness = lazyPage(() => import('./components/NewBusiness'))
const BandiLibrary = lazyPage(() => import('./components/BandiLibrary'))

// L'ordine è quello in cui si lavora: agevolazioni → allocazione (tutti i bandi e il piano) → budget di ogni bando → confronto con chi ha già vinto.
const TABS = [
  ['nuova', 'Ricerca senza bilancio', Sprout],
  ['agevolazioni', 'Agevolazioni', HandCoins], ['allocation', 'Allocazione', Split], ['canvas', 'Budget', Calculator], ['pattern', 'Confronto', GitCompare], ['candidatura', 'Candidatura', PenLine],
  ['bandi', 'Bandi', Library], ['auditor', 'Verifica', ShieldCheck], ['guida', 'Guida', BookOpen], ['profilo', 'Profilo', User],
]
// Una riga per pagina: a cosa serve, in parole semplici.
const HEADS = {
  nuova: ['Ricerca senza bilancio', 'Poche domande davanti al cliente e vedi quali finanziamenti può chiedere. Senza bilancio né documenti.'],
  candidatura: ['Candidatura', 'Passo 5, facoltativo. Cosa premia il bando e una bozza dei testi da rivedere.'],
  agevolazioni: ['Agevolazioni', 'Passo 1. Chi assume l’impresa e quale sgravio vale per ogni persona: la scelta migliore la propone l’agente.'],
  bandi: ['Bandi', 'L’archivio: cerca un bando, leggi le sue regole e scegli quello per il tuo budget.'],
  canvas: ['Budget', 'Passo 3. Il budget di ogni bando, controllato regola per regola.'],
  allocation: ['Allocazione', 'Passo 2. Quali bandi sono davvero per l’impresa, quale fondo paga ogni spesa e quanto ci si può contare.'],
  pattern: ['Confronto', 'Passo 4. Il tuo budget a confronto con chi ha già partecipato: ogni budget pubblicato migliora il consiglio per tutti.'],
  auditor: ['Verifica', 'Controlla che un budget certificato non sia stato modificato.'],
  profilo: ['Profilo', 'Il profilo dello studio e i suoi lavori: ogni azienda cliente ha i suoi dati, i suoi documenti e i suoi risultati.'],
}

// Chi deve ancora aprire non ha conti da ripartire: il suo percorso è di tre passi, senza Agevolazioni, Allocazione e Confronto.
const FRESH_TABS = [['nuova', '1. Finanziamenti', Sprout], ['canvas', '2. Budget', Calculator], ['candidatura', '3. Candidatura', PenLine]]
const FRESH_HEADS = {
  nuova: ['Finanziamenti', 'Passo 1. Poche domande davanti al cliente e vedi cosa può chiedere. Senza documenti.'],
  canvas: ['Budget', 'Passo 2. Le spese previste, controllate con le regole del bando.'],
  candidatura: ['Candidatura', 'Passo 3, facoltativo. Cosa premia il bando e una bozza dei testi da rivedere.'],
}

// Le pagine già aperte restano montate (nascoste): tornando indietro si ritrova tutto com'era, senza dover rifare nulla.
function Keep({ id, tab, visited, children }) {
  if (tab !== id && !visited.has(id)) return null
  return <div className={tab === id ? '' : 'hidden'}>{children}</div>
}

const params = new URLSearchParams(window.location.search)
const startTab = tabFrom(window.location.search)
const EMPTY_REQUEST = { project_id: `PRJ-${new Date().getFullYear()}-001`, grant_rules: null, cost_items: [], entity_liquidity_eur: null, baseline_totals: null }

export default function App() {
  const bridge = useRef({})                              // ciò che l'assistente può fare nell'app: lo compila AppInner a ogni render
  return <AssistantProvider bridge={bridge} enabled><AppInner bridge={bridge} /></AssistantProvider>
}

function AppInner({ bridge }) {
  const assistant = useAssistant()
  const [user, setUser] = useState(session.user())
  const [pwOpen, setPwOpen] = useState(false)
  // il tutorial si apre da solo al primo ingresso (il server ricorda se è già stato visto, anche da un altro dispositivo); dalla Guida si riapre
  const seenKey = (u) => `quanto_tutorial_${u?.id}`
  const [tutorial, setTutorial] = useState(false)
  useEffect(() => {
    if (!user) return
    let seen = false
    try { seen = !!localStorage.getItem(seenKey(user)) } catch { /* niente localStorage */ }
    if (user.tutorial_seen === false && !seen) setTutorial(true)
  }, [user?.id])          // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => { const open = () => setTutorial(true); window.addEventListener('quanto-tutorial', open); return () => window.removeEventListener('quanto-tutorial', open) }, [])
  const closeTutorial = () => {
    setTutorial(false)
    try { localStorage.setItem(seenKey(user), '1') } catch { /* idem */ }
    if (user && user.tutorial_seen === false) { api.tutorialSeen().catch(() => {}); const u = { ...user, tutorial_seen: true }; session.set(session.token(), u); setUser(u) }
  }
  const [notice, setNotice] = useState(null)               // avvisi dopo aver aggiunto voci da documenti o dalla bozza
  const [templateOpen, setTemplateOpen] = useState(false) // arrivo dall'Allocazione: la bozza dal profilo si apre già
  const [tab, setTab] = useState(startTab || 'bandi')
  const [bandi, setBandi] = useState([])
  const [bando, setBando] = useState(null)
  const [budgetSet, setBudgetSet] = useState(null)       // i budget dei bandi ricavati dall'allocazione: {fiscal_year, budgets:[…], ok, active}
  const [request, setRequest] = useState(EMPTY_REQUEST)
  const [fields, setFields] = useState(null)
  const [criteriaTitles, setCriteriaTitles] = useState({})
  const [validation, setValidation] = useState(null)
  const [replay, setReplay] = useState(null)
  const [attestation, setAttestation] = useState(null)
  const [loading, setLoading] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState(null)
  const [importInfo, setImportInfo] = useState(null)
  const [modalOpen, setModalOpen] = useState(false)
  const [registry, setRegistry] = useState(null)
  const [guideAnchor, setGuideAnchor] = useState(null)
  const [labFrom, setLabFrom] = useState('canvas')   // da dove si è arrivati alla vista dell'algoritmo
  const seq = useRef(0)
  const debounce = useRef(null)
  const [clients, setClients] = useState(null)              // i lavori dello studio (aziende clienti)
  const [clientId, setClientId] = useState(null)            // il lavoro attivo
  const [visited, setVisited] = useState(() => new Set())
  const [menuOpen, setMenuOpen] = useState(false)
  const [wizard, setWizard] = useState(null)               // le domande a un cliente: {mode: 'new'|'ask', only: una sola domanda}
  const [profileVersion, setProfileVersion] = useState(0)
  const [applyId, setApplyId] = useState(null)             // il bando aperto in «Candidatura»
  const budgetLoaded = useRef(false)
  const requestRef = useRef(request)                   // l'ultima versione del budget, anche tra due render (serve all'assistente)
  requestRef.current = request
  useEffect(() => { setVisited((v) => (v.has(tab) ? v : new Set(v).add(tab))) }, [tab])

  const loadBandi = useCallback(async () => { setBandi(await api.bandi()) }, [])
  const loadRegistry = useCallback(() => api.registryStatus().then(setRegistry).catch(() => setRegistry({ offline: true })), [])
  useEffect(() => {
    const out = () => setUser(null)
    window.addEventListener('quanto-logout', out)
    return () => window.removeEventListener('quanto-logout', out)
  }, [])
  const logout = () => { window.dispatchEvent(new Event('quanto-logout')); session.clear(); workspace.set(null); setUser(null); setBando(null); setValidation(null); setAttestation(null); setClients(null); setClientId(null); setVisited(new Set()); budgetLoaded.current = false }
  useEffect(() => {
    if (!user) return
    loadBandi().catch((e) => setError(e.message))
    loadRegistry()
    api.fields().then((f) => setFields(f.fields)).catch(() => {})
    api.criteria().then((c) => setCriteriaTitles(Object.fromEntries(c.criteria.map((x) => [x.number, x.title])))).catch(() => {})
  }, [user, loadBandi, loadRegistry])

  const resetBudget = () => { setRequest(EMPTY_REQUEST); setBando(null); setBudgetSet(null); setValidation(null); setAttestation(null); setImportInfo(null); setNotice(null); setError(null) }
  const restoreBudget = async () => {
    budgetLoaded.current = false
    try {
      const st = await api.clientState('budget')
      const v = st.value
      if (v?.request) {
        setRequest((q) => ({ ...q, ...v.request })); setValidation(v.validation || null)
        if (v.refresh) setNotice(refreshNotice(v.refresh, v.request.cost_items))
        if (v.bandoId) {
          try {
            const d = await api.bandoDetail(v.bandoId)
            setBando(d)
            // un budget salvato senza le regole del bando non si potrebbe controllare: si rileggono dal bando
            if (!v.request.grant_rules && d.grant_rules) setRequest((q) => ({ ...q, grant_rules: d.grant_rules }))
          } catch { /* il bando potrebbe non esserci più */ }
        }
      }
      try {
        const bs = await api.clientState('budget-set')
        if (bs.value?.budgets?.length) {
          // un gruppo salvato prima della correzione può contenere agevolazioni senza budget (credito d'imposta, garanzia): si tolgono
          const list = await api.bandi().catch(() => [])
          const none = new Set(list.filter((b) => b.budget === false).map((b) => b.bando_id))
          const budgets = bs.value.budgets.filter((b) => !none.has(b.bando_id))
          if (budgets.length) setBudgetSet({ ...bs.value, budgets, active: budgets.some((b) => b.fund_id === bs.value.active) ? bs.value.active : budgets[0].fund_id })
        }
      } catch { /* nessun gruppo di budget salvato */ }
    } catch { /* nessun salvataggio: si parte da zero */ } finally { budgetLoaded.current = true }
  }
  const chooseClient = async (id) => {
    if (id === workspace.id()) return
    workspace.set(id); workspace.remember(user, id)
    setClientId(id); setVisited(new Set([tab])); setApplyId(null); resetBudget()
    if (id) await restoreBudget(); else budgetLoaded.current = true
  }
  // ricarica l'elenco dei lavori; `prefer` = lavoro da attivare (undefined = resta quello attuale)
  const refreshClients = useCallback(async (prefer) => {
    const list = await api.clients()
    setClients(list)
    const wanted = prefer !== undefined ? prefer : (workspace.id() || workspace.remembered(user))
    const target = list.some((c) => c.id === wanted) ? wanted : (list[0]?.id ?? null)
    await chooseClient(target)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [user])
  useEffect(() => { if (user) refreshClients().catch((e) => setError(e.message)) }, [user])      // eslint-disable-line react-hooks/exhaustive-deps
  // il budget del lavoro attivo si salva da solo: cambiando pagina o chiudendo la scheda non si perde nulla
  useEffect(() => {
    if (!clientId || !budgetLoaded.current || (!request.grant_rules && !request.cost_items.length)) return undefined
    const t = setTimeout(() => {
      let value = { request, bandoId: bando?.bando_id || null, validation }
      if (JSON.stringify(value).length > 1_800_000) value = { ...value, validation: null }
      api.saveClientState('budget', value).catch(() => {})
    }, 1200)
    return () => clearTimeout(t)
  }, [clientId, request, validation, bando])

  // il gruppo di budget dell'allocazione si salva da solo, con le voci del budget aperto aggiornate
  useEffect(() => {
    if (!clientId || !budgetLoaded.current || !budgetSet) return undefined
    const t = setTimeout(() => {
      const value = { ...budgetSet, budgets: budgetSet.budgets.map((b) => (b.fund_id === budgetSet.active ? { ...b, cost_items: request.cost_items } : b)) }
      api.saveClientState('budget-set', value).catch(() => {})
    }, 1200)
    return () => clearTimeout(t)
  }, [clientId, budgetSet, request.cost_items])

  // Una voce senza importo, o una persona senza retribuzione, tempo, durata (e livello, se c'è il contratto), non si può controllare: resta nell'elenco, segnalata,
  // e non blocca il resto. Il programma non completa da sé nessuno di questi dati.
  const isIncomplete = (it) => (it.category === 'PERSONNEL'
    ? !(Number(it.ral_eur) > 0 && Number(it.fte_allocation) > 0 && Number(it.duration_months) > 0) || (!!it.ccnl_code && !it.employee_level)
    : !(Number(it.amount_eur) > 0))
  const readyOf = (req) => ({ ...req, cost_items: req.cost_items.filter((it) => !isIncomplete(it)) })
  const friendly = (msg, items) => String(msg)
    .replace(/cost_items\.(\d+): (Value error, )?/g, (_, n) => { const it = items[Number(n)]; return it ? `Voce «${it.description || it.item_id}»: ` : `Voce ${Number(n) + 1}: ` })
    .replace('per una persona serve la RAL, la retribuzione annua lorda', 'serve la RAL (retribuzione annua lorda) della persona: aprila in «Modifica voce»')

  // Ogni validazione è una chiamata al server; le risposte fuori ordine vengono scartate.
  const validate = useCallback(async (req) => {
    const ready = readyOf(req)
    if (!req.grant_rules || !ready.cost_items.length) { if (req.cost_items.length) setValidation(null); return null }
    const mine = ++seq.current
    setLoading(true); setError(null)
    try {
      const res = await api.validateBudget(ready)
      if (mine === seq.current) setValidation(res)
      return res
    } catch (e) {
      if (mine === seq.current) { setError(friendly(e.message, ready.cost_items)); setValidation(null) }       // un risultato vecchio accanto a voci cambiate sarebbe fuorviante
      return null
    } finally {
      if (mine === seq.current) setLoading(false)
    }
  }, [])

  const selectBando = async (id) => {
    setBusy(true); setError(null)
    try {
      const detail = await api.bandoDetail(id)
      if (!detail.grant_rules) throw new Error('Questo bando non ha ancora regole pubblicate')
      await api.bandoSelect(id) // registra la scelta nella timeline
      setBando(detail)
      setRequest((r) => ({ ...r, grant_rules: detail.grant_rules }))
      setValidation(null); setAttestation(null); setImportInfo(null)
      requestRef.current = { ...requestRef.current, grant_rules: detail.grant_rules }
      setTab('canvas')
      return detail
    } catch (e) { setError(e.message); throw e } finally { setBusy(false) }
  }

  const importFile = async (file) => {
    setBusy(true); setError(null)
    try {
      const res = await api.importItems({ filename: file.name, content_base64: await fileToBase64(file) })
      setImportInfo(res)
      if (res.items.length) {
        const next = { ...request, cost_items: res.items }
        setRequest(next); setAttestation(null)
        await validate(next)
      }
    } catch (e) { setError(e.message) } finally { setBusy(false) }
  }

  // Modifiche alle voci: se il budget era già stato validato si ricalcola sul server dopo una breve pausa.
  const changeItems = (items) => {
    const next = { ...request, cost_items: items }
    setRequest(next); setAttestation(null)
    if (validation) {
      clearTimeout(debounce.current)
      debounce.current = setTimeout(() => validate(next), 700)
    }
  }
  // voce di personale precompilata da una busta paga: solo campi sicuri o confermati; RAL dichiarata, FTE e durata li scrive l'utente
  const addPayslipItem = (res) => {
    const it = res.cost_item
    const item = { item_id: `P-DOC${res.document_id}`, ...it }
    changeItems([...request.cost_items.filter((x) => x.item_id !== item.item_id), item])
    setTab('canvas'); scrollTop()
  }
  // tutte le voci lette da una bozza di candidatura già scritta (solo quelle confermate o già sicure)
  const addDraftItems = (res) => {
    const existing = new Set(request.cost_items.map((x) => x.item_id))
    changeItems([...request.cost_items, ...res.cost_items.filter((it) => !existing.has(it.item_id))])
    const pers = res.needs_personnel || []
    setNotice(pers.length ? [`Nella bozza ci sono ${pers.length} ${pers.length === 1 ? 'voce' : 'voci'} di personale (${pers.map((p) => `${p.description}: ${p.amount_eur.toLocaleString('it-IT', { useGrouping: 'always' })} €`).join('; ')}) non importata: il controllo vuole persona per persona livello, CCNL, RAL e quota di tempo. Aggiungila dalle buste paga nel Profilo o con «Aggiungi voce».`] : null)
    setTab('canvas'); scrollTop()
  }
  // bozza di budget dal profilo azienda: le voci TPL-* della bozza precedente vengono sostituite, il resto del budget resta
  const applyTemplate = (res) => {
    changeItems([...request.cost_items.filter((x) => !String(x.item_id).startsWith('TPL-')), ...res.cost_items])
    setNotice(res.needs_personnel ? [res.needs_personnel.message] : null)
  }
  // cosa può fare l'assistente nell'app: le stesse azioni dell'utente (cambiare pagina, scegliere il bando, mettere voci nel budget, controllarlo)
  bridge.current = {
    go: (t) => nav.go(t),
    isOwner: () => !!user?.is_owner,
    bandi: () => bandi,
    currentBando: () => bando?.bando_id || null,
    selectBando: (id) => selectBando(id),
    applyTemplate: async (res) => {
      const next = { ...requestRef.current, cost_items: [...requestRef.current.cost_items.filter((x) => !String(x.item_id).startsWith('TPL-')), ...res.cost_items] }
      requestRef.current = next; setRequest(next); setAttestation(null); setNotice(res.needs_personnel ? [res.needs_personnel.message] : null)
    },
    addItems: async (items) => {
      const ids = new Set(items.map((i) => i.item_id))
      const next = { ...requestRef.current, cost_items: [...requestRef.current.cost_items.filter((x) => !ids.has(x.item_id)), ...items] }
      requestRef.current = next; setRequest(next); setAttestation(null); setNotice(null)
    },
    validate: () => validate(requestRef.current),
  }

  // I budget ricavati dall'allocazione: ognuno è il budget di un bando, con le sue voci; si aprono uno alla volta nella pagina Budget.
  const loadSetBudget = async (set, b) => {
    const detail = await api.bandoDetail(b.bando_id)
    if (!detail.grant_rules) throw new Error('Questo bando non ha ancora regole pubblicate')
    setBando(detail)
    const next = { ...EMPTY_REQUEST, project_id: `PRJ-${set.fiscal_year}-${b.fund_id}`.slice(0, 64), grant_rules: detail.grant_rules, cost_items: b.cost_items }
    requestRef.current = next; setRequest(next); setValidation(null); setAttestation(null); setImportInfo(null); setNotice(null)
    validate(next)
  }
  const openBudgetSet = async (set, fundId) => {
    const first = set.budgets.find((b) => b.fund_id === fundId) || set.budgets[0]
    if (!first?.bando_id) { setError('Questo budget non è legato a un bando: non si può aprire'); return }
    setBusy(true); setError(null)
    try {
      const s = { ...set, active: first.fund_id }
      await loadSetBudget(s, first)
      setBudgetSet(s); setTab('canvas'); scrollTop()
    } catch (e) { setError(e.message) } finally { setBusy(false) }
  }
  const switchBudget = async (fundId) => {
    if (!budgetSet || fundId === budgetSet.active) return
    const saved = { ...budgetSet, active: fundId, budgets: budgetSet.budgets.map((b) => (b.fund_id === budgetSet.active ? { ...b, cost_items: requestRef.current.cost_items } : b)) }
    setBusy(true); setError(null)
    try { await loadSetBudget(saved, saved.budgets.find((b) => b.fund_id === fundId)); setBudgetSet(saved) } catch (e) { setError(e.message) } finally { setBusy(false) }
  }
  const closeBudgetSet = () => { setBudgetSet(null); api.saveClientState('budget-set', null).catch(() => {}) }
  // Dal bando al budget in un passo. Se il bando non è ancora studiato lo si studia QUI (senza cambiare pagina); si apre il Budget solo se il budget si può davvero fare
  // e controllare. Un'agevolazione senza budget (credito d'imposta automatico, garanzia) o un bando i cui documenti non scrivono regole non portano al Budget:
  // chi ha chiamato riceve il motivo e lo mostra dove l'utente ha cliccato.
  const budgetFrom = async (bandoId) => {
    let d = await api.bandoDetail(bandoId)
    if (d.access?.budget === false) return { ok: false, study: d.study }
    if (!d.study?.budget_ready && !d.study?.studied) {
      const r = await api.researchRun({ bando_id: bandoId })
      await loadBandi()
      d = { ...r.detail, study: r.study }
    }
    if (!d.study?.budget_ready) return { ok: false, study: d.study }
    await selectBando(bandoId); setTemplateOpen(true); nav.go('canvas'); scrollTop()
    return { ok: true, study: d.study }
  }
  // Nuovo cliente: prima chi è e come si chiama, poi le sue domande, una per schermata.
  const startClient = () => { setWizard({ mode: 'new' }); nav.go('cliente') }
  const askClient = useCallback((only) => { setWizard({ mode: 'ask', only: typeof only === 'string' ? only : null, n: Date.now() }); nav.go('cliente') }, [])          // eslint-disable-line react-hooks/exhaustive-deps
  const clientCreated = async (c, fresh) => {
    await refreshClients(c.id)
    await api.saveProfile({ company_status: fresh ? 'DA_COSTITUIRE' : 'COSTITUITA' })
    await refreshClients(c.id)
    if (fresh) nav.go('nuova'); else askClient()
  }
  const leaveClient = async (to) => { await refreshClients(clientId); setWizard(null); setProfileVersion((x) => x + 1); nav.go(to) }
  const openApplication = (id) => { setApplyId(id); nav.go('candidatura') }
  const budgetForApplication = async (id) => {
    if (bando?.bando_id === id && request.cost_items.length) { nav.go('canvas'); return }          // il budget c'è già: si apre, non si rifà
    try {
      const r = await budgetFrom(id)
      if (!r.ok) window.alert(r.study?.verdict || 'Il budget di questo bando non si può ancora preparare.')
    } catch (e) { window.alert(e.message) }
  }
  // Dal budget alla candidatura in un passo: prima si controlla e si salva, così il progetto parte dalle cifre di adesso e non da quelle di un secondo fa.
  const writeProject = async () => {
    const req = requestRef.current
    if (!req.grant_rules) throw new Error('Le regole di questo bando non sono caricate: scegli di nuovo il bando nel campo «Bando».')
    if (!readyOf(req).cost_items.length) throw new Error('Nessuna voce è completa: scrivi almeno un importo, o i dati di una persona.')
    const res = await validate(req)
    if (!res) return                                              // il motivo è già scritto nella pagina
    await api.saveClientState('budget', { request: req, bandoId: bando?.bando_id || null, validation: res })
    if (!(res.total_approved_eur > 0)) {                           // con zero spese ammesse non c'è una domanda da scrivere: si resta qui e si dice perché
      const why = [...new Set(res.items.map((i) => i.rejection_reason).filter(Boolean))].slice(0, 3).join(' ')
      throw new Error(`Nessuna spesa passa i controlli di questo bando, quindi il progetto non si scrive. ${why}`)
    }
    openApplication(bando.bando_id)
  }
  const changeProject = (project_id) => { setRequest((r) => ({ ...r, project_id })); setAttestation(null) }

  const exportAs = async (kind) => {
    try {
      const blob = await (kind === 'pdf' ? api.exportPdf(readyOf(request)) : api.exportXlsx(readyOf(request)))
      download(blob, `${validation?.cep_id || 'budget'}.${kind}`)
    } catch (e) { setError(e.message) }
  }

  const openReplay = (response) => { setReplay(response); setLabFrom('hq'); nav.go('lab') }
  // Ogni pagina ricorda a che punto eri: con {restore: true} (i «Torna a…») ci si ritrova lì, altrimenti si parte dall'inizio.
  const tabRef = useRef(tab); tabRef.current = tab
  const scrollMemo = useRef({})
  const sameEntry = useRef(false)                        // il prossimo cambio di pagina non aggiunge un passo alla cronologia
  const nav = useMemo(() => ({ go: (t, anchor, opts) => {
    scrollMemo.current[tabRef.current] = { w: window.scrollY, a: document.getElementById('app-scroll')?.scrollTop || 0 }
    if (opts?.replace && t !== tabRef.current) sameEntry.current = true
    setGuideAnchor(anchor || null); setTab(t)
    const was = opts?.restore ? scrollMemo.current[t] : null
    if (was) restoreScroll(was); else scrollTop()
  } }), [])
  // Ogni cambio di pagina lascia un passo nella cronologia: così «indietro» (anche quello del telefono) torna alla pagina prima, non fuori da QUANTO.
  // I passaggi decisi dall'app (l'ingresso, il percorso di chi deve aprire) prendono invece il posto della pagina in cui si era.
  const lastTab = useRef(null)
  useEffect(() => {
    const url = addressFor(window.location, tab, !!user)
    const here = window.location.pathname + window.location.search
    const stay = sameEntry.current || lastTab.current === null || lastTab.current === tab
    sameEntry.current = false; lastTab.current = tab
    if (url === here) return
    if (stay) window.history.replaceState(null, '', url + window.location.hash); else window.history.pushState(null, '', url)
  }, [tab, user?.id])          // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => {
    const back = () => { const t = tabFrom(window.location.search) || 'bandi'; if (t !== tabRef.current) nav.go(t, null, { restore: true, replace: true }) }
    window.addEventListener('popstate', back)
    return () => window.removeEventListener('popstate', back)
  }, [nav])

  const banner = registry?.offline ? { dot: 'bg-ink/30', text: 'Il server non risponde', tone: 'text-ink-2' }
    : !registry ? { dot: 'bg-ink/30', text: 'Mi collego al registro…', tone: 'text-ink-2' }
      : !registry.intact ? { dot: 'bg-red-500', text: `Attenzione: il registro delle certificazioni è stato alterato (voce ${registry.broken_at_seq})`, tone: 'text-red-700' }
        : registry.is_dev_key ? { dot: 'bg-amber-500', text: `Registro attivo (${registry.entries} ${registry.entries === 1 ? 'registrazione' : 'registrazioni'}) · chiave di prova: le certificazioni non valgono come prova`, tone: 'text-amber-700' }
          : { dot: 'bg-emerald-500', text: `Registro integro · ${registry.entries} ${registry.entries === 1 ? 'registrazione' : 'registrazioni'}`, tone: 'text-ink-2' }

  const activeClient = (clients || []).find((c) => c.id === clientId) || null
  const gate = clients !== null && clients.length === 0
  const fresh = !!activeClient?.new_business && activeClient.last_year == null
  const navValue = useMemo(() => ({ ...nav, fresh }), [nav, fresh])           // chi deve ancora aprire vede i suoi tre passi anche nella barra in cima
  const head = (fresh && FRESH_HEADS[tab]) || HEADS[tab]
  useEffect(() => { if (fresh && ['agevolazioni', 'allocation', 'pattern'].includes(tabRef.current)) nav.go('nuova', null, { replace: true }) }, [fresh, clientId])          // eslint-disable-line react-hooks/exhaustive-deps
  // uno studio senza clienti parte subito dalle domande, non dall'archivio dei bandi
  useEffect(() => { if (gate && tabRef.current === 'bandi') startClient() }, [gate])          // eslint-disable-line react-hooks/exhaustive-deps
  // chi ha già clienti entra nel lavoro del cliente attivo (passo 1), non nell'archivio dei bandi: una volta sola, all'ingresso
  const landed = useRef(!!startTab)
  // le pagine di presentazione non servono a chi è già entrato, il Quartier Generale solo al titolare: un indirizzo salvato o un «indietro» non deve mostrare una pagina vuota
  useEffect(() => { if (user && (!canOpen(tab) || (tab === 'hq' && !user.is_owner))) nav.go('agevolazioni', null, { replace: true }) }, [tab, user?.id])          // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => {
    if (landed.current || !activeClient) return
    landed.current = true
    if (tabRef.current === 'bandi') nav.go(fresh ? 'nuova' : 'agevolazioni', null, { replace: true })
  }, [activeClient])          // eslint-disable-line react-hooks/exhaustive-deps
  const labData = replay || validation
  const isOwner = !!user?.is_owner

  if (tab === 'supply') return <SupplyPage onHome={() => nav.go('bandi')} />
  if (!user && tab === 'visione') return <Vision onGoHome={() => nav.go('bandi')} onStart={() => { window.location.hash = 'richiedi'; nav.go('bandi') }} onSupply={() => nav.go('supply')} />
  if (!user && String(tab).startsWith('agente-')) return <AgentPage id={tab.slice(7)} onHome={() => nav.go('bandi')} onAgent={(id) => nav.go(`agente-${id}`)} onStart={() => { window.location.hash = 'richiedi'; nav.go('bandi') }} />
  if (!user && tab !== 'auditor') return <Landing onLogin={setUser} onAuditor={() => setTab('auditor')} onVision={() => nav.go('visione')} onSupply={() => nav.go('supply')} onAgent={(id) => nav.go(`agente-${id}`)} />

  return (
    <NavContext.Provider value={navValue}>
    <TokensModal />
    <div className="min-h-screen text-ink md:flex">
      {!assistant.open && <Sidebar user={user} isOwner={isOwner} tab={tab === 'lab' ? 'canvas' : tab} clients={clients} clientId={clientId} onClient={(id) => { chooseClient(id); setMenuOpen(false) }}
        onNewClient={() => { startClient(); setMenuOpen(false) }}
        onGo={(id) => { nav.go(id); setMenuOpen(false) }} onLogout={logout} open={menuOpen} onClose={() => setMenuOpen(false)}
        groups={[fresh ? { title: 'Nuova impresa', items: FRESH_TABS } : { title: 'Il percorso', items: TABS.filter(([id]) => ['agevolazioni', 'allocation', 'canvas', 'pattern', 'candidatura'].includes(id) || (id === 'nuova' && activeClient?.new_business)) },
          { title: 'Archivio e controllo', items: TABS.filter(([id]) => ['bandi', 'auditor'].includes(id)) }]}
        footer={TABS.filter(([id]) => ['guida', 'profilo'].includes(id))} onAssistant={assistant.openMenu} />}
      <div className="flex-1 min-w-0">
      <MobileBar onOpen={() => setMenuOpen(true)} onAssistant={assistant.open ? null : assistant.openMenu} />
      <main className={`px-5 md:px-12 pt-10 pb-24 mx-auto space-y-6 ${tab === 'hq' ? 'max-w-[1440px]' : 'max-w-5xl'}`}>
        {head && <PageHead icon={TABS.find(([id]) => id === tab)[2]} title={head[0]} sub={head[1]}>
          <div className="flex flex-wrap items-center gap-2 text-xs">
            {(registry?.offline || (registry && !registry.intact)) && <span className="chip"><span className={`h-1.5 w-1.5 rounded-full ${banner.dot}`} /><span className={banner.tone}>{banner.text}</span></span>}
          </div>
        </PageHead>}

        {tab === 'cliente' && (wizard?.mode === 'ask' && clientId
          ? <ExistingClient key={`${clientId}-${wizard.n}`} name={activeClient?.name} only={wizard.only} onBack={() => leaveClient('profilo')} onDone={() => leaveClient('profilo')} onFind={(noBalance) => leaveClient(noBalance ? 'nuova' : 'agevolazioni')} />
          : <NewClient onCreated={clientCreated} onBack={clients?.length ? () => nav.go('profilo') : null} />)}
        <Keep id="nuova" tab={tab} visited={visited}>{clientId ? <NewBusiness key={clientId} client={activeClient} onBudget={budgetFrom} onApply={openApplication} onSearched={() => refreshClients(clientId)} /> : gate ? <NeedClient onGo={startClient} /> : null}</Keep>
        {tab === 'candidatura' && (clientId ? <Application key={clientId} bandi={bandi} bandoId={applyId || bando?.bando_id || null} onBando={setApplyId} onBudget={budgetForApplication} /> : gate ? <NeedClient onGo={startClient} /> : null)}
        <Keep id="agevolazioni" tab={tab} visited={visited}>{clientId ? <Agevolazioni key={clientId} clientId={clientId} onBudgetFrom={budgetFrom} /> : gate ? <NeedClient onGo={startClient} /> : null}</Keep>
        {(clients !== null || error) && <Keep id="bandi" tab={tab} visited={visited}><BandiLibrary bandi={bandi} selectedId={bando?.bando_id} onSelect={selectBando} onReload={loadBandi} /></Keep>}
        <Keep id="canvas" tab={tab} visited={visited}>
          <BudgetCanvas key={clientId || 'x'} bandi={bandi} bando={bando} request={request} fields={fields} validation={validation} loading={loading} error={error} busy={busy} importInfo={importInfo} criteriaTitles={criteriaTitles}
            onSelectBando={(id) => selectBando(id).catch(() => {})} onProjectId={changeProject} onItemsChange={changeItems} onImport={importFile}
            onValidate={() => validate(request)} onRegister={() => setModalOpen(true)} onExport={exportAs} onApply={bando ? () => openApplication(bando.bando_id) : null}
            onOpenLab={() => { setReplay(null); setLabFrom('canvas'); nav.go('lab') }} onDismissImport={() => setImportInfo(null)} onGoBandi={() => nav.go(fresh ? 'nuova' : 'bandi')}
            onUsePayslip={addPayslipItem} onUseBalance={() => nav.go('allocation')} onUseDraft={addDraftItems}
            onUseTemplate={applyTemplate} onWrite={writeProject} active={tab === 'canvas'} onGoProfile={(t) => { nav.go('profilo'); if (t) profileGo(t) }} templateOpen={templateOpen} budgetSet={budgetSet} onSwitchBudget={switchBudget} onCloseBudgetSet={closeBudgetSet}
            incompleteItems={request.cost_items.filter(isIncomplete)} notice={notice} onDismissNotice={() => setNotice(null)} />
        </Keep>
        {tab === 'lab' && (
          <div className="space-y-4">
            <button onClick={() => nav.go(labFrom, undefined, { restore: true })} className="btn"><ArrowLeft className="w-3.5 h-3.5" />{labFrom === 'hq' ? 'Torna al Quartier Generale' : 'Torna al Budget'}</button>
            {replay && <div className="p-3 rounded-lg border border-brand/30 bg-brand/5 text-ink text-xs flex flex-wrap items-center justify-between gap-3">
              <span>Stai rivedendo un’esecuzione salvata ({replay.project_id} · {replay.bando_id}).</span>
              <button onClick={() => setReplay(null)} className="font-semibold text-brand-ink underline">Torna al controllo corrente</button></div>}
            <AlgorithmLab validation={labData} title={labData?.project_id} criteriaTitles={criteriaTitles} />
          </div>
        )}
        <Keep id="allocation" tab={tab} visited={visited}>{clientId ? <AllocationView key={clientId} onGoProfile={(t) => { nav.go('profilo'); if (t) profileGo(t) }} onBudgetFrom={budgetFrom} onOpenBudgets={openBudgetSet} /> : gate ? <NeedClient onGo={startClient} /> : null}</Keep>
        <Keep id="pattern" tab={tab} visited={visited}>{clientId ? <Confronto key={clientId} validation={validation} client={activeClient} bando={bando} /> : gate ? <NeedClient onGo={startClient} /> : null}</Keep>
        {tab === 'auditor' && (
          <AuditorPortal request={request} defaultProject={params.get('project') || validation?.project_id || request.project_id}
            defaultRoot={params.get('root') || validation?.merkle_root} />
        )}
        {tab === 'guida' && <Guida anchor={guideAnchor} />}
        <Keep id="profilo" tab={tab} visited={visited}>
          <Profile user={user} isOwner={isOwner} clients={clients} clientId={clientId} onSelectClient={chooseClient} onClientsChanged={refreshClients} onNew={startClient} onWizard={askClient} profileVersion={profileVersion} onNewBusiness={() => nav.go('nuova')} onChangePassword={() => setPwOpen(true)} onGoHQ={() => nav.go('hq')} onGoAllocation={() => nav.go('allocation')}
            onUsePayslip={addPayslipItem} onUseBalance={() => nav.go('allocation')} onUseDraft={addDraftItems} />
        </Keep>
        {tab === 'hq' && isOwner && <HQ onReplay={openReplay} user={user} />}
      </main>
      </div>

      {pwOpen && <PasswordModal onClose={() => setPwOpen(false)} />}
      {tutorial && <Tutorial onClose={closeTutorial} onNewClient={startClient} />}
      {validation && (
        <RegistrationModal isOpen={modalOpen} onClose={() => setModalOpen(false)} merkleRoot={validation.merkle_root} projectId={validation.project_id}
          cepId={validation.cep_id} registry={registry} attestation={attestation} onRegistered={(a) => { setAttestation(a); loadRegistry() }} />
      )}
    </div>
    </NavContext.Provider>
  )
}
