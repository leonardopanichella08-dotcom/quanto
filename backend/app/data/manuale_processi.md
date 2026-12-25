# Manuale dei processi di QUANTO

Versione 5.0 · aggiornato il 7 dicembre 2026 · Standard di ricerca e raccolta dati RICERCA-v2

Questo manuale spiega come lavora QUANTO, passo per passo, con parole semplici e con esempi. È scritto per chi usa lo strumento (commercialisti, consulenti) e per chi lo gestisce dal Quartier Generale. Ogni numero che trovi qui (limiti, soglie, pesi) è quello che il programma usa davvero: se cambia nel codice, cambia anche qui.

## 1. Le regole d'oro

Tutto quello che QUANTO fa rispetta cinque regole. Se un processo le violasse, sarebbe un errore da correggere.

1. **Non inventare mai un dato.** Se un numero non c'è, QUANTO scrive «manca» e dice cosa serve per averlo. Non lo stima a occhio e non lo chiede a un'intelligenza artificiale.
2. **Ogni numero ha una fonte.** Un tetto, una percentuale, una data: accanto c'è il documento da cui viene (con il link) e quanto è affidabile quella lettura.
3. **Stesso input, stesso risultato.** Il calcolo non usa il caso e non scrive testo: stesso budget, stesse regole, stesso risultato, oggi e tra un anno. Per questo ogni calcolo lascia un'impronta che si può verificare.
4. **Le ipotesi si dicono.** Quando per dare un importo serve una scelta dell'azienda (per esempio «finanzia tutto l'investimento con un prestito»), l'ipotesi è scritta accanto al numero.
5. **Nel dubbio decide una persona.** Se due documenti dicono cose diverse sulla stessa regola, QUANTO non sceglie: la mette da parte e la fa decidere al Quartier Generale.

## 2. La mappa: da dove si parte e dove si arriva

Il percorso di un cliente, in ordine:

1. **Catalogo**: QUANTO tiene una lista di tutti i bandi italiani aperti (circa 780 voci, aggiornate ogni notte).
2. **Studio del bando**: per un bando scelto, cerca i documenti ufficiali, li scarica, li legge e ne ricava regole, requisiti e la percentuale di agevolazione.
3. **Profilo dell'azienda**: si caricano visura e bilanci; QUANTO legge i dati e dice quanto è sicuro di ognuno.
4. **Stima dell'anno dopo**: partendo dall'ultimo bilancio si stimano spese e ricavi dell'anno da pianificare.
5. **Bandi adatti**: per ogni bando studiato si controlla se l'azienda può partecipare e quanto varrebbe in euro.
6. **Piano**: un programma matematico combina i bandi scelti e decide quale fondo paga quale spesa. Da qui nasce il «potenziale massimo».
7. **Budget**: si costruisce il budget del progetto e i 60 criteri lo controllano voce per voce.
8. **Registro**: il budget controllato lascia un'impronta firmata che chiunque può verificare.
9. **Confronto**: i budget dei clienti diventano template, per nicchia e per bando, e insegnano al sistema come si compone un budget vincente.

**I quattro passi di lavoro (10 novembre 2026).** Nel portale il lavoro su un cliente segue quest'ordine, e ogni passo è un **agente** con la sua striscia in cima alla pagina («Ho fatto · Ho trovato · Mi serve da te» e un solo pulsante per andare avanti): **1 Agevolazioni** (chi assume l'impresa e quale sgravio vale per ogni persona) → **2 Allocazione** (tutti i bandi, quali sono davvero per l'impresa, il piano) → **3 Budget** (il budget di ogni bando, controllato con i 60 criteri) → **4 Confronto** (il budget finito si confronta con chi ha già partecipato e si pubblica). Il Budget sta prima del Confronto perché il Confronto lavora su un budget già composto e controllato. Un agente non è un modello linguistico che decide: è il passo che si occupa di una cosa, la tiene aggiornata, dice cosa gli manca e lascia i suoi dati al passo dopo. I numeri restano calcolati con regole fisse.

Il resto del manuale spiega ogni passaggio.

## 3. Il processo standard di ricerca e raccolta dati (RICERCA-v2)

Questo è il modo unico, uguale per ogni bando, in cui QUANTO cerca e legge le fonti. Si chiama «studiare un bando». Dura da pochi secondi a circa mezzo minuto.

### 3.1 In una frase
QUANTO parte dalla scheda del catalogo, trova la pagina dell'ente che gestisce il bando, da lì arriva agli allegati (il bando vero, il decreto), li legge tutti e, se ancora non ha trovato la percentuale di contributo, la cerca apposta.

### 3.2 I passi, in ordine

**Passo 1: cercare.** Si parte dal nome del bando e dall'indirizzo della scheda ufficiale. Se il motore di ricerca è disponibile si aggiungono i risultati più pertinenti; in ogni caso la scheda del catalogo è il punto di partenza sicuro. Ogni indirizzo viene classificato:
- **UFFICIALE**: Gazzetta Ufficiale, Normattiva, EUR-Lex, ministeri, Invitalia, SIMEST, Mediocredito Centrale, siti delle Regioni, delle Camere di commercio, dei comuni e simili. Solo da qui si leggono regole e percentuali.
- **SECONDARIA**: blog, portali di consulenza. Si conservano come lettura di contorno ma **mai** per ricavarne una percentuale.

**Passo 2: scaricare (primo giro).** Fino a 8 documenti, 6 alla volta in parallelo. Ogni documento viene scaricato per intero (testo e file originale) e si accettano pagine web, PDF (fino a 12 MB e 400 pagine), documenti Word e fogli Excel. Prima di accettare un documento si controlla che parli davvero di quel bando (nome o parole distintive): altrimenti viene scartato, così il bando di un'altra Regione con un nome simile non inquina le regole.

**Passo 3: seguire i link (fino a tre giri).** È la parte che rende il metodo diverso da una semplice ricerca. Dalle pagine scaricate si prendono i collegamenti utili e si scelgono fino a 4 documenti per giro, con questo ordine:
- prima i PDF, poi le pagine;
- punteggio in più per parole come «bando», «avviso», «decreto», «regolamento», «allegato 1»;
- punteggio in meno per «privacy», «trattamento dei dati», «graduatoria», «report», «griglia», «CUP», «sospensione»: documenti che non contengono le regole.
Si fanno al massimo 3 giri, e solo se il tempo trascorso è sotto i 26 secondi (la funzione ha un limite di 60 secondi). Ogni giro parte dalle pagine nuove trovate nel giro precedente: scheda del catalogo, pagina dell'ente, allegati.

**Passo 4: leggere.** Tutti i documenti in memoria passano dal lettore. Un documento che «cita spesso» il bando si legge intero; gli altri solo nei passaggi che nominano il bando; i fogli elettronici si conservano come dati e non si leggono come testo normativo. Per ogni documento si scrive quanti requisiti ha dato; se non ne ha dati, si scrive il motivo (testo illeggibile, documento che non nomina il bando, testo troppo corto).

**Passo 5: cercare la percentuale, apposta.** Se dopo la lettura non c'è né una regola «contributo pari al N%» né una tabella di intensità, parte un ultimo giro (solo se sono passati meno di 30 secondi): si cercano fino a 4 documenti in più con parole come «intensità contributo percentuale spese ammissibili beneficiari». Si rilegge tutto.

**Passo 6: valutare e riferire.** Si produce un rapporto: COMPLETA, PARZIALE o INSUFFICIENTE.
- COMPLETA: almeno 20.000 caratteri di testo ufficiale, almeno 40 requisiti, almeno metà dei requisiti riconosciuti.
- PARZIALE: almeno un documento ufficiale e almeno 10 requisiti.
- INSUFFICIENTE: tutto il resto.
Il rapporto elenca una per una le lacune (per esempio «nessuna percentuale di agevolazione trovata») così nessun bando resta «a metà» senza che si sappia perché.

### 3.3 Un esempio vero: il bando SWIch 2026 della Regione Piemonte
- La scheda del catalogo (8.754 caratteri) rimandava alla pagina della Regione. Prima il sistema si fermava lì.
- Con la ricerca a più giri: scheda del catalogo, pagina della Regione (22.281 caratteri), poi gli allegati: il bando completo (177.687 caratteri), le definizioni, la normativa, le regole di compilazione. Totale: 6 documenti ufficiali, 293.206 caratteri, 158 requisiti.
- Dalla tabella del bando QUANTO ha letto: «Micro-piccole imprese: base 25%, maggiorazioni, massimo 60%» e i massimali per progetto (da 1.000.000 a 5.000.000 euro).

### 3.4 Cosa QUANTO non fa durante la ricerca
- Non usa un modello linguistico per «capire» cifre: i numeri si leggono con regole fisse e ogni cifra è legata alla frase da cui viene.
- Non legge percentuali da blog o riassunti.
- Non apre indirizzi non pubblici (reti interne, indirizzi locali) e non supera 400 richieste ogni 10 minuti.
- Non contorna i blocchi dei siti: se un sito non risponde, lo dice nel rapporto.

### 3.5 Limiti dichiarati
Le pagine costruite interamente con JavaScript danno poco testo; i PDF scansionati (immagini) non si leggono senza riconoscimento ottico; i motori di ricerca gratuiti possono bloccare un server cloud (per questo la scheda del catalogo e i suoi link sono il percorso principale).

## 4. Il catalogo nazionale

**Da dove viene.** Dal file aperto di **Incentivi Italia** (il portale nazionale che dal 24 novembre 2026 ha preso il posto di incentivi.gov.it, vedi capitolo 40), dalla mappa del sito di Invitalia e dalle pagine di ministeri, agenzie, Regioni e Unione europea (sezione 4 bis). Ogni voce ha nome, ente e link. Una volta, in totale, erano circa 6.000 voci; la maggior parte è chiusa.

**Cosa succede ogni notte** (li avvia GitHub, orari UTC; se manca il segreto `CRON_SECRET` il lavoro risulta fallito, vedi capitolo 37):
1. **03:00, aggiornamento.** Si scarica il file nazionale: si aggiungono le voci nuove, si aggiornano quelle già presenti e si tolgono dalle proposte quelle sparite.
2. **03:30, lettura delle schede.** Per ogni voce si legge la pagina ufficiale: titolo, descrizione breve, forma di agevolazione, costi ammessi, dimensione, regioni, ATECO, date di apertura e chiusura. I dati si salvano nella scheda.
3. **Pulizia.** Le voci chiuse (data di chiusura passata, o nome che cita solo anni passati e nessuna data) vengono eliminate. Per questo il catalogo «utile» resta di circa 780 voci.

**Come QUANTO sceglie quali bandi proporti (affinità).** Per le voci che non sono state ancora studiate, si calcola un punteggio da 0 a 1:
- fino a 0,45 per la quota delle tue spese che i «costi ammessi» della scheda coprono (se li coprono tutti 0,45, se ne coprono metà 0,225);
- più 0,50 se la misura è per soci come i tuoi (giovani, donne, senza lavoro);
- più 0,06 se il bando è della tua Regione, più 0,09 se il settore indicato coincide con il tuo (ATECO), più 0,03 se è per start-up innovative e tu lo sei;
- meno 0,18 se il settore indicato è un altro.
Si escludono: bandi chiusi, di un'altra Regione, di altra dimensione o ATECO, per soggetti che non sono imprese, e quelli per start-up se la tua impresa è avviata da anni. Affinità ALTA da 0,36, MEDIA da 0,15.

Esempio: un'azienda informatica di Torino. «Voucher per la digitalizzazione» di una Regione del Sud viene esclusa (Regione); «Bando SWIch Piemonte» sale in alto perché è piemontese e copre personale e consulenze, che sono le sue spese principali.

## 4 bis. Da dove arrivano i bandi: le fonti ufficiali

**Il problema.** Il catalogo nasceva da due sole mappe del sito (incentivi.gov.it e Invitalia): circa 5.500 voci, di cui solo una parte con la scheda letta e pochissime studiate a fondo. Per questo i bandi nel piano erano pochi: il piano usa solo quelli studiati.

**Il registro delle fonti** (`backend/app/core/official_sources.py`, pagina Bandi → «Da dove arrivano i bandi»). Ogni ente che pubblica bandi ha una riga con indirizzo, tipo e stato dell'ultimo controllo: 16 ministeri e dipartimenti nazionali, agenzie e fondi (MIMIT, Invitalia, SIMEST, Mediocredito Centrale, GSE, ENEA, ISMEA, INPS, ANPAL, INAIL, ICE, CDP, Agenzia delle Entrate, SACE, i fondi interprofessionali Fondimpresa, Fon.Ter, Fondartigianato e For.Te), il sistema delle Camere di commercio (Unioncamere, Punto Impresa Digitale), l'Unione europea (Funding & Tenders, CORDIS, EIC, Erasmus+, EEN, LIFE, EIF) e tutte le 20 Regioni e province autonome con le loro finanziarie e portali dei fondi europei (Lazio Innova, Finpiemonte, FILSE, Sviluppo Toscana, Sviluppumbria, Veneto Sviluppo, Sardegna Impresa, Euro Info Sicilia e altre): 90 fonti in tutto. Il 24 ottobre 2026 ne rispondevano 65 su 75 controllate; le altre (certificato non valido, sito spento, blocco dei programmi) sono segnate «Non raggiungibile» e riprovate a ogni controllo.

**Come si raccolgono i bandi.** Il raccoglitore parte dalla pagina dell'ente, apre al massimo quattro pagine-elenco collegate («Bandi e avvisi», «Incentivi»…) e tiene i collegamenti il cui testo nomina un bando, avviso, contributo, voucher, incentivo o finanziamento. Scarta gare d'appalto, concorsi, elenchi, graduatorie, delibere, bandi per i Comuni, immobili, personale, edizioni passate e programmazioni chiuse (es. «14-20»), e i nomi di sezione («Bandi e avvisi»). Il nome della voce è il testo ESATTO del collegamento; l'ente e la Regione vengono dal registro; **date, importi e requisiti non si scrivono mai dal nome**.

**Controllo sulla pagina.** Quando si legge la scheda di una voce raccolta, la pagina deve «parlare come un bando»: devono comparire almeno 3 espressioni tipiche (beneficiari, spese ammissibili, dotazione finanziaria, presentazione delle domande, a fondo perduto, scadenza…). Altrimenti la voce è marcata «scartata»: resta in memoria (così non rientra) ma non si mostra né si conta. Il 24 ottobre 2026 su 329 voci raccolte, 191 sono state scartate dal controllo e 133 tenute.

**Quando.** Ogni notte, nel lavoro delle 03:30, prima della lettura delle schede (15 secondi di raccolta, poi le schede). Chiunque può anche premere «Cerca nuovi bandi adesso» (una volta ogni 90 secondi). Le fonti meno recenti si controllano per prime.

**Cosa NON si vede.** Le pagine che costruiscono l'elenco con JavaScript (es. Lombardia – Bandi online, Marche – Bandi, Lazio Innova) non sono leggibili da un server: lo stato dice «Solo JavaScript». L'EU Funding & Tenders Portal richiede la sua interfaccia dati, non ancora collegata. Gli sgravi INPS sono inseriti a mano e verificati (Agevolazioni). Una fonte che funziona oggi può cambiare pagina domani: lo stato lo mostra.

**Perché gli studiati sono pochi, e cosa cambia.** Studiare un bando = scaricare e leggere per intero i documenti ufficiali: circa un minuto. Leggere la scheda è veloce ma non dà regole. Ora l'Allocazione parte da TUTTI i bandi letti: mostra per ciascuno un **tetto provvisorio** ricavato solo dalle cifre della scheda («agevolazione massima ÷ spesa massima», applicata alle spese dell'azienda coperte dai costi ammessi, mai oltre l'agevolazione massima; nessun tetto per prestiti, garanzie o schede senza cifre) e il pulsante «Studia a fondo tutti i bandi affini» li studia uno dopo l'altro (con avanzamento e pulsante per fermarsi), aggiornando la stima. Solo i bandi studiati entrano nel piano con importi veri.

Esempio: la scheda di «Contributo macchinari» dice «agevolazione fino a 40.000 €, spesa fino a 100.000 €» e ammette impianti e macchinari. L'azienda ha 500.000 € di beni strumentali: tetto provvisorio 40.000 € (intensità 40%). Dopo lo studio, regole, de minimis e requisiti danno l'importo vero (che può essere zero).

## 4 ter. I documenti per fare la domanda

**Cosa fa.** Per ogni bando (anche non ancora studiato) QUANTO cerca nella pagina ufficiale e nei documenti già letti i collegamenti a modulo di domanda, formulario / scheda progetto, allegati, dichiarazioni e istruzioni (PDF, Word, Excel), li scarica, li conserva per riaprirli e ne ricava che cosa chiedono (`backend/app/core/application_forms.py`, scheda «Per fare la domanda» nei Bandi e «Documenti per la domanda» nelle voci del catalogo e dell'Allocazione).

**Che cosa si legge** (regole fisse, nessun modello linguistico; ogni voce è la riga del documento con il nome del documento):
- **Documenti da presentare:** elenchi introdotti da «alla domanda devono essere allegati…», «da allegare», «documentazione da presentare», «allegare obbligatoriamente», e i titoli «Allegato B – …» nei bandi;
- **Domande a cui rispondere:** frasi che iniziano con Descrivere, Indicare, Specificare, Illustrare, Elencare, Motivare, Quantificare…, domande che finiscono con «?» e le sezioni numerate dei formulari;
- **Dati da inserire:** voci seguite da una riga da compilare («Denominazione ______», «Codice fiscale ……»);
- **Dichiarazioni da rendere:** caselle da spuntare (☐) e punti dopo «DICHIARA» («di essere una micro, piccola o media impresa…»).
Nei bandi e nei decreti si leggono solo gli allegati: domande, campi e dichiarazioni stanno nei moduli.

**Cosa si scarta.** Informative privacy, graduatorie, elenchi, delibere, regolamenti europei, proroghe e riaperture dei termini, siti di consulenti (si seguono solo siti ufficiali). Una pagina «Modulistica» si apre per un salto per prendere i file che elenca.

**Limiti dichiarati.** I PDF scansionati non si leggono (manca l'OCR) e i vecchi .doc / .xls nemmeno: il file resta scaricabile e porta un avviso. Molti enti pubblicano la domanda solo sulla piattaforma con accesso: in quel caso QUANTO dice che non ci sono documenti, non li inventa. Le frasi spezzate su due righe nel PDF possono comparire tagliate. **Prima di presentare si controlla sempre il testo ufficiale.**

Esempio vero (24 ottobre 2026, Invitalia «Investimenti sostenibili 4.0»): trovati modulo di domanda fac-simile (9 domande, 15 campi, 11 dichiarazioni), dichiarazione sui dati contabili e decreto direttoriale; «Avviso STEP 2026» di Sviluppumbria: domande di ammissione, procura, schede progetto (33 domande, 27 campi).

**Il catalogo e la ricerca guardano l'azienda (7 novembre 2026, dopo la revisione di tutto il portale).** Quando c'è un lavoro attivo con regione o ATECO: (1) la ricerca nelle Agevolazioni («Cerca nel catalogo») mostra solo i bandi che possono riguardare l'azienda; (2) la sfoglia dei bandi in memoria (pagina Bandi) segna ogni bando che non la riguarda con «Non per la tua azienda: motivo» e, con la casella «solo adatti alla mia azienda» (attiva di base), lo nasconde, dicendo quanti ne ha nascosti; (3) il catalogo raccolto dalle fonti ufficiali scarta all'origine le voci senza il nome del bando («Consulta qui l'Avviso», «Il testo dell'avviso»), le notizie di servizio («Avviate le procedure di erogazione…», «Boom di domande…») e le pagine che non sono bandi per imprese; le voci già raccolte che non passano il filtro si scartano a ogni raccolta notturna (mai una voce già studiata o richiesta da un cliente); (4) il settore si legge anche dall'ente che pubblica: ISMEA e il Ministero dell'Agricoltura sono agricoltura, il Dipartimento per lo Sport è sport, il Ministero della Cultura è cultura.

## 5. La lettura delle regole di un bando

Dopo aver scaricato i documenti QUANTO ricava tre cose diverse.

**a) Le regole numeriche** (le uniche che «accendono» i controlli del budget): per esempio «le consulenze non possono superare il 20% del totale», «tetto del costo orario 35 euro», «il contributo è pari al 50% delle spese». Si leggono con formule fisse. Se lo stesso testo dà due valori diversi per la stessa regola (75% e 70%), QUANTO non ne pubblica nessuno e li manda alla persona del Quartier Generale. Una regola già pubblicata non viene mai sovrascritta da una lettura successiva: solo una persona può correggerla. Ogni regola pubblicata ha un livello di affidabilità: PRIMARIA (letta dal testo ufficiale), SECONDARIA (da una guida), INTERPRETAZIONE (lettura di un testo ambiguo) o PARSING (estratta in automatico).

**b) I requisiti**: le frasi del bando che sono obblighi, divieti, limiti o informazioni, ognuna collegata al tema («chi può presentare domanda», «spese ammissibili», ecc.) e ai controlli del budget che riguardano.

**c) Le cifre**: tetti, soglie e importi presenti nel testo, strutturati.

Le regole pubblicate compongono un «insieme di regole» con un'impronta (hash): cambiare una regola cambia l'impronta e quindi anche l'impronta di ogni budget calcolato con quella regola.

## 6. Quanto vale un bando in euro

Per ogni bando adatto a un'azienda, QUANTO calcola un valore con un intervallo: dal valore prudente al valore con tutte le maggiorazioni. La percentuale viene da qui, in questo ordine:

1. **Regola pubblicata**: il bando dichiara «contributo pari al N% delle spese». Valore unico.
2. **Modello del bando** (per i bandi curati): per ogni bando dove l'aiuto non è una semplice percentuale, c'è una formula con le sue fonti e le sue ipotesi.
3. **Tabella del testo ufficiale**: la tabella delle intensità per dimensione d'impresa.

Il valore si calcola sulla spesa prevista dell'anno nelle categorie ammesse dal bando. Se il bando ha un tetto per progetto, il valore non lo supera.

### 6.1 Le tabelle di intensità
Molti bandi regionali scrivono le percentuali in una tabella per dimensione. QUANTO legge ogni riga dove la dimensione apre la riga («Micro-piccole imprese», «Medie imprese», «Grandi imprese») e prende la prima percentuale come **base** e la più alta come **massimo** (base più tutte le maggiorazioni). Per un'azienda piccola si usano solo le righe che la riguardano. Esempio: «Micro-piccole imprese 25% 20% 15% 60%» diventa base 25%, massimo 60%. Con 1.965.919 euro di spesa prevista: da 491.480 a 1.179.552 euro. Di ogni riga si conserva il testo da cui viene e il documento in cui sta.

### 6.2 I modelli dei bandi curati

| Bando | Natura del valore | Come si calcola | Ipotesi dichiarata |
|---|---|---|---|
| Nuova Sabatini | Contributo sugli interessi | Interessi convenzionali di un finanziamento a 5 anni al 2,75% (3,575% per 4.0 e green), rate semestrali costanti: 7,66% (10,0%) dell'investimento | Si finanzia l'intero investimento. Il metodo ufficiale è nella circolare MIMIT: verificarlo prima di indicare l'importo al cliente |
| Iperammortamento | Risparmio fiscale | Maggiorazione (180% fino a 2,5 milioni) per l'aliquota IRES del 24%: 43,2% dei beni | Serve reddito imponibile capiente e beni 4.0 |
| Fondo 394/81 (SIMEST) | Fondo perduto | 10% (con almeno un requisito) o 20% (imprese energivore) | Il finanziamento copre le spese; il fondo perduto rientra nel de minimis |
| Horizon Europe | Fondo perduto | Dal 70% (innovazione, imprese a scopo di lucro) al 100% (ricerca) | È un massimo teorico: solo la parte di spesa che entra in un progetto è finanziata |
| Fondo di Garanzia PMI | Garanzia (non è un guadagno) | 50% (liquidità) o 80% (investimenti) del finanziamento bancario | L'investimento è finanziato per intero con un prestito |

La **garanzia** non si somma ai contributi: si calcola solo l'importo garantibile (per esempio 78.861-126.178 euro su un finanziamento di 157.722 euro).

### 6.3 Quando manca la percentuale
QUANTO non inventa nulla. Il bando resta nella lista «Bandi senza una percentuale nei documenti letti» con il motivo, e si può rilanciare lo studio: la ricerca cerca apposta la percentuale.

## 7. Lo studio, i lavori e il profilo dell'azienda

**Lo studio e i lavori.** L'account è dello studio: nome, password e token valgono per tutto lo studio. Ogni azienda cliente è un **lavoro**: sotto il Profilo dello studio si aprono tanti lavori quanti sono i clienti, e ognuno ha il suo profilo, i suoi bilanci, i suoi documenti, il suo modello di previsione e i suoi risultati salvati. Il lavoro attivo si sceglie dal selettore in alto: tutte le pagine (Allocazione, Budget, Confronto) mostrano allora i dati di quell'azienda e di nessun'altra. Per questo non si mescolano mai: ogni dato aziendale vive con la chiave «studio + lavoro». Eliminare un lavoro cancella i suoi dati (si riscrive il nome per confermare), ma i template di budget restano allo studio.

**Cosa si salva da solo, per ogni lavoro.** Le scelte e i risultati restano: anno e percentuali dell'Allocazione, bandi inclusi nel piano, obiettivo e de minimis; il budget con il bando scelto e il risultato del controllo; il motore, il bando e i dati inseriti nel Confronto. Cambiando pagina si ritrova tutto com'era, e anche chiudendo e riaprendo QUANTO. I calcoli si rifanno da soli sugli stessi dati, con lo stesso risultato.

**Il profilo dello studio.** La pagina Profilo ha quattro sezioni: **Lavori** (le aziende clienti e il lavoro attivo), **Studio e dati** (nome, ruolo, ragione sociale e partita IVA dello studio, telefono), **Sicurezza** (cambio password con le regole in vista, uscita da tutti i dispositivi, ultimi accessi) e **Piano e dati** (crediti, operazioni recenti, esportazione di tutti i dati dello studio in un file, eliminazione dell'account con password e e-mail). L'e-mail è l'identificativo di accesso e non si cambia da qui.

**I token.** Il lavoro con QUANTO è libero: profilo, documenti, stima, bandi adatti, controllo del budget (anche cento volte mentre lo scrivi), assistente, Confronto e Verifica non costano nulla. I token servono dove c'è un calcolo grande o un consegnabile, e il costo segue **quanti dati si analizzano**:
- **Piano di allocazione: da 2 a 4,8 token.** 2 di base, più fino a 1,4 secondo il bilancio (quante righe di spesa analizza) e fino a 1,4 secondo i bandi nel piano (quanto sono corposi). Prima di calcolare, l'app mostra il costo con il suo perché e aspetta la tua conferma. Vale 30 giorni per lo stesso lavoro e anno: ricalcolare con altre scelte non costa di più; se i dati diventano più grandi si paga solo la differenza.
- **Consegnare un budget: da 1 a 2 token** (esportarlo o registrarlo): 1 fino a 25 voci, 1,5 fino a 60, 2 oltre. Una consegna vale 30 giorni per lo stesso budget.
- **Studiare un bando nuovo: 3 token** (1 per rifare lo studio di uno in memoria, 0 per uno già studiato); se la lettura è completa 1 torna indietro. I bandi vanno studiati prima dell'allocazione: solo quelli con regole pubblicate entrano nel piano, gli altri sono in «Da studiare».
- **Pubblicare un budget per tutti: +0,5 token** (Confronto → «Pubblica il tuo budget», o il tasto in fondo al Budget). Una volta per cliente e bando, al massimo 10 al mese. Allena il motore collettivo, che è ciò che rende QUANTO più preciso per tutti.

**Oggi è una fase di prova: tutto è gratuito.** I costi che leggi sono quelli previsti per il futuro: nessun token viene scalato e nulla si blocca (il menu a sinistra mostra «Prova gratuita»). Il listino previsto: **Studio 209 € al mese o 1.999 € all'anno**, con **15 token al mese**; **Studio Pro 499 € al mese o 4.790 € all'anno**, con 40 token (non ancora attivabile). Con Studio hai 15 token al mese (quelli non usati restano fino a 30), più **10 di benvenuto che non scadono**. Quando finiscono, **10 token in più costano 149 €**. Si spendono prima quelli del mese, poi gli altri. Se un'operazione fallisce i token tornano da soli. Se finiscono, il lavoro continua e si fermano solo piano, consegne e studi nuovi, con un messaggio chiaro; un anticipo di cortesia di 2 token evita di restare bloccati. Dove si vede: in basso nel menu a sinistra e in Profilo → Piano e dati. Le ricariche sono richieste: il pagamento online non è ancora attivo e le elabora il titolare dal Quartier Generale (Utenti → Accredita). Esempio: uno studio con 12 clienti in un mese fa 4 piani (15,6 token), 10 consegne (13), studia 2 bandi nuovi (4 con i premi) e pubblica 6 budget (+3): consuma 29,6 token, 15 inclusi e 14,6 in più, cioè 2 pacchetti da 25 €.

### 7.1 Il profilo dell'azienda e i documenti

**I documenti** (visura, bilanci, buste paga, F24, bozze di candidatura, altri file) si caricano nel Profilo. Il lettore trasforma ogni file in campi e per ogni campo dice quanto è sicuro: AUTO (sicuro), da verificare, confermato, corretto. Entrano nei calcoli solo i campi sicuri o confermati da una persona; i campi incerti restano da controllare e il totale dell'anno viene segnalato come parziale finché non si verificano.

**Da dove viene ogni dato.** Ogni valore ricorda se viene da un documento (con quale), se è stato scritto a mano o se è derivato (per esempio la regione dalla provincia). Un valore scritto a mano non viene mai sovrascritto da una nuova lettura. Se un documento viene eliminato, i valori che ne venivano decadono.

**La dimensione dell'impresa** (micro, piccola, media, grande) si ricava da dipendenti e fatturato con le soglie europee. È indicativa: non guarda il totale di bilancio né le imprese collegate.

**Documenti fatti come quelli veri.** Un bilancio vero è lungo (stato patrimoniale, conto economico, rendiconto, nota integrativa, relazione, spesso un allegato con il dettaglio conto per conto) e ripete gli stessi costi in più tabelle. QUANTO legge gli importi anche senza centesimi, ignora i piè di pagina, e quando i costi compaiono più volte usa **una sola tabella**: quella che torna con il «Totale costi della produzione» del documento e ha più righe riconosciute, così nessun costo si conta due volte. Lo stesso vale per la domanda di contributo (costi per voce, per pacchetto di lavoro, per persona). Dove un'etichetta compare più volte conta la più specifica («Addetti» e non «numero medio annuo di addetti»; ATECO prevalente e non secondario). Nei modelli F24 si leggono le sole sezioni con codice tributo e un importo nella colonna «a credito compensati» è un credito, non un debito. I costi che nessun bando rimborsa (imposte indirette, quote associative, liberalità, svalutazioni, carburanti) vanno nella categoria **«Altro (non agevolabile)»**: sono nel totale dei costi ma non nelle cinque categorie di spesa.

**Cosa QUANTO legge, oltre a visura e bilanci.** Ogni file riconosciuto diventa dati, con il foglio e la riga (o la pagina) da cui vengono:

| File | Cosa ne ricava | A cosa serve |
|---|---|---|
| Excel dell'organico | persona per persona: livello, contratto, ore, RAL | il budget del personale, il controllo del costo orario |
| Libro cespiti (Excel) | i beni, il costo storico, l'ammortamento | beni a fine vita da rinnovare, ammortamento da non contare |
| Registro delle fatture ricevute (Excel) e fatture elettroniche (XML, anche in un archivio ZIP) | spese per voce e per anno | le spese per voce del budget |
| Bilancio di verifica del gestionale (Excel o CSV) | i costi conto per conto | il bilancio di un anno senza PDF |
| Bilancio in formato XBRL | ricavi, costi, personale, utile per esercizio | confronto con il bilancio PDF |
| Budget dell'azienda, piano degli investimenti, piano delle assunzioni (Excel) | gli importi dell'anno del progetto | il budget dal piano, non dalla previsione |
| Registro degli aiuti (Excel), dichiarazione de minimis, visura aiuti dell'RNA | le concessioni con data, regime, importo, COR | il residuo de minimis e la verifica |
| Libro soci | quote dei soci; le società socie si nominano, le persone restano un codice | impresa unica |
| Dichiarazioni IVA, IRAP, REDDITI | volume d'affari, valore della produzione, reddito | coerenza con il bilancio |
| Estratto conto | il saldo alla data | controllo di liquidità |
| Preventivi dei fornitori | fornitore, numero, validità, importo, voce | l'importo vero di un acquisto previsto |
| DURC, contratto di locazione, credito ricerca e sviluppo, piano di ammortamento di un finanziamento | scadenze e importi | requisiti e cumulo |

Un file che non si riconosce resta archiviato, senza inventare nulla. I tracciati della visura RNA e dell'XBRL che QUANTO legge oggi sono quelli dei file di prova: sul primo file vero potrebbe servire un adattamento.

**Coerenza tra i documenti.** Nella pagina «Cosa ho letto dai documenti» la scheda «Coerenza tra i documenti» confronta carte che parlano della stessa cosa. Esempio: il volume d'affari IVA 2025 è 1.579.064 € e i ricavi del bilancio 1.583.200 €: differenza 0,3%, torna. Se la differenza supera il 5% viene segnalata da spiegare. Controlla anche che le quote dei soci sommino il 100%, la scadenza del DURC, l'età della visura aiuti e i preventivi scaduti.

**Come si lavora nel Profilo di un cliente.** La pagina è fatta di sezioni che si aprono e si chiudono, ognuna con il suo riassunto già in testa: «Configurazione guidata» (aperta finché il profilo non è completo), «Il profilo dell'azienda» (chiusa: dice solo quanti dati mancano), «I documenti» (aperta solo se c'è qualcosa da fare), «Cosa ho letto dai documenti» e «Aiuti ricevuti». In cima c'è sempre **un solo «Prossimo passo»**, con il pulsante che porta esattamente al punto giusto: carica la visura, rispondi alla domanda, completa il dato mancante, verifica le letture incerte. Esempio: con 17 buste paga la cui RAL è solo stimata, il pulsante «Verifica ora» apre la verifica rapida, una tabella con valore letto e frase di origine di tutte le letture; togli il segno a quelle che non tornano e confermi le altre con un clic. Un pulsante in un'altra pagina (per esempio «Completa il profilo» nell'Allocazione, o «Carica il registro del personale» nel Budget) apre il Profilo già sulla sezione giusta, con un anello che evidenzia il punto. Il dettaglio di un documento si apre subito sotto di lui; se le letture incerte sono tutte giuste, «Sono tutte giuste» le conferma insieme, e «Vai al prossimo» passa al documento successivo.

**Tutti i file dell'azienda** si possono aprire, scaricare uno per uno o tutti insieme in un archivio ZIP con l'elenco.

## 7 bis. Che tipo di impresa è, e le domande al cliente

QUANTO lavora con tre tipi di impresa, perché cambia il documento di partenza e quindi i dati da inserire:
- **Società di capitali** (SRL, SRLS, SPA…): partono dal **bilancio** e dalla visura. Servono ricavi e i costi per categoria.
- **Società di persone** (SNC, SAS, società semplice) e **ditte individuali o liberi professionisti**: non hanno il bilancio, hanno la **dichiarazione dei redditi** (Modello Redditi). Bastano **due numeri**: i ricavi o i compensi (quadro RF, RG o RE) e le spese per lavoro dipendente; il resto è facoltativo.

**Chi ha scelto società di persone o ditta individuale non legge mai la parola «bilancio»**: ogni schermata, messaggio e domanda dell'assistente parla di «dichiarazione dei redditi» (e di «periodo d'imposta»), il passo del profilo chiede i due numeri invece di caricare il PDF, la forma giuridica non è più obbligatoria e la domanda sulla start-up innovativa non compare. Il tipo di impresa **si deduce da solo** dalla forma giuridica della visura (S.r.l., S.N.C., «impresa individuale»…); se non si riconosce, è la prima domanda della scheda. Le **domande al cliente** (pulsante «Nuovo cliente», una per schermata) raccolgono quasi tutto con un tocco: tipo di impresa, impresa già costituita o da costituire, regione e provincia, codice ATECO (anche secondari), dipendenti, anno di costituzione una **sola domanda sull'età** della maggioranza dei soci o del titolare (meno di 35 anni, da 35 a 39, 40 o più: chi ha meno di 35 anni ne ha anche meno di 40, quindi non si chiede due volte) e tre risposte sì/no che nessun documento può dare: impresa a prevalenza femminile (per una ditta: «il titolare è una donna»), un socio o il titolare disoccupato o inoccupato, impresa regolare con DURC, contributi e imposte (più «start-up innovativa» solo per le società di capitali). «Non so» lascia la risposta vuota: le agevolazioni che dipendono da quella risposta restano «da verificare», non vengono scartate né indovinate.

## 7 ter. Le agevolazioni che non sono bandi

La pagina **Agevolazioni** raccoglie, famiglia per famiglia, tutto ciò che può aiutare l'impresa a crescere oltre ai bandi:
- **Esoneri e sgravi INPS**: Bonus Giovani 2026 (esonero del 100% dei contributi, fino a 500 € al mese, 650 € nella ZES unica, per 12 o 24 mesi), Bonus Donne 2026 (fino a 650 €, 800 € se la lavoratrice abita nella ZES unica), Bonus ZES 2026 (650 € al mese per 24 mesi, per chi ha 35 anni o più ed è disoccupato da 24 mesi, in imprese fino a 10 dipendenti nella ZES unica), Bonus Stabilizzazione 2026 (500 € al mese per 24 mesi), assunzione di madri con tre figli, Decontribuzione Sud. **Non si sommano**: per ogni assunzione conta il più ricco. Valgono per assunzioni a tempo indeterminato nel 2026; richiedono DURC regolare, incremento occupazionale netto, nessun licenziamento per motivo oggettivo nei 6 mesi prima e dopo; Bonus Giovani, Donne e ZES sono aiuti di Stato, la Stabilizzazione no. Dettagli e fonti nel capitolo 38.
- **Incentivi regionali all'occupazione** (FSE+), **voucher occupazionali**, **tirocini** con indennità rimborsata (Garanzia Giovani), **bonus di trasformazione del tirocinio**, **apprendistato** (sgravio e formazione esterna gratuita): importi e requisiti cambiano da Regione a Regione, quindi QUANTO **non scrive nessun importo**: dice come funziona, cosa serve e cerca nel catalogo il bando della Regione dell'impresa (da studiare a fondo come ogni altro bando).
- **Vantaggi fiscali** sulle assunzioni (maggiorazione del costo deducibile) e **nuove imprese e autoimpiego** (Resto al Sud 2.0, Autoimpiego Centro-Nord, Smart&Start, microcredito).

Per ogni misura l'app dice **«per te sì»**, **«da verificare»**, **«non per te»**, **«scaduta»** o **«dopo la costituzione»**, e perché: le condizioni sull'impresa (regione e ZES, dipendenti, DURC, tipo di impresa) si controllano da sole sul profilo; quelle sul lavoratore (età, genere, mesi senza lavoro) sono «chi assumere», una scelta del datore. Ogni misura porta la sua **fonte** e il suo **grado di verifica**: «letta su fonti secondarie» (le circolari INPS riportate dalla stampa specializzata, da confermare sul sito INPS prima di presentare la domanda) oppure «parametri da leggere nel bando». Le circolari cambiano ogni anno: l'elenco ha una data dell'ultimo controllo.

**Dalla misura agli altri strumenti.** La pagina Agevolazioni non è un elenco da leggere: ogni misura porta all'azione successiva. Per le famiglie regionali e per le nuove imprese, «Cerca nel catalogo» trova i bandi della Regione dell'impresa; per ognuno **«Fai il budget per questo bando»** (se il bando è solo letto in breve lo studia a fondo e poi apre la pagina Budget con la bozza dalle spese dell'impresa) e **«Vedi nell'allocazione»** (lo porta nel piano che decide quale bando paga cosa). Per gli esoneri INPS non esiste un budget da compilare, perché il vantaggio si applica in busta paga: **«Usa nelle assunzioni dell'Allocazione»** porta ai bisogni di crescita, dove si vede quante assunzioni servono, in quale reparto e quanto valgono al massimo.

**Dalla pagina Agevolazioni all'Allocazione (7 novembre 2026).** Prima il pulsante «Usa nelle assunzioni dell'Allocazione» portava solo alla pagina, senza scegliere nulla: l'agevolazione non entrava in nessun calcolo. Ora **sceglie davvero**: la scelta si salva per ogni lavoro (chiave `allocation_measures`), l'Allocazione la legge, il server (`POST /profile/measures/selection`, `measures.selection`) la valuta sull'impresa e la somma al totale. Regole: entra nel totale solo se è **applicabile** (nessun dato decisivo mancante: se manca il DURC, la sede o i dipendenti non si somma e si dice cosa manca); gli esoneri 2026 **non si sommano tra loro**: per ogni assunzione conta il più ricco; il valore è un **massimo** (tetto mensile × mesi × assunzioni; il numero di assunzioni parte da quelle che servono alla crescita prevista e si cambia con − e +). Per ogni scelta l'Allocazione mostra le condizioni sull'impresa rispettate o da chiarire, chi assumere, contratto e periodo, **le dichiarazioni** e le condizioni da rispettare, il cumulo e gli aiuti di Stato, la procedura, la norma e la fonte. Una misura non applicabile non si può scegliere; una «da verificare» si sceglie ma resta fuori dal totale.

**Chi assume l'impresa: una agevolazione per persona (10 novembre 2026).** Prima si sceglieva una misura alla volta e due esoneri 2026 per persone diverse non si sommavano (contava solo il più ricco, anche se le persone erano due). Ora la pagina chiede **chi si assumerà**: per ogni persona sesso, età (sotto o dai 35 anni in su) e da quanto è senza lavoro (meno di 6 mesi, 6-12, 12-24, 24 o più). Le persone arrivano già pronte dal bisogno di crescita («servono 2 persone»); i dati si completano a mano. Per **ogni persona** QUANTO sceglie **una sola** misura, la più ricca tra quelle che valgono per l'impresa (regione, DURC, dipendenti) **e per lei** (età, sesso, mesi senza lavoro): esempio, un under 35 disoccupato da 24 mesi in Puglia ha il Bonus Giovani a 650 € × 24 mesi = **15.600 €**; una donna di 40 anni che abita in Puglia, disoccupata da 12-24 mesi, il Bonus Donne a 800 € × 12 mesi = **9.600 €**. Persone diverse si sommano. **L'anno di assunzione conta**: gli esoneri 2026 valgono solo per chi è assunto entro il 31/12/2026, quindi una persona assunta nel 2027 non li ha e il piano del 2027 non li somma per lei (prima si sommavano comunque: era un errore). Per il 2027 servirà una nuova norma, che QUANTO non inventa. Se per una persona un'agevolazione è certa e un'altra più ricca dipende da un dato mancante (per esempio il sesso), si conta la certa e si mostra l'altra («potrebbe valere di più: Bonus Donne, 19.200 €, se indichi il sesso»). Una persona a cui manca un dato decisivo si mostra («non nel piano: manca l'anno di assunzione») ma **non entra nel totale**; il suo massimo possibile compare a parte («altri X € al massimo, se i dati mancanti lo confermano»). Le persone indicate diventano da sole le agevolazioni dell'Allocazione (stessa chiave `allocation_measures`, righe «assegnate» con i mesi di ogni persona: `POST /profile/measures/assign`, `measures.assign`). I pulsanti «Usa nell'Allocazione» sulle singole misure sono stati **sostituiti** da questo elenco di persone: le scelte fatte in passato restano nell'Allocazione finché non si indicano le persone, poi le sostituisce la scelta per persona. Per le famiglie regionali il «Cerca nel catalogo» descritto sopra non serve più premerlo (vedi il paragrafo seguente).

**Le misure regionali sono collegate al catalogo da sole.** Tirocini, voucher, incentivi all'occupazione e apprendistato mostrano «N bandi aperti · Regione» (ricerca per nome nel catalogo, solo bandi aperti e solo quelli che possono riguardare l'impresa: `bandi.open_by_terms`); aprendo la misura si vede l'elenco con «Fai il budget» e «Vedi nell'Allocazione» (che studia il bando a fondo se serve). Se non ce ne sono lo dice. **Quanto sono fresche le regole:** la pagina dice quanti giorni fa sono state controllate e, oltre 45 giorni, lo scrive tra le cose che servono. Non c'è ancora un controllo automatico sul testo delle circolari INPS.

## 8. La stima dell'anno dopo

La stima parte dall'ultimo bilancio disponibile e applica a ogni voce (personale, beni strumentali, consulenze, spese generali, formazione, e anche ricavi) una variazione annua per gli anni che mancano.

**Da dove viene la percentuale di ogni voce, in ordine:**
1. quella scritta da te in questo calcolo;
2. quella del tuo modello di previsione (indicata dal cliente, dal suo CFO o stimata dal tuo studio);
3. quella che risulta dai due ultimi bilanci (già inserita, senza che tu debba riscriverla).

**La spiegazione di ogni riga** usa i numeri dei documenti. Esempio: «Nel bilancio 2024 il personale era 748.700 euro, nel 2025 890.700: +19,0%. I ricavi sono passati da 1.327.900 a 1.583.200 (+19,2%): la voce pesa il 56,4% e poi il 56,3% dei ricavi, in linea. Gli addetti medi sono passati da 13 a 15». Sotto la riga si indicano i nomi dei file da cui vengono i dati. Se la variazione supera il 25% l'anno, compare un punto di attenzione.

La formula è: stima = ultimo bilancio × (1 + variazione) elevato al numero di anni.

## 9. I bandi adatti

**Regola ferrea (24 ottobre 2026): un bando che non può riguardare l'azienda non è mai «da verificare».** Prima bastava che mancasse una percentuale o un dato perché un bando finisse tra i «da verificare»: così un bando sugli autobus elettrici del PNRR era comparso per un negozio di abbigliamento. Ora ogni bando studiato passa per questi controlli (`backend/app/core/relevance.py`), e basta un NO per escluderlo, con il motivo scritto:
- **Apertura**: stato dichiarato, scadenza letta, finestra delle regole.
- **Spese ammesse**: almeno una categoria di spesa dell'azienda è ammessa?
- **Territorio**: se il nome o l'ente nominano una Regione, una provincia o un capoluogo («Camera di commercio di Chieti e Pescara» = Abruzzo), la sede deve essere lì; per i bandi del catalogo conta anche la Regione della scheda ufficiale.
- **Settore (ATECO)**: se il bando nomina un settore (trasporti e autobus, agricoltura e pesca, semiconduttori, turismo, cultura e cinema, sanità, ricerca industriale, sport, commercio) il codice ATECO dell'azienda deve rientrarci; se il bando non nomina settori non si esclude nulla; se l'ATECO manca non si esclude per un dato che manca. Per i bandi del catalogo valgono anche codici ATECO, settori elencati e dimensione della scheda.
- **Chi può presentare domanda**: se il testo nomina solo enti pubblici, Comuni, scuole, associazioni, famiglie o persone fisiche e nessuna impresa, non è per un'azienda.
- **Start-up**: se è riservato alle start-up innovative.

Ogni controllo vale OK (dimostrato dai dati), NO (smentito dai dati) o DA VERIFICARE (manca un dato, e si dice quale). Il risultato:
- **Adatto**: nessun NO, nessun controllo decisivo da verificare, e c'è un valore in euro. **Solo gli adatti entrano nei calcoli e nel piano.**
- **Da verificare**: nulla lo esclude, ma manca un dato decisivo o il valore. Ogni scheda dice che cosa manca. **Non si somma mai e non entra mai da solo in un piano o in un progetto.**
- **Non adatto**: almeno un NO. Ogni scheda mostra il motivo («Il bando è rivolto a: trasporti e mezzi di trasporto. Il tuo codice ATECO 47.71.10 non rientra.»).

Le stesse regole filtrano il catalogo («Da studiare») e i bandi collegati a ogni idea di progetto. Esempio: per un negozio di abbigliamento in Abruzzo (ATECO 47.71.10) il bando Horizon Europe e il bando FVG per la validazione di tecnologie sono «Non adatti» (settore e Regione), mentre il voucher digitalizzazione di una Camera di commercio abruzzese resta tra gli adatti.

Quando una voce supera un tetto del bando (consulenze, spese generali), QUANTO dice quanto è ammissibile e quanto resta a carico.

## 10. Il piano, il potenziale massimo e il bilancio ricostruito

**Il totale e da dove viene (7 novembre 2026).** Nella parte «Tutti insieme» (e nel progetto scelto) il riquadro «Il totale e da dove viene» somma le tre fonti di contributo e dice, per ognuna, di che tipo è: **bando sulle spese dell'anno** (dal piano, senza contare due volte la stessa spesa), **bando a progetto** (dal piano del progetto scelto; non si somma se il progetto include anche le spese correnti, già contate) e **agevolazione sul lavoro**. Ogni riga mostra il contributo, la **quota del totale**, la **percentuale applicata** (per un bando la percentuale delle spese ammissibili, per un'agevolazione l'esonero e il tetto mensile), su che cosa si calcola, e, aprendola, **perché è stata scelta**: i controlli superati con il loro motivo (apertura, spese ammesse, territorio, settore, soggetti), che spese paga nel piano e in che percentuale, il tipo di aiuto e come si accede, il de minimis, il testo ufficiale con la fonte; per le agevolazioni, condizioni, dichiarazioni, cumulo e norma. Sotto compaiono i bandi inclusi ma non necessari (le loro spese sono già coperte) e le agevolazioni scelte ma non sommate, con il motivo. Un «da verificare» non entra mai nel totale.

**La barra in alto (dal 24 ottobre 2026).** In cima alla pagina Allocazione una barra fissa divide il lavoro in quattro parti, una alla volta: **1 · L'azienda** (profilo, stima delle spese, bisogni di crescita), **2 · Bandi adatti** (ogni bando da solo: adatti alle spese dell'anno, adatti a un progetto, da verificare, non adatti con il motivo, da studiare dal catalogo; le schede si scorrono di lato e ogni gruppo si apre e si chiude), **3 · Tutti insieme** (la somma dei bandi adatti alle spese dell'anno senza contare due volte la stessa spesa, il piano voce per voce, i budget e il valore reale) e **4 · Progetti** (i bisogni dell'azienda, i progetti possibili, i bandi a progetto adatti, e per il progetto scelto il piano e un budget per ogni bando). Sopra ogni grafico c'è una riga che dice che cos'è e come si legge; sotto ogni riga di numeri la spiegazione resta visibile.

**Cosa serve per crescere (Bisogni).** Dal bilancio e dalla previsione dei ricavi QUANTO calcola, a parità di produttività, quante persone e quanti strumenti servono in più. Esempio: nel 2025 i ricavi sono 1.583.200 € con 15 persone (105.547 € a persona); nel 2027 si prevedono 2.249.512 € (+42,1%), quindi servono 21,3 persone; 5 sono già nel piano delle assunzioni e ne manca circa 1, a 59.380 € l'anno (personale 890.700 € ÷ 15). Per gli strumenti si usa il libro cespiti: beni per euro di ricavi (38,5%); a ricavi più alti servono più beni, meno quelli già nel piano degli investimenti. È un'ipotesi dichiarata, non una previsione: ogni cifra mostra i dati da cui viene, e se un dato manca (organico, libro cespiti) lo dice senza stimare. Da questi bisogni nasce il progetto **«Crescita prevista»**, il primo della lista: persone (tipo «Occupazione e assunzioni») e strumenti (tipo «Macchinari, impianti e beni strumentali»). Il tasto «Cerca i bandi che lo finanziano» lo calcola come scenario «Un progetto».

**In quali reparti servono le persone.** Il numero di persone si divide per reparto (marketing e vendite, tecnici e ingegneri, produzione e operai, magazzino e logistica, amministrazione, informatica): se lo studio li indica, valgono quelli; altrimenti QUANTO propone la **stessa composizione di oggi**, dai ruoli del registro del personale, e lo dichiara come ipotesi; senza ruoli lo chiede. Un tocco su − o + cambia la scelta. Il bisogno si riassume in **al massimo 40 parole** (esempio: «Per sostenere la crescita del 42,1% servono 3 persone (2 in produzione, 1 in marketing e vendite) e strumenti per circa 90.000 €. 5 assunzioni sono già in programma.»). Poi due strade: **senza scrivere nessun progetto**, gli esoneri INPS adatti (con quanto valgono al massimo per quelle persone e chi assumere); **con un nuovo progetto**, i tipi di progetto da scrivere per far finanziare quelle persone (per esempio sviluppo commerciale per il marketing, innovazione di prodotto per i tecnici, ampliamento della produzione per gli operai) e i bandi che li finanziano; il progetto «Crescita prevista» ha una riga di spesa per reparto e il budget di ogni bando nasce da lì.

**Come usa i bandi.** L'allocazione parte da tutti: la **lettura in breve** riguarda tutto il catalogo (la scheda ufficiale dice chi può partecipare, quali spese ammette, di quale regione è) e ordina i bandi per affinità; la riga «Li uso tutti» dice quante schede sono lette e quante sono già studiate. Solo i bandi **studiati a fondo** (regole e requisiti letti dai documenti) hanno un importo e fanno il piano. Per un progetto, QUANTO elenca anche i bandi del catalogo la cui scheda ammette le spese di quel progetto («Altri bandi che potrebbero finanziarlo»): si studiano con un tasto e, a studio finito, entrano nel piano. Quando si crea il **budget** di un bando solo letto in breve, QUANTO lo studia prima da cima a fondo, poi costruisce il budget.


**Il piano** è un problema di ottimizzazione risolto con un programma matematico esatto (HiGHS). Per ogni spesa decide quale fondo la paga e in che quota, rispettando:
- ogni spesa non è coperta oltre il 100%;
- il tetto di ogni fondo;
- i massimali per categoria (consulenze, spese generali);
- i fondi non cumulabili sulla stessa spesa;
- il plafond de minimis (300.000 euro in tre anni per impresa unica; meno per agricoltura e pesca, §34);
- le finestre di attività del bando.
Il solver lavora in euro per trovare la struttura migliore; gli importi finali sono interi in centesimi, arrotondati per difetto e **ri-verificati in aritmetica esatta** contro tutti i vincoli.

**Un piano esce sempre.** Non coprire nulla rispetta già ogni vincolo, quindi un piano valido esiste sempre. Il calcolo procede per passaggi: se un passaggio non risponde in tempo resta il piano del passaggio prima, e se non risponde neanche il primo QUANTO costruisce il piano voce per voce. Tutto il calcolo dura al massimo 25 secondi. Quando non è dimostrato che il piano sia il migliore possibile, la pagina lo dice; i limiti dei bandi sono rispettati in ogni caso.

Tre obiettivi: pagare il meno possibile di tasca propria (quello di default), coprire più spese possibile, usare meno fondi possibile.

**Il de minimis, in parole semplici.** È il tetto europeo agli aiuti «piccoli» (Reg. UE 2023/2831): un'impresa unica può ricevere al massimo 300.000 euro in tre anni mobili (50.000 per chi produce in agricoltura, 30.000 per la pesca). Conta solo per i bandi che lo dichiarano; gli altri non lo toccano.

**Quali bandi sono in de minimis.** Lo dice solo una fonte: la scheda curata del bando (per esempio il fondo perduto SIMEST) oppure il testo ufficiale letto, che cita il regime o i suoi regolamenti (2023/2831, 1407/2013). Se il testo lo cita ma lo nega («non rientra nel regime de minimis»), il bando non conta e la frase si mostra. Le fonti secondarie non servono a questo. Ogni bando in de minimis porta un'etichetta con la frase da cui viene.

**Quanto ne resta all'azienda: la stima automatica.** QUANTO non legge il Registro Nazionale degli Aiuti, quindi non inserisce un numero inventato: lo calcola da ciò che l'azienda ha dichiarato nel profilo, voce «Contributi pubblici ricevuti nell'esercizio» dei tre esercizi che precedono l'anno del piano. Per prudenza ogni contributo dichiarato conta come de minimis. Il residuo è 300.000 − somma, mai sotto zero, e porta sempre la sua base: **dato dichiarato** (tutti e tre gli anni compilati), **dato parziale** (alcuni anni; per gli altri non si sottrae nulla) o **ipotesi** (nessun anno compilato: si assume che non ci siano aiuti; non è un dato verificato). Il campo si può correggere a mano; l'assistente raccoglie i dati spiegando dove trovarli (visura aiuti RNA, provvedimenti di concessione, dichiarazioni firmate; per un gruppo si sommano le società collegate). In più il piano dice quanto de minimis usa davvero: se ne usa 17.000 euro, resta valido anche se l'azienda ne ha già ricevuti fino a 283.000. Il piano non si blocca mai in attesa di questo dato.

**Il piano è sempre lo stesso e sempre il massimo.** Stessi dati, stessi bandi nel catalogo, stesso risultato, in euro e in centesimi. Quando due fondi valgono uguale su una spesa, la scelta non dipende dall'ordine in cui arrivano ma da una regola fissa: prima il valore più alto, poi (a parità) il fondo senza de minimis, poi il fondo con il tetto più alto, poi il nome. Il piano considera di default **tutti i bandi adatti** e include da solo quelli che entrano nel catalogo; cambia solo se cambiano i dati dell'azienda o il catalogo (per esempio Invitalia pubblica un bando nuovo). Se togli dei bandi a mano, il piano è un sottoinsieme e lo dice.

**Come leggere i numeri del riquadro.** «Coperto dai bandi» è quanto delle spese dell'anno pagano i bandi (due cifre: scenario prudente e massimo con tutte le maggiorazioni); «Su una spesa di» è la spesa prevista; «Quota coperta» è il rapporto tra le due; «Resta a tuo carico» è il resto. Nella tabella «Da solo» è ciò che darebbe ogni bando se fosse l'unico, «Nel piano insieme» ciò che serve davvero quando lavorano insieme. Gli scarti di pochi centesimi sono arrotondamenti: il piano lavora in centesimi interi, sempre per difetto. La legenda è sempre visibile sotto i risultati.

**Cosa mostrano i grafici.** Tutti i bandi del piano compaiono in legenda e in tabella, ognuno con il suo colore (12 colori). Un bando che non porta euro in più è indicato «non serve»: la sua spesa è già coperta da un bando più conveniente (una spesa riceve un solo fondo perduto) o ha raggiunto il suo tetto. Non è scartato e rientra da solo se i dati cambiano.

**Il potenziale massimo** combina tutti i bandi adatti. Regola di prudenza: due contributi a fondo perduto non si sommano sulla stessa spesa, quindi ogni voce riceve un solo contributo, il migliore. Garanzie, interessi e risparmi fiscali invece possono convivere. Il piano si calcola due volte: con le percentuali prudenti e con le percentuali massime, e si mostra l'intervallo.

Esempio (azienda di prova, spesa 1.965.919 euro): da 1.307.746 a 1.863.062 euro coperti (66,5% e oltre), con 8 bandi. Sommando i bandi uno per uno si arriverebbe a 2.394.221 euro: la differenza è la stessa spesa che non si può pagare due volte.

**Il bilancio ricostruito** è un grafico: per ogni categoria di spesa, quanto copre ciascun bando e quanto resta a carico.

Il valore è un massimo teorico: parte dalla spesa prevista come se fosse tutta progetto. Nota professionale da riportare al cliente: l'esito reale dipende dall'istruttoria e dalle risorse disponibili.

## 11. La bozza di budget dal profilo e i pacchetti di lavoro

**La bozza di budget** si costruisce sull'azienda, non copiando l'ultimo bilancio. Il **personale è persona per persona**: dall'organico letto nei documenti (registro del personale in Excel e buste paga) ogni dipendente diventa una voce con livello, contratto, retribuzione annua lorda e quota di tempo sul progetto. Le **altre spese sono voci precise** (affitti, energia, licenze software, trasferte…), ognuna con la sua fonte: il budget dell'azienda per l'anno del progetto se è stato caricato, il piano degli investimenti per gli acquisti di beni, altrimenti la previsione dal bilancio. L'**ammortamento non entra**: è il costo di beni già acquistati. Tiene le voci che il bando ammette (quelle che esclude per nome restano fuori), applica la quota di progetto che scegli (per esempio 50% della spesa annua e del tempo di ogni persona) e riduce le voci sopra i tetti. Ciò che manca (investimenti previsti, tabella di un contratto) è scritto nell'elenco «cosa manca».

**Dall'allocazione ai budget dei bandi**: dopo l'allocazione su più bandi, «Crea i budget dei bandi» ricava il budget di ognuno, controllato con i suoi 60 criteri e verificato insieme agli altri (nessuna persona oltre il 100% del tempo, nessun cumulo vietato, de minimis rispettato). Si aprono nella pagina Budget uno alla volta.

**Come si accede a un bando (non tutti chiedono un progetto)**: nella scheda di ogni bando, «Progetti e voci di spesa», QUANTO dice con quale modalità si accede, con un esempio e la frase del testo che lo prova.

| Modalità | Esempio | Su cosa si calcola | Le spese correnti sono una base valida? |
|---|---|---|---|
| Progetto o investimento | ricerca e sviluppo, Smart&Start | le spese nuove del progetto | solo per forma (spese generali a forfait, personale realmente dedicato) |
| Credito d'imposta automatico | iperammortamento, Transizione 5.0 | gli acquisti qualificati dell'anno | no: contano i beni acquistati |
| Garanzia e liquidità | Fondo di garanzia PMI | il finanziamento bancario da garantire | sì: serve il fabbisogno di cassa |
| Occupazione | incentivi alle assunzioni | le persone assunte e i loro requisiti | no: contano le assunzioni |
| Spese commerciali | SIMEST: fiere, e-commerce, export | le spese commerciali del programma | sì, se sostenute per il programma e dopo la domanda |
| Ristoro | caro energia, crisi | i dati storici di bilancio | sì: si calcola sui bilanci |

Esempio semplice: un'azienda spende ogni anno 20.000 € di fiere. Con SIMEST sono una base valida; con un bando di ricerca no (serve un progetto nuovo); con il Fondo di garanzia non conta nessuna delle due.

**Spese dell'anno e Un progetto: i due scenari dell'Allocazione.** La pagina mostra un solo **Risultato**, con un interruttore a due posizioni, perché i bandi sono di due famiglie diverse e non vanno mescolati. **Spese dell'anno**: le spese che l'azienda sostiene comunque (personale, affitti, licenze…), coperte dai bandi che **non chiedono un progetto**: crediti d'imposta automatici, spese commerciali, incentivi alle assunzioni. **Un progetto**: spese nuove e straordinarie (un investimento, una ricerca), coperte dai bandi che **finanziano progetti**. Un bando a progetto non paga le spese correnti, quindi non entra nelle spese dell'anno: nella sua scheda c'è scritto «Finanzia le spese nuove di un progetto» e, al posto dell'importo, i progetti possibili. «Includi nel piano» e «Includi nel progetto» sono la stessa spunta: decide quali bandi entrano nel calcolo dello scenario che stai guardando, e le due scelte restano separate (passare da uno scenario all'altro non cancella nulla). Esempio: con le sole spese dell'anno, 2 bandi coprono 148.000 € su 2,1 milioni (7%); il progetto «Rinnovo dei beni a fine vita» ha un suo calcolo, con i bandi che finanziano progetti come questo.

**Da dove nascono i progetti, e cosa succede se per un bando non ce n'è.** Le idee di progetto nascono dai documenti dell'azienda (piano degli investimenti, beni a fine vita, piano delle assunzioni, formazione, promozione, energia). Ogni idea elenca i bandi che finanziano quel tipo di progetto, e ogni bando a progetto mostra le idee collegate. Se per un bando a progetto i tuoi documenti non suggeriscono nessuna idea adatta, QUANTO non ne inventa: lo scrive («nessun progetto tra quelli proposti») ed elenca quei bandi nella sezione Progetti; serve un progetto scritto dal cliente.

**Idee di progetto**: nell'Allocazione, il passo «Idee di progetto e misure senza progetto» è facoltativo (senza, il piano parte dalle spese annuali dell'azienda). Propone progetti ricavati dai documenti: investimenti già in programma, beni a fine vita, assunzioni previste, formazione, promozione. Ogni spesa è **nuova** (la causa il progetto), **corrente** (l'azienda la sostiene già: valida o no a seconda del bando) o **da quantificare** (serve un preventivo). Sono ipotesi da validare con l'imprenditore. Esempio: il piano delle assunzioni prevede un data engineer a settembre: l'idea dice che mancano RAL e livello e propone i bandi per l'occupazione, che chiedono contratto e DURC, non un progetto. Il costo del personale si rendiconta sulle ore realmente dedicate e alla retribuzione vera: il controllo 15 la confronta con la busta paga.

**Preventivi**: se hai caricato il preventivo di un fornitore per un acquisto previsto, l'idea di progetto usa l'importo del preventivo (il più basso se sono più d'uno) al posto di quello del piano, e lo scrive con il fornitore e la validità. Un preventivo scaduto non si usa e viene segnalato. Esempio: il piano prevede 45.000 € di infrastruttura cloud; il preventivo di Nuvola Datacenter è di 48.600 €: l'idea mostra 48.600 € e ricorda che il piano diceva 45.000 €.

**Quanto vale davvero, e quando incassi** (passo 8 dell'Allocazione): un contributo nominale non è un incasso. Per ogni bando del piano scrivi la probabilità di successo, il costo di istruttoria e la percentuale del consulente (anche zero): QUANTO non li inventa, e senza mostra solo il nominale. Con le ipotesi calcola il valore atteso e il netto, e la probabilità sopra la quale conviene. Anticipo e mesi di rimborso si leggono dal bando se le sue regole sono pubblicate; li puoi correggere. Poi mostra mese per mese quanto l'azienda deve anticipare (le spese si pagano subito, i contributi arrivano dopo) e quali altri aiuti già presi (credito d'imposta ricerca e sviluppo, altri aiuti del registro) si sommano. Esempio: contributo di 60.000 €, probabilità 50%, consulente 10%, istruttoria 3.000 €: ci si può contare per 30.000 €, tolti 3.000 € di consulente e 3.000 € di istruttoria restano 24.000 €. Un secondo bando da 30.000 € con probabilità 20% e istruttoria 8.000 € vale 6.000 € e costa 8.000 €: non conviene alle ipotesi indicate.

**Livelli di contratto mancanti** (area riservata, Fonte B): se una persona ha un livello che non è in tabella, il controllo del suo costo orario resta in attesa e la bozza di budget lo scrive. Se tutti i livelli già pubblicati di quel contratto hanno gli stessi parametri (ore, oneri, TFR), il manager può preparare una **bozza** che aggiunge i livelli mancanti con gli stessi valori. La bozza non conta nei calcoli finché il manager non la controlla sul testo del contratto e la pubblica attestandolo. Se i livelli pubblicati hanno parametri diversi non si deduce nulla: la tabella va caricata dal contratto. Esempio: COMMERCIO ha i livelli 3 e 4 con 1.680 ore, 29,5% e 8,33%; manca il 5: si prepara la bozza con 1.680 ore, 29,5% e 8,33% anche per il 5, il manager verifica sul contratto e pubblica.

**Voci escluse lette dal testo**: se il testo di un bando dice che una voce non è ammissibile, QUANTO propone l'esclusione ma **non la attiva da sola**: va in revisione e la conferma una persona nel Quartier Generale. Una voce letta male toglierebbe soldi ammessi.

**L'azienda di prova si aggiorna da sola**: chi ha già caricato l'azienda di prova la trova all'ultima versione aprendo la pagina dei documenti (i file nuovi o cambiati si caricano da soli, quelli tolti dal set di prova si eliminano). A chi non l'ha mai caricata non viene caricato nulla.

**De minimis e impresa unica**: nel Profilo, «Aiuti ricevuti, impresa unica e registro nazionale». Si rispondono cinque domande sui legami con altre imprese, si elencano le imprese collegate, e per ognuna (la tua azienda e le collegate) si riportano le concessioni della visura aiuti ufficiale dell'RNA con la data di consultazione. QUANTO le confronta con i documenti, calcola il residuo del triennio sommando tutte le imprese e, finché la verifica non è completa e recente (30 giorni), usa nel piano un residuo ridotto del 10% del tetto. La visura aiuti, se la carichi come documento, viene letta da sola (data, misura, regime, importo, COR) e confrontata con il registro e con la dichiarazione de minimis; se la dichiarazione dice che l'impresa non è collegata ad altre, QUANTO propone «No» a tutte e cinque le domande, ma la risposta resta tua. La verifica si attesta; non sostituisce la dichiarazione firmata dal legale rappresentante. Esempio: l'azienda risulta aver ricevuto 16.500 €, ma la visura mostra anche 40.000 € di una controllata: l'impresa unica ne ha già usati 56.500, e finché la visura non è caricata e recente il piano usa 270.000 € invece di 283.500.


**I pacchetti di lavoro (WP)**: se il bando divide il lavoro in WP, QUANTO assegna ogni voce ammessa a un WP rispettando le quote minime e massime di ogni WP, le categorie ammesse e i tetti per categoria dentro ogni WP, e si avvicina alle quote desiderate. È un programma lineare misto-intero. Esempio: 100.000 euro di voci con WP al 50/30/20%: a voci intere lo scostamento è di 10, 5 e 5 punti; dividendo una sola voce scende a zero. I vincoli dei WP li dichiara chi sa come il bando divide il lavoro: non si leggono dal testo.

**I video.** Il video di presentazione (circa 40 secondi) è nella pagina iniziale. I 17 video tutorial stanno nella pagina del loro strumento, come una scheda con la locandina che si apre al clic: nel Profilo «Lo studio e i lavori» e «I documenti diventano dati»; in Bandi «Il catalogo» e «Studiare un bando»; nell'Allocazione, dentro ogni passo, la stima, i bandi adatti, il valore in euro, il risultato, i progetti, il valore reale e gli incassi, i budget dei bandi; nel Budget «Il budget e i 60 criteri»; in Verifica «Il registro firmato»; nel Confronto «I template»; accanto all'assistente «L'assistente guidato». Tutti sono raccolti in Guida → Video, e il percorso completo in 9 passi è in Guida → Percorso rapido. I numeri nei video sono esempi con l'azienda di prova fittizia.

## 12. Il budget e i 60 criteri

Nella pagina Budget ogni sezione di consultazione è chiusa di base: **Cosa chiede il bando** (obblighi, divieti e limiti estratti dai documenti, con i controlli collegati), **Controllo per controllo** (la griglia dei 60 criteri), **Controlli sull'intero budget**, **Come lo fanno aziende simili** (il budget accanto al consiglio del motore collettivo, con lo scarto voce per voce) e **Riassunto**. Una voce si apre in una scheda a parte, con i suoi controlli o per modificarla.

**Come nasce un budget, in quattro passi.** (1) **Leggo il bando**: dai testi ufficiali ricavo le regole (percentuali, tetti, voci escluse, date). I 60 criteri sono una lista fissa, uguale per tutti i bandi; **36 funzionano sempre** perché guardano solo i dati della voce (per esempio il calcolo del costo orario di una persona, l'IVA, l'ammortamento, i metodi di pagamento), **24 dipendono da una regola del bando** (per esempio il tetto sul costo orario, il tetto percentuale sulle consulenze, la data da cui le spese sono ammesse, il plafond de minimis, la non cumulabilità). Ogni regola letta accende i suoi criteri; se il bando non dà una regola, quei criteri restano spenti e sulle voci risultano **«non valutato»**, mai «superato». Nella pagina Bandi, scheda «Controlli attivati», una griglia di 60 quadratini mostra per ogni bando quali sono accesi dalle sue regole, quali girano solo sui dati e quali sono spenti. Esempio: un bando che dichiara «le consulenze non superano il 20% del totale» accende il criterio 31; un bando che non dice nulla sulle consulenze lo lascia spento, e la sua riga di consulenza risulta «non valutata» su quel punto. (2) **Preparo la bozza** dai documenti dell'azienda: ogni persona con livello e RAL, le spese una per una; lascio fuori ciò che il bando non ammette e riduco ciò che supera i tetti. (3) **Controllo con i 60 criteri**: i criteri guardano il **budget**, non il bando (il bando fornisce le regole, il budget è ciò che si controlla); ogni voce risulta ammessa, ridotta, respinta o in attesa di un documento, con il motivo, e il controllo si ripete da solo a ogni modifica. (4) **Correggi e registra**: sistemi le voci segnalate, poi esporti e registri il budget con un'impronta firmata. Se per quel bando e quella nicchia esistono template (pagina Confronto), il consiglio suggerisce come ripartire il budget; se non ce ne sono, la bozza parte solo dai dati dell'azienda e QUANTO lo dice. **QUANTO non promette un budget «vincente»**: lo rende ammissibile e coerente con le regole; se il bando sarà vinto dipende dal progetto e dagli altri candidati, e la graduatoria non è prevedibile.

**Allocazione e budget.** L'allocazione decide quale bando paga quale spesa; non è un budget. Dopo l'allocazione, «Budget dei bandi» ricava **un budget per ogni bando** del piano (ognuno ha le sue regole e si presenta a parte, quindi non esiste un budget unico) e li verifica anche insieme: nessuna persona oltre il 100% del tempo, nessun cumulo vietato, de minimis rispettato. Nella pagina Budget i budget del piano compaiono come una barra di schede, una per bando. **«Esci dal gruppo»** (prima «Chiudi il gruppo») non unisce né calcola nulla: toglie la barra e ti lascia a lavorare su **un solo budget**, quello che hai aperto; gli altri escono dalla barra e le modifiche non salvate si perdono (con una conferma). Per riaverli: Allocazione → «Budget dei bandi». Esempio: tre bandi del piano annuale danno tre budget; salvi o esporti ognuno per il suo bando; «Esci dal gruppo» serve solo se vuoi lavorare su uno di essi senza la barra.

Quando premi «Controlla il budget», il motore applica i 60 criteri a ogni voce e poi guarda il budget intero. Un criterio gira solo se il bando dichiara la regola e la voce ha il dato: altrimenti risulta «non valutato», mai «superato». Per ogni voce l'esito è ammessa, ridotta, respinta, in attesa di documento o non valutata, con il motivo e la fonte della regola. Il file «I 60 criteri spiegati» descrive ogni criterio con un esempio.

Esempio: tetto consulenze 20% del totale ammissibile. Inserisci 30.000 euro di consulenze con altre spese per 70.000: ne vengono ammessi 17.500, perché 17.500 è il 20% di 87.500 (70.000 più 17.500).

## 13. Il registro firmato

Ogni budget controllato può lasciare un'impronta (radice di Merkle: una sola impronta che riassume tutte le righe). L'impronta entra in un registro dove si può solo aggiungere: ogni riga contiene l'impronta della precedente e una firma. Cambiare il passato rompe la catena. La voce n. 1 del registro non si può cancellare, per costruzione. Un revisore può verificare un budget con la chiave pubblica, anche senza accedere ad altro.

## 14. Il Confronto: i template e come l'algoritmo impara

### 14.1 A cosa serve
Il Confronto risponde a una domanda da commercialista: «Per un'azienda di questa nicchia, che sceglie questo bando, com'è fatto di solito il budget che vince?». La risposta nasce dai template che salvi tu (e, se condivisi, da quelli degli altri).

### 14.2 Cos'è un template
Un template è una scheda con:
- la **nicchia**: il codice ATECO dell'azienda (per esempio 01.11 = coltivazione di cereali; la nicchia è identificata dalle prime due cifre e dal settore: Agricoltura, Manifattura, Informazione e comunicazione...);
- il **bando** scelto;
- la **ripartizione del budget** in otto voci: personale, beni strumentali, consulenze, ricerca e sviluppo, spese generali, formazione, comunicazione, altro. Devono sommare 100%;
- l'**esito**: bozza, presentato, ammesso, non ammesso (e, se vuoi, il punteggio);
- dimensione, Regione, importo del budget e una nota.

Esempio: un'azienda agricola sceglie un bando e costruisce un budget con il 13% in consulenze, il 16,1% in ricerca e sviluppo, il 45% in beni strumentali, il resto in personale, spese generali, formazione e comunicazione. Il commercialista lo salva come template con esito «presentato».

### 14.3 Come nasce il consiglio
Quando chiedi il budget consigliato per una nicchia e un bando, QUANTO cerca i template simili su sei livelli, dal più preciso al più generale:
1. stessa nicchia e stesso bando;
2. stesso settore e stesso bando;
3. stesso bando;
4. stessa nicchia;
5. stesso settore;
6. tutti i template.
Usa il **primo livello che ha almeno 3 template**. Se nessuno ne ha 3, dice «ancora pochi dati» e non inventa nulla.

Poi fa una **media pesata**: ogni template pesa secondo l'esito.

| Esito | Peso |
|---|---|
| Ammesso | 3 |
| Presentato | 1,5 |
| Bozza | 1 |
| Non ammesso | 0,25 |

Esempio numerico: tre template della stessa nicchia e dello stesso bando, quota consulenze 20% (ammesso), 5% (non ammesso), 13% (bozza). Media pesata = (3 × 20% + 0,25 × 5% + 1 × 13%) / (3 + 0,25 + 1) = 17,5%. Senza pesi sarebbe il 12,7%: il budget che ha vinto trascina il consiglio.

Il consiglio comprende anche:
- l'**intervallo tipico** per ogni voce (media più o meno la dispersione dei template): dove c'è più libertà e dove no;
- il **livello di fiducia**: ALTA se si usa il livello 1 con almeno 8 template; MEDIA se si usa il livello 1, 2 o 3 (c'è un bando preciso); BASSA se si usano solo livelli generici;
- gli **stili di budget**: con almeno 6 template, un raggruppamento automatico (k-means con seme fisso, quindi ripetibile) trova gruppi di budget simili e dice quanti di ciascun gruppo hanno vinto; se i gruppi non sono ben separati, non si inventano stili;
- una **spiegazione** in frasi: quanti template, quanti ammessi, quali voci pesano di più.

### 14.4 Come l'algoritmo si auto-migliora
Non c'è un addestramento notturno né una «scatola nera»: il consiglio si ricalcola ogni volta, da tutti i template, quindi **migliora da solo a ogni dato nuovo**. In concreto:
1. **Più template, livello più preciso.** Con 2 template della stessa nicchia e dello stesso bando QUANTO scende a un livello più generale (stesso settore, o tutti) e la fiducia è bassa; con 3 template arriva il consiglio preciso (fiducia media); con 8 diventa alta.
2. **Gli esiti spostano il consiglio.** Quando il bando risponde, aggiorni l'esito del template. Se un budget passa da «presentato» ad «ammesso», il suo peso sale da 1,5 a 3 e il consiglio si sposta verso quel budget. Se passa a «non ammesso», il peso scende a 0,25.
3. **Misura onesta.** Ogni volta che salvi un template, QUANTO registra a quanta distanza era dal consiglio che c'era in quel momento (metà della somma degli scarti, da 0 a 100%). Quando ci sono almeno 5 esiti noti tra i budget vicini al consiglio (scarto fino al 10%) e almeno 5 tra gli altri, QUANTO mostra se i budget vicini vincono più spesso. Finché i dati non bastano, lo dice.
4. **Riproducibile.** Ogni consiglio porta l'impronta dei template usati: stessi template, stesso consiglio.

Esempio: un commercialista lavora con aziende agricole. Mese 1: salva 3 template: fiducia media. Mese 6: ne ha 9, 4 ammessi: fiducia alta, intervalli più stretti, e due stili («beni strumentali» e «consulenze»), con 4 ammessi sul primo. Un nuovo cliente agricolo sceglie lo stesso bando: il consiglio mostra una ripartizione di partenza basata su 9 casi reali.

### 14.4 bis Gli esempi di partenza nel motore collettivo
All'inizio i budget reali sono pochi, quindi il motore collettivo contiene **48 template di esempio**: per ogni bando con regole pubblicate (Horizon Europe, FVG, Smart&Start, SIMEST, Iperammortamento, Sabatini, Investimenti sostenibili 4.0) ci sono ripartizioni del budget per nicchie ATECO plausibili, **controllate con le regole di quota di quel bando**: categorie ammesse, tetto sulle consulenze, forfait sulle spese generali. Il risultato è «conforme», «conforme con riduzioni» (il motore taglierebbe una parte) o «non conforme» (una voce non è ammessa). Ci sono anche casi non conformi: servono per imparare cosa evitare.

Non sono budget di aziende reali e non hanno un esito di bando: «conforme» non vuol dire «ammesso». Per questo nel Confronto compaiono come «esempi» (per esempio «3 reali + 5 esempi»), non contano come ammessi, pesano la metà e, quando in un gruppo ci sono 8 template reali, non contano più. Con soli esempi la fiducia è sempre bassa. Il motore interno non li usa. Il titolare può vederli, ricrearli o toglierli dal Quartier Generale.

Esempio: scegli Smart&Start e la nicchia software. Prima, senza dati, il Confronto diceva «ancora pochi dati». Ora mostra un consiglio di partenza (beni poco sotto la metà, personale circa un quarto, consulenze circa un quinto) basato su 3 esempi, con fiducia bassa. Man mano che salvi budget veri, il consiglio si sposta verso di loro.

### 14.5 La mappa nicchie e bandi
Mostra, per ogni nicchia, quali bandi hanno scelto i clienti, con la ripartizione media, quanti sono stati presentati e quanti ammessi. Serve a vedere a colpo d'occhio «che cosa fanno le aziende agricole» o «che cosa fanno le imprese informatiche».

### 14.6 I due motori e la privacy
Lo studio sceglie con quale motore confrontarsi:
- **Motore collettivo**: lavora sui template **pubblicati per tutti**, in forma anonima: così l'algoritmo si auto-migliora con i dati di tutti. Pubblicare è la scelta predefinita e regala 0,5 token (una volta per cliente e bando, al massimo 10 al mese); chi preferisce può tenere un template «solo nello studio»: allena soltanto il motore interno, e lo si può pubblicare dopo dall'elenco.
- **Motore interno**: lavora solo sui template del tuo studio. Serve a vedere come lavora il tuo studio, senza influenze esterne.
L'elenco dei template dello studio è sempre visibile (con il cliente da cui vengono) e lì si aggiorna l'esito. I template contengono solo nicchia, bando, Regione, dimensione, quote ed esito: ragione sociale e partita IVA non vengono nemmeno salvate. La nota libera resta dello studio e l'algoritmo non la usa. Dei template degli altri studi si usano solo gruppi di almeno 3: sotto questa soglia non entrano, così nessuno può risalire a un singolo cliente. Nel Confronto compaiono solo i bandi affini al lavoro attivo (stesso criterio dell'Allocazione); chi ha partecipato a un bando diverso lo cerca per nome.

### 14.6 bis Il consiglio verificato con le regole del bando (10 novembre 2026)
Il consiglio è una media dei budget degli altri: se la media sfora una regola del bando, prima la proponeva lo stesso. Ora ogni consiglio e ogni budget che confronti vengono **verificati con le regole di quota del bando** (categorie ammesse, tetto sulle consulenze, forfait sulle spese generali). Se non le rispettano, la pagina lo dice, spiega quale regola e quanto, e propone **la stessa ripartizione portata dentro le regole** (le voci non ammesse escono, le consulenze scendono al tetto, il resto si redistribuisce in proporzione), con il tasto «Parti da questa versione». La versione corretta si propone solo se rispetta tutte le regole. Se le regole del bando non sono ancora state lette, lo dice invece di fingere di aver controllato.

**La probabilità di partenza per l'Allocazione.** Con almeno **3 budget di un bando con esito deciso** (ammesso o non ammesso; i presentati senza risposta non contano e gli esempi mai) il Confronto offre nel «Valore reale e incassi» del piano il dato «2 ammessi su 3 budget con esito noto (stessa nicchia e stesso bando). Usa 67%». Prima la stessa nicchia e lo stesso bando, poi tutto il bando. Si accetta o si corregge: non si applica da solo.

### 14.7 Nota professionale
Il consiglio è una statistica sulla struttura della spesa, non una previsione di esito. Non sostituisce la verifica dei requisiti formali con la documentazione del cliente.

## 15. Il Quartier Generale

L'area riservata al titolare dell'account. Contiene: panoramica con i contatori; timeline di ogni operazione; mappa delle operazioni; archivio dei bandi (ogni documento scaricato con testo e file originale, regole e requisiti modificabili, rilettura, esportazione, eliminazione); catalogo; tabelle ufficiali (CCNL e simili, versionate per data); utenti; esplora del database (sola lettura per il registro firmato, che non si può toccare); questo manuale.

### 15.1 L'assistente guidato

Dove l'utente dovrebbe inserire dati o muoversi nell'app, può affidare il lavoro all'assistente (pulsante «Assistente» nel menu, oppure «Fallo fare all'assistente» nei punti in cui serve). È una **chat**: si scrive cosa si vuole fare (per esempio «prepara la bozza di budget», «calcola il potenziale massimo», «dichiara gli aiuti ricevuti») oppure si sceglie uno dei suggerimenti sopra la barra di scrittura. L'assistente capisce la richiesta con parole chiave, non è un modello linguistico, e se non capisce lo dice. L'app si riduce a sinistra, in una scheda con gli angoli arrotondati, con sotto due pillole (il passo in corso e «Interrompi»); a destra, sullo sfondo giallo sfumato, compare la chat con l'elenco di **tutti i passaggi**, che si spuntano man mano. Mentre l'assistente lavora l'app si muove da sola (cambia pagina, salva, calcola) e non si può toccare. Quando manca un dato lo chiede nella chat, e per ogni campo spiega in parole semplici **cos'è, cosa scrivere, perché serve, dove si trova e un esempio**. Si può interrompere in qualsiasi momento con «Interrompi», scrivendo «annulla» o chiudendo, e riprendere da soli.

Le attività: **calcolare il potenziale massimo** (controlla i dati, chiede quelli che mancano, stima l'anno, cerca i bandi adatti, verifica il de minimis, mostra il risultato); **preparare la bozza di budget** (sceglie il bando, la quota di progetto, crea la bozza dall'azienda con le persone già dentro, chiede le persone una per una con ruolo, CCNL, livello, RAL, quota di tempo e mesi solo se nei documenti non ci sono, e controlla il budget con i 60 criteri); **dichiarare gli aiuti già ricevuti**; **completare i dati dell'azienda**. L'assistente esegue solo le azioni che farebbe l'utente e non inventa mai un dato: usa ciò che l'utente scrive o che è già nel profilo. Se una tabella necessaria non esiste (per esempio nessun CCNL pubblicato) lo dice e salta il passaggio, senza scegliere al posto dell'utente.

## 16. Quello che QUANTO non fa

- Non firma e non presenta la candidatura: ne prepara una bozza, se lo studio la vuole (sezione 26).
- Non prevede l'esito di un bando: il Confronto è una statistica, il potenziale è un massimo teorico.
- Non somma garanzie e contributi.
- Non usa percentuali da fonti non ufficiali.
- Non carica bandi da testo libero: i bandi si studiano dal catalogo con il processo standard (il caricamento manuale di documenti è riservato all'operatore nel Quartier Generale).

## 17. Glossario in parole semplici

- **Aliquota / intensità**: la percentuale delle spese che il bando rimborsa.
- **Fondo perduto**: soldi che non si restituiscono.
- **ATECO**: il codice che dice di che settore è l'azienda.
- **Nicchia**: un gruppo di aziende dello stesso settore (stesse prime due cifre ATECO).
- **De minimis**: un tetto agli aiuti piccoli: 300.000 euro in tre anni per impresa unica, meno per agricoltura e pesca.
- **CUP**: il codice che identifica un progetto finanziato con soldi pubblici.
- **Impronta (hash)**: un codice che cambia se cambia anche una sola cifra.
- **Template**: la scheda di un budget con nicchia, bando ed esito.
- **Fiducia**: quanto è solido un consiglio, in base a quanti template lo sostengono.

## 18. Cosa cambia con gli agenti (10 novembre 2026)

**Allocazione: novità e segnali.** In cima alla pagina l'agente dice quanti bandi ha letto e studiato, quanti sono adatti e quanto vale il totale; e **cosa è cambiato dall'ultima volta che l'hai aperta** (bandi diventati adatti o non più adatti, con «Ho visto»). La novità si calcola all'apertura della pagina, confrontando i bandi adatti di adesso con quelli salvati per quel lavoro (chiave `agent_seen`): non è un calcolo notturno. Su ogni bando, in «Dettagli», c'è «Il giudizio sbaglia: non è per questa azienda» (o «invece è per questa azienda» se il bando risultava non adatto): il segnale è **anonimo** (un codice per studio, ATECO a due cifre e regione; tabella `relevance_signals`, una volta per studio e bando) e un manager lo legge nel Quartier Generale → Catalogo («Giudizi di pertinenza segnalati dagli studi») per decidere se aggiungere una parola al dizionario dei settori. Nessuna parola entra da sola; un bando segnalato «non è per me» esce dal piano di quel lavoro.

**Le agevolazioni regionali collegate al catalogo** cercano nel nome del bando parole precise, non una parola sola: «Voucher occupazionali» non trova il «Voucher Doppia Transizione», il bonus per trasformare un tirocinio non trova i bandi di «trasformazione digitale».

**Dal Budget al Confronto.** «Confronta con chi ha già vinto» porta nel Confronto il bando, il codice ATECO e le quote del budget appena controllato. Prima il Confronto poteva riaprirsi con il bando e le quote salvate in precedenza: ora le scelte salvate non sovrascrivono un budget appena arrivato.

**Tempi.** Il calcolo dei bandi per un lavoro è stato **misurato**: 0,7 secondi sul database di prova. Non è stato ottimizzato; si rimisura quando ci saranno molti più bandi studiati.

**Budget.** La pagina apre con la sua striscia (cosa ho preparato, cosa ho trovato sulle voci, cosa manca: un CUP, una busta paga) e un pulsante che cambia col momento: «Vai ai bandi», «Controlla il budget», «Confronta con chi ha già vinto».

## 19. Bando o agevolazione, territorio provato, studio che dice cosa fare (10 novembre 2026)

**Un'agevolazione non ha un budget.** Non tutto ciò che QUANTO trova è un bando con un progetto da presentare. Un credito d'imposta automatico (per esempio l'iperammortamento), una garanzia sul finanziamento, un incentivo alle assunzioni o un ristoro calcolato sui bilanci **non hanno un budget di spese**: si usano in dichiarazione, con la banca o in busta paga. Per queste voci il portale le chiama **agevolazioni** (non «bando») e **non mostra in nessuna pagina** un pulsante che porti al Budget: nell'Allocazione la scheda dice «È un'agevolazione: non si fa un budget» e il valore resta nel piano; nella pagina Budget non si possono scegliere dal menu; i budget preparati dall'Allocazione le saltano e le elencano a parte («Nel piano, ma senza budget»); la bozza dal profilo le rifiuta. Hanno un budget i bandi a progetto e quelli che finanziano un programma di spese commerciali (fiere, e-commerce, export). Come si decide: dalla modalità letta nei testi del bando; per le voci non ancora studiate dalla «forma di agevolazione» della scheda ufficiale (credito d'imposta, agevolazione fiscale, garanzia, esenzione, sgravio = niente budget) o, se manca, da parole del nome come «credito d'imposta» o «agevolazioni fiscali».

**Il territorio si prova, non si presume.** Un bando di un ente locale (Comune, Unione dei comuni, Comunità montana, GAL, Camera di commercio) vale solo per le imprese di quel territorio. Prima bastava che nulla lo escludesse; ora serve una **prova positiva**: il nome dell'ente è un capoluogo o una provincia della regione dell'impresa, oppure la scheda ufficiale indica la sua regione. Altrimenti il bando non si propone, con il motivo scritto. Esempio: a un'impresa abruzzese non compare più «Comune di Corleto Perticara – Bando occupazione e territorio» (Basilicata). Per le agevolazioni regionali (tirocini, voucher, incentivi all'occupazione) i bandi collegati devono essere **provati nella regione** dell'impresa: le misure nazionali non compaiono sotto una misura regionale.

**Lo studio dice cosa si può fare, non «completo» o «parziale».** Studiare un bando legge i documenti ufficiali; non può far comparire una percentuale o un tetto che i documenti pubblici non scrivono. Per questo dopo lo studio la pagina dice in una frase cosa si può fare: «Lette 7 regole numeriche: il budget si controlla con queste regole», oppure «I documenti ufficiali letti non scrivono regole numeriche: il budget non si può controllare con le regole del bando. Non è un difetto dello studio», e se la percentuale c'è o no. Lo studio si fa **dove si clicca** (Agevolazioni, Allocazione, Budget, Bandi): nessun rimando ad altre pagine. «Riprova la lettura» compare solo se non si è letto nessun documento ufficiale (siti non raggiungibili) o se la lettura ha più di 60 giorni; altrimenti rifarlo darebbe lo stesso risultato. «Studia e fai il budget» apre il Budget solo se il budget si può fare e controllare; altrimenti il motivo resta sotto la voce.

**Meno passaggi.** «Prepara e apri i budget dei bandi» (in cima all'Allocazione) crea i budget e apre direttamente la pagina Budget se stanno bene insieme. Dopo lo studio di un bando del catalogo, l'Allocazione apre il gruppo dove è finito e lo evidenzia; arrivando dalle Agevolazioni con «Vedi nell'Allocazione» la stima si ricalcola e la scheda del bando si apre da sola.

## 20. Niente sparisce dalla somma, ricerca su tutto il catalogo, caricamento visibile (10 novembre 2026)

**Ogni bando che non entra in «Tutti insieme» dice perché.** Sotto il totale c'è «Fuori da questa somma, e perché»: un bando a progetto («finanzia le spese nuove di un progetto, non le spese correnti dell'anno: si calcola in Progetti», con il pulsante «Vai ai progetti»), un bando da verificare con un importo («da solo varrebbe 26.428 €, ma non si somma finché non è chiarito: …», con «Apri la scheda del bando»), una garanzia («non è denaro che arriva all'azienda, copre una parte di un prestito»), un bando tolto a mano («Rimetti nel piano»). Nel grafico di «Bandi adatti» hanno una barra **solo i bandi adatti**: verde se si sommano in «Tutti insieme», viola se sono a progetto. Un bando da verificare non ha barra, e nella sua scheda l'importo è grigio con la scritta «Da solo varrebbe · non conta». Esempio: prima «ON – Oltre Nuove imprese a tasso zero» compariva in verde con 26.428 € in «Bandi adatti» e spariva da «Tutti insieme» senza spiegazione.

**Stesse spese, stesse cifre.** Il valore di un bando «da solo» si calcola sulle stesse spese del piano (budget dell'azienda, acquisti previsti, previsione dal bilancio), non più sulla sola previsione: l'iperammortamento valeva 72.127 € in «Bandi adatti» e 119.284 € in «Tutti insieme»; ora vale 119.284 € in entrambi.

**Requisiti sull'impresa letti nel testo.** Se il bando scrive «imprese costituite da non più di 60 mesi» e il profilo dice che l'impresa è del 2010, il bando è **non adatto**, con la frase del bando come motivo. Se l'anno di costituzione manca, il bando è da verificare e il profilo chiede quel dato. Lo stesso per la compagine («in prevalenza giovani tra 18 e 35 anni o donne»): esclude solo se il profilo dice di no a entrambe; un punteggio in più o «comprese le imprese femminili» non sono requisiti. Se il testo dice «nuove imprese» ma non il limite, il limite non si inventa: resta da verificare.

**Bando o agevolazione: la scheda ufficiale controlla le parole.** La modalità letta dalle parole del testo si confronta con la «forma di agevolazione» della scheda ufficiale e con il nome. Esempio: «Finanziamento agevolato per la realizzazione di investimenti per l'innovazione digitale e/o per la transizione ecologica» citava liquidità e garanzie e risultava «agevolazione senza budget»; la scheda dice «finanziamento agevolato» e il nome dice «investimenti»: è un **bando a progetto**, con budget, e non si calcola sulle spese correnti dell'anno. Un credito d'imposta o un'esenzione scritti nel nome o nella forma restano agevolazioni; un incentivo alle assunzioni resta calcolato sulle persone; un prestito per la liquidità resta senza budget.

**La ricerca è su tutto il catalogo.** I bandi adatti si cercano tra **tutti** i bandi aperti del catalogo, non tra quelli già studiati. Ci sono due letture: quella breve della scheda ufficiale (chi può partecipare, quali spese, quale regione) per tutti, e lo studio a fondo (regole e importi) per i bandi che servono. Le schede non ancora lette ora **non si scartano**: si giudicano dal nome e dall'ente e, se nulla le esclude, compaiono in «Da studiare» con «Scheda da leggere». Aprendo l'Allocazione, QUANTO legge subito a lotti le schede che mancano e rifà il giudizio da solo. Una pagina ufficiale che non risponde si segna e si riprova dopo le altre, senza bloccare la fila. Resta una regola prudente: un bando di un ente locale (per esempio un piccolo Comune) si propone solo se è provato che sta nella regione dell'impresa; con tutte le schede lette, la prova viene dalla regione scritta nella scheda.

**Il caricamento si vede.** Aprendo l'Allocazione il riquadro «L'azienda» si riempie di nero da sinistra a destra mentre si caricano profilo, previsione e giudizio dei bandi; gli altri riquadri restano in attesa. Quando è pieno, si passa da soli a «Bandi adatti».


**Quanti bandi affini ci sono, e in che ordine.** Lo studio a fondo resta a richiesta: costa token ed è parte del modello di QUANTO. Ma l'Allocazione dice sempre quanti bandi di tutto il catalogo sono da studiare per l'azienda: in cima («Da studiare nel catalogo: 4 molto affini e 11 affini»), nel passo «Bandi adatti» e nella sezione «Affini da studiare · tutto il catalogo», con quattro numeri (molto affini, affini, poco affini, scheda da leggere) e i bandi divisi in questi gruppi, ognuno numerato secondo la sua posizione su tutto il catalogo. Tutti i molto affini e gli affini sono sempre nell'elenco, senza tagli; «Studia tutti i molto affini e affini» li studia tutti, non più solo i primi 60.

**Una segnalazione si può annullare.** «Il giudizio sbaglia» lascia una segnalazione anonima; accanto c'è «Annulla»: la segnalazione si cancella e, se il bando era stato tolto dal piano, ci rientra.

**La bozza di budget chiede solo ciò che serve, e lo fa caricare lì.** Si chiede solo ciò che il bando ammette: se il bando non ammette la formazione, la formazione non si chiede. Una categoria senza spese non è un dato mancante, perché l'azienda può non averne: è «facoltativa», chiusa in un riquadro. Ciò che serve davvero (le persone in organico quando nei documenti c'è solo il costo del personale; gli acquisti previsti per un bando a progetto; la RAL di una persona) compare in cima con tre righe: che cosa manca, quali documenti ho già letto («Ho letto: Bilancio 2025.pdf… Lì non c'è»), quale documento serve («Il registro del personale: nome o ruolo, livello, CCNL, RAL, ore»). Il pulsante «Carica…» lo carica sul posto e la bozza si rifà da sola. Esempio: senza bilancio, la bozza non dà più un errore ma propone «Carica il bilancio» (o, con la dichiarazione dei redditi, di scrivere i due numeri nel profilo).

**Un bando che «non serve» dice perché e quando servirebbe.** Con «Tutti i bandi inclusi» attivo, ogni bando che diventa adatto entra da solo nel piano (con l'etichetta «nuovo»). Se il programma non gli assegna nessuna spesa, la sua riga lo spiega. Esempio: «Fondo Salvaguardia imprese – Perché non serve: paga le stesse spese di «CCIAA Chieti Pescara…», che ne copre di più (66.070,17 € contro 33.035,09 €). Due contributi a fondo perduto non si pagano sulla stessa spesa: il programma tiene il più conveniente. Quando servirebbe: se «CCIAA…» non entra nel piano (per esempio se non viene concesso): da solo coprirebbe 33.035,09 €.» Accanto c'è «Toglilo dal piano». Lo stesso testo compare nel totale, sotto «Inclusi nel piano ma non necessari».

## 21. La homepage, la newsletter e le domande frequenti (15 novembre 2026)

**La homepage parla allo studio.** È editoriale e istituzionale: fondo bianco, apertura a tutta altezza con la fotografia di uno skyline all'alba, griglie a linee sottili al posto delle schede, il giallo del marchio solo per i dettagli. Le sezioni sono: il Metodo (cinque passi, dal documento del cliente alla domanda), un esempio che mostra una frase del bando diventare regola e calcolo, i 4 Agenti con il loro video e il video di lancio, la pagina per i commercialisti con principi e condizioni, Insights e newsletter, le domande frequenti, l'accesso.

**Gli articoli sono «in arrivo».** Non si pubblicano titoli o date di riempimento: compaiono i tre argomenti (normativa, bandi, studio) finché gli articoli veri non sono scritti.

**La newsletter salva solo ciò che serve.** L'iscrizione chiede l'indirizzo e il consenso esplicito; si salvano l'indirizzo, il momento e la versione del testo di consenso. Una seconda iscrizione non crea un doppione. Esempio: chi si iscrive due volte con «Studio@Esempio.it» e «studio@esempio.it» risulta iscritto una volta sola.

**Le 200 domande frequenti** sono scritte per il commercialista che valuta QUANTO, divise in quindici argomenti, con una ricerca che legge domande e risposte. Le risposte vengono dal documento tecnico (dossier v4.5) e dicono anche ciò che è in prova o da fare, per esempio che la lettura delle scansioni non è attiva in produzione o che i documenti legali sul trattamento dei dati vanno formalizzati prima dei clienti reali.

**Seconda versione (15 novembre 2026, dopo la revisione del titolare).** Solo i colori del marchio (bianco, nero, giallo), niente blu e nessun riquadro: i quattro verbi (Trova, Studia, Costruisce, Controlla) sono parole enormi il cui contorno si riempie di nero mentre si scorre; la pratica si compone riga per riga accanto ai cinque passi; i quattro agenti si passano il lavoro lungo un binario. La barra in alto è una pillola di vetro trasparente che sparisce scendendo e torna risalendo; il logo «Q» giallo non c'è più. Il video dei quattro agenti parte da solo e scorre in loop come un'animazione, senza controlli, con la spiegazione accanto. Il modulo della newsletter è stato tolto dalla pagina. In pagina restano 8 domande; tutte le 200 sono nel file `faq.md` (non collegato dall'interfaccia, per motori di ricerca e assistenti AI) e si possono chiedere a «Chiedi a QUANTO», che risponde solo con le risposte scritte. Esempio: alla domanda «qual è il prezzo?» risponde con «Quanto costa QUANTO?»; a una domanda che non c'entra dice che non ha una risposta scritta.

## 22. Richieste di accesso e Quartier Generale riordinato (16 novembre 2026)

*(Dal 12 dicembre la registrazione è libera: vedi capitolo 30. Questo percorso torna solo se il titolare spegne l'accesso libero.)*

**Chi si registra aspetta l'approvazione.** Il modulo «Richiedi accesso» del sito chiede nome, e-mail, password e, se vuole, lo studio. Non apre l'app: crea un account non attivo e una richiesta in attesa. Alla persona compare un riquadro con i tre passi (richiesta inviata, approvazione e livello, e-mail con «Accedi»). Se prova a entrare prima, con la password giusta legge «la tua richiesta è in attesa di approvazione»; con la password sbagliata resta «credenziali non corrette», così nessuno può scoprire quali indirizzi esistono. Le richieste in attesa sono al massimo 200: il modulo è pubblico e non deve poter riempire il database.

**Il titolare decide dal Quartier Generale, sezione Accessi.** Per ogni richiesta sceglie il livello e approva, oppure rifiuta con un motivo facoltativo. I livelli sono due: **Utente** e **Manager**. Oggi danno gli stessi poteri: gli aggiornamenti dei dati e le regole dei bandi sono solo del titolare (capitolo 37). Il Quartier Generale resta riservato al titolare: nessun livello lo apre. Esempio: Laura chiede l'accesso, il titolare sceglie «Utente» e preme «Approva come Utente»; l'account si attiva e Laura può entrare con la password scelta.

**L'e-mail è già scritta.** All'approvazione (e al rifiuto) QUANTO prepara oggetto e testo con il nome, il livello e il collegamento per entrare. QUANTO non spedisce da solo: «Apri nella posta» compila il messaggio nel programma di posta del titolare, che lo controlla e lo invia; poi preme «Segna inviata». Finché non è segnata, la richiesta resta tra le «E-mail da inviare» e il numero compare accanto a «Accessi». Si può anche copiare il testo.

*(Riordinato ancora il giorno dopo: le cinque voci di oggi sono nel capitolo 23.)*

**Quartier Generale: da 12 sezioni a 5.** Panoramica (poche cifre, tre grafici, le cose da fare in cima), Accessi (richieste, e-mail pronte, utenti), Attività (grafico delle operazioni cliccabile, cronologia, fascicoli per progetto), Dati (Bandi, Catalogo, Tabelle ufficiali, Storico budget, Documenti, Database) e Manuale. Niente è stato tolto: Timeline, Mappa operazioni e Fascicoli sono ora dentro Attività; Banca pattern è «Storico budget». Le informazioni che si ripetevano (numero di utenti, dimensione del database, registro) sono in una sola riga di stato in fondo alla Panoramica.

**Correzione.** Il pulsante di registrazione del sito chiamava per errore il registro firmato invece della creazione dell'account (due funzioni con lo stesso nome): ora è `requestAccess`.

## 23. Quartier Generale ricostruito, chatbot sui dati e Marketing LinkedIn (17 novembre 2026)

**Cinque voci, ognuna con una riga che dice a cosa serve.** A sinistra: **Oggi** (le cose da fare, quattro numeri, un grafico e il chatbot), **Accessi** (richieste, livelli, utenti), **Marketing** (sito, post e campagne LinkedIn), **Dati** (esplora, chiedi, correggi i contenuti) e **Sistema** (cronologia, salute, manuale). Le cose da fare compaiono in giallo solo quando ci sono: richieste da decidere, e-mail da inviare, post da approvare, account LinkedIn da collegare.

**Il chatbot risponde con i dati veri.** La domanda in italiano diventa una ricerca su un insieme di dati del datacenter. Con la chiave di Claude la traduce Claude; senza, un riconoscitore a parole chiave. La ricerca passa sempre dagli stessi controlli: solo colonne del catalogo, sola lettura, mai password, token, chiavi o testi integrali. La frase di risposta la scrive il codice dai numeri trovati, non il modello. Sotto ogni risposta c'è «Come ho cercato». Esempio: «utenti per livello» → «Utenti per livello: 5 in tutto; il gruppo più grande è USER con 3» e un grafico a barre.

**Il datacenter** (Dati → Esplora) elenca gli insiemi di dati per gruppo (Persone, Lavoro degli studi, Bandi e regole, Marketing). Per ognuno si sceglie come raggrupparlo (per una colonna o per giorno, settimana, mese), cosa misurare e il periodo; il risultato è un grafico o una tabella e si scarica in CSV.

**Marketing.** Ripreso da QUANTO Growth e portato dentro QUANTO. Due account LinkedIn previsti (profilo del fondatore e pagina QUANTO), collegati con il permesso ufficiale e i token cifrati. Un post passa da bozza a da approvare, approvato (o programmato, se ha una data) e pubblicato: senza approvazione non si pubblica (lo impone il database) e, se si modifica dopo, va riapprovato. «Pubblica ora su LinkedIn» lo invia davvero; «L'ho pubblicato a mano» lo segna soltanto. I post programmati e approvati partono da soli: GitHub controlla ogni ora tra le 5 e le 19 UTC (`/api/v2/cron/marketing`); partono anche quando si apre il Quartier Generale. Le campagne a pagamento hanno budget, date e dati giornalieri (impressioni, clic, spesa, contatti); QUANTO calcola il costo per clic e per contatto. Finché LinkedIn non concede l'Advertising API i numeri si inseriscono a mano o dal CSV di Campaign Manager. Statistiche, follower, visite e risposte di LinkedIn si aggiungono e non si riscrivono.

**Visite al sito.** La homepage registra le pagine viste e i clic su «Richiedi accesso» con una sessione casuale: niente nomi, indirizzi o IP. Si salvano la provenienza (sito di arrivo senza parametri) e i parametri utm, così si vede quanta gente arriva da LinkedIn e quanti chiedono l'accesso. Esempio: un link nel post con `?utm_source=linkedin&utm_campaign=lancio` fa comparire «linkedin» tra le fonti.

## 24. L'assistente a tutto schermo con i quattro agenti (18 novembre 2026)

**Una chat, come quelle che si usano tutti i giorni.** «Assistente» apre una schermata bianca a tutto schermo: in alto solo «quanto», «Guarda la pagina» e la chiusura. Al centro le quattro mascotte, la domanda «Cosa facciamo oggi?» e la barra per scrivere; sotto, i quattro agenti: **Fiuto** (agevolazioni), **Riparto** (allocazione e aiuti già ricevuti), **Spunta** (budget) e **Duo** (confronto). Un clic su un agente gli dà il suo lavoro.

**Gli agenti si fanno vedere mentre lavorano.** Ogni attività mostra la mascotte dell'agente che la fa, con il passaggio in corso scritto accanto (la mascotte si muove finché lavora), l'elenco dei passaggi e, quando serve un dato, il riquadro per scriverlo con «perché serve», «dove lo trovi» ed esempio. A fine lavoro: «Vedi il risultato nella pagina».

**Si agisce su tutto il portale.** Oltre alle attività (trovare le agevolazioni, calcolare il potenziale, preparare il budget, confrontare i bandi, dichiarare gli aiuti ricevuti, completare i dati dell'azienda) si può scrivere «apri …» con il nome di una pagina: l'assistente ci porta e si abbassa. Per esempio «apri bandi», «vai al budget». «Guarda la pagina» abbassa la chat in qualunque momento; una mascotte in basso a destra riporta indietro e dice se l'agente sta ancora lavorando o aspetta un dato. Il titolare può anche fare domande sui dati («quanti utenti per livello?»): la risposta arriva dal datacenter del Quartier Generale, con i numeri veri.

**Cosa non fa.** Non è un modello che inventa: capisce le richieste con parole chiave, esegue le stesse azioni dell'utente e chiede i dati che mancano. Se non capisce, dice cosa sa fare.

## 25. Un motore, due mercati (7 dicembre 2026)

**QUANTO è un solo motore con due canali.** Il motore (**Infrastructure**) tiene insieme dati sulle imprese, misure, regole, calcolo, verifica dei requisiti, allocazione, confronto e raccolta degli esiti. Lo usano due linee: **Professional**, per studi di commercialisti e consulenti di finanza agevolata, è tutto ciò che questo manuale descrive; **Supply**, per i fornitori che vendono investimenti alle imprese, è da validare e nell'app non c'è.

**I quattro agenti sono quattro modi di usare lo stesso motore**, non quattro prodotti. Il percorso parte dall'obiettivo dell'impresa: di quanto vuole crescere, cosa le serve, chi lo paga, quale progetto, quale budget allegare. Esempio: con +8% di ricavi servono più persone e strumenti; QUANTO dice quali esoneri e bandi li coprono e quanto resta a carico.

**I dati di uno studio restano dello studio.** Non alimentano campagne per i fornitori. Nel motore comune entra solo un budget che lo studio pubblica, in forma anonima.

**Cosa non si promette mai**, agli studi come ai fornitori: finanziamenti garantiti o acquisti gratuiti. Si tengono distinti incentivo potenziale, verifica preliminare, eleggibilità effettiva, domanda presentata, domanda approvata e beneficio ottenuto.

## 26. Nuovo cliente, nuova impresa e candidatura (8 dicembre 2026)

**Si parte da «Nuovo cliente», nel menu.** Una domanda per schermata: chi hai davanti, come si chiama, poi le domande giuste per quel caso. Se si carica la visura, le risposte che contiene si saltano. Ogni risposta si cambia dal Profilo, toccando la riga.

**Nuova impresa** è per chi deve ancora aprire o ha appena aperto. Non serve il bilancio: si dicono forma, soci, regione, attività, assunzioni e spese previste. QUANTO cerca in tutto il catalogo e divide le misure in adatte, da verificare e da studiare. L'importo compare solo per le adatte. Se il testo ufficiale non dice che può partecipare anche chi deve ancora aprire, la misura resta fuori fino all'apertura. Per il cliente c'è un PDF di una pagina con il logo dello studio. Finché non ci sono i conti, il menu di questo cliente ha solo tre passi: Finanziamenti, Budget, Candidatura. Agevolazioni, Allocazione e Confronto compaiono dopo il primo anno di conti.

**Candidatura** è facoltativa e vale per tutti i clienti. QUANTO mostra i punti da scrivere e i criteri del bando, poi prepara la bozza con il racconto del cliente e il budget. Dove manca un dato scrive «[dato da inserire]». Lo studio può copiare una richiesta per la propria AI, senza nome dell'impresa, partita IVA, codice fiscale e recapiti, e riportare il testo: i numeri che non sono nei dati vengono segnalati, i fatti scritti a parole vanno riletti.

**Requisiti confrontati con l'impresa.** Per i bandi curati QUANTO controlla regioni, spesa minima, anni di conti depositati ed export. Esempio: SIMEST chiede almeno due anni di conti depositati e il 10% del fatturato dall'estero, quindi non si propone a chi ha appena aperto. Se un dato manca lo si chiede, e la misura resta «da verificare». Per la Nuova Sabatini i lavori nei locali non contano. L'iperammortamento è uno sconto sulle tasse: a una nuova impresa si mostra senza cifra.

**Pagine di Invitalia.** Ogni pagina dichiara stato, categoria e destinatari. Entrano in ricerca solo gli incentivi non chiusi e rivolti alle imprese, con le loro regioni. Resto al Sud 2.0 e Autoimpiego Centro-Nord: 18-35 anni, senza lavoro, niente agricoltura e pesca, domanda nel mese di apertura o in quello dopo, prima di iniziare a lavorare.

**Campagna marketing.** Dal Profilo lo studio può inviare la richiesta di una campagna. Arriva al titolare nel Quartier Generale: per ora è solo una richiesta.

## 27. Il quinto agente: Orbita, la candidatura (10 dicembre 2026)

**Chi è.** Il pianeta nero con l'anello giallo. Lavora nella pagina Candidatura, dopo il Budget. Per chi deve ancora aprire è il terzo passo: Finanziamenti, Budget, Candidatura.

**Cosa fa.** Legge i moduli ufficiali del bando, dice per ogni domanda cosa premia la commissione e quanti punti vale, fa otto domande semplici sul progetto e scrive una prima bozza. Usa solo il racconto del cliente e le cifre del budget. Dove manca un dato scrive «[dato da inserire]». Si scarica in Word.

**Cosa non fa.** Non inventa numeri e non usa modelli linguistici. Se lo studio ripassa il testo con un'AI esterna, la richiesta da copiare non contiene nome, partita IVA o recapiti, e al rientro QUANTO segnala ogni numero che non era nei dati.

**Dove si vede.** Homepage (cinque agenti e la luna con tutti e cinque), pagina «Come lavora» di Orbita, assistente («Prepara la candidatura») e barra dei passi in cima alle pagine.

## 28. Bandi chiusi, date, verifica finale, bandi e agevolazioni divisi (11 dicembre 2026)

**Ogni notte.** Alle 4 e alle 5 (ora di Londra) QUANTO riapre le pagine ufficiali dei bandi che ha in catalogo, prima quelli studiati o chiesti dai clienti e quelli di Invitalia, poi quelli controllati da più tempo. Se la pagina scrive che il bando è chiuso («Stato: Chiuso», «non sarà più possibile presentare la domanda», una scadenza passata), il bando esce dal catalogo. Se la stessa misura è chiusa su Invitalia, si chiude anche la sua copia su altri portali. Un bando tolto non rientra per un mese, anche se l'elenco del sito lo ripropone; dopo un mese si riguarda, perché una misura può riaprire. Se una pagina non risponde, il bando non si chiude: si riprova la notte dopo. Esempio: ON - Nuove imprese a tasso zero, chiuso dal 1° dicembre 2026.

**Quando si propone.** Prima di mostrare i risultati, QUANTO riapre in quel momento le pagine dei bandi adatti e delle prime 40 schede del catalogo. Quelli chiusi escono e vanno tra gli esclusi, con il motivo. Anche la pagina per il cliente si ricontrolla prima di essere scaricata. Se una pagina oggi non risponde, la scheda lo dice: «controlla che sia ancora aperto prima di fare domanda».

**Date e «chi arriva prima».** Ogni misura dice quando scade e quanti giorni mancano. Se non c'è una data lo scrive: «chiude quando finiscono i fondi» o «l'ente non scrive una data di scadenza». Quando le domande si esaminano in ordine di arrivo, la scheda lo mostra in nero, «Vince chi arriva prima», con la frase della pagina ufficiale.

**Per chi è.** Ogni misura dice se è per chi deve ancora aprire, per imprese nate da poco, per start-up innovative o per imprese già aperte. Chi deve ancora aprire vede solo le misure che lo accettano per iscritto sulla pagina ufficiale. Un'impresa aperta da più di cinque anni non vede le misure per nuove imprese o per start-up.

**Altre regioni.** Chi deve ancora aprire risponde a «Sei disposto ad aprire anche in altre regioni?». Se sì, vede a parte le misure di altre regioni, ognuna con le regioni dove bisogna aprire, senza importi.

**Meno dati.** Per cercare bastano forma, soci, regione, anno, ATECO e dipendenti. Le domande sui soci vengono subito, perché contano più del bilancio: una misura per giovani o donne, se i soci lo sono, va in cima. Bilancio, DURC ed export si aggiungono dopo dalla scheda e servono solo per gli importi. Anche le spese previste sono facoltative: senza, la ricerca trova le misure ma non mostra cifre.

**Bandi e agevolazioni.** I risultati sono divisi in due: Bandi (si presenta una domanda con un progetto e un budget) e Agevolazioni (sconti, garanzie e sgravi, senza un budget da approvare, comprese quelle per chi assume). Si vedono insieme, ma con «Tutti / Bandi / Agevolazioni» si guarda una parte sola. Anche la pagina per il cliente li separa.

## 29. Tabelle dei contratti caricate da sole e prima fase di prova (11 dicembre 2026)

**Tabella del contratto che manca.** Una voce di personale si calcola con la tabella ufficiale del contratto collettivo (ore, contributi, TFR). Se la tabella manca, QUANTO la carica da sola dalle fonti che conosce, con la fonte scritta accanto, e la pubblica come ufficiale (evento `fonte_b.auto_load`). Lo fa quando legge una busta paga, quando un contratto viene riconosciuto e ogni notte.
- Commercio e Terziario: ore 1.720 (Reg. UE 2021/1060, art. 55); contributi 28,98% (aliquote INPS del terziario, circolare 117/2022, allegato 1; FIS e INAIL esclusi per prudenza); TFR 6,91% (art. 2120 c.c., meno 0,50% della L. 297/1982).
- Metalmeccanico (impiegati e operai): tabelle del Ministero del Lavoro, DD n. 94 del 26/10/2026, valide dal 1/6/2026.
- Per un altro contratto: Quartier Generale → Tabelle ufficiali. L'avviso nel Budget dice quale contratto e livello mancano.
- Si spegne con `QUANTO_AUTO_FONTE_B=0` (lo fanno i test).

**Cosa ha trovato la prova con 1.000 imprese simulate** (tutte le regioni, 15 settori, ditte, società, chi deve aprire):
- Horizon Europe era «adatto» per bar, forni e aziende agricole. È un contratto tipo della Commissione, non un bando: ora resta «da verificare» con il motivo «serve una call aperta e un progetto di ricerca», e non entra nelle somme.
- Resto al Sud 2.0 diceva «la percentuale non è scritta», ma la pagina di Invitalia dice 75% fino a 120.000 € e 70% da 120.000 a 200.000 €. Ora QUANTO legge la fascia e usa la percentuale della spesa del cliente; oltre 200.000 € la parte in più non riceve nulla.
- Una finestra per una parte di una misura (Smart&Start, partenariati italo-tedeschi dal 15/12) non dice più che tutta la misura «apre il 15/12».
- Fra «Chi può presentare domanda» non compaiono più le istruzioni del modulo online (box, DSAN, allegati).
- «N misure controllate» ora è la somma di quelle in pagina e delle escluse; una misura proposta in un'altra regione non conta anche tra le escluse.
- Un finanziamento con una quota a fondo perduto (Fondo 394/81) si chiama così, non «contributo a fondo perduto»; le date nei controlli sono scritte all'italiana.
- Nessuna violazione delle regole del prodotto su 1.000 imprese (bandi chiusi, regione sbagliata, ditte che leggono «bilancio», importi senza percentuale, risultati diversi a ogni giro). Ogni ricerca dura in media mezzo secondo.


## 30. Accesso libero, tutorial e token illimitati (12 dicembre 2026)
Per ora QUANTO è aperto a tutti e gratuito al 100%.
- **Registrazione**: nome, e-mail, password e (facoltativo) telefono; l'informativa sui dati va accettata. Si entra subito, senza approvazione. L'interruttore è `QUANTO_OPEN_SIGNUP` (predefinito acceso); spegnendolo torna la richiesta da approvare (§ Accessi). Chi era rimasto in attesa entra al primo accesso.
- **Quartier Generale**: resta solo del titolare. Chi si iscrive è sempre «Utente» e la e-mail del titolare non si può registrare dal sito.
- **Dati raccolti**: data di iscrizione e di consenso, provenienza (link o sito da cui arriva), tipo di dispositivo, accessi, operazioni, clienti, budget pubblicati. Il titolare li vede in Quartier Generale → Accessi → «Iscritti» e li scarica in CSV. Le operazioni restano nel registro come sempre.
- **Tutorial**: al primo ingresso si apre un tutorial di 9 schermate (benvenuto, cliente, agevolazioni, piano, budget, confronto, candidatura, assistente, tutto pronto). Il server ricorda che è stato visto; si rivede dalla Guida.
- **Token illimitati**: nessuna operazione scala token (`QUANTO_TOKENS_CHARGE` spento); la barra mostra «∞ Token illimitati».
- **Confronto**: dal 21/12/2026 pubblicare il budget per tutti (anonimo) è lo standard; salvarlo solo nello studio è una scelta e non dà premi. Chi lo pubblica per tutti riceve +0,5 token (una volta per cliente e bando, al massimo 10 al mese). Oggi questi premi si mettono da parte: il titolare vede per ogni iscritto quanti token avrà in più quando i token conteranno.

## 31. Percentuali legate a una fascia di spesa (15 dicembre 2026)
Un testo ufficiale può scrivere percentuali con una fascia («40% per programmi fino a 200.000 €») e altre senza («50% delle spese»).
- **Vale la fascia in cui cade la spesa**, anche se altre righe non hanno fascia. Se la spesa non cade in nessuna fascia valgono solo le righe senza fascia; se non ce ne sono, nessuna stima.
- **Oltre l'ultima fascia** il contributo ha un tetto. Se c'è una sola frase «fino a X €», non si sa se X è il tetto della spesa o del contributo: la stima prudente usa il primo, quella massima il secondo, e QUANTO scrive che va controllato sul bando.
- **Contributo di zero euro**: se il calcolo dà zero, in «Nuova impresa» non si mostra nessuna cifra.
- **Messaggi**: «Non trovato» si usa solo se manca ciò che è stato chiesto. Un guasto del programma si presenta come «errore interno», con il nome del dato mancante.

## 32. Riassunto e dossier sempre aggiornati (16 dicembre 2026)
Il riassunto e il dossier non sono più file preparati a mano: QUANTO li genera quando qualcuno li scarica.
- **Dove**: Guida → Documenti per tutti; Quartier Generale → Manuale per il titolare. È lo stesso documento.
- **Cosa si aggiorna da solo**: la data, i numeri del sistema e del catalogo e i capitoli nuovi di questo manuale. Il dossier riporta il capitolo intero, il riassunto i titoli degli ultimi quattro.
- **Cosa serve da una persona**: ogni modifica della logica va scritta qui. Se manca, il controllo su GitHub lo segnala con un errore.
- **Se qualcosa non va**: si scarica l'ultima copia salvata e il nome del file lo dice («copia_salvata»).
- **Cosa non c'è**: quanti studi, clienti e calcoli ha QUANTO non si scrive nei documenti, perché li leggono tutti.

## 33. Numeri, date e parole come si scrivono in Italia (16 dicembre 2026)
«85.000» vale ottantacinquemila ovunque: nelle pagine, nei fogli Excel e CSV, nelle correzioni a mano, nell'assistente.
- **Una sola regola** (`core/numeri.py`, uguale a `frontend/src/lib/numero.js`): il punto seguito da tre cifre separa le migliaia, la virgola i decimali. «1.234,50» e «1200.50» si leggono bene tutti e due. Nei file XML delle fatture il punto è sempre il decimale.
- **Una parola al posto di un numero** non diventa zero né «manca»: QUANTO dice quale casella correggere. «Infinito» e «nan» non sono numeri.
- **Le caselle degli importi** mostrano i punti delle migliaia e non cambiano più valore con la rotella del mouse. Quella sbagliata diventa rossa.
- **I motivi dei controlli** sono scritti con importi, date e nomi italiani. Le impronte dei budget non cambiano.
- **I numeri a parole** nella Candidatura: «duecentomila euro», «200 mila» e «1,2 milioni» si confrontano con il budget come «200.000 €». Fino a dieci contano solo davanti a una misura («tre assunzioni»), perché «i tre obiettivi» non è un dato.
- **I segni**: in un bilancio «(45.200)» è una perdita. Se il segno non è chiaro («- 45.200») decide una persona.
- **I file CSV** non possono più contenere formule nascoste: una cella che comincia con «=», «+», «-» o «@» resta testo.
- **«Indietro»** nel browser e sul telefono torna alla pagina prima, non fuori da QUANTO. Ogni pagina ha il suo indirizzo, si può ricaricare e salvare tra i preferiti.

## 34. Conti corretti dopo la campagna di 1.000 prove (16 dicembre 2026)
La campagna (`backend/tests/campagna/`) simula 3.000 utenti su dieci aree. Ogni difetto trovato è stato corretto e la sua prova resta.
- **Tetto de minimis**: 300.000 € in tre anni per quasi tutte le imprese, 50.000 € per la produzione agricola, 30.000 € per la pesca. Prima valeva 300.000 € per tutti. I tre anni si contano giorno per giorno; lo stesso aiuto letto in due documenti conta una volta, due aiuti uguali con codici COR diversi contano due volte.
- **Apprendisti**: il costo usa l'aliquota scritta nel prospetto paghe, mai più alta di quella della tabella; se manca, lo si chiede. **Occasionali**: il costo è il compenso, senza TFR né contributi da dipendente.
- **IVA**: quella indetraibile segue la quota ammessa della spesa. Se non si sa se è recuperabile, non conta come costo.
- **Ordine delle voci**: scrivere le stesse voci in un altro ordine non cambia più il totale ammesso.
- **Budget dall'Allocazione**: una persona compare una volta sola, anche se nel bilancio il personale sta su più righe. Se due fondi pagano la stessa spesa, a ciascuno si chiede solo la sua parte.
- **Budget con zero euro ammessi**: non è più «valido».
- **Cassa**: l'impresa deve saper anticipare l'intera fattura, anche la parte che il bando taglia.
- **Previsione**: un salto fuori misura tra due bilanci (per esempio da 2.000 € a 180.000 €) si segnala e non si applica. L'orizzonte massimo è dieci anni.
- **Dimensione dell'impresa**: con meno di 250 persone e oltre 50 milioni di ricavi serve anche il totale dell'attivo. Finché manca, la dimensione resta da verificare e il bando non entra nelle somme.
- **Trento e Bolzano**: sono due territori. Un bando della Provincia di Trento non si propone a un'impresa di Bolzano, e viceversa. Se nel profilo manca la provincia, la si chiede.
- **Sgravi sulle assunzioni**: senza DURC regolare non ne spetta nessuno. La **Decontribuzione Sud** (circolare INPS 32/2025) vale per le otto regioni della legge e solo per chi era già assunto a tempo indeterminato al 31 dicembre dell'anno prima: nel 2026 è il 20% dei contributi, fino a 125 € al mese. Prima QUANTO scriveva «qualsiasi contratto». È un aiuto de minimis e non entra nei totali, perché serve l'elenco dei contratti in corso. Per Marche e Umbria resta da verificare.
- **Risparmi d'imposta**: contano solo se ci sono imposte da pagare. Con una perdita restano «da verificare».
- **Fatture elettroniche**: quelle emesse sono ricavi e non entrano nelle spese; la stessa fattura caricata due volte conta una volta.

## 35. Registro per studio, privacy e accessi (16 dicembre 2026)
- **Registro delle certificazioni**: ogni registrazione appartiene al codice di progetto e allo studio. Prima il primo studio che usava «PRJ-2026-001» lo toglieva a tutti gli altri. Se la Verifica trova lo stesso codice in più studi e nessuna impronta corrisponde, lo dice e non ne sceglie una a caso.
- **Verifica veloce**: le registrazioni già controllate si confrontano con un'impronta calcolata dal database; firme e collegamenti si rifanno solo per le nuove. Se l'impronta non torna, se cambiano le chiavi di fiducia o dopo un'ora si ricontrolla tutto. Con 50.000 registrazioni la Verifica resta sotto il secondo.
- **Versione del motore**: se le regole di calcolo sono cambiate dopo la registrazione, la Verifica lo scrive: un'impronta diversa in quel caso non è per forza una manomissione.
- **Bilanci di altri**: l'Allocazione legge solo i bilanci dello studio e del lavoro attivo.
- **Confronto**: i budget degli altri si usano solo se in quel gruppo vengono da almeno tre imprese diverse. Tre bozze dello stesso cliente sono un cliente solo.
- **Token**: quelli restituiti tornano nel gruppo da cui erano usciti (del mese o senza scadenza).
- **Cancellare un account** porta via anche ciò che era stato fatto senza scegliere un cliente. Il diario resta, senza l'e-mail.
- **Nel diario** si scrive il numero del documento, non il nome del file, che può contenere il nome di una persona.
- **Iscrizioni a raffica**: dalla stessa rete se ne accettano 20 all'ora (`QUANTO_SIGNUPS_PER_HOUR`, 0 = nessun limite). L'indirizzo non si salva: resta per un'ora solo un'impronta.
- **Notifiche ai gestionali**: ogni evento porta un numero (`event_id`) dentro il corpo firmato. Chi lo riceve due volte può scartare il doppione.
- **Richieste scritte male** (caratteri illeggibili, dati del tipo sbagliato) ricevono un messaggio chiaro invece di «errore interno».

## 36. I budget salvati si rifanno da soli (18 dicembre 2026)
Quando una regola di calcolo viene corretta, QUANTO rifà i budget già salvati con gli stessi valori scritti dallo studio e con le tabelle ufficiali di allora. Così cambia solo ciò che dipende dalla correzione.
- **Budget dei lavori**: si aggiornano al loro posto. Chi li apre legge il totale di prima, quello nuovo e le voci cambiate.
- **Budget certificati**: il calcolo nuovo si salva accanto. Il certificato resta nel registro, che non si modifica: dice che cosa fu certificato quel giorno. Per certificare i conti nuovi serve un altro codice progetto.
- **Apprendisti**: prima non si potevano indicare, quindi in un budget vecchio un apprendista risulta a tempo indeterminato e costa troppo. QUANTO non può saperlo dai valori: lo chiede allo studio.
- **Da rivedere**: se oggi serve un dato che allora non si chiedeva, il budget resta com'era e si conta a parte. Nessun dato viene inventato.
- **Quando**: alla pubblicazione, all'apertura del lavoro e ogni notte. L'esito sta nel Quartier Generale, in Sistema → Salute.

## 37. Permessi, fonti ufficiali e lavori notturni (18 dicembre 2026)
Un controllo di tutte le rotte ha trovato permessi troppo larghi sulle parti in comune. Sono stati chiusi.

**Chi può fare cosa**
- **Le regole dei bandi sono di tutti, quindi le cambia solo il titolare.** Correggere una regola, approvarla, caricare un testo a mano: solo dal Quartier Generale. Uno studio può cercare un bando e farlo studiare, ma il risultato viene dai testi ufficiali, non da ciò che scrive lo studio.
- **Ogni studio vede il suo.** Nella scheda di un bando non compaiono più i calcoli e i documenti di altri studi, né quanti lo hanno usato. «Ultimo budget uguale» guarda solo i budget dello stesso studio.
- **Limiti all'ora.** Ricerche, letture e studi dei bandi hanno un tetto per utente. Chi lo supera legge quando può riprovare.
- **Utente e Manager oggi hanno gli stessi poteri.** Solo il titolare apre il Quartier Generale.

**Solo fonti ufficiali**
- Una regola nasce solo da un documento su un sito ufficiale: ministeri, Regioni, Unione europea, agenzie, il sito dell'ente che pubblica il bando. L'elenco è chiuso e si guarda l'indirizzo vero, non ciò che la pagina dice di sé.
- Esempio: un articolo che riassume il bando con «contributo del 70%» si può leggere, ma non produce nessuna regola e il pulsante per aggiungerlo non c'è.
- Il documento deve parlare di quel bando. Un decreto ufficiale su un'altra misura viene rifiutato, con il motivo.

**Controllo delle regole già salvate.** All'avvio e ogni notte QUANTO ripassa le regole in memoria. Se una non poteva essere pubblicata (fonte non ufficiale, o approvata da chi non poteva) torna «in attesa di revisione» e non entra nei calcoli. Il valore non si cancella: il titolare lo rivede. L'esito sta in Sistema → Salute.

**Lavori notturni**
- Se manca il segreto `CRON_SECRET` nel repository, GitHub segna il lavoro **fallito** e manda l'avviso. Prima lo segnava riuscito anche se non faceva nulla.
- Ogni lavoro lascia una riga nella cronologia. In Sistema → Salute si legge quando è passato l'ultimo e se uno manca da troppo.
- I post di LinkedIn programmati e approvati partono da soli, con un controllo ogni ora di giorno.

## 38. Agevolazioni sulle assunzioni rilette sul testo INPS (18 dicembre 2026)
Le misure del 2026 erano prese da articoli specializzati. Ora sono controllate sulle circolari INPS 55, 56, 57 e 72 del 2026, sulla pagina INPS che presenta la circolare 82 e sulla circolare 1/E del 2025 delle Entrate. Ogni misura porta il collegamento alla fonte, quando c'è.

**Un errore corretto: il Bonus Donne.** Il tetto di 800 € al mese vale se la **lavoratrice abita** nella ZES unica, non se ci ha sede l'impresa. Esempio: una ditta di Bari assume una donna che abita a Milano. Prima QUANTO contava 800 € × 24 mesi = 19.200 €, ora 650 € × 24 = 15.600 €. Una ditta di Milano che assume una donna che abita a Bari ora ha i suoi 800 €. La pagina chiede dove abita la persona; se non si sa, conta 650 € e lo dice.

**Altre correzioni**
- **Meno di 6 mesi senza lavoro** non esclude più dal Bonus Giovani e dal Bonus Donne: basta un'altra categoria (15-24 anni, senza diploma, persone a carico). QUANTO non conosce questi dati, quindi la mostra «da verificare» e non la somma.
- **Tra 12 e 24 mesi senza lavoro** si contano 12 mesi di esonero. Diventano 24 in alcune categorie: la pagina lo scrive, ma non lo somma.
- **Licenziamenti**: i 6 mesi prima e dopo si guardano nella stessa sede, e quelli dopo riguardano la persona assunta e chi ha la stessa qualifica.
- **Bonus Stabilizzazione**: non è un aiuto di Stato; vale per contratti a termine fino a 12 mesi cominciati entro il 30 aprile 2026.
- **Madri con tre figli**: esonero fino a 8.000 € l'anno, per 12, 18 o 24 mesi. Non si somma, perché QUANTO non chiede quanti figli ha la persona.
- **SIISL**: dal 1° dicembre 2026 la posizione va pubblicata sul portale prima di assumere. La regola è letta su fonti secondarie e si parla di un rinvio: la pagina lo dice.

**Il 2027.** Il disegno di legge di bilancio propone di prorogare gli esoneri, ma al 18 dicembre 2026 non è legge. Per chi si assume nel 2027 QUANTO non conta nulla. Le misure vanno rilette quando la legge è approvata.

## 39. Mail di benvenuto, scadenze rilette ogni giorno e pagine più sobrie (18 dicembre 2026)
**Quartier Generale: la mail di benvenuto.** Con l'accesso libero chi si iscrive entra subito: non c'è nulla da approvare e nessun indirizzo da confermare. Resta una cosa utile, il benvenuto. Prima «Oggi» scriveva «2 e-mail di conferma da inviare» e in «Accessi» non se ne vedeva nessuna. Ora:
- **un solo elenco**: il numero in «Oggi» è quello delle bozze che si aprono in «Accessi»;
- **a chi**: a ogni iscritto che non l'ha ancora ricevuta, e a chi era rimasto in attesa di un'approvazione, per dirgli che ora può entrare. Non al titolare né agli account spenti;
- **un solo riquadro**: nome, e-mail, studio, telefono, data di iscrizione e la bozza, che si può correggere. «Apri nella posta» la mette nel proprio programma, «L'ho inviata» passa alla prossima;
- **«Non inviare»** toglie la persona dall'elenco senza scrivere che la mail è partita;
- QUANTO non spedisce da solo: ogni messaggio lo vede prima il titolare. Nella mail non c'è mai la password.

**Nuova impresa: i giorni si ricontano.** La ricerca salvata teneva il testo del giorno in cui era stata fatta. Esempio: cercando l'11 dicembre una misura che scade il 31, il 18 si leggeva ancora «mancano 20 giorni» invece di 13. Ora i giorni si ricontano a ogni apertura, la pagina dice di che giorno è la ricerca e una misura scaduta nel frattempo esce dall'elenco, con un avviso.

**Parole al posto delle sigle.** Le etichette interne non si vedono più: «Testo ufficiale» e non PRIMARIA, «Letto in parte» e non PARTIAL. Il significato non cambia.

**Guida.** I sei passi del percorso rapido aprono ognuno la sua pagina: prima portavano a quella sbagliata e l'ultimo non si apriva.

**Allocazione.** Il pulsante che toglie il progetto scelto si fermava con un errore: ora funziona. Un controllo automatico cerca errori di questo tipo prima di ogni pubblicazione.

**Assistente.** Una pagina nera con una domanda, il campo per scrivere e sette scelte. Il suo pulsante e il simbolo dei token illimitati brillano, così si trovano subito; chi ha chiesto al computer meno animazioni li vede fermi. Fa le stesse cose di prima.

## 40. Un bando è adatto solo se l'ente scrive che l'impresa può chiederlo (19 dicembre 2026)
**Il caso.** A chi voleva aprire un cinema in Abruzzo, con 120.000 € di spese, QUANTO proponeva come «adatto» il Fondo Salvaguardia imprese, con 30.000 € stimati. Quel fondo è per imprese già aperte, in crisi, con più di 250 dipendenti (o con un marchio storico o attività strategiche). C'erano quattro errori:
- le **spese ammesse** valevano come prova. Che un bando paghi le attrezzature non dice chi può chiederlo;
- la frase su **chi può fare domanda** non si confrontava con l'impresa;
- il «**contributo proprio** pari ad almeno il 25%», cioè i soldi che deve mettere l'impresa, era letto come un contributo del 25%: 120.000 × 25% = 30.000 €, inventati;
- una pagina che non si leggeva lasciava comunque la misura tra quelle proposte.

**L'esame d'ammissione.** Ora ogni misura passa un esame, anche quelle non ancora studiate. QUANTO prende le parole dell'ente su chi può chiederla e le confronta con l'impresa:
- **soggetto**: imprese, enti pubblici, associazioni, un solo destinatario già scelto;
- **stato**: da aprire, già costituita, aperta da almeno un certo tempo, con bilanci approvati;
- **crisi o danni**: solo per imprese in difficoltà, o colpite da un evento. Una frase come «imprese che non si trovano in difficoltà» dice il contrario, e si legge così;
- **numeri**: dipendenti minimi e massimi, fatturato minimo;
- **settore, luogo, forma giuridica** e requisiti rari (marchio storico, accordo già firmato).

**I tre esiti.**
- **Adatto**: l'ente scrive chi può chiederla, l'impresa ci rientra e nessun controllo decisivo è rimasto aperto.
- **Da verificare** o **da studiare**: c'è almeno un punto che QUANTO non sa confermare. La pagina dice quale e non mostra cifre. Una condizione che non capisce non si ignora: si mostra.
- **Esclusa**: un requisito non torna. Il motivo si legge con le parole dell'ente.

Esempio: con le stesse risposte di prima, per il cinema gli adatti sono zero, Smart&Start è da verificare e poche misure sono da studiare. Meglio nessun adatto che uno sbagliato.

**La casella «impresa da costituire» non basta.** Nel catalogo nazionale è spuntata anche per misure che poi chiedono imprese già aperte. Da sola non prova niente: serve la frase.

**Chi entra nel capitale non dà un contributo.** Se l'ente compra quote della società, QUANTO lo dice e non mostra importi.

**Pagine che non si leggono.** Il portale incentivi.gov.it ha chiuso il 24 novembre 2026 e il nuovo indirizzo è incentivitalia.gov.it: per questo tante pagine «non rispondevano». Ora QUANTO legge il file aperto che il portale pubblica ogni notte (dati di Incentivi Italia, licenza CC BY 4.0) e lo riscarica da solo se ha più di 36 ore. Le voci di prima sono state ritrovate con il nuovo indirizzo, senza perdere il lavoro già fatto. Per le altre pagine QUANTO prova due volte; se non ci riesce, e non l'ha letta nelle ultime 72 ore, **la misura non si propone** e finisce tra le escluse con il motivo.

**Altre correzioni.**
- «Lavoratori» conteneva «oratori» e mandava alcune misure nel settore sport; «24 mesi» era letto come 24 dipendenti.
- Un bando di un Comune, di una Provincia o di una Camera di commercio chiede sempre di controllare che la sede sia in quel territorio.
- Le percentuali già salvate che venivano dal «contributo proprio» tornano in attesa di revisione. Il valore resta scritto.
- Le ricerche di «Nuova impresa» fatte prima di oggi non si mostrano più: le risposte restano e la ricerca si rifà con un clic.

**Cosa resta da sapere.** QUANTO confronta le frasi che riconosce. Per questo una misura mai studiata non è mai «adatta»: al massimo «da studiare», e il testo intero va letto prima di parlarne al cliente.

## 41. Tutti i requisiti o niente, verifica prima del budget, Confronto aperto a tutti (21 dicembre 2026)
**La regola.** Un bando si consiglia solo se **ogni** requisito di chi può chiederlo è provato per quell'impresa. Basta un requisito smentito e il bando non si usa: niente importo, niente piano, niente budget. Una domanda con un requisito mancante non si può inviare, o viene respinta subito. Che il bando paghi alcune spese del cliente non conta niente.

**I tre esiti, ovunque nell'app** (Allocazione, Nuova impresa, sezione Bandi, Budget):
- **Adatto**: ogni requisito è provato dai dati dell'impresa o dalle risposte dello studio. Solo questi entrano nelle somme.
- **Da confermare: non consigliato**: nessun requisito è smentito, ma almeno uno non è provato. Non si mostrano importi né tetti. Lo studio può rispondere requisito per requisito.
- **Non può chiederlo**: almeno un requisito è smentito. Il motivo si legge con le parole dell'ente.

**I requisiti che ora si controllano, oltre a «già costituita o da costituire»:**
- **start-up innovativa** iscritta alla sezione speciale: smentita se il profilo dice di no e l'ente la chiede in modo netto («esclusivamente», «possono presentare domanda»). Un premio («maggiorazione per le start-up innovative») o un elenco più largo («comprese le start-up innovative») non è un requisito. La **PMI innovativa** resta da confermare: il profilo non lo dice;
- **dimensione** scritta nella frase: «solo PMI», «micro e piccole», «microimprese». Una grande impresa non chiede un bando per le PMI;
- **soci disoccupati o inoccupati**, quando l'ente li chiede;
- **cooperative**: un fondo per lavoratori costituiti in cooperativa non è per una SRL;
- **filiera**: «filiera automotive», «filiera degli autobus». Serve farne parte e il codice ATECO da solo non lo dice: da confermare;
- **codici ATECO e settori** del file nazionale, **settore scritto nel titolo** («Contributo alle edicole», «autotrasporto», «strutture ricettive»), **ente locale** (Comune, Provincia, Camera di commercio): prima si leggevano solo per alcune pagine, ora entrano nell'esame di ogni scheda;
- **spesa minima** del progetto («progetti da almeno 7,5 milioni»): prima si perdeva. Se lo studio ha indicato la spesa del progetto si confronta; altrimenti è da confermare;
- **età dell'impresa**: una «Sezione Start up» non è per un'impresa aperta nel 2005. Con cinque anni esatti decide la data scritta nel bando;
- **DURC**: se il profilo dice che l'impresa non è in regola, nessun aiuto pubblico (DL 69/2013, art. 31);
- **ente che compra quote** (capitale di rischio): non è un contributo, si mostra e non si consiglia da solo.

**Un errore di lettura corretto.** «Esclusivamente» era letto come «esclusi»: la frase «possono presentare domanda esclusivamente le start-up innovative» passava come se l'ente non chiedesse niente. Ora restringe, come deve.

**La verifica prima del budget.** Dalla sezione Bandi, «Fai il budget per questo bando» apre prima la verifica dei requisiti per il cliente scelto. È il passaggio standard e si può saltare. Per ogni requisito si legge cosa scrive l'ente e come sta l'impresa. Quelli aperti hanno due pulsanti: «Sì, l'impresa lo soddisfa» e «No». La risposta si salva con la data e chi l'ha data. Vale solo per quel cliente e per quella frase: se l'ente cambia il testo, la risposta vecchia non vale più. Con un requisito smentito il budget non si prepara, anche chiamando direttamente la bozza dal Budget. Stessa verifica nel Budget, nell'Allocazione e in Nuova impresa.

**Anche le voci scritte a mano (22 dicembre).** Il blocco non riguarda solo la bozza automatica. Nella pagina Budget, scegliendo il bando a mano, il controllo e l'esportazione rispondono «il cliente non può chiedere» con il motivo. Il piano di allocazione lascia fuori le linee di un bando non adatto, da qualunque parte arrivino, e dice perché; i budget creati dal piano fanno lo stesso.

**Il catalogo dice il vero.** Confronto voce per voce con il file nazionale: date, importi, forme dell'aiuto, regioni. Correzioni:
- il «tetto provvisorio» che supponeva un aiuto del 100% quando la scheda non dava la spesa massima è tolto. Si mostra solo la cifra dell'ente;
- la spesa minima senza massima ora si scrive («Almeno 7.500.000 €»);
- le regioni ripetute nel file si contano una volta.

**Confronto.** Lo standard è pubblicare il proprio budget per tutti gli studi, sempre senza nomi, cifre esatte o documenti. «Solo per il mio studio» resta una scelta.

**Le prove.** `tests/test_requisiti_tutti.py` prova ogni requisito, le risposte dello studio e il blocco del budget. `tests/test_sessanta_prove_requisiti.py` fa 60 prove di utenti veri: sei imprese di studi diversi contro dieci misure. L'esito atteso è scritto a mano in `tests/sessanta_casi.py`. Ogni prova passa dalle rotte dell'app: iscrizione, cliente, profilo, verifica, risposte, budget. Al primo giro 20 prove su 60 non tornavano: in 12 sbagliava QUANTO (quasi sempre per «esclusivamente»), in 8 l'esito atteso andava precisato (per esempio un bar non è nella filiera dell'auto: è escluso, non da confermare).

## 42. Le domande che decidono, chieste solo quando servono (23 dicembre 2026)
Alle domande di sempre (età, genere, disoccupazione, regione, ATECO, forma, anno, dipendenti) se ne aggiungono sei. Ognuna è un requisito come gli altri: una risposta che non torna esclude il bando, senza risposta il bando resta «da confermare» e non si consiglia.

| Domanda | Cosa confronta QUANTO |
|---|---|
| Comune della sede operativa | L'elenco dei comuni della scheda, «Comune di …» nel titolo o in chi può chiederlo |
| Valore del progetto | La spesa minima scritta dall'ente (in «Nuova impresa» è la somma delle spese già indicate) |
| Aiuti de minimis degli ultimi tre anni | Il tetto: 300.000 €, meno per agricoltura e pesca. Se i tre ultimi bilanci lo dichiarano, si calcola da lì |
| Partner: altre imprese o università | Le misure «in forma aggregata», «reti di impresa», «almeno tre imprese» |
| Brevetti, marchi, certificazioni | Le frasi «titolari di», «in possesso di»: chi paga per ottenere un brevetto non lo chiede prima |
| Chi si vuole assumere | Gli incentivi per giovani, donne, over 50, lavoratori con disabilità |

**Solo quando contano.** Alla fine delle domande di base QUANTO guarda le misure ancora in gara. Chiede solo le risposte da cui dipende almeno una di loro, e dice per quante misure conta. Il comune non si chiede se i bandi comunali sono già esclusi per la regione.

**Dove.** Nella procedura del cliente esistente e in «Nuova impresa», una domanda per schermata. Si cambiano poi dalla scheda del cliente.

**Nuova impresa già aperta.** Mancava la domanda «quanti dipendenti ha oggi»: si chiedeva solo quanti ne assumerà. Senza quel numero la dimensione restava ignota, e nessuna misura per le PMI risultava adatta.

**Limiti dichiarati.** QUANTO riconosce le frasi scritte nella scheda ufficiale. Le zone particolari (aree interne, ZES) non si decidono dal comune: restano da confermare. Un comune scritto con un errore risulta diverso: il motivo dello scarto lo mostra.

## 43. Gruppi alternativi, settori e risposte che escludono subito (23 dicembre 2026)
**Il caso.** A chi doveva ancora aprire un cinema in Campania, QUANTO mostrava Cultura Cresce con «Chiede un'impresa aperta da tempo: imprese costituite da oltre 5 anni». La scheda ufficiale elenca **tre gruppi**, e ne basta uno: imprese con più di 5 anni, imprese da costituire o con meno di 5 anni, imprese sociali. L'avviso li tratta in tre parti (Capo A, B e C).

**La regola.** Quando l'ente elenca gruppi alternativi, QUANTO prova ogni gruppo da solo. Vale quello in cui l'impresa sta meglio: i requisiti degli altri gruppi non la riguardano. Se nessun gruppo va bene, il bando è escluso e si legge perché. Un elenco di requisiti («le imprese devono possedere: …») resta invece tutto obbligatorio.

**I settori.** Il cinema (ATECO 59) per la classificazione è comunicazione, per gli enti è cultura. Con «settori: Cultura» Cultura Cresce veniva esclusa. Ora un'attività può stare in più settori. Dove l'elenco dice solo «Artigianato» o «Altri servizi», il bando resta da confermare invece di essere escluso.

**Un «No» toglie subito il bando.** Quando lo studio risponde che l'impresa non soddisfa un requisito, la misura esce dall'elenco e finisce tra le escluse, con il motivo e il pulsante «Rivedi la risposta». Se conferma tutti i requisiti, passa tra quelle provate.

**Ricerche di prima.** Le ricerche salvate prima di oggi non si mostrano più: le risposte restano e si rifà con un clic.

**Una sola scheda per misura.** La stessa misura può arrivare dal file nazionale e dalla pagina di Invitalia: si mostra una volta. I gruppi si leggono anche quando la pagina li scrive con il punto e virgola.

**Solo per start-up innovative.** Se il nome o la frase su chi può chiederla dicono «per start-up innovative», senza nominare le PMI o le imprese, a chi risponde di non esserlo la misura non si propone.

## 44. Che cosa è davvero un requisito, e il budget senza richiedere due volte le stesse cose (24 dicembre 2026)
**Il caso.** Come «condizione da confermare» compariva la frase «gli enti creditizi potranno beneficiare di requisiti patrimoniali più favorevoli». Non è un requisito: non cambia chi può presentare la domanda. E dopo aver risposto a tutte le domande per trovare il bando, la pagina Budget chiedeva il bilancio dell'anno prima a chi doveva ancora aprire.

**Che cosa non è un requisito.** Prima di trasformare una frase dell'ente in una condizione, QUANTO la riconosce per quello che è:

| La frase parla di… | Esempio | Cosa succede |
|---|---|---|
| Una preferenza, un punteggio, una corsia | «Avranno priorità le imprese femminili» | Non è una condizione |
| Un vantaggio per altri soggetti | «Gli enti creditizi potranno beneficiare…» | Non è una condizione |
| La procedura, o cosa succede dopo | «La domanda si presenta online» | Non è una condizione |
| Un allargamento | «Possono partecipare anche le imprese agricole» | Non restringe |
| La spesa | «Sono ammesse le spese per macchinari» | Si controlla nel budget |
| Un elenco o un rimando | «Devono possedere i seguenti requisiti:» | Si dice che vanno letti, non si inventano |

Contano come «non è un requisito» anche le frasi che raccontano lo strumento («il Fondo affianca le imprese che…»), quelle che dicono solo quando vanno posseduti i requisiti, quelle sulle imprese estere e quelle sugli organismi di ricerca partner. Un elenco spezzato («devono, al momento della domanda») si presenta come elenco, non come condizione monca. Resta un limite: le voci di un elenco di alternative («titolare di impresa», «socio lavoratore») possono comparire come condizione da confermare; il bando in quel caso non entra tra i consigliati.

Le frasi di esempio con la risposta giusta stanno in un file (`backend/tests/dati/frasi_requisiti.tsv`): ogni errore trovato ci entra e la prova fallisce se torna.

**La riga «Apertura».** La ricerca considerava aperto un bando quando la pagina ufficiale appena letta aveva una scadenza o uno sportello; la verifica prima del budget no. Ora usano la stessa regola. Ciò che resta incerto e non dipende dall'impresa sta in una parte separata, «Da controllare sulla pagina ufficiale», con il collegamento.

**Il budget non richiede niente due volte.** La pagina Budget mostra in alto ciò che il cliente ha già detto (impresa, forma, regione, ATECO, età, persone da assumere) con «Correggi». Sotto c'è il modello da compilare: le voci tipiche di una domanda, con le spese previste già scritte. Quando si scrive il dettaglio, il «previsto, da dettagliare» scende da solo. Ogni persona si scrive con retribuzione, tempo e mesi: se manca un dato, QUANTO lo dice. «Controlla e scrivi il progetto» porta alla candidatura.

**Chi deve ancora aprire** non riceve richieste di bilancio, busta paga o documenti: non li ha.

**La verifica legge le stesse risposte della ricerca.** Spese previste, assunzioni e «è innovativa» contavano nella ricerca e non nella verifica. Un cliente con 82.000 € di spese e non innovativo poteva così preparare il budget di un bando che chiede almeno 100.000 € e una start-up innovativa. Ora non può.

Vale anche per chi ha già i bilanci: se ha descritto un progetto, la verifica e il modello guardano le spese di quel progetto, non quelle dell'anno. Un progetto di 6.300 € non basta per un bando che parte da 20.000 €, anche se nei bilanci ci sono spese più alte. Il piano dell'Allocazione resta calcolato sui bilanci, perché riguarda le spese dell'anno.

**Nessuna cifra inventata.** Le voci tipiche partivano con importi e retribuzioni di esempio (30.000 € di stipendio, 40.000 € di macchinario). Ora partono vuote.

**Una spesa prevista non ha ancora documenti.** Sulla Nuova Sabatini ogni spesa prevista valeva zero, con «CUP obbligatorio mancante»: ma il CUP arriva con la domanda. Ora il motore distingue la spesa **prevista** da quella **sostenuta**. Per una spesa prevista il codice CUP, la fase di rendicontazione e il criterio di ripartizione delle utenze non fermano la riga: compaiono in «Quando spendi». Se la spesa risulta pagata, o il CUP è scritto male, valgono le regole di prima.

**Ammortamento.** Dove il bando paga solo l'ammortamento dei beni (per esempio Horizon Europe), il modello chiede la percentuale annua. Senza, quelle righe non contano.

**Candidatura.** Se nel budget controllato non passa nessuna spesa, si resta sulla pagina Budget con il motivo. Al posto di un piano dei costi non compaiono le spese previste.

**Regioni.** «Friuli-Venezia Giulia» scritto con il trattino vale come senza.

**Limiti dichiarati.** Il riconoscimento delle frasi è fatto di regole: una frase scritta in modo nuovo può restare «da confermare» anche se non è un requisito. Si aggiunge all'elenco delle prove e si corregge.

## 45. La divisione ottimale prevista (25 dicembre 2026)

Chi deve aprire di solito sa quanto spenderà in grandi voci («50.000 € di macchinari e arredi»), non riga per riga. Nella pagina Budget il pulsante **«Dividi le spese»** ripartisce quella stima nelle righe del modello.

**Cosa fa.** Voce per voce divide la cifra del cliente tra le righe che il bando paga, secondo il tipo di attività (bar o ristorante, negozio, software, produzione…). Il tipo si ricava dall'ATECO; se manca si chiede, e la scelta resta salvata per quel cliente.

**Cosa non fa.** Non sposta soldi da una voce all'altra e non cambia il totale. Non tocca le righe già scritte. Non mette nulla nelle righe che il bando esclude: lo dice. Si ferma ai limiti del bando sulla pubblicità; per consulenze, gestione e software avvisa che il controllo taglierà il di più.

**Le persone.** La cifra prevista diventa retribuzione lorda in parti uguali, con i contributi e il TFR del contratto scelto per ciascuna, a tempo pieno per 12 mesi se non è scritto altro, senza superare il costo orario massimo del bando. Senza contratto e livello i contributi non si conoscono: quella persona resta da compilare. La pagina ora dice anche che senza contratto una persona non si può contare.

**Limite dichiarato.** Le proporzioni tra le righe sono ipotesi di partenza scritte nel programma (`budget_split.py`), non dati ufficiali né medie di aziende vere: la pagina lo scrive e vanno controllate con i preventivi. «Annulla la divisione» rimette le cifre di prima.

## 46. Ogni contratto e ogni tipo di assunzione (25 dicembre 2026)

Nelle righe delle persone si potevano scegliere solo il commercio e la metalmeccanica: un bar, un albergo o uno studio non potevano contare un dipendente. La pagina non chiedeva mai il tipo di assunzione, e un contratto a tempo determinato sarebbe stato respinto perché la maggiorazione di legge non era mai stata caricata.

**I contratti.** Ora si sceglie tra i contratti di commercio e turismo, industria, artigianato, servizi, sanità, sociale, cultura, agricoltura, più «Altro». Dove c'è una tabella ufficiale precisa (commercio, metalmeccanica industria) resta quella, con i livelli. Per gli altri vale la regola del settore e il livello è facoltativo: non cambia il calcolo.

**Da dove vengono i contributi.** Commercio, turismo, pubblici esercizi e studi: 28,98% (INPS, circ. 117/2022; L. 88/1989 art. 49). Industria, artigianato e altri servizi: 25,62%, cioè solo le voci che paga ogni datore (pensione 23,81%, disoccupazione 1,61%, garanzia TFR 0,20%). Agricoltura: 21,66%. TFR 6,91% (art. 2120 c.c.), 1.720 ore l'anno (Reg. UE 2021/1060).

**Limite dichiarato.** Il calcolo è prudente: mancano INAIL, cassa integrazione, malattia e fondi del contratto, quindi il costo vero è di solito più alto. Per alcuni settori (pubblici esercizi, pulizie, logistica, cooperative sociali…) il Ministero del Lavoro pubblica tabelle proprie: non sono ancora caricate.

**I tipi di assunzione.**

| Tipo | Come si conta |
|---|---|
| Tempo indeterminato | retribuzione + contributi + TFR |
| Tempo determinato | in più il contributo addizionale 1,4% (L. 92/2012) |
| Stagionale | senza l'1,4% |
| Apprendistato | aliquota ridotta da scegliere: 3,11%, 4,61% o 11,61% |
| Collaborazione (co.co.co.) | 23,35%, o 16% per chi ha già un'altra pensione; niente TFR (INPS, circ. 8/2026) |
| Prestazione occasionale | il compenso |
| Tirocinio | l'indennità |

Chi ha la partita IVA o arriva da un'agenzia non è un dipendente: va tra le consulenze.

**Le parole della pagina.** Dietro «Cosa significano questi campi» sono spiegati contratto, livello, retribuzione lorda, tempo sul progetto e mesi, con un esempio. «Tempo %» ora si chiama «Tempo sul progetto %».

**Divisione ottimale.** Rispetta il tipo di assunzione: a parità di quota, chi costa meno di contributi ha una retribuzione lorda più alta.
