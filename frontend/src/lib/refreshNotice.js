const eur = (n) => `${Number(n || 0).toLocaleString('it-IT', { useGrouping: 'always', minimumFractionDigits: 2, maximumFractionDigits: 2 })} €`

/** Che cosa è cambiato in un budget che QUANTO ha rifatto da solo dopo una correzione dei calcoli. I valori scritti dallo studio sono gli stessi. */
export function refreshNotice(refresh, items = []) {
  const name = (id) => items.find((i) => i.item_id === id)?.description || id
  const ask = refresh.ask_apprentices ? ['Se una delle persone è un apprendista, apri la voce e scegli «Apprendista» nel contratto: prima non si poteva indicare e il suo costo risulta troppo alto.'] : []
  if (refresh.after_eur == null) return ask
  const same = refresh.before_eur === refresh.after_eur
  return [
    `Abbiamo corretto alcune regole di calcolo e rifatto questo budget con i tuoi stessi valori. ${same ? `Il totale ammesso resta ${eur(refresh.after_eur)}.` : `Il totale ammesso passa da ${eur(refresh.before_eur)} a ${eur(refresh.after_eur)}.`}`,
    ...(refresh.items || []).slice(0, 6).map((i) => `${name(i.item_id)}: ${i.before_eur === i.after_eur ? 'stesso importo, esito dei controlli diverso' : `da ${eur(i.before_eur)} a ${eur(i.after_eur)}`}.`),
    ...((refresh.items || []).length > 6 ? [`Altre voci cambiate: ${refresh.items.length - 6}.`] : []),
    ...ask,
    'Se lo avevi già certificato, il certificato resta valido per i conti di allora. Per certificare quelli nuovi usa un altro codice progetto.',
  ]
}
