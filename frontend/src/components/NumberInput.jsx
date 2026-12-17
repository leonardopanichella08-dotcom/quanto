import React, { useEffect, useRef, useState } from 'react'
import { leggiNumero, scriviNumero } from '../lib/numero'

/** Casella per importi e percentuali. Si scrive all'italiana («85.000», «1.234,50») e quando si esce si vede come è stata letta la cifra.
 *  A chi la usa passa sempre il numero in forma semplice («85000») o la stringa vuota, come faceva <input type="number">; la rotella del mouse non cambia il valore.
 *  `keepInvalid`: il testo illeggibile si passa così com'è, e il server lo rifiuta spiegando perché. Serve dove una casella vuota vorrebbe dire «cancella il dato». */
export default function NumberInput({ value, onChange, min, max, step, className = 'field', decimals = 4, keepInvalid = false, ...rest }) {
  const now = value === undefined || value === null ? '' : String(value)
  const [text, setText] = useState(() => scriviNumero(now, decimals) || now)
  const sent = useRef(now)
  useEffect(() => {                                              // il valore è cambiato da fuori: un documento letto, «torna alla stima», un altro cliente
    if (now !== sent.current) { sent.current = now; setText(scriviNumero(now, decimals) || now) }
  }, [now, decimals])
  const n = leggiNumero(text)
  const low = min !== undefined && n < Number(min); const high = max !== undefined && n > Number(max)
  const bad = n !== null && (Number.isNaN(n) || low || high)
  const write = (raw) => {
    setText(raw)
    const x = leggiNumero(raw.replace(/[.,]$/, ''))              // «12,» a metà digitazione vale 12
    const out = x === null ? '' : Number.isNaN(x) ? (keepInvalid ? raw : '') : String(x)
    sent.current = out
    onChange({ target: { value: out } })
  }
  return <input {...rest} type="text" inputMode="decimal" autoComplete="off" value={text} className={`${className}${bad ? ' !border-red-500' : ''}`} aria-invalid={bad || undefined}
    title={bad ? (Number.isNaN(n) ? 'Non è un numero: scrivi per esempio 85.000 oppure 1.234,50' : low ? `Da ${scriviNumero(Number(min))} in su` : `Al massimo ${scriviNumero(Number(max))}`) : rest.title}
    onChange={(e) => write(e.target.value)} onBlur={() => { if (n !== null && !Number.isNaN(n)) setText(scriviNumero(n, decimals)) }} />
}
