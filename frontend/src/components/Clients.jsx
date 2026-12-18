import React, { useState } from 'react'
import { Briefcase, Pencil, Plus, Trash2 } from 'lucide-react'
import { api } from '../lib/api'
import { fmtNum } from '../lib/format'

/** Quando serve un lavoro attivo e non c'è. */
export function NeedClient({ onGo }) {
  return (
    <div className="card p-8 text-center space-y-3 max-w-xl mx-auto">
      <Briefcase className="w-8 h-8 text-mute mx-auto" />
      <h3 className="font-semibold text-base">Aggiungi il primo cliente</h3>
      <p className="text-xs text-ink-2 leading-relaxed">Una domanda alla volta. Bastano un paio di minuti.</p>
      <button className="btn-primary" onClick={onGo}>Nuovo cliente</button>
    </div>
  )
}

/** I lavori dello studio: una scheda per azienda cliente, con a che punto è. */
/* I lavori salvati del cliente, con il loro nome. Le memorie di servizio (cosa l'agente ha già mostrato…) non interessano a chi legge e non si elencano. */
const SAVED = { allocation: 'allocazione', allocation_measures: 'agevolazioni scelte', budget: 'budget', confronto: 'confronto', 'budget-set': 'budget dei bandi', 'aids-register': 'aiuti ricevuti', 'project-ideas': 'idee di progetto', 'new-business': 'nuova impresa', application: 'candidatura' }
const savedNames = (c) => c.saved.map((s) => SAVED[s.key]).filter(Boolean)

export function ClientsPanel({ clients, clientId, onSelect, onChanged, onNew }) {
  const [error, setError] = useState(null)
  const [renaming, setRenaming] = useState(null)

  const rename = async (c) => {
    const n = window.prompt('Nuovo nome del lavoro', c.name)
    if (n == null || !n.trim() || n.trim() === c.name) return
    try { await api.patchClient(c.id, { name: n.trim() }); await onChanged(clientId) } catch (err) { setError(err.message) }
  }
  const remove = async (c) => {
    const typed = window.prompt(`Eliminare «${c.name}» con profilo, bilanci, documenti e risultati salvati? I template di budget restano.\n\nPer confermare riscrivi il nome del lavoro:`)
    if (typed == null) return
    try { await api.deleteClient(c.id, typed); await onChanged(c.id === clientId ? null : clientId) } catch (err) { setError(err.message) }
  }

  return (
    <div className="space-y-4" id="lavori">
      <div className="flex flex-wrap items-center gap-3">
        <h3 className="font-semibold text-lg flex-1">I tuoi clienti</h3>
        <button className="btn-primary" onClick={onNew}><Plus className="w-3.5 h-3.5" />Nuovo cliente</button>
      </div>
      {error && <p className="text-xs text-red-700">{error}</p>}
      {clients && clients.length === 0 && <div className="p-4 rounded-2xl border border-dashed border-line-strong text-xs text-ink-2">Nessun cliente ancora. Premi «Nuovo cliente» e rispondi alle domande.</div>}
      <div className="grid md:grid-cols-2 xl:grid-cols-3 gap-3">
        {(clients || []).map((c) => {
          const on = c.id === clientId
          return (
            <div key={c.id} className={`rounded-2xl border p-5 flex flex-col gap-3 ${on ? 'border-ink bg-white' : 'border-transparent bg-field'}`}>
              <div className="flex items-start gap-2">
                <div className="min-w-0 flex-1"><p className="text-sm font-semibold text-ink break-words">{c.name}</p>
                  <p className="text-[11px] text-mute">{[c.ateco_code && `ATECO ${c.ateco_code}`, c.region, c.size].filter(Boolean).join(' · ') || 'Profilo da completare'}</p></div>
                {on && <span className="tag bg-ink text-white">In uso</span>}
              </div>
              <div className="flex flex-wrap gap-x-4 gap-y-1 text-[11px] text-ink-2">
                <span>Profilo {fmtNum(c.completeness_pct, 0)}%</span>
                <span>{c.new_business && !c.last_year ? 'Nuova impresa' : c.last_year ? `${c.document_label === 'dichiarazione dei redditi' ? 'Ultima dichiarazione' : 'Ultimo bilancio'} ${c.last_year}` : `Nessuna ${c.document_label || 'bilancio'}`.replace('Nessuna bilancio', 'Nessun bilancio')}</span>
                <span>{c.documents} {c.documents === 1 ? 'documento' : 'documenti'}</span>
                {savedNames(c).length > 0 && <span className="w-full">Salvati: {savedNames(c).join(', ')}</span>}
              </div>
              <div className="flex items-center gap-1 mt-auto pt-1">
                {!on && <button className="btn" onClick={() => onSelect(c.id)}>Apri</button>}
                <span className="flex-1" />
                <button className="p-2 rounded-full text-mute hover:text-ink hover:bg-tint transition" onClick={() => rename(c)} title="Rinomina" aria-label={`Rinomina ${c.name}`}><Pencil className="w-3.5 h-3.5" /></button>
                <button className="p-2 rounded-full text-mute hover:text-red-700 hover:bg-tint transition" onClick={() => remove(c)} title="Elimina" aria-label={`Elimina ${c.name}`}><Trash2 className="w-3.5 h-3.5" /></button>
              </div>
            </div>
          )
        })}
      </div>
    </div>
  )
}
