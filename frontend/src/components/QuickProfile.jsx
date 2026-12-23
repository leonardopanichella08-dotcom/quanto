import React, { useCallback, useEffect, useState } from 'react'
import { ChevronRight, Loader2 } from 'lucide-react'
import { api } from '../lib/api'
import { fmtEur } from '../lib/format'

const SHORT = { company_type: 'Tipo di impresa', region: 'Regione', ateco_code: 'Codice ATECO', employees: 'Dipendenti', founded_year: 'Anno di apertura', founders_age: 'Età', women_majority: 'A maggioranza femminile',
  founders_unemployed: 'Titolare o socio disoccupato', exports_10pct: 'Vende all’estero (almeno 10%)', durc_regular: 'In regola con i contributi', is_innovative_startup: 'Start-up innovativa',
  town: 'Comune', project_value_eur: 'Valore del progetto', de_minimis_received_eur: 'De minimis ricevuti', with_partners: 'Con dei partner', ip_assets: 'Brevetti e certificazioni', hire_types: 'Chi assumere' }

/** Le risposte del cliente, in una lista. Si tocca una riga e si cambia solo quella, nella sua schermata. */
export default function QuickProfile({ version = 0, onAnswer }) {
  const [ov, setOv] = useState(null)
  const load = useCallback(() => api.profile().then(setOv).catch(() => {}), [])
  useEffect(() => { load() }, [load, version])
  if (!ov) return <p className="text-xs text-mute flex items-center gap-2"><Loader2 className="w-3.5 h-3.5 animate-spin" />Carico…</p>
  const show = (f) => {
    if (f.value == null) return null
    const list = { company_type: ov.company_types, founders_age: ov.founders_ages }[f.key]
    if (list) return list.find((o) => o.value === f.value)?.label
    if (Array.isArray(f.value)) return f.value.map((v) => ov.choices?.[f.key]?.find((o) => o.value === v)?.label || v).join(', ')
    if (f.kind === 'money') return fmtEur(f.value)
    return f.value === true ? 'Sì' : f.value === false ? 'No' : String(f.value)
  }
  return (
    <ul className="divide-y divide-line">
      {ov.quick.fields.filter((f) => SHORT[f.key]).map((f) => (
        <li key={f.key} id={`pf-${f.key}`}>
          <button type="button" className="w-full flex items-center gap-3 py-3 text-left text-sm hover:bg-tint rounded-lg px-2" onClick={() => onAnswer(f.key)}>
            <span className="flex-1 text-ink">{SHORT[f.key]}</span><span className={show(f) ? 'text-ink-2 text-right' : 'font-medium text-ink underline'}>{show(f) || 'Rispondi'}</span><ChevronRight className="w-4 h-4 text-mute shrink-0" />
          </button>
        </li>
      ))}
    </ul>
  )
}
