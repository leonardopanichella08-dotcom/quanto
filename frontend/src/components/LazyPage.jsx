import React, { Suspense, lazy } from 'react'
import { Loader2 } from 'lucide-react'

// Le pagine che servono solo ad alcuni (homepage, presentazione, Quartier Generale) si scaricano quando si aprono: il primo caricamento pesa meno.
// Dopo una pubblicazione i pezzi vecchi non esistono più: chi aveva la pagina aperta ricarica una volta da solo, poi legge un messaggio con «Ricarica».
const KEY = 'quanto_ricaricata'

function Missing() {
  return (
    <div className="min-h-[50vh] flex flex-col items-center justify-center gap-3 p-6 text-center text-sm text-ink-2">
      <p>Non riesco a caricare questa pagina. Forse QUANTO è stato appena aggiornato, o la connessione si è interrotta.</p>
      <button type="button" className="btn-primary" onClick={() => window.location.reload()}>Ricarica la pagina</button>
    </div>
  )
}

export function lazyPage(load) {
  const Lazy = lazy(() => load()
    .then((m) => { try { sessionStorage.removeItem(KEY) } catch { /* sessionStorage non disponibile */ } return m })
    .catch(() => {
      let tried = true
      try { tried = sessionStorage.getItem(KEY) === '1'; if (!tried) sessionStorage.setItem(KEY, '1') } catch { /* idem: niente ricarica automatica */ }
      if (!tried) { window.location.reload(); return new Promise(() => {}) }
      return { default: Missing }
    }))
  return function LazyPage(props) { return <Page><Lazy {...props} /></Page> }
}

export function Page({ children }) {
  return (
    <Suspense fallback={<div className="min-h-[50vh] flex items-center justify-center" role="status" aria-label="Caricamento"><Loader2 className="w-5 h-5 animate-spin text-ink-3" /></div>}>
      {children}
    </Suspense>
  )
}
