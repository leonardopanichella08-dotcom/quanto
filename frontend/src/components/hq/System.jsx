import React from 'react'
import { AlertTriangle, CheckCircle2 } from 'lucide-react'
import { fmtBytes, quanti } from '../../lib/format'
import Activity from './Activity'
import Manual from './Manual'
import { Pills } from './charts'

/* Sistema: cosa è successo (attività), se tutto è a posto (salute) e come funziona (manuale). */
const refreshText = (r) => {
  if (!r) return 'nessun ricalcolo necessario finora'
  const sum = (k) => (r.saved?.[k] || 0) + (r.certified?.[k] || 0)
  return `rifatti il ${new Date(r.ts).toLocaleDateString('it-IT')} con le regole di oggi · cambiati ${sum('cambiato')} (certificati ${r.certified?.cambiato || 0}) · invariati ${sum('invariato')} · da rivedere ${sum('da_rivedere')} · senza i valori originali ${sum('senza_dati')}`
}

const nightText = (n) => {
  if (!n) return 'stato non disponibile'
  const last = n.last_ts ? `ultimo giro ${new Date(n.last_ts).toLocaleString('it-IT', { dateStyle: 'short', timeStyle: 'short' })}` : 'mai partiti da soli'
  if (n.ok) return `regolari · ${last}`
  return `${last} · fermi: ${n.late.join(', ')} · ${n.secret_configured ? 'manca CRON_SECRET su GitHub, oppure è diverso da quello del server' : 'manca CRON_SECRET sul server'}`
}

const guardText = (g) => {
  if (!g) return 'controllo non ancora fatto'
  const when = `controllo del ${new Date(g.ts).toLocaleDateString('it-IT')}`
  const n = g.addresses?.length || 0
  return g.suspended || g.phrases || n ? `${when} · ${quanti(g.suspended, 'regola rimessa', 'regole rimesse')} da confermare in ${quanti(g.bandi, 'bando', 'bandi')} · ${quanti(g.phrases, 'frase', 'frasi')} da rivedere${n ? ` · ${quanti(n, 'indirizzo non ufficiale tolto', 'indirizzi non ufficiali tolti')}` : ''}` : `${when} · tutte da fonti ufficiali o decise dal titolare`
}

function Health({ data }) {
  const rows = [
    [data.registry.intact, 'Registro firmato', data.registry.intact ? `integro · ${data.registry.entries} registrazioni` : 'ALTERATO: una registrazione non torna'],
    [!data.registry.is_dev_key, 'Chiave di firma', data.registry.is_dev_key ? `di prova (${data.registry.key_id}): va sostituita in produzione` : data.registry.key_id],
    [data.auth.required, 'Accesso all’app', data.auth.required ? `protetto · ${data.auth.users} utenti` : 'NON protetto'],
    [!data.storage.volatile, 'Database', `${data.storage.engine} · ${fmtBytes(data.storage.size_bytes)}`],
    [!(data.budget_refresh?.saved?.da_rivedere || data.budget_refresh?.certified?.da_rivedere), 'Budget salvati', refreshText(data.budget_refresh)],
    [!!data.night_jobs?.ok, 'Lavori notturni', nightText(data.night_jobs)],
    [!!data.rules_guard && !data.rules_guard.suspended, 'Regole dei bandi', guardText(data.rules_guard)],
  ]
  return (
    <ul className="card divide-y divide-line">
      {rows.map(([ok, label, text]) => (
        <li key={label} className="flex flex-wrap sm:flex-nowrap items-start gap-x-3 gap-y-0.5 px-6 py-4 text-sm">
          {ok ? <CheckCircle2 className="w-4 h-4 mt-0.5 shrink-0 text-emerald-700" /> : <AlertTriangle className="w-4 h-4 mt-0.5 shrink-0 text-amber-600" />}
          <span className="w-44 shrink-0 font-medium">{label}</span><span className={`min-w-0 break-words ${ok ? 'text-ink-2' : 'text-amber-800'}`}>{text}</span>
        </li>
      ))}
    </ul>
  )
}

export default function System({ view, setView, data, ops, opsById, onReplay }) {
  return (
    <div className="space-y-6">
      <Pills items={[['activity', 'Attività'], ['health', 'Salute'], ['manual', 'Manuale']]} value={view} onChange={setView} />
      {view === 'activity' && <Activity ops={ops} opsById={opsById} onReplay={onReplay} />}
      {view === 'health' && <Health data={data} />}
      {view === 'manual' && <Manual />}
    </div>
  )
}
