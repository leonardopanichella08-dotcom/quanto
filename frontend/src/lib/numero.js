// Un solo modo di leggere e scrivere le cifre: lo stesso del server (backend/app/core/numeri.py), provato caso per caso da tests/campagna/test_blocco_10.
// «85.000» è ottantacinquemila, non ottantacinque: la virgola è il decimale, il punto separa le migliaia.
const MAX = 1e12
const GRUPPI = /^[1-9]\d{0,2}(\.\d{3})+$/
const SEMPLICE = /^(\d+(\.\d+)?|\.\d+)$/

/** Il numero scritto da una persona. `null` se la casella è vuota, `NaN` se quello che c'è scritto non è un numero. */
export function leggiNumero(v) {
  if (v === null || v === undefined) return null
  if (typeof v === 'number') return Number.isFinite(v) && Math.abs(v) <= MAX ? v : NaN
  let s = String(v).replace(/[\s'’]|€|EUR(O)?\b/gi, '')
  if (!s) return null
  let meno = false
  if (s.startsWith('(') && s.endsWith(')')) { s = s.slice(1, -1); meno = true }
  if (/^[+\-−]/.test(s)) { meno = meno || s[0] !== '+'; s = s.slice(1) }
  else if (s.endsWith('-')) { meno = true; s = s.slice(0, -1) }
  if (s.split(',').length === 2) {
    const [intero, dec] = s.split(',')
    if (!/^(\d*|\d{1,3}(\.\d{3})+)$/.test(intero) || !/^\d+$/.test(dec)) return NaN
    s = `${intero.replace(/\./g, '') || '0'}.${dec}`
  } else if (GRUPPI.test(s)) s = s.replace(/\./g, '')
  if (!SEMPLICE.test(s)) return NaN
  const n = Number(s)
  return Number.isFinite(n) && n <= MAX ? (meno ? -n : n) : NaN
}

/** Vero se nella casella c'è un numero utilizzabile. */
export const eNumero = (v) => { const n = leggiNumero(v); return n !== null && !Number.isNaN(n) }

/** Come si mostra una cifra dentro una casella: «85.000», «1.234,5». Al massimo `decimali` cifre dopo la virgola. */
export function scriviNumero(v, decimali = 4) {
  const n = typeof v === 'number' ? v : v === '' || v === null || v === undefined ? NaN : Number(v)
  return Number.isFinite(n) ? n.toLocaleString('it-IT', { maximumFractionDigits: decimali, useGrouping: 'always' }) : ''
}
