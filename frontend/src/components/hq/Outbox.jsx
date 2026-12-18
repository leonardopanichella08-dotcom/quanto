import React, { useEffect, useState } from 'react'
import { ArrowRight, Check, Copy, Loader2, Mail } from 'lucide-react'
import { fmtTs } from '../../lib/format'

/* Le e-mail da mandare agli iscritti, una alla volta e nello stesso riquadro: chi è, la bozza da correggere, «Apri nella posta», «L'ho inviata» e si passa
   alla prossima. QUANTO non spedisce da solo: il titolare vede ogni messaggio prima che parta. L'elenco arriva dal server (access.outbox). */
const KIND = { BENVENUTO: 'Benvenuto', APPROVED: 'Accesso approvato', REJECTED: 'Accesso non attivato' }
const crlf = (t) => t.replace(/\r?\n/g, '\r\n')             // i programmi di posta di Windows vogliono il ritorno a capo completo
const mailto = (m) => `mailto:${encodeURIComponent(m.email)}?subject=${encodeURIComponent(m.subject)}&body=${encodeURIComponent(crlf(m.body))}`

function CopyButton({ text, label }) {
  const [ok, setOk] = useState(false)
  const run = async () => { try { await navigator.clipboard.writeText(text); setOk(true); setTimeout(() => setOk(false), 1600) } catch { /* appunti non disponibili: il testo si seleziona a mano */ } }
  return <button type="button" onClick={run} aria-label={`Copia ${label}`} title={`Copia ${label}`} className="p-2 rounded-full text-mute hover:text-ink hover:bg-tint transition shrink-0">{ok ? <Check className="w-4 h-4 text-emerald-700" /> : <Copy className="w-4 h-4" />}</button>
}

export default function Outbox({ mails, busy, onDone }) {
  const [id, setId] = useState(null)
  const [drafts, setDrafts] = useState({})                  // le correzioni restano se si passa a un altro destinatario e si torna
  const [opened, setOpened] = useState({})
  const [done, setDone] = useState(0)
  const at = Math.max(0, mails.findIndex((m) => m.id === id))
  const base = mails[at]
  useEffect(() => { if (base && base.id !== id) setId(base.id) }, [base, id])
  if (!base) {
    return done > 0 ? <section className="card p-6 text-sm text-ink-2 flex items-center gap-2" role="status"><Check className="w-4 h-4 text-emerald-700 shrink-0" />Finito: nessuna e-mail da inviare.</section> : null
  }
  const m = { ...base, ...drafts[base.id] }
  const edit = (k) => (e) => setDrafts((d) => ({ ...d, [base.id]: { ...d[base.id], [k]: e.target.value } }))
  const close = async (sent) => { if (await onDone(m.id, sent ? { subject: m.subject, body: m.body } : { sent: false })) { setDone((n) => n + 1); setId(null) } }
  const who = [['Nome', m.name], ['E-mail', m.email], ['Studio', m.studio || 'non indicato'], ['Telefono', m.phone || 'non indicato'], ['Iscritto il', fmtTs(m.requested_at)]]
  return (
    <section className="card p-6 space-y-6" aria-label="E-mail da inviare">
      <div className="flex flex-wrap items-start gap-x-4 gap-y-1">
        <div className="min-w-0 flex-1">
          <h3 className="text-[15px] font-semibold tracking-tight">E-mail da inviare</h3>
          <p className="text-[13px] text-ink-2 mt-0.5">Le bozze sono pronte. Aprila nella tua posta, controllala e inviala: QUANTO non spedisce da solo.</p>
        </div>
        <span className="text-[13px] text-mute tabular-nums">{at + 1} di {mails.length}</span>
      </div>
      {mails.length > 1 && (
        <div className="flex gap-2 overflow-x-auto -mx-6 px-6" role="tablist" aria-label="Destinatari">
          {mails.map((x) => <button key={x.id} type="button" role="tab" aria-selected={x.id === base.id} onClick={() => setId(x.id)} className={`px-3.5 py-2 rounded-full text-xs font-medium whitespace-nowrap transition ${x.id === base.id ? 'bg-ink text-white' : 'bg-tint text-ink-2 hover:text-ink'}`}>{x.name}</button>)}
        </div>
      )}
      <dl className="grid grid-cols-2 lg:grid-cols-5 gap-x-6 gap-y-4">
        {who.map(([k, v]) => <div key={k} className={`min-w-0 ${k === 'E-mail' ? 'col-span-2 lg:col-span-1' : ''}`}><dt className="label">{k}</dt><dd className="text-[13px] text-ink break-words mt-0.5">{v}</dd></div>)}
      </dl>
      <div className="rounded-2xl bg-field p-5 space-y-4">
        <p className="flex items-center gap-2 text-[13px]"><span className="text-mute w-16 shrink-0">A</span><span className="flex-1 min-w-0 break-all text-ink">{m.email}</span><CopyButton text={m.email} label="l’indirizzo" /></p>
        <label className="flex items-center gap-2 text-[13px] border-t border-line pt-3"><span className="text-mute w-16 shrink-0">Oggetto</span><input className="flex-1 min-w-0 bg-transparent outline-none text-ink font-medium" maxLength={200} value={m.subject} onChange={edit('subject')} /><CopyButton text={m.subject} label="l’oggetto" /></label>
        <div className="border-t border-line pt-3 flex items-start gap-2">
          <textarea aria-label="Testo dell’e-mail" className="flex-1 min-w-0 bg-transparent outline-none text-[13px] leading-relaxed text-ink resize-y [field-sizing:content]" rows={17} maxLength={8000} value={m.body} onChange={edit('body')} />
          <CopyButton text={m.body} label="il testo" />
        </div>
      </div>
      <div className="flex flex-wrap items-center gap-2">
        <a className={opened[m.id] ? 'btn' : 'btn-primary'} href={mailto(m)} onClick={() => setOpened((o) => ({ ...o, [m.id]: true }))}><Mail className="w-3.5 h-3.5" />{opened[m.id] ? 'Riapri nella posta' : 'Apri nella posta'}</a>
        <button type="button" className={opened[m.id] ? 'btn-primary' : 'btn'} disabled={busy} onClick={() => close(true)}>{busy ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Check className="w-3.5 h-3.5" />}L’ho inviata{mails.length > 1 ? ', prossima' : ''}{mails.length > 1 && <ArrowRight className="w-3.5 h-3.5" />}</button>
        <button type="button" className="text-[13px] text-ink-2 hover:text-ink px-3 py-2 sm:ml-auto" disabled={busy} onClick={() => close(false)}>Non inviare</button>
      </div>
      <p className="text-xs text-mute">{KIND[m.kind]}. Se la posta non si apre, copia indirizzo, oggetto e testo con i pulsanti a destra. Se il messaggio torna indietro, l’indirizzo è sbagliato.</p>
    </section>
  )
}
