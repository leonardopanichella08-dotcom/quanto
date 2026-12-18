import React, { useCallback, useEffect, useMemo, useState } from 'react'
import { Check, ChevronDown, ChevronRight, Loader2, X } from 'lucide-react'
import { api } from '../../lib/api'
import { fmtTs } from '../../lib/format'
import Users from './Users'
import Outbox from './Outbox'
import People from './People'
import { Big, ChartTitle, Donut } from './charts'

/* Accessi: chi ha chiesto di entrare, a che livello, e l'e-mail di conferma già pronta.
   In cima le e-mail da mandare, con la bozza pronta (Outbox); poi gli iscritti, le richieste da decidere quando l'accesso non è libero, e gli utenti. */

function Pending({ r, levels, busy, onApprove, onReject }) {
  const [level, setLevel] = useState('USER')
  const [rejecting, setRejecting] = useState(false)
  const [reason, setReason] = useState('')
  const lv = levels.find((l) => l.id === level)
  return (
    <div className="py-4 border-t border-line first:border-0 space-y-3">
      <div className="flex flex-wrap items-baseline gap-x-3 gap-y-0.5">
        <span className="font-semibold text-sm">{r.name}</span>
        <span className="text-xs text-ink-2">{r.email}</span>
        {r.studio_name && <span className="text-xs text-ink-2">· {r.studio_name}</span>}
        <span className="text-[11px] text-mute font-mono ml-auto">{fmtTs(r.requested_at)}</span>
      </div>
      {!rejecting ? (
        <div className="flex flex-wrap items-center gap-3">
          <div className="inline-flex rounded-full bg-black/[0.05] p-0.5" role="radiogroup" aria-label="Livello da assegnare">
            {levels.map((l) => (
              <button key={l.id} role="radio" aria-checked={level === l.id} onClick={() => setLevel(l.id)} className={`px-3.5 py-1.5 rounded-full text-xs font-medium transition ${level === l.id ? 'bg-brand text-white' : 'text-ink-2 hover:text-ink'}`}>{l.label}</button>
            ))}
          </div>
          <button className="btn-primary" disabled={busy} onClick={() => onApprove(r.id, level)}>{busy ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Check className="w-3.5 h-3.5" />}Approva come {lv?.label}</button>
          <button className="btn" disabled={busy} onClick={() => setRejecting(true)}>Rifiuta</button>
          <p className="text-xs text-mute basis-full">{lv?.help}</p>
        </div>
      ) : (
        <div className="flex flex-wrap items-center gap-2">
          <input className="field !w-72" autoFocus placeholder="Motivo (facoltativo, finisce nell’e-mail)" value={reason} onChange={(e) => setReason(e.target.value)} />
          <button className="btn-primary" disabled={busy} onClick={() => onReject(r.id, reason)}>{busy ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <X className="w-3.5 h-3.5" />}Conferma il rifiuto</button>
          <button className="btn" onClick={() => setRejecting(false)}>Annulla</button>
        </div>
      )}
    </div>
  )
}

export default function Access({ me, onChanged }) {
  const [data, setData] = useState(null)
  const [users, setUsers] = useState([])
  const [error, setError] = useState(null)
  const [busy, setBusy] = useState(null)
  const [showDone, setShowDone] = useState(false)
  const load = useCallback(async () => {
    try { const [d, u] = await Promise.all([api.accessRequests(), api.users()]); setData(d); setUsers(u); setError(null); onChanged?.() } catch (e) { setError(e.message) }
  }, [onChanged])
  useEffect(() => { load() }, [load])
  const act = async (id, fn) => { setBusy(id); setError(null); try { await fn(); await load(); return true } catch (e) { setError(e.message); return false } finally { setBusy(null) } }

  // con l'accesso libero non c'è nulla da decidere: chi si iscrive è dentro, chi era in attesa entra al primo accesso. Resta la mail di benvenuto (Outbox)
  const pending = useMemo(() => (data?.counts?.open ? [] : (data?.requests || []).filter((r) => r.status === 'PENDING')), [data])
  const free = (r) => r.decided_by === 'accesso libero'          // chi è entrato da solo si legge negli Iscritti, non tra le richieste chiuse
  const mails = data?.mails || []
  const done = useMemo(() => (data?.requests || []).filter((r) => r.status !== 'PENDING' && r.mail_sent_at && !free(r)), [data])
  const hidden = useMemo(() => new Set((data?.requests || []).filter((r) => r.status !== 'APPROVED').map((r) => r.user_id)), [data])
  const active = users.filter((u) => u.active)
  if (!data) return error ? <div className="p-3 rounded-xl border border-red-500/30 bg-red-500/10 text-red-700 text-xs">{error}</div> : <p className="text-xs text-mute flex items-center gap-2"><Loader2 className="w-3.5 h-3.5 animate-spin" />Caricamento…</p>

  return (
    <div className="space-y-8">
      <Outbox mails={mails} busy={busy === 'mail'} onDone={(id, mail) => act('mail', () => api.accessMailSent(id, mail))} />
      <People />
      {error && <div className="p-3 rounded-xl border border-red-500/30 bg-red-500/10 text-red-700 text-xs">{error}</div>}

      {!data.counts?.open && <><div className="card p-6 grid sm:grid-cols-3 gap-6 items-start">
        <Big label="Da decidere" value={pending.length} tone={pending.length ? 'text-ink' : 'text-mute'} note={pending.length ? 'scegli il livello e approva' : 'nessuna richiesta in attesa'} />
        <Big label="E-mail da inviare" value={mails.length} tone={mails.length ? 'text-ink' : 'text-mute'} note={mails.length ? 'già scritte, mancano solo da spedire' : 'tutto inviato'} />
        <div><span className="label block mb-1.5">Utenti attivi per livello</span><Donut size={64} center={active.length} parts={[{ label: 'Utenti', value: active.filter((u) => u.role === 'USER').length }, { label: 'Manager', value: active.filter((u) => u.role === 'MANAGER').length }]} /></div>
      </div>

      <section className="card p-5">
        <ChartTitle>Richieste di accesso</ChartTitle>
        {pending.length === 0
          ? <p className="text-sm text-ink-2">Nessuna richiesta da decidere.</p>
          : pending.map((r) => <Pending key={r.id} r={r} levels={data.levels} busy={busy === r.id} onApprove={(id, level) => act(id, () => api.approveAccess(id, level))} onReject={(id, reason) => act(id, () => api.rejectAccess(id, reason))} />)}
      </section></>}

      {done.length > 0 && (
        <section>
          <button onClick={() => setShowDone(!showDone)} className="text-xs text-ink-2 hover:text-ink inline-flex items-center gap-1">{showDone ? <ChevronDown className="w-3 h-3" /> : <ChevronRight className="w-3 h-3" />}Richieste già chiuse ({done.length})</button>
          {showDone && (
            <ul className="mt-2 divide-y divide-line text-xs">
              {done.map((r) => <li key={r.id} className="py-2 flex flex-wrap gap-x-3"><span className="font-medium">{r.name}</span><span className="text-ink-2">{r.email}</span><span>{r.status === 'APPROVED' ? `approvato · ${r.level_label}` : 'rifiutato'}</span><span className="text-mute font-mono ml-auto">{fmtTs(r.decided_at)}</span></li>)}
            </ul>
          )}
        </section>
      )}

      <section>
        <ChartTitle>Utenti</ChartTitle>
        <Users me={me} list={users} hideIds={hidden} reload={load} />
      </section>
    </div>
  )
}
