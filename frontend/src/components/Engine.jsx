import React from 'react'
import { ArrowRight } from 'lucide-react'
import './Engine.css'

/* «Un motore, due mercati» (pitch v12). Ogni riquadro mostra cosa fa con una piccola animazione: Professional controlla le voci di un budget,
   Supply accende, tra tante imprese, quelle che possono usare un incentivo. Sono disegni, non dati. Usato in homepage e in «La visione».
   Supply resta «In validazione» finché non ci sono fornitori paganti: nessun prezzo e nessun risultato. */
const LINES = [78, 56, 90, 64]
const PARTS = ['Imprese', 'Incentivi', 'Regole', 'Calcolo', 'Requisiti', 'Esiti']
const FIT = new Set([3, 7, 12, 14, 21, 26, 29, 33, 38, 44, 47, 51, 55])      // settore e territorio giusti
const OK = new Set([7, 21, 29, 38, 51])                                      // requisiti verificati

export function Field({ className = '' }) {
  return <div className={`eng-field ${className}`} aria-hidden="true">{Array.from({ length: 60 }, (_, k) => <i key={k} className={OK.has(k) ? 'ok' : FIT.has(k) ? 'fit' : ''} style={{ '--d': `${((k * 7) % 12) * 0.06}s` }} />)}</div>
}

export default function Engine({ onProfessional, onSupply }) {
  return (
    <div className="eng">
      <div className="eng-top">
        <button type="button" className="eng-card" onClick={onProfessional}>
          <span className="eng-state">Oggi</span>
          <span className="eng-art eng-lines" aria-hidden="true">{LINES.map((w, k) => <i key={w} style={{ '--w': `${w}%`, '--k': k }}><u /><b>✓</b></i>)}</span>
          <strong>Professional</strong>
          <span className="eng-who">Più pratiche, con lo stesso team.<br />Per studi di commercialisti e consulenti.</span>
          <span className="eng-go">Conosci gli agenti<ArrowRight size={14} /></span>
        </button>
        <button type="button" className="eng-card dark" onClick={onSupply}>
          <span className="eng-state">In validazione</span>
          <span className="eng-art"><Field /></span>
          <strong>Supply</strong>
          <span className="eng-who">Nuove vendite, grazie agli incentivi.<br />Per chi vende investimenti alle imprese.</span>
          <span className="eng-go">Scopri Supply<ArrowRight size={14} /></span>
        </button>
      </div>
      <svg className="eng-wires" viewBox="0 0 800 84" preserveAspectRatio="none" aria-hidden="true">
        {['M198 0 C198 56 400 28 400 84', 'M602 0 C602 56 400 28 400 84'].map((d, k) => <g key={d}><path d={d} /><path d={d} pathLength="1" className="run" style={{ animationDelay: `${k * 1.2}s` }} /></g>)}
      </svg>
      <div className="eng-core">
        <strong>Il motore comune</strong>
        <ul>{PARTS.map((p, k) => <li key={p} style={{ '--k': k }}>{p}</li>)}</ul>
      </div>
    </div>
  )
}
