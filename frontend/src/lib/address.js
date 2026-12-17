// L'indirizzo di ogni pagina (?tab=…). Serve a tre cose: «indietro» torna alla pagina prima e non fuori da QUANTO, ricaricare lascia dove si era, una pagina si può salvare tra i preferiti.
const PAGES = ['nuova', 'agevolazioni', 'allocation', 'canvas', 'pattern', 'candidatura', 'bandi', 'auditor', 'guida', 'profilo', 'hq', 'supply', 'visione']
const PUBLIC = ['auditor', 'supply', 'visione']
const isAgent = (t) => /^agente-[a-z]+$/.test(String(t))

/** La pagina scritta nell'indirizzo, o null se non c'è o non si può riaprire così (per esempio le domande a un nuovo cliente). */
export const tabFrom = (search) => {
  const t = new URLSearchParams(search).get('tab')
  return PAGES.includes(t) || isAgent(t) ? t : null
}

/** Le pagine che chi è entrato può aprire: la visione e le schede degli agenti sono la presentazione, per chi non è entrato. */
export const canOpen = (tab) => tab !== 'visione' && !isAgent(tab)

/** L'indirizzo di una pagina. Chi non è entrato vede la presentazione, che resta all'indirizzo pulito. Le altre voci (campagne utm_…) non si toccano; quelle del Quartier Generale e della Verifica escono con la loro pagina. */
export const addressFor = ({ pathname, search }, tab, signedIn) => {
  const q = new URLSearchParams(search)
  if (signedIn || PUBLIC.includes(tab) || isAgent(tab)) q.set('tab', tab); else q.delete('tab')
  if (tab !== 'hq') { q.delete('hq'); q.delete('linkedin') }
  if (tab !== 'auditor') { q.delete('project'); q.delete('root') }
  const s = q.toString()
  return pathname + (s ? `?${s}` : '')
}
