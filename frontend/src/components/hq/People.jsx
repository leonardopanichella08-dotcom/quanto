import React, { useEffect, useMemo, useState } from 'react'
import { Download, Loader2 } from 'lucide-react'
import { api } from '../../lib/api'
import { fmtTs, quanti } from '../../lib/format'
import { csvText } from '../../lib/csv'
import { Big, ChartTitle } from './charts'

/* Iscritti (accesso libero, dicembre 2026): chi è entrato, come contattarlo, quanto usa QUANTO e quanti token ha messo da parte
   pubblicando budget nel Confronto. I token messi da parte varranno quando i token conteranno: oggi è tutto gratis. */

const tok = (n) => Number(n || 0).toLocaleString('it-IT', { useGrouping: 'always', maximumFractionDigits: 1 })

const csv = (rows) => {
  const head = ['Nome', 'E-mail', 'Telefono', 'Studio', 'Iscritto il', 'Informativa accettata', 'Da dove', 'Dispositivo', 'Accessi', 'Operazioni', 'Clienti', 'Budget pubblicati', 'Token futuri', 'Ultima attività', 'Tutorial visto']
  return csvText([head, ...rows.map((p) => [p.name, p.email, p.phone, p.studio, p.signed_up_at, p.privacy_accepted_at, p.source, p.device, p.logins, p.actions, p.clients, p.published, p.future_tokens, p.last_seen_at, p.tutorial_seen ? 'sì' : 'no'])])
}

export default function People() {
  const [data, setData] = useState(null)
  const [error, setError] = useState(null)
  const [q, setQ] = useState('')
  useEffect(() => { api.people().then(setData).catch((e) => setError(e.message)) }, [])
  const rows = useMemo(() => {
    const s = q.trim().toLowerCase()
    return (data?.people || []).filter((p) => !s || [p.name, p.email, p.studio, p.phone].some((x) => (x || '').toLowerCase().includes(s)))
  }, [data, q])
  if (error) return <div className="p-3 rounded-xl border border-red-500/30 bg-red-500/10 text-red-700 text-xs">{error}</div>
  if (!data) return <p className="text-xs text-mute flex items-center gap-2"><Loader2 className="w-3.5 h-3.5 animate-spin" />Caricamento…</p>
  const t = data.totals
  const save = () => {
    const url = URL.createObjectURL(new Blob([csv(rows)], { type: 'text/csv;charset=utf-8' }))
    const a = document.createElement('a'); a.href = url; a.download = `iscritti-quanto-${new Date().toISOString().slice(0, 10)}.csv`; a.click(); URL.revokeObjectURL(url)
  }
  return (
    <section className="card p-6 space-y-6">
      <div className="flex flex-wrap items-center gap-3 [&>div:first-child]:mb-0">
        <ChartTitle>Iscritti</ChartTitle>
        <span className="text-xs text-mute">Accesso libero{data.free ? ' · tutto gratuito, token illimitati' : ''}. Lo vedi solo tu.</span>
        <button className="btn ml-auto" onClick={save} disabled={!rows.length}><Download className="w-3.5 h-3.5" />Scarica CSV</button>
      </div>
      <div className="grid grid-cols-2 sm:grid-cols-4 gap-6">
        <Big label="Iscritti" value={t.people} note={`${t.with_phone} con telefono`} />
        <Big label="Attivi in 7 giorni" value={t.active_7d} />
        <Big label="Budget pubblicati" value={t.published} note="nel Confronto, per tutti" />
        <Big label="Token futuri" value={tok(t.future_tokens)} note="premi messi da parte: varranno quando i token conteranno" />
      </div>
      <input className="field max-w-xs" placeholder="Cerca per nome, e-mail, studio o telefono" value={q} onChange={(e) => setQ(e.target.value)} />
      {rows.length === 0 ? <p className="text-sm text-ink-2">Ancora nessun iscritto. Quando qualcuno preme «Entra gratis» sul sito, lo trovi qui.</p> : (
        <div className="overflow-x-auto -mx-6 px-6">
          <table className="w-full text-[13px] min-w-[640px]">
            <thead><tr className="text-left text-mute border-b border-line">
              {['Chi', 'Contatti', 'Iscritto', 'Uso', 'Token futuri'].map((h) => <th key={h} className="py-2 pr-3 font-medium">{h}</th>)}
            </tr></thead>
            <tbody className="divide-y divide-line">
              {rows.map((p) => (
                <tr key={p.id} className="align-top">
                  <td className="py-3 pr-4"><span className="block font-medium text-ink">{p.name}</span><span className="text-mute">{p.studio || '—'}</span></td>
                  <td className="py-3 pr-4"><a className="block underline decoration-line-strong" href={`mailto:${p.email}`}>{p.email}</a>{p.phone ? <a className="text-ink-2" href={`tel:${p.phone.replace(/\s/g, '')}`}>{p.phone}</a> : <span className="text-mute">senza telefono</span>}</td>
                  <td className="py-3 pr-4 tabular-nums whitespace-nowrap">{fmtTs(p.signed_up_at)}<span className="block text-mute">{[p.source && `da ${p.source}`, p.device].filter(Boolean).join(' · ')}</span>{!p.active && <span className="block text-amber-700">non attivo</span>}</td>
                  <td className="py-3 pr-4 text-ink-2 whitespace-nowrap">{quanti(p.logins, 'accesso', 'accessi')} · {quanti(p.actions, 'operazione', 'operazioni')}<span className="block text-mute">{quanti(p.clients, 'cliente', 'clienti')} · tutorial {p.tutorial_seen ? 'visto' : 'non visto'}</span>{p.last_seen_at && <span className="block text-mute">ultima attività {fmtTs(p.last_seen_at)}</span>}</td>
                  <td className="py-3 pr-4 whitespace-nowrap"><span className={`font-semibold ${p.future_tokens ? 'text-emerald-700' : 'text-mute'}`}>+{tok(p.future_tokens)}</span><span className="block text-mute">{quanti(p.published, 'pubblicato', 'pubblicati')}</span></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  )
}
