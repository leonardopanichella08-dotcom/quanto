import React, { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from 'react'
import { AlertTriangle, ArrowUp, Check, Eye, Loader2, Minus, Square, X } from 'lucide-react'
import { TASKS, TASK_ORDER } from './tasks'
import TutorialVideo from '../components/TutorialVideo'
import { api } from '../lib/api'
import { leggiNumero, scriviNumero } from '../lib/numero'

/** L'assistente guidato: una chat. Si scrive cosa si vuole fare (o si sceglie un suggerimento) e l'assistente prende in mano i passaggi in cui l'utente dovrebbe
 *  inserire dati o muoversi nell'app: li esegue lui (cambia pagina, salva, calcola) e, quando gli serve un valore, lo chiede nella chat spiegando in parole semplici
 *  cos'è, cosa scrivere, perché serve e dove si trova. Non è un modello linguistico: capisce le richieste con parole chiave e non inventa mai un dato.
 *  Mentre lavora, l'app resta visibile in una scheda ridotta a sinistra e si vede cosa succede. */
class Cancelled extends Error {}
const Ctx = createContext(null)
export const useAssistant = () => useContext(Ctx) || { start: () => {}, openMenu: () => {}, open: false, busy: false }

// I cinque agenti di QUANTO, con le loro mascotte: ognuno prende il lavoro che sa fare.
export const AGENTS = {
  fiuto: { name: 'Fiuto', role: 'Agevolazioni', img: '/landing/mascotte-fiuto.webp', task: 'agevolazioni', line: 'Trovo le agevolazioni che spettano all’azienda' },
  riparto: { name: 'Riparto', role: 'Allocazione', img: '/landing/mascotte-riparto.webp', task: 'allocazione', line: 'Calcolo il potenziale e divido le spese' },
  spunta: { name: 'Spunta', role: 'Budget', img: '/landing/mascotte-spunta.webp', task: 'budget', line: 'Scrivo il budget e lo controllo' },
  duo: { name: 'Duo', role: 'Confronto', img: '/landing/mascotte-duo.webp', task: 'confronto', line: 'Confronto bandi e scenari' },
  orbita: { name: 'Orbita', role: 'Candidatura', img: '/landing/mascotte-orbita.webp', task: 'candidatura', line: 'Scrivo la bozza della candidatura' },
}
const TEAM = { name: 'QUANTO', img: '/landing/mascotte-squadra.webp' }
const TASK_AGENT = { agevolazioni: 'fiuto', profilo: 'fiuto', allocazione: 'riparto', deminimis: 'riparto', budget: 'spunta', confronto: 'duo', candidatura: 'orbita' }
export const agentOf = (task) => AGENTS[TASK_AGENT[task]] || TEAM

const SUGGEST = {
  agevolazioni: 'Trova le agevolazioni dell’azienda',
  allocazione: 'Calcola il potenziale massimo',
  budget: 'Prepara la bozza di budget',
  confronto: 'Confronta i bandi',
  candidatura: 'Prepara la candidatura',
  deminimis: 'Dichiara gli aiuti già ricevuti',
  profilo: 'Completa i dati dell’azienda',
}
// parole chiave (senza accenti) per capire cosa si chiede; vince l'attività con più corrispondenze
const INTENTS = {
  agevolazioni: ['agevolazion', 'assunzion', 'incentiv', 'credito d', 'crediti d', 'bonus', 'fiuto'],
  allocazione: ['potenziale', 'allocazion', 'massimo', 'bandi adatti', 'quanto copr', 'quanto valgono', 'piano', 'stima', 'quali bandi', 'calcola', 'riparto'],
  budget: ['budget', 'bozza', 'persone', 'personale', 'spese del progetto', 'controlla', 'spunta'],
  confronto: ['confront', 'scenari', 'paragon', 'meglio tra', 'duo'],
  candidatura: ['candidatura', 'domanda', 'formulario', 'testi', 'scrivi', 'bozza dei testi', 'orbita'],
  deminimis: ['de minimis', 'minimis', 'aiuti', 'contributi ricevuti', 'plafond', 'tetto'],
  profilo: ['profilo', 'visura', 'bilancio', 'azienda', 'mancano', 'partita iva', 'ateco', 'completa'],
}
// «apri …», «vai a …», «portami …»: si va alla pagina e la chat si chiude
const PAGES = [
  ['quartier generale', 'hq', 'Quartier Generale'], ['agevolazion', 'agevolazioni', 'Agevolazioni'], ['allocazion', 'allocation', 'Allocazione'],
  ['budget', 'canvas', 'Budget'], ['confront', 'pattern', 'Confronto'], ['bandi', 'bandi', 'Bandi'], ['verifica', 'auditor', 'Verifica'],
  ['candidatur', 'candidatura', 'Candidatura'], ['guida', 'guida', 'Guida'], ['profilo', 'profilo', 'Profilo'],
]
const plain = (s) => String(s || '').normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase()
function interpret(text) {
  const t = plain(text)
  if (/\b(annulla|interrompi|stop|basta|ferma)\b/.test(t)) return { stop: true }
  if (/^(apri|vai|portami|mostrami|mostra|torna)\b/.test(t)) {
    const page = PAGES.find(([w]) => t.includes(w))
    if (page) return { page: page[1], label: page[2] }
  }
  let best = null
  let bestScore = 0
  for (const [id, words] of Object.entries(INTENTS)) {
    const score = words.reduce((n, w) => n + (t.includes(w) ? 1 : 0), 0)
    if (score > bestScore) { best = id; bestScore = score }
  }
  return best ? { task: best } : { task: null }
}

let uid = 0
const mid = () => `m${(uid += 1)}`
const GREETING = 'Ciao! Dimmi cosa ti serve: lo faccio io e ti chiedo solo i dati che mancano.'

export function AssistantProvider({ bridge, enabled, children }) {
  const [chat, setChat] = useState(null)               // null = chiuso; altrimenti l'elenco dei messaggi
  const token = useRef(0)
  const waiting = useRef(null)

  const addMsg = useCallback((m) => setChat((c) => (c ? [...c, { id: mid(), ...m }] : c)), [])
  const updRun = useCallback((my, fn) => setChat((c) => (c ? c.map((m) => (m.type === 'run' && m.token === my ? fn(m) : m)) : c)), [])

  const makeApi = (my) => {
    const alive = () => { if (my !== token.current) throw new Cancelled() }
    const patch = (id, p) => updRun(my, (r) => ({ ...r, steps: r.steps.map((s) => (s.id === id ? { ...s, ...p } : s)) }))
    return {
      bridge: () => bridge.current,
      begin: (id, detail = null) => { alive(); patch(id, { status: 'doing', detail }); updRun(my, (r) => ({ ...r, busy: true, prompt: null })) },
      done: (id, detail = null) => { alive(); patch(id, { status: 'done', detail }) },
      skip: (id, detail = null) => { alive(); patch(id, { status: 'skipped', detail }) },
      fail: (id, detail = null) => { alive(); patch(id, { status: 'failed', detail }) },
      pause: (ms = 700) => new Promise((res) => setTimeout(res, ms)).then(alive),
      ask: (id, prompt) => new Promise((resolve) => {
        alive()
        patch(id, { status: 'asking' })
        updRun(my, (r) => ({ ...r, busy: false, prompt: { ...prompt, stepId: id, nonce: Math.random() } }))
        waiting.current = { my, resolve, prompt }
      }),
      /** aspetta un evento dell'app (es. il risultato dell'Allocazione); null se non arriva entro il tempo */
      waitFor: (name, ms = 90000) => new Promise((resolve) => {
        let done = false
        const end = (v) => { if (done) return; done = true; window.removeEventListener(name, on); clearTimeout(t); resolve(v) }
        const on = (e) => end(e.detail ?? true)
        const t = setTimeout(() => end(null), ms)
        window.addEventListener(name, on)
      }).then((v) => { alive(); return v }),
      finish: (summary) => { alive(); updRun(my, (r) => ({ ...r, finished: true, busy: false, prompt: null, summary })) },
    }
  }

  const open = !!chat && enabled
  const start = useCallback((taskId, params = {}) => {
    const t = TASKS[taskId]
    if (!t) return
    const my = ++token.current
    waiting.current = null
    const run = { id: mid(), type: 'run', token: my, task: taskId, title: t.title, steps: t.steps.map((s) => ({ ...s, status: 'todo' })), prompt: null, answers: [], busy: true, finished: false, summary: null, error: null, params }
    setChat((c) => [...(c || [{ id: mid(), role: 'assistant', type: 'text', text: GREETING }]),
      { id: mid(), role: 'user', type: 'text', text: params.userText || SUGGEST[taskId] || t.title },
      { id: mid(), role: 'assistant', type: 'text', agentTask: taskId, text: `Va bene: ${t.title.charAt(0).toLowerCase()}${t.title.slice(1)}. Ecco i passaggi.` }, run])
    const a = makeApi(my)
    Promise.resolve().then(() => t.run(a, params)).catch((e) => {
      if (e instanceof Cancelled) return
      updRun(my, (r) => ({ ...r, error: e?.message || String(e), busy: false, prompt: null }))
    })
  }, [])                                                   // eslint-disable-line react-hooks/exhaustive-deps

  const cancelRun = useCallback(() => {                    // ferma l'attività ma lascia aperta la chat: riprende l'utente
    token.current += 1
    waiting.current = null
    setChat((c) => (c ? c.map((m) => (m.type === 'run' && !m.finished ? { ...m, busy: false, prompt: null, cancelled: true, steps: m.steps.map((x) => (x.status === 'doing' || x.status === 'asking' ? { ...x, status: 'skipped' } : x)) } : m)).concat([{ id: mid(), role: 'assistant', type: 'text', text: 'Mi fermo qui. Da questo punto riprendi tu: quello che avevo già fatto resta salvato.' }]) : c))
  }, [])
  const close = useCallback(() => { token.current += 1; waiting.current = null; setChat(null) }, [])
  const openMenu = useCallback(() => { token.current += 1; waiting.current = null; setChat([{ id: mid(), role: 'assistant', type: 'text', text: GREETING }]) }, [])

  const submit = (values) => {
    const w = waiting.current
    if (!w) return
    waiting.current = null
    const fields = w.prompt.fields || []
    const said = values == null ? 'Salto questo passaggio' : fields.length === 0 ? 'Sì' : fields.map((f) => {
      const v = values[f.key]
      if (v === undefined) return null
      const shown = f.kind === 'select' ? (f.options.find((o) => o.value === v)?.label ?? v) : f.kind === 'yesno' ? (v ? 'Sì' : 'No') : f.kind === 'money' ? `${Number(v).toLocaleString('it-IT', { useGrouping: 'always' })} €` : f.kind === 'percent' ? `${v}%` : String(v)
      return `${f.label}: ${shown}`
    }).filter(Boolean).join(' · ') || 'Lascio vuoto'
    updRun(w.my, (r) => ({ ...r, prompt: null, busy: true, answers: [...r.answers, said] }))
    w.resolve(values)
  }

  // un messaggio scritto dall'utente: pagina, attività, domanda sui dati (solo titolare) oppure aiuto
  const [peek, setPeek] = useState(false)
  const say = useCallback(async (text) => {
    const t = String(text || '').trim()
    if (!t) return
    const intent = interpret(t)
    const running = (chat || []).some((m) => m.type === 'run' && !m.finished && !m.cancelled && !m.error)
    if (intent.stop) {
      if (running) cancelRun()
      else addMsg({ role: 'assistant', type: 'text', text: 'Non c’è nulla in corso. Dimmi pure cosa vuoi fare.' })
      return
    }
    if (running) {
      addMsg({ role: 'user', type: 'text', text: t })
      addMsg({ role: 'assistant', type: 'text', text: waiting.current ? 'Mi serve il dato qui sopra: compilalo, oppure scrivi «annulla» per fermarmi.' : 'Sto lavorando: appena finisco te lo dico. Scrivi «annulla» per fermarmi.' })
      return
    }
    if (intent.page) {
      if (intent.page === 'hq' && !bridge.current.isOwner?.()) {
        addMsg({ role: 'user', type: 'text', text: t }); addMsg({ role: 'assistant', type: 'text', text: 'Il Quartier Generale è riservato al titolare.' }); return
      }
      addMsg({ role: 'user', type: 'text', text: t })
      addMsg({ role: 'assistant', type: 'text', text: `Ti porto in ${intent.label}.` })
      bridge.current.go?.(intent.page)
      setTimeout(() => setPeek(true), 650)
      return
    }
    if (intent.task) { start(intent.task, { userText: t }); return }
    addMsg({ role: 'user', type: 'text', text: t })
    if (bridge.current.isOwner?.()) {                        // il titolare può chiedere ai dati di tutto il portale
      const id = mid()
      setChat((c) => (c ? [...c, { id, role: 'assistant', type: 'text', text: 'Cerco nei dati…', pending: true }] : c))
      try {
        const r = await api.hqAsk(t)
        setChat((c) => (c ? c.map((m) => (m.id === id ? { ...m, pending: false, text: r.answer, data: r.result } : m)) : c))
      } catch (e) {
        setChat((c) => (c ? c.map((m) => (m.id === id ? { ...m, pending: false, text: e.message } : m)) : c))
      }
      return
    }
    addMsg({ role: 'assistant', type: 'text', text: 'Non ho capito cosa vuoi che faccia. Chiedimi di trovare le agevolazioni, calcolare il potenziale, preparare il budget, confrontare i bandi, oppure «apri» una pagina (per esempio «apri bandi»).' })
  }, [chat, start, addMsg, cancelRun, bridge])

  useEffect(() => {
    const on = (e) => { setPeek(false); start(e.detail?.task, e.detail || {}) }
    window.addEventListener('quanto-assistant', on)
    const off = () => close()
    window.addEventListener('quanto-logout', off)
    return () => { window.removeEventListener('quanto-assistant', on); window.removeEventListener('quanto-logout', off) }
  }, [start, close])
  useEffect(() => { if (!enabled) close() }, [enabled, close])
  useEffect(() => { if (!chat) setPeek(false) }, [chat])
  const shown = open && !peek
  useEffect(() => {
    if (!shown) return undefined
    const prev = document.body.style.overflow
    document.body.style.overflow = 'hidden'
    return () => { document.body.style.overflow = prev }
  }, [shown])

  const lastRun = useMemo(() => [...(chat || [])].reverse().find((m) => m.type === 'run') || null, [chat])
  const busy = !!lastRun && lastRun.busy && !lastRun.finished
  const value = useMemo(() => ({ start, stop: close, openMenu: () => { setPeek(false); openMenu() }, open: shown, busy }), [start, close, openMenu, shown, busy])

  // L'app resta montata sotto (non perde nulla); la chat le si appoggia sopra a tutto schermo. «Guarda la pagina» la abbassa per un momento.
  return (
    <Ctx.Provider value={value}>
      <div id="app-scroll" className="contents">{children}</div>
      {open && peek && <Peek agent={busy || lastRun?.prompt ? agentOf(lastRun?.task) : TEAM} busy={busy} lastRun={lastRun} onBack={() => setPeek(false)} />}
      {shown && <Screen chat={chat} lastRun={lastRun} busy={busy} onClose={close} onPeek={() => setPeek(true)} onStop={cancelRun} onSubmit={submit} onSay={say} onSuggest={(id) => start(id, {})} />}
    </Ctx.Provider>
  )
}

// ------------------------------------------------------------------------------------------------ la pagina abbassata: una mascotte riporta alla chat
function Peek({ agent, busy, lastRun, onBack }) {
  return (
    <button className="asst-peek" onClick={onBack}>
      <img src={agent.img} alt="" className={busy ? 'asst-bob' : ''} />
      <span>{busy ? `${agent.name} sta lavorando…` : lastRun?.prompt ? `${agent.name} ti aspetta nella chat` : 'Torna alla chat'}</span>
    </button>
  )
}

// ------------------------------------------------------------------------------------------------ la chat a tutto schermo
function Screen({ chat, lastRun, busy, onClose, onPeek, onStop, onSubmit, onSay, onSuggest }) {
  const [text, setText] = useState('')
  const scroller = useRef(null)
  const input = useRef(null)
  useEffect(() => { scroller.current?.scrollTo({ top: scroller.current.scrollHeight, behavior: 'smooth' }) }, [chat, lastRun?.prompt])
  useEffect(() => { input.current?.focus() }, [])
  const empty = chat.length <= 1 && !lastRun
  const active = lastRun && !lastRun.finished && !lastRun.cancelled && !lastRun.error
  const send = (e) => { e?.preventDefault(); if (!text.trim()) return; onSay(text); setText('') }
  const composer = (
    <form className="asst-input" onSubmit={send}>
      <input ref={input} id="asst-input" value={text} onChange={(e) => setText(e.target.value)} autoComplete="off"
        placeholder={busy ? 'Sto lavorando… scrivi «annulla» per fermarmi' : lastRun?.prompt ? 'Compila il riquadro qui sopra, o scrivi «annulla»' : 'Chiedi qualcosa ai tuoi agenti…'} aria-label="Scrivi all’assistente" />
      {active ? <button type="button" className="asst-send" onClick={onStop} aria-label="Ferma"><Square className="w-3.5 h-3.5" fill="currentColor" /></button>
        : <button type="submit" className="asst-send" disabled={!text.trim()} aria-label="Invia"><ArrowUp className="w-4 h-4" /></button>}
    </form>
  )
  return (
    <div className="asst-screen" role="dialog" aria-label="Assistente QUANTO">
      <header className="asst-top">
        <span className="asst-brand">quanto</span>
        <span className="flex-1" />
        <button className="asst-ghost" onClick={onPeek}><Eye className="w-4 h-4" />Guarda la pagina</button>
        <button className="asst-ghost asst-ghost-icon" onClick={onClose} aria-label="Chiudi l’assistente"><X className="w-4 h-4" /></button>
      </header>

      {empty ? (
        <main className="asst-home">
          <img src={TEAM.img} alt="Fiuto, Riparto, Spunta, Duo e Orbita" className="asst-team" />
          <h1>Cosa facciamo oggi?</h1>
          <p>Cinque agenti lavorano per te. Scrivi cosa ti serve: muovo io il portale e ti chiedo solo i dati che mancano.</p>
          <div className="asst-home-input">{composer}</div>
          <div className="asst-agents">
            {Object.values(AGENTS).map((ag) => (
              <button key={ag.name} className="asst-agent" onClick={() => onSuggest(ag.task)}>
                <img src={ag.img} alt="" /><span><b>{ag.name}</b><small>{ag.line}</small></span>
              </button>
            ))}
          </div>
          <div className="asst-more">
            <button onClick={() => onSuggest('profilo')}>{SUGGEST.profilo}</button><span>·</span>
            <button onClick={() => onSuggest('deminimis')}>{SUGGEST.deminimis}</button><span>·</span>
            <TutorialVideo id="T16" variant="link" />
          </div>
        </main>
      ) : (
        <>
          <div ref={scroller} className="asst-thread">
            <div className="asst-col">
              {chat.map((m) => (m.type === 'run'
                ? <RunCard key={m.id} run={m} onSubmit={onSubmit} onRetry={() => onSuggest(m.task)} onPeek={onPeek} />
                : <Msg key={m.id} m={m} />))}
            </div>
          </div>
          <footer className="asst-foot"><div className="asst-col">{composer}<p className="asst-note">Non invento nessun dato: uso solo ciò che scrivi tu o che è già nel portale.</p></div></footer>
        </>
      )}
    </div>
  )
}

function Msg({ m }) {
  const agent = m.agentTask ? agentOf(m.agentTask) : TEAM
  if (m.role === 'user') return <div className="asst-row asst-row-user"><div className="asst-user">{m.text}</div></div>
  return (
    <div className="asst-row">
      <img src={agent.img} alt="" className={`asst-face ${agent === TEAM ? 'asst-face-team' : ''} ${m.pending ? 'asst-bob' : ''}`} />
      <div className="asst-say">
        <p>{m.text}</p>
        {m.data?.rows?.length > 0 && (
          <ul className="asst-data">{m.data.rows.slice(0, 8).map((r, i) => <li key={i}>{Object.values(r).map((v) => (v == null ? '—' : String(v))).join(' · ')}</li>)}</ul>
        )}
      </div>
    </div>
  )
}

function Bubble({ role, children }) {
  return role === 'user' ? <div className="asst-row asst-row-user"><div className="asst-user">{children}</div></div> : <div className="asst-row"><div className="asst-say"><p>{children}</p></div></div>
}

const ICON = {
  done: <span className="asst-st asst-st-done"><Check className="w-3 h-3" /></span>,
  doing: <span className="asst-st"><Loader2 className="w-3 h-3 animate-spin" /></span>,
  asking: <span className="asst-st asst-st-ask"><i /></span>,
  skipped: <span className="asst-st asst-st-skip"><Minus className="w-3 h-3" /></span>,
  failed: <span className="asst-st asst-st-fail"><X className="w-3 h-3" /></span>,
  todo: <span className="asst-st asst-st-todo" />,
}

function RunCard({ run, onSubmit, onRetry, onPeek }) {
  const ag = agentOf(run.task)
  const now = run.steps.find((s) => s.status === 'doing' || s.status === 'asking')
  return (
    <div className="space-y-3">
      <div className="asst-agentline">
        <img src={ag.img} alt="" className={run.busy && !run.finished ? 'asst-bob' : ''} />
        <div className="min-w-0">
          <p className="asst-agentname">{ag.name}<span>{ag.role || 'Squadra'}</span></p>
          <p className="asst-agentnow">{run.finished ? 'Ho finito.' : run.cancelled ? 'Mi sono fermato.' : now ? `${now.title}${now.detail ? ` — ${now.detail}` : '…'}` : 'Comincio…'}</p>
        </div>
      </div>
      <div className="asst-steps">
        <p className="asst-steps-title">{run.title}</p>
        <ol className="space-y-2.5">
          {run.steps.map((s) => (
            <li key={s.id} className="flex gap-2.5">
              <span className="mt-0.5 shrink-0">{ICON[s.status]}</span>
              <div className="min-w-0">
                <p className={`text-[13px] leading-snug ${s.status === 'todo' || s.status === 'skipped' ? 'text-ink-2/60' : 'text-ink font-medium'}`}>{s.title}</p>
                {s.detail && <p className="text-[11px] text-ink-2 leading-relaxed mt-0.5">{s.detail}</p>}
              </div>
            </li>
          ))}
        </ol>
      </div>
      {run.answers.map((a, i) => <Bubble key={i} role="user">{a}</Bubble>)}
      {run.prompt && <Prompt key={run.prompt.nonce} prompt={run.prompt} onSubmit={onSubmit} />}
      {run.error && (
        <div className="asst-alert">
          <p className="font-medium inline-flex items-center gap-1.5"><AlertTriangle className="w-3.5 h-3.5" />Mi sono fermato</p>
          <p className="leading-relaxed">{run.error}</p>
          <button className="asst-chip" onClick={onRetry}>Riprova</button>
        </div>
      )}
      {run.finished && (
        <div className="asst-done">
          <p className="text-[13px] font-semibold inline-flex items-center gap-1.5"><Check className="w-4 h-4" />Fatto</p>
          {run.summary && <p className="text-[13px] leading-relaxed whitespace-pre-line">{run.summary}</p>}
          <button className="asst-chip mt-1" onClick={onPeek}>Vedi il risultato nella pagina</button>
        </div>
      )}
    </div>
  )
}

const NUMERIC = new Set(['money', 'number', 'percent'])
const initial = (f) => (f.default !== undefined && f.default !== null ? String(f.default) : '')

function Prompt({ prompt, onSubmit }) {
  const [vals, setVals] = useState(() => Object.fromEntries(prompt.fields.map((f) => [f.key, initial(f)])))
  const [err, setErr] = useState(null)
  const set = (k, v) => { setVals((x) => ({ ...x, [k]: v })); setErr(null) }
  const go = () => {
    const out = {}
    for (const f of prompt.fields) {
      const raw = vals[f.key]
      const empty = raw === '' || raw === undefined
      if (empty) { if (!f.optional) { setErr(`Manca: ${f.label}.`); return } continue }
      if (NUMERIC.has(f.kind)) {
        const n = leggiNumero(raw)
        if (n === null || Number.isNaN(n) || n < (f.min ?? 0)) { setErr(`${f.label}: scrivi un numero${f.min != null ? ` da ${f.min} in su` : ' non negativo'}.`); return }
        if (f.max != null && n > f.max) { setErr(`${f.label}: al massimo ${scriviNumero(f.max)}.`); return }
        out[f.key] = n
      } else if (f.kind === 'yesno') out[f.key] = raw === 'yes'
      else out[f.key] = String(raw).trim()
    }
    const bad = prompt.validate?.(out)
    if (bad) { setErr(bad); return }
    onSubmit(out)
  }
  return (
    <form className="asst-prompt" onSubmit={(e) => { e.preventDefault(); go() }}>
      <div className="space-y-1">
        <p className="text-[13px] font-semibold">{prompt.title}</p>
        {prompt.intro && <p className="text-[12px] text-ink-2 leading-relaxed">{prompt.intro}</p>}
      </div>
      {prompt.fields.map((f) => (
        <div key={f.key} className="space-y-1.5">
          <label className="text-[12px] font-semibold text-ink" htmlFor={`as-${f.key}`}>{f.label}{f.optional ? ' (facoltativo)' : ''}</label>
          {f.what && <p className="text-[11px] text-ink-2 leading-relaxed">{f.what}</p>}
          <div className="flex items-center gap-2">
            {f.kind === 'select' || f.kind === 'yesno' ? (
              <select id={`as-${f.key}`} className="asst-field" value={vals[f.key]} onChange={(e) => set(f.key, e.target.value)}>
                <option value="">— scegli —</option>
                {(f.kind === 'yesno' ? [{ value: 'yes', label: 'Sì' }, { value: 'no', label: 'No' }] : f.options).map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}
              </select>
            ) : (
              <input id={`as-${f.key}`} className="asst-field text-right tabular-nums" type={NUMERIC.has(f.kind) ? 'number' : 'text'} step={f.step || (f.kind === 'money' ? 0.01 : 'any')} inputMode={NUMERIC.has(f.kind) ? 'decimal' : undefined}
                value={vals[f.key]} placeholder={f.placeholder || ''} onChange={(e) => set(f.key, e.target.value)} />
            )}
            {f.kind === 'money' && <span className="text-xs text-ink-2">€</span>}
            {f.kind === 'percent' && <span className="text-xs text-ink-2">%</span>}
            {f.suffix && <span className="text-xs text-ink-2 whitespace-nowrap">{f.suffix}</span>}
            {f.zeroLabel && <button type="button" className="asst-chip whitespace-nowrap" onClick={() => set(f.key, '0')}>{f.zeroLabel}</button>}
          </div>
          {(f.why || f.where || f.example) && (
            <ul className="text-[11px] text-ink-2/80 leading-relaxed space-y-0.5">
              {f.why && <li><span className="font-semibold text-ink-2">Perché serve:</span> {f.why}</li>}
              {f.where && <li><span className="font-semibold text-ink-2">Dove lo trovi:</span> {f.where}</li>}
              {f.example && <li><span className="font-semibold text-ink-2">Esempio:</span> {f.example}</li>}
            </ul>
          )}
        </div>
      ))}
      {err && <p className="text-xs text-red-700">{err}</p>}
      <div className="flex flex-wrap items-center gap-2">
        <button type="submit" className="asst-go">{prompt.submitLabel || 'Conferma e continua'}</button>
        {prompt.skipLabel && <button type="button" className="asst-chip" onClick={() => onSubmit(null)}>{prompt.skipLabel}</button>}
      </div>
    </form>
  )
}
