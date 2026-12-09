import React, { useCallback, useEffect, useState } from 'react'
import { ArrowRight, Briefcase, Building2, CheckCircle2, Download, FolderOpen, HandCoins, KeyRound, ListChecks, Loader2, LogOut, ShieldCheck, Sparkles, Trash2, User, Wand2 } from 'lucide-react'
import { api, download, session } from '../lib/api'
import { fmtTs } from '../lib/format'
import { Fold, SectionTitle } from './ui'
import { flashTo, takeProfileTarget } from '../lib/nav'
import { nextStep } from '../lib/profileSteps'
import DocumentFacts from './DocumentFacts'
import AidsPanel from './AidsPanel'
import TutorialVideo from './TutorialVideo'
import Documents from './Documents'
import CompanyProfile from './CompanyProfile'
import ProfileSetup from './ProfileSetup'
import Guide from './Guide'
import { TokenCard } from './Tokens'
import QuickProfile from './QuickProfile'
import { docWords } from '../lib/words'
import { ClientsPanel } from './Clients'
import { CampaignCard } from './Campaign'

const STATUS_TONE = { OK: 'text-emerald-700', WARN: 'text-amber-700', FAIL: 'text-red-700', DENIED: 'text-red-700', LOCKED: 'text-red-700', CONFLICT: 'text-amber-700', NOT_FOUND: 'text-amber-700' }
const ROLE_LABEL = { MANAGER: 'Manager', USER: 'Utente' }

function Activity() {
  const [list, setList] = useState(null)
  const [error, setError] = useState(null)
  const load = useCallback(() => api.meActivity(30).then(setList).catch((e) => setError(e.message)), [])
  useEffect(() => { load() }, [load])
  return (
    <div className="card p-5 space-y-3">
      <SectionTitle>Le tue operazioni recenti</SectionTitle>
      {error && <p className="text-xs text-red-700">{error}</p>}
      {!list && !error && <p className="text-xs text-mute flex items-center gap-2"><Loader2 className="w-3.5 h-3.5 animate-spin" />Carico…</p>}
      {list && list.length === 0 && <p className="text-xs text-mute">Ancora nessuna operazione registrata su questo account.</p>}
      {list && list.length > 0 && (
        <div className="space-y-1.5 max-h-96 overflow-y-auto">
          {list.map((e) => (
            <div key={e.id} className="flex gap-3 text-xs border-b border-line pb-1.5 last:border-0">
              <span className="font-mono text-[11px] text-mute w-32 shrink-0">{fmtTs(e.ts)}</span>
              <span className={`shrink-0 font-medium w-20 ${STATUS_TONE[e.status] || 'text-ink-2'}`}>{e.status !== 'OK' ? e.status : ''}</span>
              <span className="text-ink-2 leading-snug">{e.summary}</span>
            </div>
          ))}
        </div>
      )}
    </div>
  )
}


const SECTIONS = [['lavori', 'Lavori', Briefcase], ['studio', 'Studio e dati', User], ['sicurezza', 'Sicurezza', ShieldCheck], ['piano', 'Piano e dati', Sparkles]]

function Notice({ tone = 'ok', children }) {
  return <p className={`text-xs ${tone === 'ok' ? 'text-emerald-700' : 'text-red-700'}`} role={tone === 'ok' ? 'status' : 'alert'}>{children}</p>
}

/** I dati dello studio: chi sei, come ti chiami in fattura, come ti raggiungono. L'e-mail è l'accesso e non si cambia da qui. */
function StudioData({ me, onSaved }) {
  const [f, setF] = useState(null)
  const [busy, setBusy] = useState(false)
  const [msg, setMsg] = useState(null)
  useEffect(() => { if (me) setF({ name: me.name || '', studio_name: me.studio_name || '', studio_vat: me.studio_vat || '', phone: me.phone || '', job_title: me.job_title || '', studio_logo: me.studio_logo || '' }) }, [me])
  if (!f) return <p className="text-xs text-mute flex items-center gap-2"><Loader2 className="w-3.5 h-3.5 animate-spin" />Carico…</p>
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value })
  const pickLogo = (e) => {
    const file = e.target.files?.[0]
    e.target.value = ''
    if (!file) return
    if (!['image/png', 'image/jpeg'].includes(file.type) || file.size > 290000) { setMsg({ ok: false, text: 'Il logo deve essere PNG o JPG, fino a 290 KB.' }); return }
    const r = new FileReader()
    r.onload = () => { setF((x) => ({ ...x, studio_logo: r.result })); setMsg(null) }
    r.readAsDataURL(file)
  }
  const save = async (e) => {
    e.preventDefault(); setBusy(true); setMsg(null)
    try { const u = await api.updateMe(f); setMsg({ ok: true, text: 'Dati salvati.' }); onSaved(u) } catch (err) { setMsg({ ok: false, text: err.message }) } finally { setBusy(false) }
  }
  return (
    <form onSubmit={save} className="card p-6 space-y-5 max-w-3xl">
      <div><SectionTitle>Dati dello studio</SectionTitle><p className="text-xs text-mute mt-1">Compaiono nei documenti e nelle esportazioni dello studio.</p></div>
      <div className="grid sm:grid-cols-2 gap-4">
        <label className="space-y-1"><span className="label">Nome e cognome</span><input className="field" value={f.name} onChange={set('name')} maxLength={120} required autoComplete="name" /></label>
        <label className="space-y-1"><span className="label">Ruolo</span><input className="field" value={f.job_title} onChange={set('job_title')} maxLength={80} placeholder="Dottore commercialista, consulente…" /></label>
        <label className="space-y-1 sm:col-span-2"><span className="label">Ragione sociale dello studio</span><input className="field" value={f.studio_name} onChange={set('studio_name')} maxLength={160} autoComplete="organization" /></label>
        <label className="space-y-1"><span className="label">Partita IVA dello studio</span><input className="field" value={f.studio_vat} onChange={set('studio_vat')} inputMode="numeric" placeholder="11 cifre" /></label>
        <label className="space-y-1"><span className="label">Telefono</span><input className="field" value={f.phone} onChange={set('phone')} autoComplete="tel" placeholder="+39 …" /></label>
        <div className="space-y-1 sm:col-span-2"><span className="label">Logo dello studio</span>
          <div className="flex flex-wrap items-center gap-3">
            {f.studio_logo && <img src={f.studio_logo} alt="Logo dello studio" className="h-12 max-w-[10rem] object-contain" />}
            <label className="btn cursor-pointer">{f.studio_logo ? 'Cambia logo' : 'Scegli il logo'}<input type="file" accept="image/png,image/jpeg" className="sr-only" onChange={pickLogo} /></label>
            {f.studio_logo && <button type="button" className="btn" onClick={() => setF({ ...f, studio_logo: '' })}>Togli</button>}
            <span className="text-[11px] text-ink-2">Compare nella pagina che dai al cliente.</span>
          </div></div>
        <label className="space-y-1 sm:col-span-2"><span className="label">E-mail di accesso</span><input className="field bg-field text-mute" value={me.email} readOnly aria-readonly="true" /><span className="text-[11px] text-mute">È il tuo identificativo di accesso: non si modifica da qui.</span></label>
      </div>
      <div className="flex items-center gap-3"><button className="btn-primary" disabled={busy}>{busy && <Loader2 className="w-3.5 h-3.5 animate-spin" />}Salva i dati</button>{msg && <Notice tone={msg.ok ? 'ok' : 'err'}>{msg.text}</Notice>}</div>
    </form>
  )
}

const RULES = [['Almeno 12 caratteri', (p) => p.length >= 12], ['Contiene lettere e numeri', (p) => /[A-Za-z]/.test(p) && /\d/.test(p)]]

function PasswordForm({ email }) {
  const [cur, setCur] = useState('')
  const [next, setNext] = useState('')
  const [again, setAgain] = useState('')
  const [busy, setBusy] = useState(false)
  const [msg, setMsg] = useState(null)
  const ok = RULES.every(([, t]) => t(next)) && next === again && cur && !next.toLowerCase().includes((email || '').split('@')[0].toLowerCase())
  const submit = async (e) => {
    e.preventDefault(); setBusy(true); setMsg(null)
    try {
      await api.changePassword(cur, next)
      setMsg({ ok: true, text: 'Password cambiata. Per sicurezza ora si esce da tutti i dispositivi: rientra con la nuova password.' })
      setTimeout(() => { session.clear(); window.dispatchEvent(new Event('quanto-logout')) }, 2200)
    } catch (err) { setMsg({ ok: false, text: err.message }) } finally { setBusy(false) }
  }
  return (
    <form onSubmit={submit} className="card p-6 space-y-4 max-w-xl">
      <div><SectionTitle icon={KeyRound}>Cambia la password</SectionTitle><p className="text-xs text-mute mt-1">Dopo il cambio tutti i dispositivi collegati vengono scollegati.</p></div>
      <label className="block space-y-1"><span className="label">Password attuale</span><input className="field" type="password" autoComplete="current-password" value={cur} onChange={(e) => setCur(e.target.value)} /></label>
      <label className="block space-y-1"><span className="label">Nuova password</span><input className="field" type="password" autoComplete="new-password" value={next} onChange={(e) => setNext(e.target.value)} /></label>
      <label className="block space-y-1"><span className="label">Ripeti la nuova password</span><input className="field" type="password" autoComplete="new-password" value={again} onChange={(e) => setAgain(e.target.value)} /></label>
      <ul className="text-[11px] space-y-0.5">
        {RULES.map(([t, test]) => <li key={t} className={test(next) ? 'text-emerald-700' : 'text-mute'}>{test(next) ? '✓' : '○'} {t}</li>)}
        <li className={next && next === again ? 'text-emerald-700' : 'text-mute'}>{next && next === again ? '✓' : '○'} Le due password coincidono</li>
        <li className="text-mute">○ Non deve contenere la parte iniziale della tua e-mail</li>
      </ul>
      <div className="flex items-center gap-3"><button className="btn-primary" disabled={busy || !ok}>{busy && <Loader2 className="w-3.5 h-3.5 animate-spin" />}Cambia password</button>{msg && <Notice tone={msg.ok ? 'ok' : 'err'}>{msg.text}</Notice>}</div>
    </form>
  )
}

function Security({ me, logins }) {
  const [busy, setBusy] = useState(false)
  const out = async () => {
    if (!window.confirm('Uscire da tutti i dispositivi, compreso questo? Per rientrare servirà la password.')) return
    setBusy(true)
    try { await api.signOutEverywhere() } finally { session.clear(); window.dispatchEvent(new Event('quanto-logout')) }
  }
  return (
    <div className="space-y-6">
      <PasswordForm email={me.email} />
      <div className="card p-6 space-y-4 max-w-xl">
        <div><SectionTitle icon={LogOut}>Sessioni</SectionTitle><p className="text-xs text-mute mt-1">L’accesso dura 8 ore. Se hai usato un computer non tuo, scollega tutti i dispositivi.</p></div>
        <button className="btn" onClick={out} disabled={busy}>{busy && <Loader2 className="w-3.5 h-3.5 animate-spin" />}Esci da tutti i dispositivi</button>
      </div>
      <div className="card p-6 space-y-3 max-w-xl">
        <SectionTitle>Ultimi accessi</SectionTitle>
        <dl className="grid grid-cols-2 gap-y-1 text-xs"><dt className="text-mute">Account creato</dt><dd className="text-ink-2">{fmtTs(me.created_at)}</dd><dt className="text-mute">Ultimo accesso</dt><dd className="text-ink-2">{me.last_login_at ? fmtTs(me.last_login_at) : '—'}</dd></dl>
        <div className="border-t border-line pt-2 space-y-1">
          {(logins || []).length === 0 && <p className="text-xs text-mute">Nessun accesso registrato.</p>}
          {(logins || []).map((l, i) => <div key={i} className="flex gap-3 text-xs"><span className="font-mono text-[11px] text-mute w-32 shrink-0">{fmtTs(l.ts)}</span><span className={l.status === 'OK' ? 'text-ink-2' : 'text-red-700'}>{l.status === 'OK' ? 'Accesso riuscito' : 'Accesso negato'}</span></div>)}
        </div>
      </div>
    </div>
  )
}

function DataAndPlan({ me }) {
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState(null)
  const [del, setDel] = useState({ open: false, password: '', email: '' })
  const exportAll = async () => {
    setBusy(true); setError(null)
    try { download(await api.exportMe(), `quanto-dati-${new Date().toISOString().slice(0, 10)}.json`) } catch (e) { setError(e.message) } finally { setBusy(false) }
  }
  const remove = async (e) => {
    e.preventDefault(); setBusy(true); setError(null)
    try { await api.deleteMe(del.password, del.email); session.clear(); window.dispatchEvent(new Event('quanto-logout')) } catch (err) { setError(err.message) } finally { setBusy(false) }
  }
  return (
    <div className="space-y-6">
      <TokenCard />
      <div className="card p-6 space-y-3 max-w-xl">
        <div><SectionTitle icon={Download}>I tuoi dati</SectionTitle><p className="text-xs text-mute mt-1">Un unico file con i dati dello studio, i lavori con profilo e bilanci, i template di budget e le operazioni recenti. I documenti caricati si scaricano da ogni lavoro.</p></div>
        <button className="btn" onClick={exportAll} disabled={busy}>{busy && <Loader2 className="w-3.5 h-3.5 animate-spin" />}Scarica tutti i dati (JSON)</button>
      </div>
      <Activity />
      {!me.is_owner && (
        <div className="card p-6 space-y-3 max-w-xl border-red-500/30">
          <div><SectionTitle icon={Trash2} className="text-red-700">Elimina l’account</SectionTitle><p className="text-xs text-mute mt-1">Cancella lo studio con tutti i lavori, i documenti, i risultati salvati e i template. Non si può annullare: scarica prima i dati.</p></div>
          {!del.open ? <button className="btn text-red-700" onClick={() => setDel({ ...del, open: true })}>Elimina l’account…</button> : (
            <form onSubmit={remove} className="space-y-3">
              <label className="block space-y-1"><span className="label">Password</span><input className="field" type="password" autoComplete="current-password" value={del.password} onChange={(e) => setDel({ ...del, password: e.target.value })} /></label>
              <label className="block space-y-1"><span className="label">Riscrivi la tua e-mail ({me.email})</span><input className="field" value={del.email} onChange={(e) => setDel({ ...del, email: e.target.value })} autoComplete="off" /></label>
              <div className="flex gap-2"><button className="btn-primary !bg-red-700" disabled={busy || !del.password || del.email.trim().toLowerCase() !== me.email}>{busy && <Loader2 className="w-3.5 h-3.5 animate-spin" />}Elimina definitivamente</button><button type="button" className="btn" onClick={() => setDel({ open: false, password: '', email: '' })}>Annulla</button></div>
            </form>
          )}
        </div>
      )}
      {error && <Notice tone="err">{error}</Notice>}
    </div>
  )
}


const OPEN_KEY = (clientId) => `quanto.profile.open.${clientId}`
const readOpen = (clientId) => { try { return JSON.parse(sessionStorage.getItem(OPEN_KEY(clientId)) || '{}') } catch { return {} } }

/** L'area di lavoro del cliente attivo: sezioni che si aprono e si chiudono, ognuna con il riassunto in testa, e un solo «prossimo passo» che porta al punto giusto. */
function ClientWorkspace({ active, version, bump, onNewBusiness, onWizard, onGoAllocation, onUsePayslip, onUseBalance, onUseDraft }) {
  const [ov, setOv] = useState(null)
  const [docs, setDocs] = useState([])
  const [openMap, setOpenMap] = useState(() => readOpen(active.id))
  const [stepReq, setStepReq] = useState(null)
  const [aziendaTarget, setAziendaTarget] = useState(null)
  const [docFocus, setDocFocus] = useState(null)
  const [pending, setPending] = useState(null)
  const [more, setMore] = useState(false)
  useEffect(() => { Promise.all([api.profile(), api.fcDocuments()]).then(([o, d]) => { setOv(o); setDocs(d) }).catch(() => {}) }, [version, active.id])
  useEffect(() => { try { sessionStorage.setItem(OPEN_KEY(active.id), JSON.stringify(openMap)) } catch { /* storage non disponibile */ } }, [openMap, active.id])

  const toReview = docs.reduce((n, d) => n + (d.to_review || 0), 0)
  const pct = ov?.completeness_pct ?? 0
  // per difetto: la guida è aperta finché il profilo non è completo, i documenti solo se c'è qualcosa da fare con loro, il profilo dell'azienda no
  const defaults = { quick: true, setup: false, azienda: false, documenti: toReview > 0 }
  const isOpen = (id) => (id in openMap ? openMap[id] : !!defaults[id])
  const toggle = (id) => setOpenMap((m) => ({ ...m, [id]: !isOpen(id) }))

  const go = useCallback((t) => {
    if (!t) return
    const n = Date.now()
    if (t.to !== 'quick') setMore(true)
    setOpenMap((m) => ({ ...m, [t.to]: true }))
    if (t.to === 'setup') { if (t.step) setStepReq({ id: t.step, n }); setTimeout(() => flashTo('sez-setup'), 120) }
    else if (t.to === 'quick') onWizard(t.field)
    else if (t.to === 'azienda') { setAziendaTarget({ ...t, n }); if (!t.field && !t.fin) setTimeout(() => flashTo('sez-azienda'), 120) }
    else if (t.to === 'documenti') { setDocFocus({ doc: t.doc, n }) }
    else if (t.to === 'letto') flashTo('sez-letto')
    else if (t.to === 'aiuti') flashTo('sez-aiuti')
  }, [onWizard])
  useEffect(() => {                                       // un pulsante di un'altra pagina ha chiesto un punto del Profilo
    const on = () => { const t = takeProfileTarget(); if (t) setPending(t) }
    window.addEventListener('quanto-profile-goto', on)
    on()
    return () => window.removeEventListener('quanto-profile-goto', on)
  }, [])
  useEffect(() => { if (pending) { const t = pending; setPending(null); setTimeout(() => go(t), 200) } }, [pending, go])

  // un solo passo alla volta: finché mancano i dati di base si torna alle domande, una per schermata
  const fresh = active.new_business && !active.last_year
  const basics = ov && (!ov.company_type || !active.region || ov.last_year == null)
  const next = !ov ? null : fresh ? { text: 'Trova i finanziamenti con poche domande. I documenti si caricano dopo l’apertura.', btn: 'Vai ai finanziamenti', short: 'i finanziamenti' }
    : basics ? { text: 'Rispondi alle domande che mancano, una alla volta.', btn: 'Continua', short: 'le domande che mancano' } : nextStep(ov, docs)
  const go2 = (t) => (fresh ? onNewBusiness() : basics ? onWizard() : t ? go(t) : onGoAllocation?.())
  const missingN = ov ? ov.missing.length : 0
  return (
    <div className="space-y-4">
      {next && (
        <div className={`rounded-2xl border p-4 flex flex-wrap items-center gap-3 ${next.done ? 'border-emerald-500/30 bg-emerald-500/5' : 'border-brand/50 bg-brand/5'}`} role="status">
          <span className={`w-9 h-9 rounded-full flex items-center justify-center shrink-0 ${next.done ? 'bg-emerald-500/20 text-emerald-700' : 'bg-brand/25 text-brand-ink'}`}>{next.done ? <CheckCircle2 className="w-4 h-4" /> : <Wand2 className="w-4 h-4" />}</span>
          <div className="min-w-0 flex-1"><p className="label">{next.done ? 'Tutto a posto' : 'Prossimo passo'}</p><p className="text-sm text-ink leading-snug">{next.text}</p></div>
          <button className="btn-primary" onClick={() => go2(next.t)}>{next.btn}<ArrowRight className="w-3.5 h-3.5" /></button>
        </div>
      )}
      {!fresh && <Fold id="sez-quick" icon={HandCoins} title="Le risposte" summary="Tocca una riga per cambiarla" open={isOpen('quick')} onToggle={() => toggle('quick')}><QuickProfile version={version} onAnswer={onWizard} /></Fold>}
      {fresh && !more && <button className="btn" onClick={() => setMore(true)}>L’impresa ha aperto? Mostra documenti e dati</button>}
      <div className={fresh && !more ? 'hidden' : 'space-y-4'}>
      <Fold id="sez-setup" icon={ListChecks} title="Documenti passo passo" summary={ov ? `${pct}% completo${next && !next.done ? ` · prossimo: ${next.short || next.btn.toLowerCase()}` : ''}` : 'Carico…'} badge={pct === 100 && toReview === 0 ? 'completa' : 'da fare'} tone={pct === 100 && toReview === 0 ? 'ok' : 'warn'}
        open={isOpen('setup')} onToggle={() => toggle('setup')}>
        <ProfileSetup version={version} onChanged={bump} onGoAllocation={onGoAllocation} stepRequest={stepReq}
          onGoDocuments={(doc) => go({ to: 'documenti', doc })} onGoAzienda={(t) => go({ to: 'azienda', ...t })} />
      </Fold>
      <Fold id="sez-azienda" icon={Building2} title="Il profilo dell’azienda" summary={ov ? [ov.size?.label, `completezza ${pct}%`, missingN ? `${missingN} ${missingN === 1 ? 'dato da completare' : 'dati da completare'}` : 'nessun dato mancante'].filter(Boolean).join(' · ') : 'Carico…'}
        badge={missingN ? `${missingN} da completare` : 'completo'} tone={missingN ? 'warn' : 'ok'} open={isOpen('azienda')} onToggle={() => toggle('azienda')}>
        <CompanyProfile version={version} target={aziendaTarget} onChanged={bump} />
      </Fold>
      <Fold id="sez-documenti" icon={FolderOpen} title={`I documenti di ${active.name}`} summary={docs.length === 0 ? 'nessun documento ancora' : `${docs.length} ${docs.length === 1 ? 'documento' : 'documenti'}${toReview ? ` · ${toReview} letture da verificare` : ' · tutto verificato'}`}
        badge={toReview ? `${toReview} da verificare` : null} tone="warn" open={isOpen('documenti')} onToggle={() => toggle('documenti')}>
        <p className="text-xs text-mute pt-2">{docWords(ov).tax ? 'Visura, dichiarazione dei redditi (se vuoi allegarla), buste paga, F24, bozze di candidatura e ogni altro documento aziendale:' : 'Visura, bilanci, buste paga, F24, bozze di candidatura e ogni altro documento aziendale:'} restano dentro questo lavoro e li vede solo il tuo studio. Clicca un documento per aprirne il dettaglio proprio sotto di lui.</p>
        <TutorialVideo id="T02" />
        <Documents onUsePayslip={onUsePayslip} onUseBalance={onUseBalance} onUseDraft={onUseDraft} onProfileChanged={bump} refreshKey={version} focus={docFocus} />
      </Fold>
      <div id="sez-letto" className="scroll-mt-20"><DocumentFacts version={version} /></div>
      <div id="sez-aiuti" className="scroll-mt-20"><AidsPanel /></div>
      </div>
    </div>
  )
}

export default function Profile({ user, isOwner, clients, clientId, onSelectClient, onClientsChanged, onNew, onNewBusiness, onWizard, profileVersion = 0, onChangePassword, onGoHQ, onGoAllocation, onUsePayslip, onUseBalance, onUseDraft }) {
  const [version, setVersion] = useState(0)          // si alza quando un documento cambia: il profilo azienda si ricarica
  const [section, setSection] = useState('lavori')
  const [me, setMe] = useState(null)
  const [logins, setLogins] = useState([])
  const bump = useCallback(() => { setVersion((v) => v + 1); onClientsChanged?.(clientId) }, [onClientsChanged, clientId])
  useEffect(() => { api.meProfile().then((r) => { setMe(r.profile); setLogins(r.logins) }).catch(() => {}) }, [])
  const active = (clients || []).find((c) => c.id === clientId)
  useEffect(() => {                                   // un pulsante di un'altra pagina porta a un punto dei lavori: si torna a quella sezione
    const on = () => setSection('lavori')
    window.addEventListener('quanto-profile-goto', on)
    return () => window.removeEventListener('quanto-profile-goto', on)
  }, [])
  return (
    <div className="space-y-6">
      <Guide page="profilo" />
      <div className="flex items-center gap-4">
        <span className="w-12 h-12 rounded-full bg-tint-2 flex items-center justify-center text-base font-semibold text-ink-2 shrink-0">{(user.name || user.email).slice(0, 1).toUpperCase()}</span>
        <div className="min-w-0">
          <p className="text-base font-semibold text-ink truncate">{me?.studio_name || user.name}</p>
          <p className="text-xs text-mute truncate">{[me?.studio_name ? user.name : null, user.email, ROLE_LABEL[user.role] || user.role].filter(Boolean).join(' · ')}</p>
        </div>
      </div>
      <div className="flex gap-1 border-b border-line overflow-x-auto" role="tablist" aria-label="Sezioni del profilo">
        {SECTIONS.map(([id, label, Icon]) => (
          <button key={id} role="tab" aria-selected={section === id} onClick={() => setSection(id)}
            className={`inline-flex items-center gap-1.5 px-4 py-2.5 text-[13px] whitespace-nowrap -mb-px border-b-2 transition ${section === id ? 'border-ink text-ink font-medium' : 'border-transparent text-ink-2 hover:text-ink'}`}>
            <Icon className="w-4 h-4" />{label}
          </button>
        ))}
      </div>

      {section === 'lavori' && (
        <div className="space-y-6">
          <TutorialVideo id="T01" />
          <div className="card p-6"><ClientsPanel clients={clients} clientId={clientId} onSelect={onSelectClient} onChanged={onClientsChanged} onNew={onNew} /></div>
          {active && (
            <div className="space-y-4" key={active.id}>
              <div className="flex items-center gap-2"><Briefcase className="w-4 h-4 text-ink-2" /><h3 className="text-[15px] font-semibold text-ink">{active.name}</h3></div>
              <ClientWorkspace active={active} version={version + profileVersion} bump={bump} onNewBusiness={onNewBusiness} onWizard={onWizard} onGoAllocation={onGoAllocation} onUsePayslip={onUsePayslip} onUseBalance={onUseBalance} onUseDraft={onUseDraft} />
            </div>
          )}
        </div>
      )}
      {section === 'studio' && me && <StudioData me={me} onSaved={(u) => { setMe(u); try { const cur = session.user(); if (cur) session.set(session.token(), { ...cur, name: u.name }) } catch { /* sessione non disponibile */ } }} />}
      {section === 'studio' && me && <CampaignCard me={me} />}
      {section === 'sicurezza' && me && <Security me={me} logins={logins} />}
      {section === 'piano' && me && <DataAndPlan me={me} />}
      {isOwner && section === 'studio' && (
        <button onClick={onGoHQ} className="w-full max-w-3xl card p-5 flex items-center gap-4 text-left hover:border-line-strong transition">
          <Building2 className="w-5 h-5 text-ink-2 shrink-0" />
          <div className="min-w-0 flex-1"><p className="text-sm font-semibold text-ink">Quartier Generale</p><p className="text-xs text-mute">Riservato al titolare: memoria del sistema, bandi, tabelle ufficiali, utenti e database.</p></div>
        </button>
      )}
    </div>
  )
}
