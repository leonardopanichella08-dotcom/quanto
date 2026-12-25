# Diario di staffetta

Due sessioni di Claude Code lavorano su `main`. Prima di toccare qualcosa, scrivi qui sotto in «In corso ora» chi sei e su cosa lavori;
quando hai finito sposta la riga nel «Diario» (in cima, la più recente prima) e svuota la tua voce.

## In corso ora
| Sessione | Da quando | Su cosa (file o area) | Note |
|---|---|---|---|
| — | — | — | — |

## Diario

### 2026-12-25 · ogni contratto e ogni tipo di assunzione
- `ccnl_sources.py`: contratti per settore con un solo livello «*» (`fonte_b.ccnl` lo accetta per qualunque livello scritto); maggiorazione del tempo determinato caricata dalla L. 92/2012 (mancava: ogni contratto a termine era respinto). Tabelle caricate anche all'apertura del modello.
- Tipi nuovi `SEASONAL`, `INTERNSHIP`, `COORDINATED`; righe persona in `BudgetForm.jsx` con spiegazione dietro la «i».
- Da fare se serve: tabelle del Ministero del Lavoro per pubblici esercizi, pulizie, logistica, cooperative sociali. Manuale, capitolo 46.

### 2026-12-25 · divisione ottimale prevista nel Budget
- `core/budget_split.py`, rotta `POST /api/v2/budget/form/split`, riquadro in `BudgetForm.jsx`. Proporzioni per attività dichiarate come ipotesi; il bando decide cosa resta fuori.
- Trovato per strada: senza contratto una persona era respinta al controllo e la pagina non lo diceva.
- Test: `tests/test_budget_modello.py`. Manuale, capitolo 45.

### 2026-12-24 · è davvero un requisito?, budget senza richiedere due volte, spese previste senza documenti futuri
- `requirement_kind.py` riconosce preferenze, vantaggi ad altri, procedura, «dopo», spese; esempi in `tests/dati/frasi_requisiti.tsv` (ogni falso requisito trovato va lì).
- Pagina Budget: `budget_form.py`, `GET /budget/form`, `components/BudgetForm.jsx`. La verifica legge le stesse risposte della ricerca (`new_business.plan_facts`).
- Motore: campo `planned`; per una spesa prevista CUP, milestone e utenze diventano «Quando spendi» (`later`), non sospendono la riga.
- Test: `tests/test_budget_modello.py`, `tests/test_frasi_requisiti.py`. Manuale, capitolo 44.
- Campagna di 3.000 clienti simulati: per chi ha i bilanci la verifica ora giudica il progetto descritto nella ricerca (`admission.checks_for(project=…)`); il piano dell'Allocazione resta sui bilanci (`project=False`).

### 2026-12-23 · gruppi alternativi, cinema = cultura, il «No» toglie il bando
- `eligibility.alternatives` / `judge` per gruppo; `catalog_meta.sector_fit` (cinema e libri sono anche Cultura); `admission.answered` + `new_business.as_of_today(saved, scope)`; LOGIC=5.
- Test: `tests/test_gruppi_alternativi.py` e mirati. Manuale, capitolo 43.

### 2026-12-23 · sei domande che decidono, solo quando contano
- Campi profilo `town`, `project_value_eur`, `de_minimis_received_eur`, `with_partners`, `ip_assets`, `hire_types`; controlli in `eligibility.py`; `matching.open_questions`; rotte `GET /profile/open-questions` e `POST /new-business/questions`; `components/Domande.jsx`. «Nuova impresa» già aperta ora chiede i dipendenti di oggi.
- Test: `tests/test_sei_domande.py` e i mirati. Manuale, capitolo 42.

### 2026-12-22 · requisiti anche sul budget a mano e nel piano
- `/budget/validate` ed export rifiutano un bando con un requisito smentito per il cliente; `/allocation/optimize` e `allocation_budgets.build` lo lasciano fuori. `admission.refusal`. Test in `tests/test_requisiti_tutti.py`.

### 2026-12-21 · tutti i requisiti o niente, verifica prima del budget, Confronto per tutti
- Nuovi `core/admission.py` (verifica per cliente, risposte dello studio in `client_state` chiave `requisiti`), rotte `POST /profile/admission` e `/profile/admission/confirm`, `components/AdmissionCheck.jsx`. `eligibility.judge` legge la scheda intera (ATECO, settori, titolo, filiera, cooperative, spesa minima, età, DURC); «esclusivamente» non è più una negazione.
- `budget_template` rifiuta un bando con un requisito smentito. Confronto: «Per tutti» è lo standard. Tetto provvisorio solo con spesa massima scritta.
- Test: `tests/test_requisiti_tutti.py`, `tests/test_sessanta_prove_requisiti.py` (60 prove, casi in `tests/sessanta_casi.py`) e i test mirati. Suite intera e campagna al CI. Manuale, capitolo 41.

### 2026-12-19 · un bando è adatto solo con la prova di chi può chiederlo
- Nuovi `core/eligibility.py` (esame d'ammissione) e `core/open_data.py` (file aperto di Incentivi Italia al posto di incentivi.gov.it, chiuso). Toccati matching, final_check, catalog_meta, relevance, new_business, open_check, rules_guard; pagina `NewBusiness.jsx`.
- Test: `tests/test_ammissione.py` e i test mirati delle parti toccate. Suite intera e campagna lasciate al CI. Manuale, capitolo 40.

### 2026-12-18 · Pagine più sobrie, assistente minimale, mail di benvenuto nel Quartier Generale
- **Accessi**: `access.outbox()` è l'unico elenco delle e-mail da mandare (benvenuto per l'accesso libero) e `counts()['mail_to_send']` è la sua lunghezza. Riquadro unico in `hq/Outbox.jsx`. «Non inviare» = `mail_skipped_at` (migrazione 32). Le cose da decidere si leggono da `to_decide`, mai da `PENDING`.
- **Nuova impresa**: `new_business.as_of_today` riconta i giorni della ricerca salvata e toglie le misure scadute.
- **Stile**: etichette con la classe `.tag`, collegamenti con `.link`, freccia unica per menu e riquadri; testo minimo 11 px; niente celeste e viola. Guida e video della pagina stanno insieme: `<Guide page video>`. Sigle interne tradotte in `lib/format.js` (`bandoStatus`, `CONFIDENCE_LABEL`, `calmo`) e `data/opLabels.js`: un evento nuovo va aggiunto lì.
- **Assistente**: pagina nera e minimale, senza luna né mascotte in grande (i file immagine restano). Pulsante (`.asst-glow`) e infinito (`.inf-badge`, disegno SVG) brillano: il titolare li vuole così. Manuale §39.

### 2026-12-18 · Permessi delle parti in comune, solo fonti ufficiali, lavori notturni, misure INPS rilette
- **Permessi**: le rotte di `ingestion` sono del titolare; la scheda di un bando non mostra calcoli e documenti di altri studi (`bandi.for_studio`); `_same_as_last` guarda solo lo stesso studio (migrazione 31, `runs.owner`); limiti orari in `core/limits.py`. `tests/test_permessi.py` prova ogni rotta con cinque tipi di utente e `tests/permessi_rotte.txt` dichiara a chi è aperta: **una rotta nuova va aggiunta lì**, altrimenti la prova fallisce.
- **Fonti**: regole solo da indirizzi ufficiali (`official_sources.is_official_for`) e da documenti che parlano di quel bando (`pipeline.refusal`). `core/rules_guard.py` ripassa le regole già salvate all'avvio e ogni notte e rimette in revisione quelle che non potevano esserci (`QUANTO_RULES_GUARD=0` lo spegne).
- **Lavori notturni**: senza `CRON_SECRET` il lavoro fallisce invece di risultare riuscito; ogni giro lascia `cron.run`, letto in Sistema → Salute; post di LinkedIn programmati ogni ora.
- **Misure**: circolari INPS 55, 56, 57, 72 lette per intero; Bonus Donne a 800 € secondo la residenza della lavoratrice (`home_zes`), non la sede dell'impresa. Da rileggere con la legge di bilancio 2027.
- **Documenti**: dossier e manuale allineati al codice (affinità, Fonte B, cinque voci del Quartier Generale, sette attività dell'assistente). Indirizzo pubblico: quantoeu.it. Manuale §37-38.

### 2026-12-18 · I budget salvati si rifanno da soli quando cambiano le regole di calcolo
- `core/budget_refresh.py`: stessi valori, tabelle di allora; all'avvio del server (thread), all'apertura del lavoro e nel controllo notturno, una volta per `engine_version`. I certificati non si toccano. Esito in HQ → Sistema → Salute. Nei test è spento (`QUANTO_BUDGET_REFRESH=0`). Manuale §36.

### 2026-12-16 · Campagna di 1.000 prove su 3.000 utenti simulati, e correzione di ciò che ha trovato
- `backend/tests/campagna/` (10 blocchi da 100, `LEGGIMI.md`), lavoro di CI a parte; le prove ordinarie girano con `--ignore=tests/campagna`.
- **Sicurezza**: l'Allocazione leggeva il bilancio di un altro studio conoscendone il codice (`fonte_c.balance_expenses(ref, scope)`); formule nei CSV; controllo del titolare sui lavori periodici; corpi JSON scritti male → 4xx (`core/json_guard.py`, `errori.py`); al massimo 20 iscrizioni all'ora dalla stessa rete (migrazione 30, `access.count_signup`); Verifica del registro incrementale (`registry._CHECKPOINT`); pagine caricate a parte (`LazyPage.jsx`, primo caricamento 473 KB).
- **Registro**: voce per codice di progetto **e** studio. Migrazione 29 (`anchors.project_ref`, `studio_ref`); le voci di prima restano valide. La Verifica dice se il motore è cambiato dopo la registrazione.
- **Numeri**: `core/numeri.py` e `frontend/src/lib/numero.js` leggono «85.000» allo stesso modo; importi nelle pagine con `components/NumberInput.jsx`, mai `type="number"`. Plurali con `numeri.quanti` / `format.quanti`.
- **Regole**: de minimis per settore (50.000 € agricoltura, 30.000 € pesca), apprendisti, occasionali, IVA indetraibile, DURC, Decontribuzione Sud (circolare INPS 32/2025), Trento e Bolzano come due territori, numeri a parole nella Candidatura, ordine delle voci, persone una volta sola per budget.
- **Pagine**: `frontend/src/lib/address.js`, ogni pagina ha un indirizzo e «indietro» funziona. Manuale §33-35.

### 2026-12-16 · Riassunto e dossier si generano da soli, anche nella Guida
- `core/documents.py` li costruisce al download da `docs/` + manuale + numeri vivi (solo catalogo e codice); rotte `/documents` (tutti) e `/hq/files` (titolare); font DejaVu nel repository. Manuale §32.
- CI `manuale-aggiornato`: se cambia `backend/app/core` senza un capitolo nel manuale, errore (`[senza manuale]` nel commit per le modifiche senza effetti).

### 2026-12-15 — «Nuova impresa» non si ferma più (dato mancante: 'band')
- Un testo ufficiale con percentuali con e senza fascia di spesa fermava tutta la ricerca: `benefit_extract.range_for` e `valuation.value_bando` corretti. Una sola fascia ora limita il contributo (prima 50% «fino a 100.000 €» su 1.000.000 € dava 500.000 €). Manuale §31.
- `applications._guard`: 404 solo se manca il codice chiesto, il resto è 500 con il nome del dato. 5 test nuovi.
### 2026-12-14 · QUANTO su Google Cloud Run (Vercel in pausa fino al 12/01/2027)
- `Dockerfile` + `.dockerignore` in radice; `app/static_site.py` serve il sito con le intestazioni di `vercel.json` (solo se c'è `QUANTO_STATIC_DIR`); `deps.client_ip` prende l'ultima voce di X-Forwarded-For; cron in `.github/workflows/cron.yml`. Guida `docs/CLOUD_RUN.md`, 3 test (`test_cloud_run.py`). Documenti cifrati con la chiave di Vercel: messaggio chiaro (409) e `QUANTO_FILE_KEY_PREVIOUS` per rileggerli; il travaso si fa quando Vercel si sblocca (12/01/2027). Provato senza Docker in una copia con la stessa struttura del contenitore.
### 2026-12-12 · Accesso libero e gratuito, tutorial di 9 schermate, token illimitati, premi del Confronto messi da parte
- Registrazione aperta (`QUANTO_OPEN_SIGNUP`, predefinito acceso; nei test spento): nome, e-mail, password, telefono facoltativo, informativa obbligatoria; si entra subito come USER. Il Quartier Generale resta solo del titolare; la sua e-mail non si può registrare. Migrazione 28 (`open_signup`).
- Raccolta dati: iscrizione, informativa, provenienza, dispositivo, accessi, operazioni, clienti; HQ → Accessi → «Iscritti» con CSV (`core/people.py`, `GET /hq/people`).
- Tutorial (`components/Tutorial.jsx`) al primo ingresso, ricordato dal server (`POST /auth/me/tutorial-seen`), riapribile dalla Guida. Assistente e barra dei token con effetto leggero; «Assistente» anche nella barra del telefono.
- Confronto: il privato è lo standard, +0,5 solo pubblicando per tutti; i premi si mettono da parte (`tokens.saved_for_later`). Manuale §30.
### 2026-12-11 · Tabelle CCNL caricate da sole, prima fase di prova (1.000 imprese simulate)
- TPL-P01 respinta: Fonte B era vuota. `core/ccnl_sources.py` carica Commercio/Terziario (norme + INPS) e Metalmeccanico (DD 94/2026) con la fonte; chiamata da `company_facts.ccnl_code`, buste paga e controllo notturno. Avviso del Budget dice contratto e livello che mancano.
- Prova pre-beta (`tests/test_prebeta.py`): Horizon MGA non più adatto a tutti (serve una call), fasce di spesa di Resto al Sud (75%/70%, tetto 200.000 €), finestre parziali non aprono la misura, istruzioni del modulo fuori dai requisiti, conti di «misure controllate», 394/81 «finanziamento con quota a fondo perduto», date italiane. Manuale §29.
### 2026-12-11 · Bandi chiusi fuori ogni notte, date, verifica finale, bandi e agevolazioni divisi
- ON era proposto anche se chiuso dal 1/12 (Invitalia e MIMIT): una scheda letta non si rileggeva più. `open_check.py` legge stato, chiusura, date, «chi arriva prima» e «accetta chi deve aprire» dalle pagine ufficiali; migrazione 27 (`checked_at`, `closed_on`, `open_facts`, tabella `closed_bandi`); cron `/cron/catalog-check` alle 4 e alle 5; un bando tolto non rientra per 30 giorni.
- `final_check.py`: nel momento in cui si propone si rileggono le pagine (adatti + prime 40 del catalogo); chi deve aprire vede solo misure che lo accettano per iscritto; più di 5 anni → niente misure per nuove imprese o start-up. Ogni misura ha `when`, `first_come`, `audience`, `section`.
- Compagine prima del bilancio (+0,5 se la misura è per soci come quelli, spese 0,45); procedura cliente con meno domande (DURC, export, bilancio dopo); spese facoltative; domanda «altre regioni»; risultati e pagina per il cliente divisi in Bandi e Agevolazioni. Test: `test_open_check.py`. Manuale §28.
### 2026-12-11 · Bandi adatti: un solo numero
- «Bandi adatti» diceva 3 (solo spese dell'anno), «Il quadro» 9 (tutti): ora entrambi dicono «9 adatti: 3 per le spese dell'anno, 6 a progetto».
### 2026-12-11 · L'allocazione consegna sempre un piano
- «Il risolutore non ha prodotto una soluzione»: l'ultimo stadio (scelta tra piani di pari valore) finiva il tempo senza un punto e si buttava via l'ottimo già dimostrato. Ora ogni stadio che non risponde lascia il piano precedente; se manca anche il primo c'è `_greedy` (voce per voce, in interi). Tempo totale 25 s (12 per stadio, 4 per lo spareggio).
- `_repair`: il massimale per categoria toglieva un centesimo alla volta (bloccato con importi grandi); ora in un colpo. Toglie anche le briciole di fondi non cumulabili lasciate dalle tolleranze.
- `test_allocation_always.py` (32 test): casi casuali, ogni stadio che fallisce (vuoto o errore), vincoli controllati al centesimo. Pagina: «Calcolo interrotto» con «Riprova»; il valore massimo che non arriva non cancella il piano.
### 2026-12-10 · Il quinto agente: Orbita (Candidatura)
- Nuova luna con cinque agenti (`luna-agenti*.webp`, `assistente-sfondo.webp`), mascotte `mascotte-orbita.webp` ritagliata, squadra a cinque.
- Orbita in homepage (cinque colonne, tre+due sotto i 1080 px), pagina «Come lavora», assistente (attività `candidatura`), barra dei passi. Documenti: manuale §27, `docs/agenti` §4 bis, dossier 13 e 18.1 e 31.27, riassunto, FAQ, llms.txt.
- Tolte tutte le icone a stelline «AI» (`Sparkles`, `Wand2`) dall'interfaccia.
### 2026-12-10 · CI di nuovo verde, inserimento più pulito
- CI rossa dal 10/11: l'impronta di XBRL e CSV dell'azienda di prova cambiava con i fine riga di Linux. `.gitattributes`: i documenti di prova sono `-text`. La CI scrive gli errori come note sul commit (`pytest-github-actions-annotate-failures`).
- `Steps.jsx`: un campo scritto passa subito alla domanda dopo (prima chi scriveva veloce perdeva il dato); «Non lo so» non sembra già scelto; contatore nascosto nelle due domande iniziali. Chi ha clienti entra nel passo 1, non in Bandi; barra dei passi a 3 per chi deve aprire; bandi chiusi segnati nel Budget; codici `TPL-` nascosti; Allocazione chiede prima i dati che servono ai calcoli.
### 2026-12-08 · requisiti dei bandi confrontati con l'impresa
- Investimenti Sostenibili 4.0 risulta chiuso (Invitalia, 7/10). `limits` nei bandi curati + `matching.limit_checks`; nuovo dato di profilo `exports_10pct`. Pagine Invitalia lette con `invitalia_facts` (stato, destinatari, regioni): le vecchie si rileggono da sole e intanto non si propongono.
- Test: `test_requisiti_impresa.py`; corretti i test che dipendevano dalla data di oggi. PDF di dossier e riassunto rigenerati.
### 2026-12-08 · nuovo cliente una domanda alla volta, nuova impresa, candidatura, campagne
- `Steps.jsx` + `ClientWizard.jsx`: «+ Nuovo cliente» nel menu, una domanda per schermata. Chi deve ancora aprire ha solo tre passi nel menu (Finanziamenti, Budget, Candidatura).
- Backend: `new_business.py`, `application_writer.py`, `campaigns.py`, migrazione 26. Resto al Sud 2.0 e Autoimpiego Centro-Nord: regioni ed età dalle pagine Invitalia.
- Provato nel browser, anche a 375 px; 8 test nuovi verdi, build verde in CI.
### 2026-12-07 · «Un motore, due mercati» più piccola
- Tolto il blocco giallo: il motore comune è solo testo sotto un puntino. Sezione da 900 a 680 px. Solo `Engine.css`.
### 2026-12-07 · «Un motore, due mercati» rifatta e pagina di QUANTO Supply
- `Engine.jsx/.css`: riquadri cliccabili con un disegno animato (voci controllate, imprese che si accendono) e fili verso il motore. Nuova `SupplyPage.jsx/.css`, anche da `/?tab=supply`. Provato a 1280 e 390 px.
### 2026-12-07 · homepage: nuova foto della luna
- Apertura con `luna-agenti.webp` (1672x941, scelta dal titolare: agenti più piccoli, stelle a fuoco) al posto della versione 4K.
### 2026-12-07 · homepage: luna in 4K
- Apertura con `luna-1280/2560/3840.webp` dall originale 4K del titolare, al posto di `scena-luna`.
### 2026-12-07 · homepage: il portale in cinque passi
- La sezione mostrava due schede dello stesso bando. Ora «Dal cliente al budget. Tutto nel portale.»: Cliente, Agevolazioni, Piano, Budget, Confronto, con schermate vere (`app-*.webp`, 1180x692 a 1,6x) prese dall'app locale con Meridiana. Aggiornati anche i due riquadri in alto.
### 2026-12-07 · scene degli agenti in homepage e nelle loro pagine
- Homepage: apertura a tutto schermo con gli agenti sulla luna (`scena-luna.webp`, mai ritagliata ai lati), riquadri sotto con le scene.
- `AgentPage.jsx/.css`: tolti i video, una scena intera per ogni agente (Riparto e Duo con la squadra). I video tutorial restano nell'app. Provato a 1366x680 e 390 px.
### 2026-12-07 · tutto allineato al pitch v12: un motore, due mercati
- Dossier v5.0 (Moduli 3 e 18-22 riscritti, conteggi rifatti), riassunto, manuale (sezione 25), analisi dei concorrenti, agenti, nota sui video, README, CLAUDE.md, 203 FAQ.
- Homepage: titolo nuovo, sezione «Un motore, due mercati» (`Engine.jsx/.css`), tre prezzi. «La visione» rifatta: centrata, poche parole, quattro fasi.
- Listino in `tokens.py`: Studio, Studio Pro (non ancora attivabile), ricarica a 149 €. Tutto resta gratuito.
- `docs/riservato/` è esclusa da git: il repository è pubblico.
- Test: `test_tokens` e `test_hq_bandi`. Suite completa non rifatta (disco C: pieno). **Da fare: la CI segna errore nei test del backend almeno dal 10 novembre, trovare la causa.**
### 2026-11-28 · assistente: nuova immagine larga, mai ritagliata ai lati
- `assistente-sfondo.webp` sostituita con l'immagine larga del titolare (1693×929). `.asst-screen::before` largo il 100% con `aspect-ratio: 1693/929`, centrato in altezza sul nero; sfumano solo i bordi alto e basso. Su telefono resta una striscia al centro. Velo scuro al centro un po' più ampio per i collegamenti in basso.
- Build ok; provato a 1366×680 e 390 px.
### 2026-11-28 · assistente: sfondo non più ingrandito
- L'immagine (512 px) a tutto schermo era sgranata: ora `.asst-screen::before` è un quadrato al centro, `min(100vw, 100dvh, 720px)`, su fondo nero, con i bordi sfumati (`mask-image`, due gradienti in intersezione). Velo scuro più leggero sulla schermata iniziale (solo al centro, dietro le scritte).
- Build ok; provato a 1366×680 (quadrato 680 px) e 390 px.
### 2026-11-28 · assistente: sfondo senza velo bianco, testi bianchi
- Il titolare non vuole il velo bianco né la sfocatura: l'immagine resta nitida con solo un velo scuro (più forte durante la chat). Scritte bianche; schede degli agenti, domanda e bolla dell'utente in vetro scuro; campo, scelte, «Fatto» ed errori restano chiari con testo scuro; `text-ink`/`text-ink-2` schiariti solo dentro `.asst-thread`.
- Le regole hanno il prefisso `.asst-screen` perché quelle originali vengono dopo nel file e le battevano (la bolla dell'utente restava bianca su bianco).
- Build ok; provato con la stessa struttura della schermata (iniziale e chat) a 1366×680.
### 2026-11-28 · assistente: immagine di sfondo
- `public/landing/assistente-sfondo.webp` (le quattro mascotte sulla luna, 512×512, data dal titolare) dietro la schermata dell'assistente: `.asst-screen::before` con l'immagine sfocata 2,5 px, `::after` con un velo bianco più forte al centro; testi grigi scuriti, schede degli agenti in vetro chiaro, barra in basso trasparente.
- Build ok; provato con la stessa struttura della schermata a 1366×680 e 390 px (l'assistente vero si apre solo dopo l'accesso).
### 2026-11-27 · homepage: tutto più piccolo e più lontano dai bordi
- Solo `Landing.css` (blocco «27 novembre (2)» in coda): contenuto largo al massimo 1080 px con margini laterali fino a 88 px, titoli, testi, pulsanti, riquadri, carta della pratica, agenti, prezzi e domande ridotti del 10-25%, spazi tra le sezioni più corti. I riquadri a 1280 px passano da ~720 a 516 px di altezza (900 px di larghezza).
- Build ok; provato nel browser a 1280×720.
### 2026-11-27 · homepage: verbi compatti, pratica come carta 3D, via l'anteprima del portale
- Verbi: al posto della scritta enorme «QUANTO trova.», una riga con i quattro verbi e una capsula gialla che scivola da uno all'altro ogni 3,2 s (`Verbs`, misura con `useLayoutEffect`); sotto la frase e un filo che si riempie. Su telefono 2×2.
- Processo: tolta la linea temporale con i cinque cerchi; resta il titolo e una carta (`PracticeCard`) che entra inclinata e si raddrizza scorrendo, segue il mouse in 3D con un riflesso giallo, ondeggia piano; il passo corrente sta in testa alla carta, la barra di avanzamento sul bordo in basso.
- Tolta la sezione «quanto · impresa di prova» (ricostruzione del portale): eliminati `PortalPreview.jsx` e `PortalPreview.css`, usati solo lì.
- Build ok; provato nel browser a 1280 e 390 px, nessuno scorrimento laterale.
### 2026-11-24 · homepage: apertura bianca, meno testi, riquadri con immagini
- Tolta la foto dell'apertura: fondo bianco, titolo nero, barra con scritte nere. Sotto il titolo sette riquadri (`Bento`, `TILES`): squadra dei 4 agenti, due schermate vere, «60 controlli per voce» che conta, Fiuto e Spunta che ondeggiano, registro firmato che si scrive. Entrano a scaglioni, le schermate scorrono piano dentro la cornice.
- Tolti i paragrafi grigi descrittivi (metodo, gestionale, agenti, video, prezzi, didascalie delle schermate, fumetti degli agenti); passi del processo, verbi e liste dei prezzi accorciati a una riga.
- Build ok; provato nel browser a 1024 e 390 px, nessuno scorrimento laterale, console pulita.
### 2026-11-24 · homepage: immagine al posto del video, tutto centrato, verbi uno alla volta
- Tolto il video di sfondo (`public/landing/sfondo.mp4`, 4,8 MB) e `skyline-alba.jpg`: al loro posto `apertura.webp` (1920×1080, fotogramma del video) e `apertura-1080.webp` per il telefono, componente `BgImage`.
- Tutto centrato: apertura, titoli e testi, gestionale, processo (5 tappe in fila con il passo corrente sotto, su telefono tutte in colonna), agenti, principi, prezzi, domande con la chat sotto, piè di pagina.
- Sezione «Trova / Studia / Costruisce / Controlla» rifatta: «QUANTO trova.» al centro, la parola cambia da sola ogni 3,6 s (solo quando è in vista), quattro schede sotto con la barra gialla.
- Build ok; provato nel browser a 1024, 1440 e 390 px, nessuno scorrimento laterale.
### 2026-11-23 · homepage: si apre sul titolo, menu da telefono, iPhone
- La pagina si apriva sulle domande: «Chiedi a QUANTO» usava `scrollIntoView` all'avvio. Ora scorre solo dentro la chat e solo dopo una domanda; la homepage parte sempre dall'alto (anche con `#sezione` nell'indirizzo, che viene tolto).
- Tolta la pillola grigia «Per studi di commercialisti e consulenti». Menu a tendina sotto 1080 px, voce della sezione in lettura accesa, tre domande pronte nella chat, Esc chiude modulo e menu.
- iPhone: `viewport-fit=cover` e margini per tacca e barra, campi a 16 px (niente zoom), modulo di accesso come foglio dal basso, pagina ferma dietro il modulo, video forzati muti per l'avvio automatico, `ignoreMobileResize` di ScrollTrigger, effetti al passaggio spenti sugli schermi a tocco.
- Build ok; provato nel browser a 1440 e 390 px. Nessun test backend toccato.
### 2026-11-18 · homepage: agenti con pagine dedicate, prezzi, apertura
- `AgentPage.jsx/.css` nuovi (tab `agente-<id>`), `Landing.jsx/.css`, `App.jsx`, video `public/landing/sfondo.mp4` sostituito (1920×1080). Build ok, controllato da computer e telefono.

### 2026-11-18 · assistente a tutto schermo con le mascotte
- `assistant/AssistantContext.jsx` riscritto nella parte visiva (Screen, Msg, Peek, RunCard con la mascotte), `assistant/tasks.js` + agevolazioni e confronto, `App.jsx` bridge.isOwner, stili `.asst-*` sostituiti in `index.css`.
- Provato in locale nel browser (computer e telefono). Nessun test backend toccato.

### 2026-11-17 · Quartier Generale ricostruito, chatbot, Marketing
- Nuovi: `core/datacenter.py`, `core/hq_assistant.py`, `core/marketing.py`, `endpoints/marketing.py`, migrazione 25; frontend `hq/HQ.jsx` + Today, Ask, Marketing, Data, System.
- Test: `tests/test_hq_data_marketing.py` (15) e i test di accessi/HQ/utenti verdi (79). Suite completa non rilanciata.

### 2026-11-16 · richieste di accesso e Quartier Generale
- Registrazione come richiesta, approvazione con livello e e-mail pronta (`core/access.py`, `endpoints/hq.py`, migrazione 24); Quartier Generale in 5 sezioni con grafici (`frontend/src/components/hq/*`).
- Test: `tests/test_access_requests.py` (11), `test_users_auth.py`, `test_hq_bandi.py` verdi (64). Suite completa non rilanciata.

### 2026-11-15 · homepage editoriale, newsletter e 200 FAQ
- Homepage rifatta su fondo bianco con apertura fotografica, video dei 4 agenti, Insights «in arrivo», newsletter con consenso, 200 FAQ dal dossier.
- Backend: `app/core/newsletter.py`, `POST /api/v2/newsletter/subscribe`, migrazione 23; test in `tests/test_agents.py` (33 verdi con `test_postgres`).
- Resta: controllo visivo su telefono e suite completa, entrambi bloccati dal disco C: pieno.

### 2026-11-15 · setup della collaborazione
- Creati `CLAUDE.md`, `PROGRESS.md`, `COLLAB_LOG.md`, `COLLAB_GUIDE.md`, `.env.example` (radice) e completato `backend/.env.example` (tutte le variabili, senza valori).
- `.gitignore`: chiavi e file di ambiente esclusi, esempi e file di collaborazione inclusi.
- Stato di partenza: commit `69f1770`, 676 test verdi, produzione allineata a `main`.
