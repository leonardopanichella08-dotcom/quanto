import React from 'react'
import { ArrowRight, ChevronRight } from 'lucide-react'
import { useNav } from '../lib/nav'

/** L'ordine in cui si lavora: prima le agevolazioni, poi tutti i bandi e il piano, poi il budget di ogni bando, il confronto con chi ha già vinto e infine la candidatura. */
export const AGENTS = [['agevolazioni', 'Agevolazioni'], ['allocation', 'Allocazione'], ['canvas', 'Budget'], ['pattern', 'Confronto'], ['candidatura', 'Candidatura']]

/** In cima a ogni pagina-agente: in quale passo si è e, in tre righe, cosa ha fatto l'agente, cosa ha trovato e cosa gli serve. Un solo pulsante per andare avanti. */
const FRESH = [['nuova', 'Finanziamenti'], ['canvas', 'Budget'], ['candidatura', 'Candidatura']]

export default function AgentBar({ current, did, found, need, next, busy }) {
  const nav = useNav()
  const steps = nav.fresh ? FRESH : AGENTS
  const rows = [['Ho fatto', did, ''], ['Ho trovato', found, ''], ['Mi serve da te', need, 'text-amber-700']].filter((r) => r[1])
  return (
    <section aria-label="L’agente di questa pagina" className="space-y-3">
      <ol className={`flex flex-wrap items-center gap-1 text-[13px] ${current === steps[0][0] ? '' : '-ml-3'}`}>
        {steps.map(([id, label], i) => (
          <li key={id} className="flex items-center gap-1">
            {i > 0 && <ChevronRight className="w-3.5 h-3.5 text-mute/60" aria-hidden="true" />}
            <button type="button" onClick={() => nav.go(id)} aria-current={id === current ? 'step' : undefined}
              className={`px-3 py-1 rounded-full inline-flex items-center gap-1.5 transition ${id === current ? 'bg-ink text-white' : 'text-ink-2 hover:text-ink hover:bg-tint'}`}>
              <span className="tabular-nums opacity-70">{i + 1}</span>{label}
            </button>
          </li>
        ))}
      </ol>
      {(rows.length > 0 || next) && (
        <div className="card px-6 py-5 flex flex-wrap items-center gap-x-8 gap-y-4">
          <dl className="min-w-0 flex-1 basis-72 space-y-2">
            {rows.map(([label, text, tone]) => (
              <div key={label} className="flex flex-col sm:flex-row gap-0.5 sm:gap-3 text-sm leading-snug">
                <dt className="sm:w-28 shrink-0 text-mute">{label}</dt>
                <dd className={`min-w-0 text-ink-2 ${tone}`}>{text}</dd>
              </div>
            ))}
          </dl>
          {next && <button type="button" className="btn-primary" disabled={busy} onClick={next.onClick}>{next.label}<ArrowRight className="w-3.5 h-3.5" /></button>}
        </div>
      )}
    </section>
  )
}
