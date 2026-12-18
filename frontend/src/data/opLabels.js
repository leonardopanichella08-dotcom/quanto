/** Nome in italiano degli eventi che non stanno nel catalogo delle operazioni: nella cronologia del Quartier Generale non si leggono mai i codici interni. */
const LABELS = {
  'access.signup': 'Nuovo iscritto', 'access.request': 'Richiesta di accesso', 'access.approve': 'Accesso approvato', 'access.reject': 'Accesso rifiutato', 'access.mail': 'E-mail di conferma',
  'aids.confirm': 'Aiuti ricevuti confermati', 'aids.entries': 'Aiuti ricevuti aggiornati', 'aids.group': 'Gruppo di imprese aggiornato',
  'allocation.budgets': 'Budget preparati dal piano', 'application.draft': 'Bozza di candidatura', 'auth.token': 'Accesso di un programma esterno',
  'bando.application': 'Documenti di domanda letti', 'bando.upload': 'Documento del bando caricato', 'budget.refreshed': 'Budget salvati ricalcolati', 'budget.wp_plan': 'Pacchetti di lavoro',
  'campaign.request': 'Richiesta di campagna', 'campaign.status': 'Campagna aggiornata', 'catalog.cleanup': 'Catalogo ripulito', 'catalog.open_check': 'Controllo dei bandi aperti', 'catalog.read_more': 'Schede del catalogo lette',
  'client.create': 'Nuovo cliente', 'client.delete': 'Cliente eliminato', 'cron.run': 'Lavoro notturno',
  'fonte_b.auto_load': 'Tabelle ufficiali caricate', 'fonte_b.complete_levels': 'Livelli contrattuali completati', 'fonte_b.delete': 'Tabella ufficiale eliminata',
  'new_business.search': 'Ricerca per nuova impresa', 'newsletter.subscribe': 'Iscrizione alla newsletter', 'profile.update': 'Profilo dell’azienda aggiornato', 'profile.sync': 'Profilo allineato ai documenti',
  'relevance.signal': 'Segnalazione su un bando', 'rules.guard': 'Controllo delle regole dei bandi', 'sources.harvest': 'Fonti ufficiali rilette',
  'template.examples': 'Esempi caricati', 'template.examples_off': 'Esempi ritirati', 'tokens.grant': 'Token accreditati', 'tokens.publish_bonus': 'Premio di pubblicazione', 'tokens.refund': 'Token restituiti', 'tokens.spend': 'Token usati', 'tokens.topup_request': 'Richiesta di ricarica',
  'tutorial.seen': 'Tutorial completato', 'users.create': 'Utente creato', 'users.delete': 'Utente eliminato', 'users.password': 'Password cambiata', 'users.profile': 'Profilo dello studio aggiornato', 'users.sessions': 'Sessioni chiuse', 'users.update': 'Utente aggiornato',
}
/** Un codice nuovo, non ancora tradotto, si legge comunque come una parola («nuova cosa») e non come «nuova_cosa.fatta». */
export const opLabel = (code) => LABELS[code] || String(code || '').replace(/[._]/g, ' ').replace(/^./, (c) => c.toUpperCase())
/** «user:nome@studio.it#45» → «nome@studio.it»; «system» → «automatico». */
export const actorLabel = (a) => (!a || a === 'system' ? 'automatico' : a === 'self-signup' ? 'dal sito' : String(a).replace(/^user:/, '').replace(/#\d+$/, ''))
