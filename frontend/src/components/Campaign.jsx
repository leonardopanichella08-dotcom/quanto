import React, { useEffect, useState } from 'react'
import { Loader2, Megaphone } from 'lucide-react'
import { api } from '../lib/api'
import { SectionTitle } from './ui'
import { quanti } from '../lib/format'

const STATUS = { NUOVA: 'Richiesta inviata', IN_CORSO: 'In corso', CHIUSA: 'Chiusa' }
const DAYS = [15, 30, 60, 90]

/** Nel profilo dello studio: chiede a QUANTO una campagna. Per ora parte solo la richiesta. */
export function CampaignCard({ me }) {
  const [list, setList] = useState([])
  const [f, setF] = useState(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState(null)
  useEffect(() => { api.campaigns().then(setList).catch(() => {}) }, [])
  const open = list.find((x) => x.status !== 'CHIUSA')
  const send = async (e) => {
    e.preventDefault(); setBusy(true); setError(null)
    try { const r = await api.requestCampaign(f); setList([r, ...list]); setF(null) } catch (err) { setError(err.message) } finally { setBusy(false) }
  }
  return (
    <div className="card p-6 space-y-4 max-w-3xl">
      <div><SectionTitle icon={Megaphone}>Trova nuovi clienti</SectionTitle><p className="text-xs text-ink-2 mt-1">QUANTO può fare una campagna sui propri profili, con i recapiti del tuo studio e per un tempo definito.</p></div>
      {open && <p className="text-sm text-ink"><strong>{STATUS[open.status]}.</strong> {open.audience}, {open.area}, {quanti(open.days, 'giorno', 'giorni')}.{open.status === 'NUOVA' && ' Ti contattiamo noi: senza il tuo accordo non parte nulla.'}</p>}
      {!open && !f && <button className="btn-primary" onClick={() => setF({ audience: '', area: '', days: 30, note: '' })}>Invia richiesta di campagna marketing tramite QUANTO</button>}
      {!open && f && (
        <form onSubmit={send} className="space-y-3">
          <div className="grid sm:grid-cols-2 gap-3">
            <label className="space-y-1"><span className="label">A chi ti rivolgi</span><input className="field" required maxLength={300} value={f.audience} onChange={(e) => setF({ ...f, audience: e.target.value })} placeholder="es. ristoranti, chi vuole aprire" /></label>
            <label className="space-y-1"><span className="label">In quale zona</span><input className="field" required maxLength={200} value={f.area} onChange={(e) => setF({ ...f, area: e.target.value })} placeholder="es. provincia di Bari" /></label>
            <label className="space-y-1"><span className="label">Per quanto tempo</span><select className="field" value={f.days} onChange={(e) => setF({ ...f, days: Number(e.target.value) })}>{DAYS.map((d) => <option key={d} value={d}>{quanti(d, 'giorno', 'giorni')}</option>)}</select></label>
            <label className="space-y-1"><span className="label">Note (facoltative)</span><input className="field" maxLength={1000} value={f.note} onChange={(e) => setF({ ...f, note: e.target.value })} /></label>
          </div>
          <p className="text-xs text-ink-2">Con la richiesta QUANTO riceve: {[me.studio_name || me.name, me.email, me.phone || 'telefono da aggiungere qui sopra'].join(' · ')}. Li pubblichiamo solo dopo il tuo accordo sulla campagna.</p>
          <div className="flex gap-2"><button className="btn-primary" disabled={busy}>{busy && <Loader2 className="w-3.5 h-3.5 animate-spin" />}Invia la richiesta</button><button type="button" className="btn" onClick={() => setF(null)}>Annulla</button></div>
        </form>
      )}
      {error && <p className="text-xs text-red-700" role="alert">{error}</p>}
    </div>
  )
}

/** Nel Quartier Generale: le richieste degli studi e il loro stato. */
export function CampaignRequests() {
  const [list, setList] = useState(null)
  const [error, setError] = useState(null)
  useEffect(() => { api.campaignsAll().then(setList).catch((e) => setError(e.message)) }, [])
  const set = async (id, status) => {
    try { const r = await api.campaignStatus(id, status); setList((l) => l.map((x) => (x.id === id ? r : x))) } catch (e) { setError(e.message) }
  }
  if (error) return <p className="text-xs text-red-700">{error}</p>
  if (!list?.length) return null
  return (
    <section className="space-y-2">
      <h3 className="text-sm font-semibold text-ink">Campagne chieste dagli studi</h3>
      {list.map((x) => (
        <div key={x.id} className="card p-4 flex flex-wrap items-center gap-3">
          <div className="min-w-0 flex-1 text-xs text-ink-2"><p className="text-sm font-medium text-ink">{x.studio_name}</p><p>{x.audience} · {x.area} · {quanti(x.days, 'giorno', 'giorni')}</p><p>{x.email} · {x.phone}</p>{x.note && <p>{x.note}</p>}</div>
          <select className="field !w-auto" aria-label={`Stato della richiesta di ${x.studio_name}`} value={x.status} onChange={(e) => set(x.id, e.target.value)}>{Object.entries(STATUS).map(([k, l]) => <option key={k} value={k}>{k === 'NUOVA' ? 'Nuova' : l}</option>)}</select>
        </div>
      ))}
    </section>
  )
}
