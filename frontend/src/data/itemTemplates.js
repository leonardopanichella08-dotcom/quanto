// Catalogo delle voci tipiche di un budget di progetto italiano (bandi pubblici, PNRR, fondi UE).
// Ogni voce è un punto di partenza pensato per essere naturale e intuitivo da riconoscere: pre-compila la
// categoria e i campi che tipicamente la contraddistinguono (sotto-tipo, natura del bene, tipo di contratto…), mai un importo: le cifre le scrive chi fa il budget,
// tutti campi che il motore già usa — non introduce nessuna regola o criterio nuovo, solo etichette e valori
// di partenza sensati per gli stessi 60 controlli. L'utente resta libero di cambiare ogni campo dopo.
//
// Raggruppate per categoria, nello stesso ordine di CATEGORY_ORDER (lib/format.js).

const T = (id, category, label, hint, defaults = {}) => ({ id, category, label, hint, defaults })

export const ITEM_TEMPLATES = [
  // ------------------------------------------------------------------ PERSONALE
  T('pm', 'PERSONNEL', 'Project Manager / responsabile di progetto', 'Coordina il progetto: pianificazione, rendicontazione, rapporti con l’ente.',
    { contract_type: 'PERMANENT' }),
  T('researcher', 'PERSONNEL', 'Ricercatore / ricercatrice', 'Attività di ricerca e sviluppo sul progetto.',
    { contract_type: 'FIXED_TERM' }),
  T('developer', 'PERSONNEL', 'Sviluppatore software / analista IT', 'Progettazione e sviluppo di software o sistemi informativi.',
    { contract_type: 'PERMANENT' }),
  T('technician', 'PERSONNEL', 'Tecnico di laboratorio / collaudatore', 'Prove, misure, collaudi tecnici sul progetto.',
    { contract_type: 'PERMANENT' }),
  T('operator', 'PERSONNEL', 'Operaio specializzato', 'Lavorazione, produzione, montaggio.', { contract_type: 'PERMANENT' }),
  T('admin', 'PERSONNEL', 'Impiegato amministrativo', 'Segreteria, contabilità di progetto, gestione documentale.',
    { contract_type: 'PERMANENT' }),
  T('fixed_term', 'PERSONNEL', 'Collaboratore a tempo determinato', 'Assunto per la durata del progetto.', { contract_type: 'FIXED_TERM' }),
  T('occasional', 'PERSONNEL', 'Collaborazione occasionale (co.co.co / prestazione occasionale)', 'Nei limiti di reddito annuo previsti dal criterio #13.',
    { contract_type: 'OCCASIONAL' }),
  T('internal_trainer', 'PERSONNEL', 'Formatore/docente interno', 'Personale interno che eroga la formazione prevista dal progetto.', { contract_type: 'PERMANENT' }),
  T('sales', 'PERSONNEL', 'Addetto commerciale / marketing', 'Promozione e commercializzazione dei risultati di progetto.', { contract_type: 'PERMANENT' }),

  // ------------------------------------------------------------------ BENI STRUMENTALI
  T('machinery', 'CAPITAL_ASSETS', 'Macchinario di produzione', 'Impianti e macchinari nuovi per la produzione.', { asset_nature: 'HARDWARE' }),
  T('lab_equipment', 'CAPITAL_ASSETS', 'Attrezzatura da laboratorio', 'Strumentazione per prove, analisi, ricerca.', { asset_nature: 'HARDWARE' }),
  T('pc', 'CAPITAL_ASSETS', 'Personal computer / workstation', 'Postazioni di lavoro dedicate al progetto.', { asset_nature: 'HARDWARE' }),
  T('server', 'CAPITAL_ASSETS', 'Server e infrastruttura di rete', 'Server, storage, apparati di rete.', { asset_nature: 'HARDWARE' }),
  T('erp_license', 'CAPITAL_ASSETS', 'Licenza software gestionale', 'ERP, CRM o altro software gestionale.', { asset_nature: 'SOFTWARE' }),
  T('cad_license', 'CAPITAL_ASSETS', 'Licenza software di produzione (CAD/CAM/PLM)', 'Software specialistico per progettazione o produzione.', { asset_nature: 'SOFTWARE' }),
  T('website', 'CAPITAL_ASSETS', 'Sviluppo di sito web o piattaforma digitale', 'Realizzazione di un sito, e-commerce o applicazione.', { asset_nature: 'SERVICE' }),
  T('patent', 'CAPITAL_ASSETS', 'Brevetto o licenza d’uso', 'Acquisizione o deposito di un brevetto, know-how, licenza d’uso.', { asset_nature: 'IMMATERIAL' }),
  T('trademark', 'CAPITAL_ASSETS', 'Marchio registrato', 'Registrazione o acquisizione di un marchio.', { asset_nature: 'IMMATERIAL' }),
  T('solar', 'CAPITAL_ASSETS', 'Impianto fotovoltaico / efficientamento energetico', 'Impianti per la produzione o il risparmio di energia.', { asset_nature: 'HARDWARE' }),
  T('vehicle', 'CAPITAL_ASSETS', 'Veicolo aziendale', 'Automezzo strumentale all’attività di progetto.', { asset_nature: 'HARDWARE' }),
  T('furniture', 'CAPITAL_ASSETS', 'Arredi e allestimento', 'Arredamento di uffici, laboratori o punti vendita dedicati al progetto.', { asset_nature: 'HARDWARE' }),
  T('building_works', 'CAPITAL_ASSETS', 'Opere murarie / ristrutturazione', 'Lavori edili sull’immobile: spesso esclusi dal bando (criterio #16) — verifica prima.', { asset_nature: 'REAL_ESTATE' }),
  T('printer3d', 'CAPITAL_ASSETS', 'Stampante 3D / prototipazione', 'Attrezzatura per prototipazione rapida.', { asset_nature: 'HARDWARE' }),
  T('product_cert', 'CAPITAL_ASSETS', 'Certificazione di prodotto o di processo', 'Es. marcatura CE, certificazioni di settore legate a un investimento.', { asset_nature: 'SERVICE' }),

  // ------------------------------------------------------------------ CONSULENZE E FORNITORI
  T('legal', 'CONSULTING', 'Consulenza legale', 'Assistenza legale sul progetto (contratti, proprietà intellettuale…).', {}),
  T('tax', 'CONSULTING', 'Consulenza fiscale/tributaria', 'Adempimenti fiscali connessi al progetto.', {}),
  T('labor', 'CONSULTING', 'Consulenza del lavoro', 'Gestione degli aspetti giuslavoristici del personale di progetto.', {}),
  T('engineering', 'CONSULTING', 'Progettazione tecnica / ingegneristica', 'Progettazione di impianti, prodotti o processi.', {}),
  T('site_management', 'CONSULTING', 'Direzione lavori', 'Direzione e supervisione di lavori/investimenti.', {}),
  T('feasibility', 'CONSULTING', 'Studio di fattibilità', 'Analisi preliminare di fattibilità tecnico-economica.', {}),
  T('grant_application', 'CONSULTING', 'Assistenza per la domanda di finanziamento', 'Supporto nella presentazione e gestione della pratica.', {}),
  T('digital_marketing', 'CONSULTING', 'Consulenza di comunicazione e digital marketing', 'Strategia di comunicazione, campagne, contenuti digitali.', { expense_subtype: 'COMMUNICATION' }),
  T('it_dev', 'CONSULTING', 'Sviluppo IT su commessa', 'Sviluppo software affidato a un fornitore esterno.', {}),
  T('due_diligence', 'CONSULTING', 'Due diligence', 'Verifica approfondita in vista di un’operazione straordinaria.', {}),
  T('mgmt_cert', 'CONSULTING', 'Certificazione di sistema di gestione (ISO)', 'Es. ISO 9001, 14001, 45001, SA8000.', {}),
  T('testing', 'CONSULTING', 'Collaudo e verifica tecnica indipendente', 'Test e verifiche svolte da un soggetto terzo.', {}),
  T('outsourced_rd', 'CONSULTING', 'Ricerca esterna (in conto terzi)', 'Attività di ricerca e sviluppo commissionata a un ente terzo.', {}),
  T('audit', 'CONSULTING', 'Revisione contabile indipendente', 'Certificazione del rendiconto da un revisore indipendente (criterio #39).', { expense_subtype: 'AUDIT' }),
  T('press', 'CONSULTING', 'Ufficio stampa e comunicazione istituzionale', 'Comunicati, rassegna stampa, relazioni con i media.', { expense_subtype: 'COMMUNICATION' }),

  // ------------------------------------------------------------------ SPESE GENERALI
  T('rent', 'OVERHEAD', 'Canone di locazione degli uffici', 'Affitto degli spazi usati per il progetto, in proporzione a mq e mesi (criterio #42).', { expense_subtype: 'RENT' }),
  T('utilities', 'OVERHEAD', 'Utenze (luce, gas, acqua, telefono)', 'Da imputare con un criterio di ripartizione oggettivo (criterio #43).', { expense_subtype: 'UTILITIES' }),
  T('maint_ordinary', 'OVERHEAD', 'Manutenzione ordinaria', 'Manutenzione corrente di impianti o beni: di norma non ammissibile (criterio #27).', { expense_subtype: 'MAINTENANCE_ORDINARY' }),
  T('maint_extra', 'OVERHEAD', 'Manutenzione straordinaria', 'Interventi di manutenzione straordinaria legati al progetto.', { expense_subtype: 'MAINTENANCE_EXTRAORDINARY' }),
  T('guarantee', 'OVERHEAD', 'Fideiussione bancaria o assicurativa', 'Garanzia richiesta dal bando per l’anticipo o la partecipazione (criterio #38).', { expense_subtype: 'GUARANTEE' }),
  T('insurance', 'OVERHEAD', 'Polizza assicurativa di progetto', 'Copertura assicurativa specifica del progetto o dei beni acquisiti.', {}),
  T('overhead_audit', 'OVERHEAD', 'Spese di revisione contabile', 'Certificazione del rendiconto (criterio #39).', { expense_subtype: 'AUDIT' }),
  T('consumables', 'OVERHEAD', 'Materiali di consumo e cancelleria', 'Materiali non capitalizzabili usati nel progetto.', {}),
  T('communication', 'OVERHEAD', 'Comunicazione e divulgazione del progetto', 'Materiali informativi, targhe, sito dedicato al progetto (criterio #37).', { expense_subtype: 'COMMUNICATION' }),
  T('financial_charges', 'OVERHEAD', 'Spese e oneri bancari/finanziari', 'Interessi, oneri del debito: quasi sempre esclusi (criterio #16).', { expense_subtype: 'FINANCIAL_CHARGES' }),
  T('representation', 'OVERHEAD', 'Spese di rappresentanza', 'Ammissibili solo se dimostrabilmente finalizzate al progetto (criterio #44).', { expense_subtype: 'REPRESENTATION' }),

  // ------------------------------------------------------------------ FORMAZIONE
  T('external_trainer', 'TRAINING', 'Docenza esterna', 'Compenso a formatori/docenti esterni al progetto.', {}),
  T('training_materials', 'TRAINING', 'Materiale didattico', 'Dispense, manuali, materiali di supporto alla formazione.', {}),
  T('training_venue', 'TRAINING', 'Noleggio aula o location per la formazione', 'Affitto di spazi per lo svolgimento dei corsi.', {}),
  T('elearning', 'TRAINING', 'Piattaforma e-learning', 'Licenza o sviluppo di una piattaforma di formazione a distanza.', {}),
  T('skills_cert', 'TRAINING', 'Certificazione delle competenze acquisite', 'Esami o certificazioni professionali al termine del corso.', {}),
  T('training_lodging', 'TRAINING', 'Vitto e alloggio per la formazione residenziale', 'Spese per corsi che richiedono la presenza in sede diversa.', {}),
  T('language_training', 'TRAINING', 'Formazione linguistica', 'Corsi di lingua per il personale coinvolto nel progetto.', {}),
  T('mandatory_training', 'TRAINING', 'Formazione obbligatoria (es. sicurezza sul lavoro)', 'Aggiornamento professionale richiesto dalla normativa.', {}),
]

export function searchTemplates(query, category) {
  const q = (query || '').trim().toLowerCase()
  return ITEM_TEMPLATES.filter((t) => (!category || t.category === category) && (!q || t.label.toLowerCase().includes(q) || t.hint.toLowerCase().includes(q)))
}
