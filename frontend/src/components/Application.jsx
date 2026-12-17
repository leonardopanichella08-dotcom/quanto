import React, { useCallback, useEffect, useRef, useState } from 'react'
import { AlertTriangle, Check, ClipboardCopy, Download, Loader2, PenLine } from 'lucide-react'
import { api, download } from '../lib/api'
import { fmtEur, quanti } from '../lib/format'
import { Fold, Info } from './ui'
import ApplicationDocs from './ApplicationDocs'
import Steps from './Steps'

const ORIGIN = { BANDO: 'Domande lette nei moduli ufficiali.', STUDIO: 'Domande incollate dallo studio.', STANDARD: 'Nei documenti letti non ci sono domande: queste sono le più comuni. Se hai il modulo, incolla le sue.' }

function Answer({ n, q, onSave }) {
  const [text, setText] = useState(q.answer)
  useEffect(() => setText(q.answer), [q.answer])
  return (
    <li className="rounded-2xl border border-line bg-field p-4 space-y-2">
      <p className="text-sm font-semibold text-ink">{n}. {q.text}</p>
      <p className="text-xs text-ink-2 leading-relaxed">{q.rewards.length > 0 && <strong className="text-ink">Qui il bando premia: {q.rewards.map((r) => (r.points ? `${r.text} (${r.points} punti)` : r.text)).join('; ')}. </strong>}{q.advice}</p>
      <textarea className="field min-h-[9rem] leading-relaxed" aria-label={`Risposta ${n}`} value={text} placeholder="Prepara la bozza o scrivi qui." onChange={(e) => setText(e.target.value)} onBlur={() => text !== q.answer && onSave({ [q.text]: text })} />
      {q.missing > 0 && <p className="text-xs text-amber-700">{q.missing === 1 ? 'Manca un dato' : `Mancano ${q.missing} dati`}: cerca «[dato da inserire» nel testo.</p>}
      {q.unknown_numbers.length > 0 && <p className="text-xs text-red-700 flex items-start gap-1.5"><AlertTriangle className="w-3.5 h-3.5 shrink-0" />Numeri che non risultano nei dati: {q.unknown_numbers.join(', ')}. Controllali prima di inviare.</p>}
    </li>
  )
}

/** La candidatura: un passaggio facoltativo per ogni cliente. Cosa premia il bando, il racconto del progetto, la bozza dei testi. */
export default function Application({ bandi, bandoId, onBando, onBudget }) {
  const [d, setD] = useState(null)
  const [started, setStarted] = useState([])
  const [story, setStory] = useState({})
  const [busy, setBusy] = useState(null)
  const [error, setError] = useState(null)
  const [open, setOpen] = useState({})
  const [copied, setCopied] = useState(false)
  const [paste, setPaste] = useState('')
  const [ask, setAsk] = useState(null)
  const [telling, setTelling] = useState(false)            // il racconto, una domanda per schermata
  const queue = useRef(Promise.resolve())                 // i salvataggi vanno in fila: due insieme si cancellerebbero a vicenda
  const current = useRef(bandoId)
  current.current = bandoId

  const load = useCallback(() => {
    if (!bandoId) return
    const mine = bandoId
    api.application(mine).then((r) => { if (current.current === mine) { setD(r); setStory(r.story); setError(null) } }).catch((e) => current.current === mine && setError(e.message))
  }, [bandoId])
  useEffect(() => { setD(null); setError(null); setAsk(null); setTelling(false); load() }, [load])
  useEffect(() => { api.applications().then(setStarted).catch(() => {}) }, [bandoId])

  const run = (key, fn) => {
    const mine = bandoId
    const job = queue.current.then(async () => {
      setBusy(key); setError(null)
      try { const r = await fn(); if (current.current === mine) setD(r); return true } catch (e) { setError(e.message); return false } finally { setBusy(null) }
    })
    queue.current = job
    return job
  }
  const save = (body) => run('save', () => api.saveApplication(bandoId, body))
  const toggle = (k, dflt) => setOpen((o) => ({ ...o, [k]: !(o[k] ?? dflt) }))
  const options = [...new Map([...started, ...bandi.filter((b) => b.budget !== false).map((b) => ({ bando_id: b.bando_id, name: b.name }))].map((b) => [b.bando_id, b])).values()]
  if (d && !options.some((o) => o.bando_id === d.bando_id)) options.unshift({ bando_id: d.bando_id, name: d.name })

  const copy = async () => {
    try { await navigator.clipboard.writeText(d.prompt); setCopied(true); setTimeout(() => setCopied(false), 2500) } catch { setError('Il browser non permette di copiare: seleziona il testo della richiesta e copialo a mano.') }
  }
  const word = async () => {
    try { download(await api.applicationDocx(bandoId), 'candidatura.docx') } catch (e) { setError(e.message) }
  }
  const told = d ? d.story_fields.filter((f) => (story[f.key] || '').trim()).length : 0
  const written = d ? d.questions.filter((q) => q.answer).length : 0

  const must = async (job) => { if (!(await job)) throw new Error('Non sono riuscito a salvare. Riprova.') }
  if (d && telling) {
    return <Steps title={d.name} onBack={() => setTelling(false)} finishLabel="Prepara la bozza" busyLabel="Scrivo la bozza…"
      onFinish={async () => { if (told) await must(run('draft', () => api.draftApplication(bandoId))); setTelling(false) }}
      steps={d.story_fields.map((f) => ({ id: f.key, q: f.label, why: f.hint, next: (story[f.key] || '').trim() ? 'Avanti' : 'Salta',
        save: () => ((story[f.key] || '') !== (d.story[f.key] || '') ? must(save({ story: { [f.key]: story[f.key] || '' } })) : null),
        body: <textarea className="field !text-base min-h-[9rem]" aria-label={f.label} maxLength={3000} value={story[f.key] || ''} onChange={(e) => setStory({ ...story, [f.key]: e.target.value })} /> }))} />
  }

  return (
    <div className="space-y-5">
      <div className="card p-5 flex flex-wrap items-end gap-3">
        <label className="flex-1 min-w-[16rem] space-y-1"><span className="label">Per quale bando?</span>
          <select className="field" value={bandoId || ''} onChange={(e) => onBando(e.target.value || null)}><option value="">Scegli il bando</option>{options.map((b) => <option key={b.bando_id} value={b.bando_id}>{b.name}</option>)}</select></label>
        {d && <button className="btn" onClick={() => onBudget(bandoId)}>{d.budget ? `${d.budget.origin}: ${fmtEur(d.budget.total_eur)}` : 'Prepara il budget'}</button>}
        {written > 0 && <button className="btn" onClick={word}><Download className="w-3.5 h-3.5" />Scarica in Word</button>}
      </div>
      {error && <p className="text-xs text-red-700" role="alert">{error}</p>}
      {!bandoId && <p className="text-sm text-ink-2">Questo passaggio è facoltativo. Serve quando il bando chiede di descrivere il progetto.</p>}
      {bandoId && !d && !error && <p className="text-xs text-mute flex items-center gap-2"><Loader2 className="w-3.5 h-3.5 animate-spin" />Leggo il bando…</p>}
      {d && (
        <>
          <Fold id="cand-premia" title="Cosa premia il bando" summary={d.criteria.length ? `${quanti(d.criteria.length, 'criterio letto', 'criteri letti')}${d.threshold ? ` · soglia ${d.threshold.points} punti` : ''}` : 'punteggi non trovati nei documenti letti'} open={!!open.premia} onToggle={() => toggle('premia', false)}>
            {d.criteria.length === 0 && <p className="text-sm text-ink-2 pt-2">{d.documents === 0 ? 'Il bando non è ancora stato studiato: aprilo da «Bandi» e premi «Studia».' : 'Nei documenti letti non ci sono punteggi. Alcuni bandi non li usano, altri li mettono in un allegato: controlla la pagina ufficiale.'}</p>}
            <ul className="divide-y divide-line">
              {d.criteria.map((c) => (
                <li key={c.quote} className="py-3 flex gap-4">
                  <span className="w-14 shrink-0 text-center"><strong className="block text-lg tabular-nums text-ink">{c.points ?? '+'}</strong><span className="text-[11px] text-mute">{c.points ? 'punti' : 'premio'}</span></span>
                  <div className="min-w-0 space-y-1"><p className="text-sm font-medium text-ink">{c.text}</p><p className="text-xs text-ink-2 leading-relaxed">{c.advice}</p>
                    <details className="text-[11px] text-mute"><summary className="cursor-pointer">Frase ufficiale</summary>«{c.quote}» {c.url ? <a className="underline" href={c.url} target="_blank" rel="noreferrer">{c.doc}</a> : c.doc}</details></div>
                </li>
              ))}
            </ul>
            {d.threshold && <p className="text-xs text-ink-2">Soglia: «{d.threshold.quote}»</p>}
          </Fold>

          <section className="card p-6 text-center space-y-4">
            <div><h3 className="text-lg font-semibold text-ink">{told ? 'Il racconto del progetto' : 'Racconta il progetto'}</h3>
              <p className="text-sm text-ink-2">{told ? `${told} di ${quanti(d.story_fields.length, 'risposta', 'risposte')}. Valgono per tutti i bandi di questo cliente.` : `${quanti(d.story_fields.length, 'domanda', 'domande')}, una alla volta. Poi QUANTO scrive la bozza.`}</p></div>
            <button className={told ? 'btn' : 'btn-primary'} onClick={() => setTelling(true)}>{told ? 'Cambia le risposte' : 'Inizia'}</button>
          </section>

          {(told > 0 || written > 0) && <>
          <section className="card p-5 space-y-4">
            <div className="flex flex-wrap items-center gap-3">
              <div className="min-w-0 flex-1"><h3 className="text-[15px] font-semibold text-ink">I testi</h3><p className="text-xs text-ink-2">{ORIGIN[d.questions_origin]} <button className="underline text-ink" onClick={() => setAsk(d.questions_origin === 'STANDARD' ? '' : d.questions.map((q) => q.text).join('\n'))}>Cambia le domande</button></p></div>
              <button className="btn-primary" disabled={!!busy || told === 0} onClick={() => run('draft', () => api.draftApplication(bandoId))}>{busy === 'draft' ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <PenLine className="w-3.5 h-3.5" />}{written ? 'Aggiorna la bozza' : 'Prepara la bozza'}</button>
            </div>
            <p className="text-xs text-ink-2">3 token, oggi gratis. La bozza usa solo il tuo racconto e le cifre del budget. I testi che correggi restano come li hai scritti.</p>
            {ask !== null && (
              <div className="space-y-2">
                <textarea className="field min-h-[8rem]" aria-label="Domande del modulo" value={ask} onChange={(e) => setAsk(e.target.value)} placeholder="Una domanda per riga, come nel modulo. Vuoto: tornano quelle di partenza." />
                <div className="flex gap-2"><button className="btn-primary" disabled={!!busy} onClick={async () => { if (await save({ questions: ask.split('\n') })) setAsk(null) }}>Usa queste domande</button><button className="btn" onClick={() => setAsk(null)}>Annulla</button></div>
              </div>
            )}
            <ol className="space-y-3">{d.questions.map((q, i) => <Answer key={q.text} n={i + 1} q={q} onSave={(answers) => save({ answers })} />)}</ol>
          </section>

          <Fold id="cand-ai" title="Migliora i testi con la tua AI" summary="facoltativo · gratis · decidi tu quale usare" open={!!open.ai} onToggle={() => toggle('ai', false)}>
            <div className="space-y-3 pt-2">
              <p className="text-sm text-ink-2">Copia la richiesta, incollala nell’AI che usi e riporta qui la risposta. QUANTO toglie nome dell’impresa, partita IVA, codice fiscale e recapiti. <strong className="text-ink">Se nel racconto hai scritto nomi di persone, toglili prima.</strong></p>
              <textarea className="field min-h-[8rem] text-xs" readOnly value={d.prompt} aria-label="Richiesta da copiare" />
              <button className="btn" onClick={copy}>{copied ? <Check className="w-3.5 h-3.5" /> : <ClipboardCopy className="w-3.5 h-3.5" />}{copied ? 'Copiata' : 'Copia la richiesta'}</button>
              <textarea className="field min-h-[8rem]" value={paste} onChange={(e) => setPaste(e.target.value)} placeholder="Incolla qui la risposta dell’AI." aria-label="Risposta dell’AI" />
              <div className="flex items-center gap-3">
                <button className="btn-primary" disabled={!!busy || !paste.trim()} onClick={async () => { if (await run('import', () => api.importApplication(bandoId, paste))) setPaste('') }}>Usa questi testi</button>
                <Info label="Cosa controlla QUANTO"><p>Segnala in rosso ogni numero scritto in cifre che non era nel racconto, nelle domande o nel budget. Non può riconoscere un fatto inventato a parole: rileggi sempre.</p></Info>
              </div>
              <p className="text-xs text-ink-2">I testi incollati sostituiscono quelli delle stesse domande.</p>
            </div>
          </Fold>

          </>}

          <Fold id="cand-documenti" title="Moduli e allegati ufficiali" summary="cosa presentare e quali dichiarazioni servono" open={!!open.doc} onToggle={() => toggle('doc', false)}>
            <div className="pt-2"><ApplicationDocs bandoId={bandoId} /></div>
          </Fold>
          <p className="text-xs text-ink-2 text-center">QUANTO prepara la bozza. Lo studio la rivede e la firma.</p>
        </>
      )}
    </div>
  )
}
