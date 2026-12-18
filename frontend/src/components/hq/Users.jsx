import React, { useState } from 'react'
import { Loader2, Unlock, UserPlus } from 'lucide-react'
import { api } from '../../lib/api'
import { fmtTs } from '../../lib/format'
import { SectionTitle } from '../ui'

export default function Users({ me, list: all, hideIds, reload }) {
  const list = (all || []).filter((u) => !hideIds?.has(u.id))
  const [form, setForm] = useState({ email: '', name: '', password: '', role: 'USER' })
  const [error, setError] = useState(null)
  const [busy, setBusy] = useState(null)
  const [reset, setReset] = useState({})
  const [grant, setGrant] = useState({})
  const load = reload
  const act = async (id, fn) => { setBusy(id); setError(null); try { await fn(); await load() } catch (e) { setError(e.message) } finally { setBusy(null) } }
  const set = (k) => (e) => setForm({ ...form, [k]: e.target.value })
  return (
    <div className="space-y-5">
      {error && <div className="p-3 rounded-xl border border-red-500/30 bg-red-500/10 text-red-700 text-xs">{error}</div>}
      <details className="card p-6 group">
        <summary className="cursor-pointer list-none"><SectionTitle icon={UserPlus}>Crea un utente a mano</SectionTitle></summary>
        <div className="space-y-3 mt-3">
        <p className="text-xs text-ink-2">Di norma gli utenti arrivano dalle richieste di accesso. Qui ne crei uno tu: comunica la password iniziale (almeno 12 caratteri, lettere e numeri). L’utente può cambiarla dal suo profilo.</p>
        <div className="grid md:grid-cols-4 gap-3 text-xs">
          <label className="space-y-1"><span className="label">E-mail</span><input className="field" type="email" value={form.email} onChange={set('email')} /></label>
          <label className="space-y-1"><span className="label">Nome</span><input className="field" value={form.name} onChange={set('name')} /></label>
          <label className="space-y-1"><span className="label">Password iniziale</span><input className="field" type="password" autoComplete="new-password" value={form.password} onChange={set('password')} /></label>
          <label className="space-y-1"><span className="label">Ruolo</span><select className="field" value={form.role} onChange={set('role')}><option value="USER">Utente</option><option value="MANAGER">Manager</option></select></label>
        </div>
        <button className="btn-primary" disabled={!form.email || !form.name || form.password.length < 12 || busy === 'new'}
          onClick={() => act('new', async () => { await api.createUser(form); setForm({ email: '', name: '', password: '', role: 'USER' }) })}>Crea utente</button>
        </div>
      </details>
      <div className="card p-6 space-y-3">
        <SectionTitle>Utenti ({list.length})</SectionTitle>
        {list.map((u) => (
          <div key={u.id} className="px-5 py-4 rounded-2xl bg-field text-[13px] flex flex-wrap items-center gap-x-3 gap-y-2">
            <span className="font-medium text-ink">{u.name}</span><span className="text-ink-2">{u.email}</span>
            <span className={`tag ${u.role === 'MANAGER' ? 'text-brand-ink border-brand/60' : 'text-ink-2 border-line-strong'}`}>{u.role === 'MANAGER' ? 'Manager' : 'Utente'}</span>
            {!u.active && <span className="text-red-700">disattivato</span>}
            {u.locked && <span className="text-amber-700">bloccato</span>}
            <span className="text-mute">{u.last_login_at ? `ultimo accesso ${fmtTs(u.last_login_at)}` : 'mai entrato'}</span>
            <span className="ml-auto flex flex-wrap items-center gap-2">
              {u.locked && <button className="btn !py-1" onClick={() => act(u.id, () => api.patchUser(u.id, { unlock: true }))}><Unlock className="w-3 h-3" />Sblocca</button>}
              <input className="field !w-40 !py-1" type="password" autoComplete="new-password" placeholder="Nuova password" value={reset[u.id] || ''} onChange={(e) => setReset({ ...reset, [u.id]: e.target.value })} />
              <span className="inline-flex items-center gap-1"><input className="field !w-20 !py-1 text-right" inputMode="numeric" placeholder="Token" value={grant[u.id] || ''} onChange={(e) => setGrant({ ...grant, [u.id]: e.target.value.replace(/[^0-9]/g, '') })} aria-label={`Token da accreditare a ${u.name}`} />
                <button className="btn !py-1" disabled={!Number(grant[u.id]) || busy === u.id} onClick={() => act(u.id, async () => { await api.grantTokens(u.id, Number(grant[u.id]), 'ricarica elaborata dal titolare'); setGrant({ ...grant, [u.id]: '' }) })}>Accredita</button></span>
              <button className="btn !py-1" disabled={(reset[u.id] || '').length < 12 || busy === u.id} onClick={() => act(u.id, async () => { await api.patchUser(u.id, { new_password: reset[u.id] }); setReset({ ...reset, [u.id]: '' }) })}>Reimposta</button>
              <button className="btn !py-1" disabled={busy === u.id || u.id === me?.id} onClick={() => act(u.id, () => api.patchUser(u.id, { active: !u.active }))}>{busy === u.id ? <Loader2 className="w-3 h-3 animate-spin" /> : null}{u.active ? 'Disattiva' : 'Riattiva'}</button>
            </span>
          </div>
        ))}
      </div>
    </div>
  )
}
