// Solo presentazione: nessun calcolo monetario.
const eur = new Intl.NumberFormat('it-IT', { useGrouping: 'always', style: 'currency', currency: 'EUR' })
export const fmtEur = (n) => (n == null ? '—' : eur.format(n))
export const fmtNum = (n, digits = 2) => (n == null ? '—' : Number(n).toLocaleString('it-IT', { useGrouping: 'always', minimumFractionDigits: digits, maximumFractionDigits: digits }))
/** «1 bando», «3 bandi», «1.250 bandi»: il numero con la parola giusta. */
export const quanti = (n, uno, molti) => `${Number(n || 0).toLocaleString('it-IT', { useGrouping: 'always' })} ${Number(n) === 1 ? uno : molti}`
export const fmtPct = (n, digits = 1) => (n == null ? '—' : `${(n * 100).toLocaleString('it-IT', { useGrouping: 'always', maximumFractionDigits: digits })}%`)
export const fmtTs = (ts) => (ts ? new Date(ts).toLocaleString('it-IT', { dateStyle: 'short', timeStyle: 'short' }) : '—')
export const fmtBytes = (n) => (n == null ? '—' : n < 1024 ? `${n} B` : n < 1048576 ? `${(n / 1024).toFixed(1)} KB` : `${(n / 1048576).toFixed(1)} MB`)

export const STATUS_STYLE = {
  APPROVED: 'bg-emerald-500/20 text-emerald-700 border-emerald-500/30',
  CAP_EXCEEDED_ADJUSTED: 'bg-amber-500/20 text-amber-700 border-amber-500/30',
  REJECTED: 'bg-red-500/20 text-red-700 border-red-500/30',
  MISSING_DOCUMENTS: 'bg-ink/10 text-ink border-ink/30',
}
export const STATUS_LABEL = { APPROVED: 'Ammessa', CAP_EXCEEDED_ADJUSTED: 'Ridotta', REJECTED: 'Respinta', MISSING_DOCUMENTS: 'In attesa' }

export const CATEGORY_LABEL = {
  PERSONNEL: 'Personale', CAPITAL_ASSETS: 'Beni strumentali', CONSULTING: 'Consulenze', OVERHEAD: 'Spese generali', TRAINING: 'Formazione',
}
export const CATEGORY_ORDER = ['PERSONNEL', 'CAPITAL_ASSETS', 'CONSULTING', 'OVERHEAD', 'TRAINING']

export const BANDO_STATUS_STYLE = (s = '') =>
  /^(APERT|PERMANENTE|IN VIGORE)/i.test(s) ? 'bg-emerald-500/15 text-emerald-700 border-emerald-500/30'
    : s.startsWith('CHIUSO') ? 'bg-ink/10 text-ink-2 border-line-strong'
      : s.startsWith('SANDBOX') ? 'bg-brand/25 text-brand-ink border-brand/60'
        : /^(IN LAVORAZIONE|A SPORTELLO)/i.test(s) ? 'bg-tint text-ink-2' : 'bg-amber-500/15 text-amber-700 border-amber-500/30'

/** «APERTO (sportello a fondo rotativo)» → «Aperto (sportello a fondo rotativo)»: le schede ufficiali gridano, l'interfaccia no. */
export const calmo = (s = '') => String(s).replace(/^[A-ZÀ-Ý][A-ZÀ-Ý ]{3,}(?=$|[ (,.:;·])/, (w) => w[0] + w.slice(1).toLowerCase())
const READ_STATE = { PARTIAL: 'Letto in parte', COMPLETED: 'Letto', NOT_STARTED: 'Da studiare', REJECTED: 'Scartato' }
/** Lo stato di un bando in due parole: quello scritto dall'ente o, se manca, a che punto è la lettura. */
export const bandoStatus = (b = {}) => calmo((b.status || '').split(' (')[0]) || READ_STATE[b.extraction_status] || 'Da studiare'
/** Quanto è sicura una regola: la sigla resta nel database, sullo schermo ci va il significato. */
export const CONFIDENCE_LABEL = { PRIMARIA: 'Testo ufficiale', SECONDARIA: 'Fonte secondaria', INTERPRETAZIONE: 'Interpretazione', PARSING: 'Lettura automatica', DA_VERIFICARE: 'Da verificare' }
export const CONFIDENCE_STYLE = { PRIMARIA: 'bg-emerald-500/15 text-emerald-700', SECONDARIA: 'bg-amber-500/15 text-amber-700' }

export const KIND_STYLE = {
  OBBLIGO: 'bg-ink/10 text-ink border-ink/30', DIVIETO: 'bg-red-500/15 text-red-700 border-red-500/30',
  LIMITE: 'bg-amber-500/15 text-amber-700 border-amber-500/30', INFO: 'bg-ink/10 text-ink-2 border-line-strong',
  DA_REVISIONARE: 'bg-amber-500/15 text-amber-700',
}

// blocchi dei 60 criteri (Modulo 11)
export const CRITERIA_BLOCKS = [
  { from: 1, to: 15, label: 'Personale' }, { from: 16, to: 30, label: 'Beni strumentali' },
  { from: 31, to: 45, label: 'Consulenze e spese generali' }, { from: 46, to: 60, label: 'Date, cumulo, tracciabilità' },
]

// «su» con l'articolo giusto: «su gli acquisti» → «sugli acquisti», «su il finanziamento» → «sul finanziamento»
const ART = { il: 'sul', lo: 'sullo', la: 'sulla', i: 'sui', gli: 'sugli', le: 'sulle' }
export const su = (text) => {
  const s = String(text || '').trim()
  const m = /^(il|lo|la|i|gli|le)\s+(.*)$/i.exec(s)
  if (m) return `${ART[m[1].toLowerCase()]} ${m[2]}`
  if (/^l['’]/i.test(s)) return `sull’${s.slice(2)}`
  return `su ${s}`
}
