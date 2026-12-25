import React, { useEffect, useState } from 'react'
import { CheckCircle2, CircleHelp, Loader2, XCircle } from 'lucide-react'
import { api } from '../lib/api'
import { quanti } from '../lib/format'

const VERDICT = {
  ADATTO: ['Tutti i requisiti provati', 'bg-emerald-500/15 text-emerald-700'],
  DA_CONFERMARE: ['Da confermare: non consigliato', 'bg-amber-500/15 text-amber-700'],
  NON_ADATTO: ['Non può chiederlo', 'bg-red-500/10 text-red-700'],
}
const ICON = { OK: [CheckCircle2, 'text-emerald-700'], FAIL: [XCircle, 'text-red-700'], UNKNOWN: [CircleHelp, 'text-amber-700'] }

function Row({ r, busy, onAnswer }) {
  const [Icon, color] = ICON[r.result]
  const answered = r.confirmed?.answer
  return (
    <li className="flex gap-2 py-1.5">
      <Icon className={`w-3.5 h-3.5 mt-0.5 shrink-0 ${color}`} />
      <div className="min-w-0 flex-1 space-y-1">
        <p className="text-xs text-ink-2 leading-relaxed break-words"><span className="font-medium text-ink">{r.label}:</span> {r.detail}</p>
        {r.confirmable && r.sig && (
          <div className="flex flex-wrap items-center gap-2">
            {!answered && <>
              <button className="btn !py-0.5 !text-[11px]" disabled={busy} onClick={() => onAnswer(r, 'SI')}>Sì, l’impresa lo soddisfa</button>
              <button className="btn !py-0.5 !text-[11px]" disabled={busy} onClick={() => onAnswer(r, 'NO')}>No</button>
            </>}
            {answered && <button className="link text-[11px]" disabled={busy} onClick={() => onAnswer(r, 'TOGLI')}>Ritira la risposta</button>}
          </div>
        )}
      </div>
    </li>
  )
}

/** La verifica dei requisiti di un bando per il cliente attivo: ogni requisito con la frase dell'ente. Uno smentito blocca il bando; uno non provato lo lascia «da confermare».
 *  ``onContinue``: il passo dopo (il budget), offerto solo se nessun requisito è smentito. ``onSkip``: saltare la verifica (facoltativa, ma è lo standard). */
export default function AdmissionCheck({ bandoId, onContinue, continueLabel = 'Continua al budget', onSkip, onChanged, onResult, compact = false }) {
  const [res, setRes] = useState(null)
  const [error, setError] = useState(null)
  const [busy, setBusy] = useState(false)
  const [showOk, setShowOk] = useState(false)

  useEffect(() => {
    let alive = true
    setRes(null); setError(null)
    api.admission(bandoId).then((r) => { if (alive) { setRes(r); onResult?.(r) } }).catch((e) => { if (alive) { setError(e.message); onResult?.(null) } })
    return () => { alive = false }
  }, [bandoId])                 // eslint-disable-line react-hooks/exhaustive-deps

  const answer = async (r, a) => {
    setBusy(true); setError(null)
    try { const out = await api.admissionConfirm(bandoId, r.sig, a); setRes(out); onResult?.(out); onChanged?.(out) } catch (e) { setError(e.message) } finally { setBusy(false) }
  }

  if (error) {
    return (
      <div className="rounded-2xl border border-line bg-field p-4 space-y-2 text-xs">
        <p className="text-ink-2">{error}</p>
        {onSkip && <button className="link" onClick={onSkip}>Vai avanti senza verifica</button>}
      </div>
    )
  }
  if (!res) {
    return (
      <div className="flex flex-wrap items-center gap-3 text-xs">
        <span className="text-mute inline-flex items-center gap-2"><Loader2 className="w-3.5 h-3.5 animate-spin" />Controllo i requisiti del bando per questo cliente…</span>
        {onSkip && <button className="link" onClick={onSkip}>Salta la verifica</button>}
      </div>
    )
  }
  const [label, tone] = VERDICT[res.verdict]
  const failed = res.requirements.filter((r) => r.result === 'FAIL')
  const unknown = res.requirements.filter((r) => r.result === 'UNKNOWN')
  const open = unknown.filter((r) => r.confirmable)                 // questi li risponde lo studio
  const theirs = unknown.filter((r) => !r.confirmable)              // questi non dipendono dall'impresa: si guardano sulla pagina dell'ente
  const ok = res.requirements.filter((r) => r.result === 'OK')
  return (
    <div className="rounded-2xl border border-line bg-field p-4 space-y-3">
      <div className="flex flex-wrap items-center gap-2">
        <span className="text-sm font-semibold text-ink">Verifica dei requisiti</span>
        <span className={`tag ${tone}`}>{label}</span>
        <span className="text-[11px] text-mute">{quanti(ok.length, 'provato', 'provati')} · {quanti(unknown.length, 'da confermare', 'da confermare')} · {quanti(failed.length, 'smentito', 'smentiti')}</span>
      </div>
      <p className="text-xs text-ink-2 leading-relaxed">{res.message}</p>
      {failed.length > 0 && <ul className="divide-y divide-line">{failed.map((r) => <Row key={`${r.id}-${r.sig}`} r={r} busy={busy} onAnswer={answer} />)}</ul>}
      {open.length > 0 && (
        <div className="space-y-1">
          <p className="label">Da confermare: leggi la frase dell’ente e rispondi per il cliente</p>
          <ul className="divide-y divide-line">{open.map((r) => <Row key={`${r.id}-${r.sig}`} r={r} busy={busy} onAnswer={answer} />)}</ul>
        </div>
      )}
      {theirs.length > 0 && (
        <div className="space-y-1">
          <p className="label">Da controllare sulla pagina ufficiale: non dipende dall’impresa</p>
          <ul className="divide-y divide-line">{theirs.map((r) => <Row key={`${r.id}-${r.sig}`} r={r} busy={busy} onAnswer={answer} />)}</ul>
          {res.url && <a className="link text-xs" href={res.url} target="_blank" rel="noreferrer">Apri la pagina ufficiale</a>}
        </div>
      )}
      {ok.length > 0 && (
        <div>
          <button className="link text-xs" onClick={() => setShowOk(!showOk)}>{showOk ? 'Nascondi' : 'Mostra'} i requisiti provati ({ok.length})</button>
          {showOk && <ul className="divide-y divide-line mt-1">{ok.map((r) => <Row key={`${r.id}-${r.sig}`} r={r} busy={busy} onAnswer={answer} />)}</ul>}
        </div>
      )}
      {!compact && (
        <div className="text-[11px] text-mute leading-relaxed">
          <p className="font-medium text-ink-2">Da dichiarare nella domanda, per ogni bando:</p>
          {res.general.map((g) => <p key={g}>• {g}</p>)}
        </div>
      )}
      {(onContinue || onSkip) && (
        <div className="flex flex-wrap items-center gap-3 pt-1">
          {onContinue && res.can_budget && (
            <button className={res.verdict === 'ADATTO' ? 'btn-primary' : 'btn'} onClick={() => onContinue(res)}>
              {res.verdict === 'ADATTO' ? continueLabel : `${continueLabel}: i requisiti da confermare restano aperti`}
            </button>
          )}
          {!res.can_budget && <span className="text-xs text-red-700">Con un requisito smentito la domanda non si può inviare: il budget non si prepara.</span>}
        </div>
      )}
    </div>
  )
}
