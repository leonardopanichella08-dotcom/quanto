import React, { useEffect, useState } from 'react'
import { Download, Loader2 } from 'lucide-react'
import { api, download } from '../lib/api'

/** Riassunto e dossier di QUANTO, nella Guida e nel Quartier Generale: il server li genera al momento, quindi sono sempre l'ultima versione. */
export default function QuantoDocs() {
  const [docs, setDocs] = useState(null)
  const [busy, setBusy] = useState(null)
  const [error, setError] = useState(null)
  useEffect(() => { api.documents().then(setDocs).catch((e) => setError(e.message)) }, [])
  const save = async (key) => {
    setBusy(key); setError(null)
    try { const f = await api.documentPdf(key); download(f.blob, f.name) } catch (e) { setError(e.message) } finally { setBusy(null) }
  }
  const last = docs?.[0]
  return (
    <div className="space-y-3">
      {last && <p className="text-xs text-ink-2">Si generano quando li scarichi: sono sempre aggiornati. Ultima modifica compresa: «{last.last_change}»{last.last_change_on ? ` (${last.last_change_on})` : ''}.</p>}
      <div className="grid sm:grid-cols-2 gap-3 max-w-3xl">
        {(docs || []).map((d) => (
          <div key={d.key} className="card p-4 flex flex-col items-start gap-2">
            <p className="text-sm font-semibold">{d.title}</p>
            <p className="text-xs text-ink-2 leading-relaxed flex-1">{d.what}</p>
            <button type="button" className="btn" onClick={() => save(d.key)} disabled={!!busy}>
              {busy === d.key ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Download className="w-3.5 h-3.5" />}{busy === d.key ? 'Lo preparo…' : 'Scarica il PDF'}
            </button>
          </div>
        ))}
      </div>
      {error && <p className="text-xs text-red-700">{error}</p>}
    </div>
  )
}
