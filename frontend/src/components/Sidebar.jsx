import React, { useEffect, useState } from 'react'
import { Briefcase, Building2, ChevronDown, Infinity as InfinityIcon, LogOut, Menu, MessageCircle, Plus, X } from 'lucide-react'
import { Wordmark } from './ui'
import { api } from '../lib/api'
import { CreditsRing } from './CreditsBadge'
import { fmtTok, useTokens } from './Tokens'

const Item = ({ id, label, Icon, tab, onGo, extra }) => (
  <button className="nav-item" aria-current={tab === id ? 'page' : undefined} onClick={() => onGo(id)}>
    <Icon className="w-4 h-4 shrink-0" /><span className="truncate">{label}</span>{extra}
  </button>
)

function Group({ title, children }) {
  return (
    <div className="space-y-0.5">
      {title && <p className="px-3 pb-1 text-[11px] font-medium text-mute">{title}</p>}
      {children}
    </div>
  )
}

/** Il lavoro attivo: l'azienda cliente su cui lavora lo studio. Tutte le pagine di lavoro mostrano i dati di quest'azienda. */
function Workspace({ clients, clientId, onChange, onNew }) {
  if (!clients) return <div className="h-14 rounded-lg bg-field animate-pulse" aria-hidden="true" />
  if (clients.length === 0) {
    return <button className="w-full flex items-center gap-2 px-3 py-2.5 rounded-lg border border-dashed border-line-strong text-[13px] text-ink-2 hover:bg-field" onClick={onNew}><Plus className="w-4 h-4" />Aggiungi il primo cliente</button>
  }
  const current = clients.find((c) => c.id === clientId)
  return (
    <label className="block relative">
      <span className="px-1 pb-1 block text-[11px] font-medium text-mute">Cliente</span>
      <div className="relative">
        <Briefcase className="w-4 h-4 text-mute absolute left-3 top-1/2 -translate-y-1/2 pointer-events-none" />
        <select aria-label="Lavoro attivo" value={clientId || ''} onChange={(e) => (e.target.value === '__new' ? onNew() : onChange(Number(e.target.value)))}
          className="no-arrow field !pl-9 !pr-8 font-medium truncate">
          {clients.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
          <option value="__new">+ Nuovo cliente…</option>
        </select>
        <ChevronDown className="w-3.5 h-3.5 text-mute absolute right-3 top-1/2 -translate-y-1/2 pointer-events-none" />
      </div>
      {current && <p className="px-1 pt-1 text-[11px] text-mute truncate">{[current.ateco_code && `ATECO ${current.ateco_code}`, current.region].filter(Boolean).join(' · ') || 'Profilo da completare'}</p>}
    </label>
  )
}

function Credits({ onClick }) {
  const [t] = useTokens()
  if (!t) return null
  const pct = t.exempt || !t.charging ? 100 : Math.max(0, Math.min(100, Math.round((t.balance / t.cap) * 100)))
  if (t.unlimited) {
    const later = t.saved_for_later > 0 ? ` · ${fmtTok(t.saved_for_later)} da parte` : ''
    return (
      <button onClick={onClick} className="w-full flex items-center gap-2.5 px-3 py-2 rounded-xl hover:bg-tint text-left" title="Oggi QUANTO è gratuito: nessun token viene scalato. I premi del Confronto si mettono da parte per quando i token conteranno.">
        <span className="w-7 h-7 rounded-full bg-tint-2 flex items-center justify-center text-ink-2 shrink-0" aria-hidden="true"><InfinityIcon className="block w-4 h-4" /></span>
        <span className="min-w-0"><span className="block text-[12px] font-medium text-ink">Token illimitati</span>
          <span className="block text-[11px] text-mute truncate">{t.exempt ? 'account del titolare' : `gratis per ora${later}`}</span></span>
      </button>
    )
  }
  return (
    <button onClick={onClick} className="w-full flex items-center gap-2.5 px-3 py-2 rounded-xl hover:bg-tint text-left" title={t.exempt ? 'Account del titolare: nessun consumo' : `${fmtTok(t.balance)} token · ${fmtTok(t.included)} del mese, ${fmtTok(t.extra)} che non scadono`}>
      <CreditsRing pct={pct} size={22} />
      <span className="min-w-0"><span className={`block text-[12px] font-medium tabular-nums ${t.empty ? 'text-red-700' : t.low ? 'text-amber-700' : 'text-ink'}`}>{t.exempt ? 'Token illimitati' : !t.charging ? 'Prova gratuita' : `${fmtTok(t.balance)} token`}</span>
        <span className="block text-[11px] text-mute">{t.exempt ? 'account del titolare' : !t.charging ? 'nulla viene scalato' : t.empty ? 'ricarica per consegnare' : `${t.monthly} nuovi ogni mese`}</span></span>
    </button>
  )
}

/** Menu di gestione a sinistra: lavoro attivo, pagine di lavoro, archivio, profilo e crediti dello studio. */
export default function Sidebar({ onAssistant, user, isOwner, tab, onGo, clients, clientId, onClient, onNewClient, onLogout, groups, footer, open, onClose }) {
  const body = (
    <div className="h-full flex flex-col gap-5 px-3 py-4 overflow-y-auto">
      <div className="flex items-center gap-2.5 px-1">
        <Wordmark height={18} className="text-ink" />
        <button className="md:hidden ml-auto btn !px-2 !py-1.5" onClick={onClose} aria-label="Chiudi il menu"><X className="w-4 h-4" /></button>
      </div>
      <Workspace clients={clients} clientId={clientId} onChange={onClient} onNew={onNewClient} />
      {clients?.length > 0 && <button className="btn w-full justify-center -mt-2" onClick={onNewClient}>+ Nuovo cliente</button>}
      {onAssistant && (
        <button className="w-full flex items-center gap-2.5 px-3 py-2.5 rounded-xl bg-ink text-white text-[14px] font-medium hover:bg-ink/90" onClick={() => { onAssistant(); onClose?.() }}>
          <MessageCircle className="w-4 h-4 shrink-0" />Assistente
        </button>
      )}
      <nav className="flex-1 space-y-5" aria-label="Pagine">
        {groups.map((g) => (
          <Group key={g.title} title={g.title}>
            {g.items.map(([id, label, Icon]) => <Item key={id} id={id} label={label} Icon={Icon} tab={tab} onGo={onGo} />)}
          </Group>
        ))}
      </nav>
      <div className="space-y-0.5 border-t border-line pt-3">
        {footer.map(([id, label, Icon]) => <Item key={id} id={id} label={label} Icon={Icon} tab={tab} onGo={onGo} />)}
        {isOwner && <Item id="hq" label="Quartier Generale" Icon={Building2} tab={tab} onGo={onGo} />}
        <Credits onClick={() => onGo('profilo')} />
        <div className="flex items-center gap-2.5 px-3 pt-2">
          <span className="w-7 h-7 rounded-full bg-tint-2 flex items-center justify-center text-[11px] font-semibold text-ink-2 shrink-0">{(user.name || user.email).slice(0, 1).toUpperCase()}</span>
          <span className="min-w-0 flex-1"><span className="block text-[12px] font-medium text-ink truncate">{user.name}</span><span className="block text-[11px] text-mute truncate">{user.email}</span></span>
          <button onClick={onLogout} className="btn !px-2 !py-1.5" title="Esci" aria-label="Esci"><LogOut className="w-3.5 h-3.5" /></button>
        </div>
      </div>
    </div>
  )
  return (
    <>
      <aside className="hidden md:block w-64 shrink-0 bg-white/70 backdrop-blur-xl border-r border-line sticky top-0 h-screen">{body}</aside>
      {open && (
        <div className="md:hidden fixed inset-0 z-50 flex">
          <div className="absolute inset-0 bg-ink/30" onClick={onClose} aria-hidden="true" />
          <aside className="relative w-72 max-w-[85vw] bg-white h-full shadow-xl">{body}</aside>
        </div>
      )}
    </>
  )
}

export function MobileBar({ onOpen, onAssistant }) {
  return (
    <div className="md:hidden sticky top-0 z-40 flex items-center gap-3 bg-white border-b border-line px-4 py-2.5">
      <button className="btn !px-2 !py-1.5" onClick={onOpen} aria-label="Apri il menu"><Menu className="w-4 h-4" /></button>
      <Wordmark height={16} className="text-ink" />
      {onAssistant && <button className="ml-auto inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-ink text-white text-[13px] font-medium" onClick={onAssistant}><MessageCircle className="w-3.5 h-3.5" />Assistente</button>}
    </div>
  )
}
