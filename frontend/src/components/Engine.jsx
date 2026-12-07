import React from 'react'
import './Engine.css'

/* «Un motore, due mercati» (pitch v12): due riquadri collegati al motore comune. Usato in homepage e in «La visione».
   Supply resta «In validazione» finché non ci sono fornitori paganti: nessun prezzo e nessun risultato. */
const CHANNELS = [
  { name: 'Professional', state: 'Oggi', who: 'Per studi di commercialisti e consulenti.', gain: 'Più pratiche, con lo stesso team.' },
  { name: 'Supply', state: 'In validazione', who: 'Per chi vende investimenti alle imprese.', gain: 'Nuove vendite, grazie agli incentivi.', dark: true },
]
const PARTS = ['Imprese', 'Incentivi', 'Regole', 'Calcolo', 'Requisiti', 'Esiti']

export default function Engine() {
  return (
    <div className="eng">
      <div className="eng-top">
        {CHANNELS.map((c) => (
          <div key={c.name} className={`eng-card${c.dark ? ' dark' : ''}`}>
            <span className="eng-state">{c.state}</span>
            <h3>{c.name}</h3>
            <p>{c.who}</p>
            <b>{c.gain}</b>
          </div>
        ))}
      </div>
      <div className="eng-wires" aria-hidden="true"><i /><i /></div>
      <div className="eng-core">
        <h3>Il motore comune</h3>
        <ul>{PARTS.map((p) => <li key={p}>{p}</li>)}</ul>
      </div>
    </div>
  )
}
