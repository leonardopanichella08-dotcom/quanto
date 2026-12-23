import React from 'react'
import NumberInput from './NumberInput'
import { quanti } from '../lib/format'

/* Le sei domande che decidono se un bando si può chiedere (23/12). Il server dice quali contano per quel cliente: le altre non si fanno.
   Una domanda per schermata, come il resto della procedura. «Non lo so» lascia il requisito da confermare: la misura non viene consigliata. */

export const QUESTIONS = ['town', 'project_value_eur', 'de_minimis_received_eur', 'with_partners', 'ip_assets', 'hire_types']
const YESNO = [[true, 'Sì, con dei partner'], [false, 'No, da solo'], [null, 'Non lo so']]
const TEXT = {
  town: ['In quale comune sarà la sede operativa?', 'Alcuni fondi valgono solo in certi comuni.'],
  project_value_eur: ['Quanto vale il progetto?', 'Alcuni fondi chiedono una spesa minima. Basta una cifra indicativa.'],
  de_minimis_received_eur: ['Quanti aiuti «de minimis» ha ricevuto negli ultimi tre anni?', 'Contano anche le società collegate. Se nessuno, scrivi 0.'],
  with_partners: ['Il progetto si fa insieme ad altre imprese o università?', 'Alcuni fondi vogliono una rete o un partner.'],
  ip_assets: ['Ha brevetti, marchi o certificazioni?', 'Alcuni fondi sono solo per chi li ha. Anche più di uno.'],
  hire_types: ['Chi vuole assumere?', 'Molti incentivi valgono solo per certe persone. Anche più di uno.'],
}

/** Più scelte insieme; «nessuno» toglie le altre. */
export function Choices({ options, value, onChange }) {
  const mine = value || []
  const flip = (v) => onChange(v === 'NESSUNO' ? (mine.includes(v) ? [] : [v]) : (mine.includes(v) ? mine.filter((x) => x !== v) : [...mine.filter((x) => x !== 'NESSUNO'), v]))
  return (
    <div className="space-y-2">
      {(options || []).map((o) => (
        <label key={o.value} className="flex items-center gap-3 text-sm text-ink cursor-pointer"><input type="checkbox" checked={mine.includes(o.value)} onChange={() => flip(o.value)} />{o.label}</label>
      ))}
    </div>
  )
}

/** I passi per ``keys``. ``values`` sono le risposte; ``set(k, v)`` le cambia; ``save(k, v)`` (facoltativo) le registra subito. */
export function questionSteps({ keys, values, set, save, seen = {}, choices, counts = {} }) {
  const keep = (k, v) => (save ? save(k, v === '' || (Array.isArray(v) && !v.length) || v == null ? null : v) : null)
  return keys.map((k) => {
    const [q, base] = TEXT[k]
    const why = counts[k] ? `${base} Conta per ${quanti(counts[k], 'misura', 'misure')}.` : base
    if (k === 'with_partners') return { id: k, q, why, options: YESNO, value: seen[k] || values[k] != null ? values[k] : undefined, save: (v) => { set(k, v); return keep(k, v) } }
    const body = k === 'town' ? <input className="field !text-base !py-3" aria-label="Comune della sede" placeholder="es. Pescara" value={values[k] || ''} onChange={(e) => set(k, e.target.value)} />
      : k === 'ip_assets' || k === 'hire_types' ? <Choices options={choices?.[k]} value={values[k]} onChange={(v) => set(k, v)} />
        : <NumberInput className="field !text-base !py-3" min="0" aria-label={q} placeholder="0 €" value={values[k] ?? ''} onChange={(e) => set(k, e.target.value)} />
    return { id: k, q, why, body, save: () => keep(k, values[k]) }
  })
}
