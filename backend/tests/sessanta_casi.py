"""Le 60 prove degli utenti sui requisiti (21/12/2026): sei imprese di sei studi diversi contro dieci misure scritte come nel file nazionale degli incentivi.

L'esito atteso di ogni coppia è scritto a mano, leggendo la frase dell'ente come la leggerebbe un consulente, prima di guardare cosa risponde QUANTO:
- «NO» = almeno un requisito è smentito: il bando non si usa e il budget non si prepara;
- «CONFERMA» = nessun requisito smentito ma qualcuno non è provato: non si consiglia finché lo studio non risponde;
- «SI» = ogni requisito è provato dai dati dell'impresa.
Accanto, il requisito che decide (quello che un consulente direbbe per primo)."""
from datetime import date, timedelta

TRA_UN_ANNO = (date.today() + timedelta(days=365)).isoformat()
DIMENSIONI = ["Microimpresa", "Piccola Impresa", "Media Impresa", "Grande Impresa"]

# Le sei imprese: i campi sono quelli che lo studio scrive nel profilo; «bilancio» = ricavi e utile dell'ultimo esercizio (servono per la dimensione).
IMPRESE = {
    "cinema": {"campi": {"company_type": "CAPITALI", "company_status": "DA_COSTITUIRE", "region": "Abruzzo", "province": "PE", "ateco_code": "59.14", "founders_age": "U35",
                         "women_majority": False, "founders_unemployed": False, "employees": 3}},
    "bar": {"campi": {"company_type": "DITTA", "company_status": "COSTITUITA", "region": "Lombardia", "province": "MI", "ateco_code": "56.30", "founded_year": 2021, "employees": 2,
                      "founders_age": "OVER40", "women_majority": False, "is_innovative_startup": False, "durc_regular": True}},
    "officina": {"campi": {"company_type": "CAPITALI", "company_status": "COSTITUITA", "region": "Veneto", "province": "PD", "ateco_code": "25.62", "founded_year": 2005, "employees": 40,
                           "founders_age": "OVER40", "women_majority": False, "is_innovative_startup": False, "durc_regular": True}},
    "grande": {"campi": {"company_type": "CAPITALI", "company_status": "COSTITUITA", "region": "Lombardia", "province": "MI", "ateco_code": "28.11", "founded_year": 1990, "employees": 400,
                         "founders_age": "OVER40", "women_majority": False, "is_innovative_startup": False, "durc_regular": True}, "bilancio": {"revenue_eur": 90_000_000, "net_result_eur": 2_000_000}},
    "startup": {"campi": {"company_type": "CAPITALI", "company_status": "COSTITUITA", "region": "Lazio", "province": "RM", "ateco_code": "62.01", "founded_year": 2024, "employees": 4,
                          "founders_age": "U35", "women_majority": True, "is_innovative_startup": True, "durc_regular": True}, "bilancio": {"revenue_eur": 300_000, "net_result_eur": 20_000}},
    "irregolare": {"campi": {"company_type": "CAPITALI", "company_status": "COSTITUITA", "region": "Abruzzo", "province": "CH", "ateco_code": "25.62", "founded_year": 2015, "employees": 10,
                             "founders_age": "OVER40", "women_majority": False, "is_innovative_startup": False, "durc_regular": False}},
}


def misura(n, titolo, chi, cosa="Contributo a fondo perduto pari al 50% delle spese.", **altro):
    return {"idBando": str(9000 + n), "Titolo": titolo, "Descrizione": f"Cos'è Una misura di prova. A chi si rivolge {chi} Cosa prevede {cosa}", "Data_apertura": "2026-01-01",
            "Data_chiusura": TRA_UN_ANNO, "Tipologia_Soggetto": ["Impresa"], "Forma_agevolazione": ["Contributo/Fondo perduto"], "Obiettivo_Finalita": ["Sostegno investimenti"],
            "Costi_Ammessi": ["Impianti/Macchinari/Attrezzature"], "Dimensione_beneficiari": DIMENSIONI, "Regioni": [], "Comuni": [], "Ambito_territoriale": [],
            "Codici_ATECO": "tutti i settori economici ammissibili a ricevere aiuti", **altro}


MISURE = {
    "startup_innovative": misura(1, "Contributi alle start-up innovative", "Possono presentare domanda esclusivamente le start-up innovative iscritte nella sezione speciale del Registro delle imprese."),
    "solo_pmi": misura(2, "Bando investimenti produttivi", "Possono beneficiare esclusivamente le PMI con sede in Italia, regolarmente costituite e iscritte al Registro delle imprese."),
    "edicole": misura(3, "Contributo alle edicole", "Le imprese che esercitano la vendita al dettaglio di giornali e periodici.", Codici_ATECO="ATECO 2025: 47.62"),
    "abruzzo": misura(4, "Bando Abruzzo competitività", "Micro, piccole e medie imprese regolarmente costituite con sede operativa in Abruzzo.", Regioni=["Abruzzo"]),
    "tutte": misura(5, "Bando nazionale beni strumentali", "Possono beneficiare le imprese di qualsiasi dimensione con sede in Italia, regolarmente costituite e iscritte al Registro delle imprese."),
    "disoccupati": misura(6, "Autoimpiego", "Possono presentare domanda esclusivamente persone disoccupate o inoccupate. Possono fare domanda le persone fisiche che intendono costituire una nuova impresa.",
                          Tipologia_Soggetto=["Impresa da costituire - Altro", "Cittadino"]),
    "sezione_startup": misura(7, "Fondo Competitività - Sezione Start up", "Lo strumento si rivolge alle PMI regolarmente costituite e iscritte al Registro delle imprese."),
    "cooperative": misura(8, "Fondo per il recupero di aziende in crisi", "A lavoratori dipendenti di aziende in crisi che si sono costituiti in società cooperative."),
    "filiera": misura(9, "Accordi per l'innovazione nella filiera automotive", "Possono beneficiare le imprese di qualsiasi dimensione, regolarmente costituite e iscritte al Registro delle imprese."),
    "spesa_minima": misura(10, "Contratti di sviluppo industriali", "Possono beneficiare le imprese di qualsiasi dimensione, regolarmente costituite e iscritte al Registro delle imprese.",
                           Spesa_Ammessa_Min=7_500_000),
}

# (impresa, misura): (esito atteso, requisito che decide)
ATTESI = {
    ("cinema", "startup_innovative"): ("NO", "existing"),      # chiede l'iscrizione al registro: chi deve ancora aprire non c'è
    ("bar", "startup_innovative"): ("NO", "startup"),
    ("officina", "startup_innovative"): ("NO", "startup"),
    ("grande", "startup_innovative"): ("NO", "startup"),
    ("startup", "startup_innovative"): ("SI", "startup"),
    ("irregolare", "startup_innovative"): ("NO", "startup"),

    ("cinema", "solo_pmi"): ("NO", "existing"),
    ("bar", "solo_pmi"): ("SI", "size"),
    ("officina", "solo_pmi"): ("SI", "size"),
    ("grande", "solo_pmi"): ("NO", "size"),
    ("startup", "solo_pmi"): ("SI", "size"),
    ("irregolare", "solo_pmi"): ("NO", "durc"),

    ("cinema", "edicole"): ("NO", "ateco"),
    ("bar", "edicole"): ("NO", "ateco"),
    ("officina", "edicole"): ("NO", "ateco"),
    ("grande", "edicole"): ("NO", "ateco"),
    ("startup", "edicole"): ("NO", "ateco"),
    ("irregolare", "edicole"): ("NO", "ateco"),

    ("cinema", "abruzzo"): ("NO", "existing"),                 # è in Abruzzo, ma chiede imprese già costituite
    ("bar", "abruzzo"): ("NO", "territory"),
    ("officina", "abruzzo"): ("NO", "territory"),
    ("grande", "abruzzo"): ("NO", "territory"),
    ("startup", "abruzzo"): ("NO", "territory"),
    ("irregolare", "abruzzo"): ("NO", "durc"),                 # in Abruzzo sì, ma senza DURC regolare no

    ("cinema", "tutte"): ("NO", "existing"),
    ("bar", "tutte"): ("SI", "who"),
    ("officina", "tutte"): ("SI", "who"),
    ("grande", "tutte"): ("SI", "who"),
    ("startup", "tutte"): ("SI", "who"),
    ("irregolare", "tutte"): ("NO", "durc"),

    ("cinema", "disoccupati"): ("NO", "unemployed"),           # i soci del cinema hanno un lavoro
    ("bar", "disoccupati"): ("NO", "applicant"),               # è per persone che devono aprire, non per un'impresa che c'è già
    ("officina", "disoccupati"): ("NO", "applicant"),
    ("grande", "disoccupati"): ("NO", "applicant"),
    ("startup", "disoccupati"): ("NO", "applicant"),
    ("irregolare", "disoccupati"): ("NO", "applicant"),

    ("cinema", "sezione_startup"): ("NO", "existing"),
    ("bar", "sezione_startup"): ("CONFERMA", "company_age"),   # aperto nel 2021: cinque anni, proprio al limite; decide la data esatta scritta nel bando
    ("officina", "sezione_startup"): ("NO", "company_age"),
    ("grande", "sezione_startup"): ("NO", "size"),
    ("startup", "sezione_startup"): ("CONFERMA", "company_age"),   # nata nel 2024: il limite d'età va letto nel bando
    ("irregolare", "sezione_startup"): ("NO", "company_age"),

    ("cinema", "cooperative"): ("NO", "legal_form"),
    ("bar", "cooperative"): ("NO", "legal_form"),
    ("officina", "cooperative"): ("NO", "legal_form"),
    ("grande", "cooperative"): ("NO", "legal_form"),
    ("startup", "cooperative"): ("NO", "legal_form"),
    ("irregolare", "cooperative"): ("NO", "legal_form"),

    ("cinema", "filiera"): ("NO", "existing"),
    ("bar", "filiera"): ("NO", "sector"),                      # un bar non fa parte della filiera dell'auto
    ("officina", "filiera"): ("CONFERMA", "supply_chain"),
    ("grande", "filiera"): ("CONFERMA", "supply_chain"),
    ("startup", "filiera"): ("CONFERMA", "supply_chain"),
    ("irregolare", "filiera"): ("NO", "durc"),

    ("cinema", "spesa_minima"): ("NO", "existing"),
    ("bar", "spesa_minima"): ("NO", "sector"),                 # «industriali»: un bar non fa programmi industriali
    ("officina", "spesa_minima"): ("CONFERMA", "min_spend"),
    ("grande", "spesa_minima"): ("CONFERMA", "min_spend"),
    ("startup", "spesa_minima"): ("CONFERMA", "min_spend"),
    ("irregolare", "spesa_minima"): ("NO", "durc"),
}
VERDETTO = {"NO": "NON_ADATTO", "CONFERMA": "DA_CONFERMARE", "SI": "ADATTO"}
