import React, { useEffect, useRef, useState } from 'react'
import { ArrowLeft, ArrowRight, Loader2 } from 'lucide-react'

/** Una domanda per schermata. Con le scelte basta un tocco: si salva e si va avanti da soli.
 *  steps: [{ id, q, why, options: [[valore, testo, nota]], value, save(valore) }] oppure { id, q, why, body, ok, save(), next, skip }. */
export default function Steps({ steps, first = 0, onFinish, onBack, finishLabel = 'Fine', busyLabel, title, counter = true }) {
  const [i, setI] = useState(first)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState(null)
  const count = useRef(steps.length)
  count.current = steps.length
  const box = useRef(null)
  const n = Math.min(i, steps.length - 1)
  const s = steps[n]
  useEffect(() => { setError(null); box.current?.querySelector('input:not([type=file]), select, textarea')?.focus({ preventScroll: true }) }, [s.id])

  const go = async (value) => {
    if (busy) return
    setError(null)
    if (!s.options && n + 1 < count.current) {                // un campo scritto: si passa subito alla domanda dopo e si salva intanto,
      const here = n                                          // così chi scrive veloce non finisce nel campo sbagliato; se il salvataggio fallisce si torna qui
      setI(n + 1)
      try { await s.save?.(value) } catch (e) { setI(here); setError(e.message) }
      return
    }
    setBusy(true)
    try {
      await s.save?.(value)
      await new Promise((r) => setTimeout(r, s.options ? 160 : 0))          // il tempo di vedere la scelta accendersi (e di ricalcolare le domande che seguono)
      if (n + 1 >= count.current) await onFinish()
      else setI(n + 1)
    } catch (e) { setError(e.message) } finally { setBusy(false) }
  }
  return (
    <form ref={box} onSubmit={(e) => { e.preventDefault(); if (!s.options && s.ok !== false) go() }} className="max-w-xl mx-auto pt-2 md:pt-8 space-y-8">
      <div className="space-y-3">
        {counter && <div className="h-1 rounded-full bg-tint-2 overflow-hidden" role="progressbar" aria-valuemin={1} aria-valuemax={steps.length} aria-valuenow={n + 1} aria-label="Avanzamento"><span className="block h-full bg-ink rounded-full transition-all duration-300" style={{ width: `${((n + 1) / steps.length) * 100}%` }} /></div>}
        <p className="flex justify-between gap-4 text-xs text-ink-2"><span className="truncate">{title}</span>{counter && steps.length > 1 && <span className="shrink-0 tabular-nums">{n + 1} di {steps.length}</span>}</p>
      </div>
      <div className="text-center space-y-2"><h2 className="text-2xl md:text-3xl font-semibold tracking-tight text-ink">{s.q}</h2>{s.why && <p className="text-sm text-ink-2">{s.why}</p>}</div>
      {s.options ? (
        <div className="space-y-2.5">
          {s.options.map(([v, label, sub]) => (
            <button key={String(v)} type="button" disabled={busy} aria-pressed={v != null && s.value === v} onClick={() => go(v)}
              className={`w-full flex items-center gap-4 rounded-2xl px-5 py-4 text-left border-2 transition ${v != null && s.value === v ? 'border-ink bg-white' : 'border-transparent bg-white shadow-sm hover:border-line-strong'}`}>
              <span className="flex-1 min-w-0"><span className="block text-[15px] font-medium text-ink">{label}</span>{sub && <span className="block text-xs text-ink-2 mt-0.5">{sub}</span>}</span>
              <ArrowRight className="w-4 h-4 text-mute shrink-0" />
            </button>
          ))}
        </div>
      ) : <div className="rounded-2xl bg-white shadow-sm p-5 space-y-4">{s.body}</div>}
      {error && <p className="text-sm text-red-700 text-center" role="alert">{error}</p>}
      <div className="flex items-center gap-3 min-h-[2.5rem]">
        {(n > 0 || onBack) && <button type="button" className="btn" disabled={busy} onClick={() => (n > 0 ? setI(n - 1) : onBack())}><ArrowLeft className="w-3.5 h-3.5" />Indietro</button>}
        {busy && s.options && <span className="ml-auto text-xs text-ink-2 inline-flex items-center gap-2"><Loader2 className="w-3.5 h-3.5 animate-spin" />{n + 1 >= steps.length ? busyLabel : ''}</span>}
        {!s.options && <button className="btn-primary ml-auto !px-6" disabled={busy || s.ok === false}>{busy ? <><Loader2 className="w-3.5 h-3.5 animate-spin" />{n + 1 >= steps.length ? busyLabel : ''}</> : <>{n + 1 >= steps.length ? (s.next || finishLabel) : s.next || 'Avanti'}<ArrowRight className="w-3.5 h-3.5" /></>}</button>}
      </div>
    </form>
  )
}
