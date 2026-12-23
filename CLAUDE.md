# QUANTO — istruzioni per Claude Code

QUANTO trasforma gli incentivi pubblici in opportunità per le imprese: **un motore (Infrastructure), due canali**. **Professional** (studi di commercialisti e consulenti
di finanza agevolata) è il prodotto in produzione; **Supply** (fornitori B2B) è da validare e non ha codice. Professional trova le agevolazioni adatte a ogni impresa cliente,
ne studia le regole dai testi ufficiali, costruisce progetto e budget del bando e li controlla con 60 criteri deterministici; un piano
(allocazione) dice quale agevolazione paga quale spesa. Produzione: **https://quantoeu.it**, dal 14/12/2026 su **Google Cloud Run** (progetto `quanto`, europe-west1, deploy automatico da `main`; guida `docs/CLOUD_RUN.md`). Vercel (quanto-self.vercel.app) è in pausa fino al 12/01/2027.

A inizio sessione leggi anche **PROGRESS.md**, **COLLAB_LOG.md** e **COLLAB_GUIDE.md** (due sessioni lavorano sullo stesso `main`).

## Stack
- **Backend** `backend/`: Python 3.12, FastAPI, PostgreSQL (psycopg + pool; in locale e nei test Postgres incorporato `pixeltable_pgserver`),
  HiGHS (MILP dell'allocazione), Ed25519 + Merkle (registro firmato), pypdf/OCR facoltativo. Entrata `backend/main.py`; su Cloud Run il `Dockerfile` in radice (il backend serve anche il sito, `app/static_site.py`); `backend/api/index.py` è il vecchio adattatore Vercel.
- **Frontend** `frontend/`: React 18 + Vite 7 + Tailwind 3, icone lucide-react, animazioni GSAP (solo homepage). Nessun calcolo monetario nel client.
- **Deploy**: `Dockerfile` + Cloud Run (istanze 0-2, 1 GiB, timeout 300 s). Le intestazioni di sicurezza restano scritte in `vercel.json` e le legge `static_site.py`. Cron notturni `/api/v2/cron/*`: `.github/workflows/cron.yml` (segreto `CRON_SECRET`, variabile `QUANTO_URL`). IP del visitatore: ultima voce di X-Forwarded-For (`deps.client_ip`).
- **CI**: `.github/workflows/ci.yml` — pytest su Postgres 16, build del frontend, audit delle dipendenze di produzione.

## Struttura
```
backend/app/api/endpoints/   rotte /api/v2/* (bandi, profile, allocation, budget, fonte_c, hq, cron, tokens, clients…)
backend/app/core/            logica: matching (giudizio dei bandi), relevance (territorio/settore/requisiti), funding_modes (bando o agevolazione,
                             budget sì/no), catalog_meta (schede del catalogo), pipeline (studio di un bando), measures (agevolazioni sul lavoro),
                             allocation_engine (MILP), budget_basis + company_profile (spese dell'impresa), valuation, registry/merkle, fonte_c (documenti)
backend/app/data/            catalogo curato, manuale_processi.md, PDF dei documenti
backend/tests/               pytest (886 test ordinari + 1.000 della campagna in tests/campagna), conftest con Postgres incorporato o QUANTO_TEST_DATABASE_URL
frontend/src/App.jsx         navigazione e collegamenti tra pagine
frontend/src/components/     una pagina per file: AllocationView, Agevolazioni, BudgetCanvas, Confronto, BandiLibrary, Landing (homepage)…
frontend/src/lib/            api.js (tutte le chiamate), format.js, numero.js, csv.js, address.js, nav.js, idleReason.js
docs/                        dossier e riassunto (PDF generati da script Python), agenti/I_tre_agenti.md
```

## Comandi
```bash
# backend
cd backend && python -m venv .venv && .venv/Scripts/activate        # Linux/mac: source .venv/bin/activate
pip install -r requirements-dev.txt
python -m pytest -q                                                  # suite completa: ~25 min, va lanciata da sola
python -m pytest tests/test_agents.py -q                             # test mirati: preferirli durante il lavoro
python scripts/run_local.py                                         # backend locale: legge backend/.env, PostgreSQL incorporato in backend/.localdb
                                                                     # (il backend NON legge .env da solo; senza --prod ignora ogni database del file)

# frontend
cd frontend && npm install
npm run dev                                                          # http://localhost:5173, /api inoltrato a :8000
npm run build                                                        # su Windows anche: node node_modules/vite/bin/vite.js build

npm run controlla                                                    # nomi usati ma non definiti: la build non li vede, la pagina si rompe quando si apre

# documenti: il server li genera al momento (app/core/documents.py); questi comandi rifanno solo le copie salvate e la versione riservata
backend/.venv/Scripts/python docs/dossier/build_dossier.py
backend/.venv/Scripts/python docs/riassunto/build_riassunto.py
```
Variabili d'ambiente: vedi `.env.example` (radice) e `backend/.env.example`. In locale nulla è obbligatorio tranne `QUANTO_PII_KEY` e `QUANTO_FILE_KEY`
per caricare documenti. Utenti di prova locali: solo su localhost, mai in produzione.

## Strategia e documenti (7/12/2026, pitch v12)
- **Il repository è pubblico.** Mercato (TAM/SAM/SOM), conti per cliente, valutazioni, possibili acquirenti, raccolta e piani interni stanno solo in `docs/riservato/` (esclusa da git): mai copiarli in file versionati, nei messaggi di commit o nel diario.
- `build_dossier.py` genera il dossier v5.0 condivisibile e, se c'è `docs/riservato/strategia.py`, anche la versione riservata.
- Pitch, brochure, dossier, riassunto, manuale, FAQ, homepage, «La visione» e `tokens.py` devono dire le stesse cose. Listino: Studio 209 €/1.999 € (15 token), Studio Pro 499 €/4.790 € (40, non ancora attivabile), ricarica 149 € per 10 token.
- Supply: sempre «da validare»; mai clienti, prezzi o risultati inventati; mai «gratis» o «finanziamento garantito»; i dati degli studi non alimentano Supply. Mai dire che QUANTO è l'unico.

## Regole del prodotto (non vanno mai rotte)
- **Mai inventare dati.** Se un dato manca si chiede o si dichiara come lacuna; nessun valore di default inventato.
- I calcoli sono **deterministici**: un LLM non decide cifre (se c'è, scrive solo testo controllato a valle).
- **ADATTO solo con prova di chi può chiederlo** (`core/eligibility.py`, 19/12): la frase dell'ente confrontata con l'impresa. Le spese ammesse e la casella «da costituire» non provano niente; una pagina non letta non si propone; nel dubbio «da verificare» con il motivo. Catalogo nazionale: file aperto di Incentivi Italia (`core/open_data.py`), incentivi.gov.it è chiuso dal 24/11/2026.
- **Tutti i requisiti o niente** (21/12, manuale cap. 41): un solo requisito smentito (start-up innovativa, dimensione, ATECO o settore, cooperativa, spesa minima, età, DURC…) = non si consiglia e il budget non si prepara (`core/admission.py`, `matching.budget_template`). Un requisito non provato = «da confermare»: niente importi. Lo studio risponde requisito per requisito; la risposta vale per quel cliente e quella frase (`eligibility.signature`). Dalla sezione Bandi il budget passa prima dalla verifica (`AdmissionCheck.jsx`), facoltativa ma standard.
- **Sei domande solo quando contano** (23/12, cap. 42): comune, valore del progetto, de minimis, partner, brevetti/certificazioni, chi assumere (`company_profile.QUESTION_KEYS`, `matching.open_questions`, `components/Domande.jsx`). Un requisito nuovo si aggiunge con il campo `missing`, così la domanda compare da sola.
- Solo i bandi **ADATTI** entrano nelle somme; «da verificare» non si somma mai e non appare in verde.
- Un bando non pertinente non deve **mai** apparire come possibile (territorio con prova positiva, settore, requisiti dell'impresa).
- Un'**agevolazione senza budget** (credito d'imposta automatico, garanzia, incentivo alle assunzioni, ristoro) non ha pulsanti verso il Budget e non si chiama «bando».
- QUANTO non deve aiutare a far passare costi ordinari o gonfiati come costi di progetto.
- Una ditta individuale non legge mai la parola «bilancio» (dichiarazione dei redditi).
- Tutto gratuito per ora: `QUANTO_TOKENS_CHARGE` resta spento finché il titolare non dice altrimenti.
- Nessun dato personale in URL, log o nomi mostrati (le buste paga si mostrano come «Busta paga (documento N)»).

## Convenzioni
- **Lingua**: interfaccia, testi, commenti e messaggi di commit in **italiano semplice**. Frasi brevi, esempi concreti.
- **UI**: minimale, stile Apple; spiegazioni dietro una «i», sezioni di base chiuse; ogni pulsante dice cosa fa e lo fa davvero; niente scorrimenti o
  riselezioni inutili (ogni azione porta al punto giusto). Homepage e «La visione»: solo i colori del marchio (bianco, nero, grigi neutri,
  giallo **#F1E21B**; **niente blu**), apertura a tutto schermo con gli agenti sulla luna (`luna-agenti.webp`, 1672 px, larga quanto lo schermo, mai ritagliata ai lati, titolo nel cielo; 7/12), sotto i riquadri con immagini (scene degli agenti e schermate vere), pochi testi grigi, animazioni GSAP che mostrano il lavoro, barra in vetro liquido che sparisce scendendo,
  niente logo «Q» giallo da nessuna parte, né in app né come favicon (solo la scritta: `public/brand/favicon.svg` si inverte col tema scuro), poche parole.
  Mascotte dei 5 agenti in `public/landing/mascotte-*.webp` (sfondo tolto): Fiuto = Agevolazioni, Riparto = Allocazione, Spunta = Budget, Duo = Confronto, Orbita = Candidatura. Sfondo della luna con i cinque: `luna-agenti*.webp`. Niente icone a stelline «AI» nell'interfaccia.
  Le schermate «vere» del gestionale stanno in `public/landing/app-*.webp`: si rifanno dall'app reale, mai inventate. Il video dei 4 agenti parte da solo, in loop, senza controlli. FAQ: 8 in pagina; tutte (oltre 200) in
  `frontend/src/data/faq.js`, servite come `public/faq.md` (rigenerato a ogni build, non collegato dall'interfaccia, per motori di ricerca e AI) e interrogabili
  da «Chiedi a QUANTO» (`lib/faqSearch.js`: confronto di parole, nessun modello).
- **Stile del gestionale** (18/12): etichette con `.tag`, collegamenti con `.link`, riquadri `card` con `p-6`, testo mai sotto 11 px, niente celeste o viola; l'ambra solo per ciò che chiede attenzione. Mai sigle interne sullo schermo: si traducono in `lib/format.js` e `data/opLabels.js`. Guida e video: `<Guide page video>`.
- **Codice**: Python con type hint e docstring che spiegano il *perché*; React a funzioni con hook; chiamate solo via `frontend/src/lib/api.js`.
- **Numeri**: si leggono solo con `core/numeri.py` (nei corpi delle richieste il tipo `Numero`) e `frontend/src/lib/numero.js`: «85.000» = ottantacinquemila. Importi nelle pagine con `components/NumberInput.jsx`, mai `type="number"`. Frasi: `numeri.it`, `numeri.cifra`, `numeri.quanti` e `quanti` di `lib/format.js` («1 bando», «3 bandi»). `fmt` del motore entra nelle impronte: non si tocca. CSV con `export.csv_cell` / `lib/csv.js`.
- **Indirizzi**: ogni pagina ha `?tab=…` (`lib/address.js`); una pagina nuova va aggiunta a `PAGES`. Le pagine grandi si caricano a parte con `lazyPage` (`components/LazyPage.jsx`): il primo caricamento resta sotto i 500 KB.
- **Permessi**: ogni rotta nuova si dichiara in `backend/tests/permessi_rotte.txt` (PUBBLICA, UTENTE, TITOLARE, CRON) e `tests/test_permessi.py` la prova con ogni tipo di utente. Ciò che è in comune tra gli studi (regole dei bandi, tabelle, catalogo) lo cambia solo il titolare; le regole nascono solo da siti ufficiali (`official_sources.is_official_for`).
- **Identificativi in una richiesta** (bilancio, documento, modello): si cercano sempre insieme allo studio e al lavoro (`scope_of`), altrimenti «non trovato».
- Ogni correzione di logica porta un **test** in `backend/tests/` (i test raccontano il caso: `test_un_bando_di_un_comune_fuori_regione_non_si_propone…`).
- Documentare **ogni** cambio di logica in `backend/app/data/manuale_processi.md` con un capitolo numerato «## N. Titolo (data)»: da lì entra da solo in dossier e riassunto, e il CI (`manuale-aggiornato`) fallisce se manca (modifiche senza effetti: `[senza manuale]` nel commit). Se rilevanti, anche in `docs/agenti/I_tre_agenti.md`.
- Commit in italiano, frase che dice cosa cambia per l'utente; ultima riga `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.
- Mai committare segreti, `.env`, chiavi, dati di clienti reali. I documenti di prova sono sintetici (`backend/scripts/make_sample_company.py`).

## Trappole note
- La suite ordinaria (`--ignore=tests/campagna`) dura ~25-40 minuti, la campagna ~20: non lanciarle insieme al backend locale; divisa in parti, mai più di due insieme (quattro esauriscono memoria e disco e danno falsi errori); spegnere Postgres locale con `pg_ctl ... stop -m fast`.
- Su Windows gli heredoc bash con apostrofi si rompono: per patch lunghe scrivere uno script Python con il tool Write.
- GSAP + React StrictMode: usare `fromTo` con valori finali espliciti, non `from` (in sviluppo l'effetto parte due volte).
- Accessi (12/12): oggi l'accesso è libero (`QUANTO_OPEN_SIGNUP`, predefinito «1»; migrazione 28): chi si registra entra subito come USER, con informativa accettata e telefono facoltativo; HQ → Accessi → «Iscritti» mostra chi entra e cosa fa. Con `QUANTO_OPEN_SIGNUP=0` torna il vecchio percorso: account NON attivo e richiesta (`core/access.py`, migrazione 24), il titolare approva con il livello e QUANTO prepara l'e-mail (non la invia). Tutorial al primo ingresso: `components/Tutorial.jsx`. Il Quartier Generale è solo del titolare (`QUANTO_OWNER_EMAIL`): nessun livello lo apre. Nell'oggetto `api` del frontend non ripetere i nomi delle chiavi (`register` era doppio e la seconda cancellava la prima).
- Quartier Generale (17/11): 5 voci in `components/hq/HQ.jsx` (Oggi, Accessi, Marketing, Dati, Sistema). Il chatbot (`core/hq_assistant.py`) e il datacenter (`core/datacenter.py`) leggono solo le colonne del catalogo (nomi con password/token/hash/_enc/text/payload esclusi) in transazione READ ONLY; il modello traduce la domanda, le frasi con i numeri le scrive il codice. Marketing (`core/marketing.py`, migrazione 25): post solo dopo approvazione (CHECK nel database), metriche/visite/risposte grezze in sola aggiunta (trigger). Variabili: `LINKEDIN_CLIENT_ID`, `LINKEDIN_CLIENT_SECRET`, `QUANTO_FILE_KEY`, `QUANTO_PUBLIC_URL`; URL di ritorno `/api/v2/marketing/linkedin/callback`.
- Assistente (18/11): chat a tutto schermo (`assistant/AssistantContext.jsx`, stili `.asst-*` in `index.css`; dal 18/12 pagina nera e minimale su richiesta del titolare, colori nel blocco «su nero»; il pulsante `.asst-glow` e il simbolo `.inf-badge` brillano e così devono restare: «Come posso aiutarti?», il campo, sette scelte, niente luna né mascotte in apertura; la mascotte compare piccola solo mentre lavora); l'app resta montata sotto. Agenti = mascotte in `public/landing/mascotte-*.webp` (Fiuto agevolazioni/profilo, Riparto allocazione/de minimis, Spunta budget, Duo confronto: `TASK_AGENT`). «apri <pagina>» naviga (`PAGES`); il titolare può interrogare i dati (`api.hqAsk`). Nuove attività in `assistant/tasks.js` con `TASK_ORDER`.
- Pagine degli agenti (18/11): `components/AgentPage.jsx` (dati in `AGENT_PAGES`, presi da `docs/agenti/I_tre_agenti.md`, esempi «numeri di scuola» dichiarati), aperte dalla freccia «Come lavora» della homepage con il tab `agente-<id>` (solo da non connessi). In apertura una scena con l'ambiente (`public/landing/scena-*.webp`), intera; niente video e niente agenti ritagliati in grande (7/12). «Richiedi accesso» torna alla homepage con `#richiedi` e apre il modulo. La chiusura usa ancora `public/landing/apertura.webp` (1920×1080) e `apertura-1080.webp` per il telefono; niente più video di sfondo. Homepage tutta allineata al centro.
- Supply: `components/SupplyPage.jsx` (tab `supply`, indirizzo `/?tab=supply`), aperta dal riquadro nero di `Engine.jsx` e dal piè di pagina. Testi al futuro, esempio illustrativo, nessun contatto finché il titolare non sceglie quale pubblicare.
- Nuovo cliente (8/12): `components/ClientWizard.jsx` + `Steps.jsx`, **una domanda per schermata**, mai moduli con tanti campi. «Nuova impresa» (`NewBusiness.jsx`, `core/new_business.py`) per chi non ha bilancio; per chi deve ancora aprire serve una prova scritta (`relevance.new_company_fit`). I requisiti dei bandi curati stanno in `limits` (`matching.limit_checks`); le pagine Invitalia si filtrano con `catalog_meta.invitalia_facts`. Candidatura (`Application.jsx`, `core/application_writer.py`): bozza senza modelli a pagamento. Campagne (`Campaign.jsx`, migrazione 26). Manuale, sezione 26.
- Newsletter: il modulo è stato tolto dalla homepage; `POST /api/v2/newsletter/subscribe` resta (salva solo e-mail e consenso, migrazione 23) per un uso futuro.
- Il backend locale serve il codice vecchio finché non lo si riavvia.
- `index.css` definisce già una classe globale `.glass` (riquadro bianco): nelle pagine pubbliche non usarla come nome di stato (si vedevano due barre sovrapposte); si usa `is-glass`.
