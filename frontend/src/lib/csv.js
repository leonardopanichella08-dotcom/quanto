// Le celle di un file da aprire con Excel. Un testo scritto da un utente che comincia con = + - @ verrebbe eseguito come formula: si mette un apostrofo davanti.
// I numeri si scrivono con la virgola, altrimenti in un Excel italiano restano testo e non si sommano. Stessa regola di export.csv_cell nel backend.
const FORMULA = /^[=+\-@\t\r]/
const CIFRE = /^[+-]?[\d.,]+$/

export function csvCell(v) {
  if (v === null || v === undefined) return '""'
  if (typeof v === 'number') return Number.isFinite(v) ? String(v).replace('.', ',') : '""'
  const s = String(v)
  return `"${(FORMULA.test(s) && !CIFRE.test(s) ? `'${s}` : s).replace(/"/g, '""')}"`
}

/** Tutto il file, con l'inizio che fa riconoscere gli accenti a Excel. */
export const csvText = (rows) => String.fromCharCode(0xfeff) + rows.map((r) => r.map(csvCell).join(';')).join('\r\n') + '\r\n'
