"""L'esame d'ammissione: questa misura può davvero andare a QUESTA impresa? Si decide su chi può chiederla, mai sulle spese che paga.

Perché esiste. Il 19/12/2026 il «Fondo Salvaguardia imprese» è comparso tra gli «adatti» di chi voleva aprire un cinema: ammetteva spese compatibili e nessun controllo lo aveva smentito.
Il testo ufficiale però diceva che è per imprese in crisi, con oltre 250 dipendenti o un marchio storico. «Nessuno lo ha smentito» non è una prova. Qui si fa il contrario:

1. si leggono le parole dell'ente su chi può chiedere la misura;
2. ogni requisito riconosciuto si confronta con l'impresa: provato, smentito o da chiarire;
3. una condizione scritta che il programma non sa verificare NON si ignora: si mostra con la frase e va chiarita;
4. se il testo su chi può chiederla manca, la misura non può essere adatta.

Nessun modello linguistico: solo frasi riconosciute da regole scritte qui sotto, e ogni esito porta la frase da cui viene. Nel dubbio si risponde «da chiarire», mai «sì»."""
from __future__ import annotations

import re
from datetime import date
from typing import Any, Dict, Iterable, List, Optional

from app.core import relevance, requirement_kind as rk

Check = Dict[str, Any]

# ------------------------------------------------------------------------------------------------ frasi
_SPLIT = re.compile(r"(?<=[a-zà-ù0-9)»”\"])[.;:]+\s+|\n+|\s[-•–]\s*(?=[A-Za-zÀ-ù])|(?<=[.;:])\s*[-•–]\s*|(?<=[;,.]) (?=[a-h]\)\s)")
# il punto di un'abbreviazione non chiude la frase: «ai sensi dell'art. 3», «D.Lgs. n. 267» (24/12: i pezzi diventavano requisiti a sé)
_ABBREVIATION = re.compile(r"(?i)\b(?:artt?|n|nn|lett|co|c|d|l|r|m|g|p|s|v|lgs|dlgs|dpr|dpcm|dgr|reg|par|cfr|es|prot|dott|sig|spa|srl|snc|sas|ss|mm|ii|ue|ce|succ|int|del|det|all|cap|sez|tit|min|max|ca|pag)\.(?=\s*[A-Za-z0-9(«\"'])")
_DOT = "\x01"


def sentences(text: str) -> List[str]:
    safe = _ABBREVIATION.sub(lambda m: m.group(0)[:-1] + _DOT, text or "")
    return [t.replace(_DOT, ".") for t in (s.strip(" -•–;.,") for s in _SPLIT.split(safe) if s) if len(t) > 2]


def _quote(s: str, limit: int = 230) -> str:
    s = re.sub(r"\s+", " ", s).strip()
    return "«" + (s if len(s) <= limit else s[:limit].rsplit(" ", 1)[0] + "…") + "»"


def _check(cid: str, label: str, result: str, detail: str, missing: Optional[str] = None, decisive: bool = True) -> Check:
    return {"id": cid, "label": label, "decisive": decisive, "result": result, "detail": detail, **({"missing": missing} if missing else {})}


# la frase nega quello che segue («non in difficoltà», «escluse le imprese in crisi»): il requisito è il contrario
_NEGATED = re.compile(r"(?:\bnon\b|\bne\b|\bnessun\w*|esclus(?!ivament)\w+|eccezion\w+|divers\w+ da\w*|\bsenza\b|\bsalvo\b|assenza)[^.;]{0,70}$")


_OTHER_UNIT = re.compile(r"^\s*(?:\([^)]*\)\s*)?(?:mes[ie]\b|ann[oi]\b|giorn|or[ae]\b|%|per cento|euro|€|mila|milion|ore\b)")       # «da non oltre 24 mesi» non sono 24 dipendenti


def _people(rx: "re.Pattern[str]", f: str, asked: bool) -> Optional["re.Match[str]"]:
    """Il numero di dipendenti scritto nella frase, se è davvero un numero di persone."""
    m = _hit(rx, f) if asked else rx.search(f)
    return None if m is None or _OTHER_UNIT.match(f[m.end():]) else m


_NOT_INSIDE = re.compile(r"\bnon\b|\bne\b|esclus(?!ivament)|eccezion|\bsenza\b|divers\w+ da")


def _hit(rx: "re.Pattern[str]", f: str, whole: bool = False) -> Optional["re.Match[str]"]:
    """La prima volta che la frase lo chiede davvero, non per negarlo. ``whole``: la negazione può stare anche dentro («imprese che NON si trovano in difficoltà»)."""
    return next((m for m in rx.finditer(f) if not _NEGATED.search(f[:m.start()]) and not (whole and _NOT_INSIDE.search(m.group(0)))), None)


# ------------------------------------------------------------------------------------------------ requisiti riconosciuti
_DISTRESS = re.compile(r"(?:impres|aziend)\w*[^.;]{0,40}\bin (?:stato di |situazione di |condizion\w+ di |temporane\w+ |grave )*(?:difficolta|crisi)\b(?! (?:di |nell'|ad |a )?(?:acce|energetic|climatic))|stato di (?:difficolta|crisi|insolvenza)"
                       r"|difficolta economico[- ]finanziari|crisi (?:d'impresa|aziendal\w+)|piano di (?:ristrutturazione|risanamento) (?:aziendal|del debito|dell'impres|present)|concordato preventivo|amministrazione straordinaria")
_DAMAGED = re.compile(r"danneggiat\w+|(?:hanno|abbiano|che ha|aver\w*) subito (?:danni|perdite|un danno|una riduzione|cali?)|colpit\w+ (?:da|dal|dall'|dagli|dalle|dagl'|dai)\b[^.;]{0,60}(?:event|alluvion|sism|terremot|calamit|mareggiat|maltempo|incend|frana|cicl|meteo|crisi)"
                      r"|territori (?:interessati|colpiti) da|(?:danni|perdite) (?:subit|causat|derivant|conseguent)")
_SWORN = re.compile(r"(?:numero (?:di |complessivo di )?)?(?:dipendent\w+|addett\w+|occupat\w+|lavorator\w+|ula)[^.;]{0,50}?(?:superiore a|maggiore di|non inferiore a|di almeno|pari (?:ad|o superiore a)(?: almeno)?|oltre|almeno)\s*(\d[\d.]*)"
                    r"|(?:almeno|piu di|oltre|minimo|non meno di)\s*(\d[\d.]*)\s*(?:dipendent|addett|occupat|lavorator\w+ dipendent|ula\b)")
_STAFF_MAX = re.compile(r"(?:dipendent\w+|addett\w+|occupat\w+|ula)[^.;]{0,40}?(?:inferiore a|non superiore a|fino a|massimo|al massimo|meno di|non (?:piu|oltre) di?)\s*(\d[\d.]*)|(?:fino a|massimo|meno di|non piu di|non oltre|inferiore a)\s*(\d[\d.]*)\s*(?:dipendent|addett|occupat|ula\b)")
_HIRING = re.compile(r"assun|assum|nuov\w+ (?:dipendent|addett|occupat|lavorator|post)|increment|per ogni|per ciascun|stabilizz|incentiv\w+ occupaz")
_FOUNDED_BEFORE = re.compile(r"(?:costituit\w+|iscritt\w+|attiv\w+|operant\w+|in attivita|esercit\w+|avviat\w+)[^.;]{0,60}?da (?:almeno|oltre|piu di|non meno di)\s*(\d{1,3}|un|due|tre|quattro|cinque|dieci)\s*(mes[ie]|ann[oi]|esercizi)"
                             r"|(?:almeno|ultimi)\s*(\d|un|due|tre)\s*(bilanc\w+|esercizi (?:contabil\w+ )?(?:chius|approvat|complet)\w*)")
_EXISTING = re.compile(r"gia (?:costituit|operant|attiv|esistent|in attivita|iscritt|avviat)\w*|(?:regolarmente|legalmente) costituit|costituit\w+ e (?:attiv|iscritt|operant)|iscritt\w+ (?:nella|alla) sezione speciale|iscritt\w+ (?:(?:e|come) (?:attiv|impres)\w+ )?(?:e attiv\w+ )?(?:al|nel|presso il|nell'|ai|nei) (?:pertinent\w+ )?registr"
                       r"|(?:iscrizione|iscritt\w+) (?:e attiv\w+ )?(?:alla|presso la) (?:camera di commercio|cciaa)|risult\w+ attiv|bilanc\w+ (?:approvat|depositat|chius)|esercizi\w* (?:contabil\w+ )?(?:chius|approvat)|attivita (?:in essere|esistent)|imprese (?:attive|esistenti|operanti)|stato attivo")
_TURNOVER_MIN = re.compile(r"(?:fatturato|ricavi|volume d'affari)[^.;]{0,60}?(?:superiore a|non inferiore a|di almeno|pari ad almeno|minimo di|almeno)\s*(?:a |ad |di |euro |€ ?)?(\d[\d.,]*)\s*(milion\w+|mila)?")
_TURNOVER_MAX = re.compile(r"(?:fatturato|ricavi|volume d'affari)[^.;]{0,60}?(?:inferiore a|non superiore a|fino a|non superi|massimo di|entro)\s*(?:a |ad |di |i |euro |€ ?)*(\d[\d.,]*)\s*(milion\w+|mila)?")
_DONE = re.compile(r"(?:hanno|abbiano|aver|avere|avesser\w*)\s+(?:gia |regolarmente |effettivamente )?(?:effettuato|sostenuto|realizzato|assunto|presentato|partecipato|ottenuto|aderito|beneficiato|sottoscritto|avviato|stipulato|ricevuto|conseguito|concluso)"
                   r"|gia (?:beneficiari|ammess|finanziat|titolari)|collocat\w+ in graduatoria|ammess\w+ alla (?:graduatoria|fase)")
_SPECIAL_ASSET = re.compile(r"marchi\w* storic\w+|rilevanza strategic\w+|titolar\w+ di (?:un |una |uno )?(?:marchi|brevett|concession|autorizzazion|licenz|disegn)\w*|aziende? confiscat\w+|beni confiscat\w+|imprese sequestrat\w+|golden power")
_CAPITAL_ONLY = re.compile(r"(?:esclusivamente |solo |unicamente |costituit\w+ (?:in forma di|come|nella forma di|sotto forma di) |in forma di |forma giuridica di |sono )(?:le )?societa di capital")
_COOP_ONLY = re.compile(r"cooperativ")
_ARTISAN = re.compile(r"impres\w+ artigian|artigian\w+|albo (?:delle imprese |provinciale )*(?:degli )?artigian")
_FREELANCE = re.compile(r"professionist|lavorator\w+ autonom|titolari di partita iva")
# 21/12: requisiti che prima non si leggevano. Uno solo non provato e la misura non si consiglia
_INNOVATIVE = re.compile(r"start[- ]?up innovativ\w*|pmi innovativ\w*|piccole e medie imprese innovativ\w*|sezione speciale del registro delle imprese")
_ALSO = re.compile(r"(?:compres\w*|inclus\w*|\banche\b|nonche|\bivi\b|tra cui|in particolare|oltre (?:a|alle))\W+(?:\w+\W+){0,3}$")
_BONUS = re.compile(r"maggiorazion|premial|punteggi|priorit|aggiuntiv|\bin piu\b|quota riservat|riserva (?:una quota|il|di)|elevat\w+ (?:al|fino)|aumentat\w+ (?:al|fino|del)")
_STRONG = re.compile(r"riservat|esclusivamente|unicamente|\bsolo\b|\bsoltanto\b|possono (?:presentare|beneficiare|accedere|partecipare|richiedere)|beneficiari|destinatari|rivolt|rivolg|soggetti ammess|ammess\w+ (?:a|alle) (?:agevolazion|contribut|benefic)")
_SME_ONLY = re.compile(r"\bpmi\b|piccole e medie imprese|micro,? piccole e medie|micro, piccole o medie|\bmpmi\b")
_SMALL_ONLY = re.compile(r"micro e piccole imprese|micro o piccole imprese|microimprese e piccole|piccole e micro imprese|(?<!e )\bmicroimprese\b(?! e piccole e medie|, piccole e medie)")
_LARGE_TOO = re.compile(r"grandi imprese|grande impresa|imprese di (?:qualsiasi|ogni) dimension|tutte le imprese|indipendentemente dalla dimension|anche (?:le )?grandi|mid[- ]?cap")
_COOP_REQ = re.compile(r"(?:costituit\w+|costituirsi|in forma di|forma (?:giuridica )?di|esclusivamente|solo|soltanto|riservat\w+ (?:alle|a))[\s,]+(?:in\s+)?(?:forma di\s+)?(?:societa\s+)?cooperativ\w*")
_FILIERA = re.compile(r"filiera (?:del |della |dell'|degli |dei |delle )?(?!produttiv|corta\b)[a-z]{4,}(?: [a-z]{4,})?")
_UNEMPLOYED = re.compile(r"disoccupat\w*|inoccupat\w*|senza (?:un )?(?:lavoro|occupazione)|stato di disoccupazione|percettori di (?:naspi|ammortizzator)")

_LAW_NAME = re.compile(r"codice (?:civile )?(?:della )?crisi(?: d'impresa)?(?: e dell'insolvenza)?")

# chi legge «imprese» senza altro: la misura è per le imprese in generale
_GENERAL = re.compile(r"\bimpres[ae]\b|\bmpmi\b|\bpmi\b|microimpres|\baziend[ae]\b|\bsocieta\b(?! (?:sportiv|scientific))|\bditt[ae]\b|start-? ?up|operatori economici|attivita (?:economic|commercial|produttiv|artigian|imprenditorial)|esercizi (?:commercial|di vicinato|pubblic)"
                      r"|commerciant|artigian|imprenditor|esercenti|strutture ricettiv|datori di lavoro|proprietari e/o gestori|gestori di|soggetti (?:pubblici e )?privat|persone fisiche|negozi|botteghe|soggetti giuridici|agricoltor")
_ONE_NAMED = re.compile(r"(?:rivol\w+|destinat\w+|beneficiari\w*(?: e'?| unic\w+ e'?)?|concess\w+|favore|riguarda|interessa)\s+(?:alla|al|all'|della|dell'|del|la|il|l')\s*(?:societa|fondazione|impresa|azienda|ente|consorzio|associazione|comune|gruppo|istituto|universita|soggetto gestore|gestore)\b(?! (?:che|agricol|in possesso|richiedent|beneficiari|capofila|costituend|da costituire|femminil|artigian|singol))")
_SPECIAL_SUBJECT = re.compile(r"fondazion\w+|distrett\w+|universit\w+|enti (?:locali|pubblici|del terzo settore|di ricerca|fieristic\w+|di formazione|gestor\w+|bilateral\w+|ecclesiastic\w+)|associazion\w+|comuni\b|consorz\w+|confidi|istitut\w+|organizzator\w+|societa (?:sportiv|scientific)\w*|pro loco|"
                              r"organism\w+|parrocch\w+|banch\w+|intermediari finanziar\w+|onlus|odv\b|aps\b|runts|famigli\w+|cittadin\w+|student\w+|scuol\w+|lavorator\w+|disoccupat\w+|armator\w+|cooperativ\w+|emittent\w+|rett[ei] d'impres\w+|centri di\b|agenzie\b|editor\w+|produttor\w+|proprietar\w+|condomin\w+")
# un obbligo scritto che non rientra in nessuna regola: si mostra, non si ignora
_CONDITION = re.compile(r"\bdevono\b|\bdeve\b|\bpurche\b|a condizione|in possesso|requisit|\bche abbiano\b|\bche siano\b|\btitolar|che soddisf|\biscritt|\baderent|\baderit|esclusivamente|\bsoltanto\b|riservat|\bsolo\b|che (?:svolgono|esercitano|operano|gestiscono|realizzano|producono|intendono|partecipano|hanno|detengono)"
                        r"|partenariat|raggruppament|capofila|in forma (?:aggregata|associata)|almeno \w+ impres|appartenent|localizzat\w+ (?:nell|in)")
# obblighi che valgono per tutti e non dicono se la misura è per te
_ROUTINE = re.compile(r"\bdurc\b|regolarita contributiv|in regola con|antimafia|procedur\w+ concorsual|liquidazion|falliment|pieno e libero esercizio|diritti camerali|de minimis|condann|sanzion\w+ interdittiv|codice (?:penale|antimafia)|aiuti (?:illegali|incompatibili)|\bdeggendorf\b|sicurezza sul lavoro|raccomandazione|"
                      r"allegato i\b|reg\w* \(?ue|regolamento \(?ue|regolamento (?:generale|di esenzione)|definizion\w+ (?:di|europe|comunitari)|domicilio digitale|\bpec\b|firma digitale|dimension\w+ (?:di|delle) (?:micro|impres)|catastrofal|polizza")
_WHERE = re.compile(r"sede (?:legale|operativa|principale|secondaria)|unita (?:locale|operativa|produttiva)|localizzat|ubicat|con sede|operanti (?:nel|in|sul)|aventi sede|territorio (?:regionale|comunale|provinciale|nazionale|della|del)|sul territorio")
_PLACE_NARROW = re.compile(r"zone? (?:assistit\w+|logistich\w+ semplificat\w+|economich\w+ special\w+)|\bzls\b|\bzes\b(?! unica)|(?:nel|del|dal|in) (?:territorio (?:del |comunale di |comunale del )?)?comun[ei]\b[^.;,]{0,60}|territorio comunale|centro storico|cratere|perimetro|ambito territoriale|aree? (?:intern|montan|di crisi|del gal|gal|svantaggiat)\w*|distretto (?:urbano|del commercio|diffuso)|zona (?:franca|rossa|economica)|piccoli comuni|comuni (?:con|montan|ricadent|sotto|fino)|frazion")

# ------------------------------------------------------------------------------------------------ strumento: soldi dati o altro?
_EQUITY = re.compile(r"venture capital|partecipazion\w+ (?:di minoranza|diretta|nel capitale|al capitale)|capitale di rischio|quasi[- ]equity|\bequity\b|sottoscrizion\w+ (?:di |del )?(?:quote|capitale|aument)|aument\w+ di capitale|ingresso nel capitale|invest\w+ (?:direttamente )?nel capitale")


def is_equity(forms: Iterable[str], texts: Iterable[str]) -> bool:
    """La misura entra nel capitale dell'impresa: non è un contributo, anche se la scheda spunta «fondo perduto»."""
    said = [str(f).lower() for f in forms or []]
    if said and not any("capitale di rischio" in f for f in said):
        return False
    return any(_hit(_EQUITY, relevance._fold(s)) for t in texts for s in sentences(t or ""))


# ------------------------------------------------------------------------------------------------ numeri
_WORDS = {"un": 1, "una": 1, "due": 2, "tre": 3, "quattro": 4, "cinque": 5, "dieci": 10}


def _int(x: Optional[str]) -> Optional[int]:
    if not x:
        return None
    return _WORDS.get(x) or (int(re.sub(r"\D", "", x)) if re.search(r"\d", x) else None)


def _money(m: "re.Match[str]") -> Optional[float]:
    raw, unit = m.group(1).rstrip(".,"), m.group(2) or ""
    raw = raw.replace(".", "").replace(",", ".") if re.search(r"\.\d{3}(?!\d)|,", raw) else raw
    try:
        return float(raw) * (1_000_000 if unit.startswith("milion") else 1_000 if unit == "mila" else 1)
    except ValueError:
        return None


# ------------------------------------------------------------------------------------------------ chi è il soggetto
def _kinds_check(kinds: List[str], profile: Dict[str, Any]) -> Optional[Check]:
    """La casella «Tipologia soggetto» della scheda. Da sola non prova niente (molti enti le spuntano tutte), ma smentisce: se l'impresa non c'è, la misura non è per lei."""
    low = [k.lower() for k in kinds if k]
    if not low:
        return None
    opening, solo = profile.get("company_status") == "DA_COSTITUIRE", profile.get("company_type") == "DITTA"
    listed = ", ".join(kinds[:4])
    business = [k for k in low if k.startswith("impresa") or k.startswith("cooperative") or k.startswith("rete") or k.startswith("consorzio")]
    plain = [k for k in low if k.startswith("impresa") and "da costituire" not in k]
    newco = [k for k in low if "da costituire" in k]
    if not business:
        if any(k.startswith("professionista") for k in low):
            return _check("applicant", "Chi può chiederla", "UNKNOWN" if solo else "FAIL", "È per i professionisti, non per le imprese." if not solo else "È per i professionisti: vale solo se l'attività è una professione.")
        return _check("applicant", "Chi può chiederla", "FAIL", f"La scheda ufficiale la riserva a: {listed}.")
    if not plain and not newco:
        return _check("applicant", "Chi può chiederla", "FAIL", f"La scheda ufficiale la riserva a: {listed}. Non a una singola impresa come la tua.")
    if not plain and not opening:
        return _check("applicant", "Chi può chiederla", "FAIL", "È solo per imprese ancora da costituire: la tua è già aperta.")
    pool = newco if opening and newco else plain or newco
    women, young, inno = ([k for k in pool if w in k] for w in ("femminil", "giovanil", "innovativ"))
    if pool and len(women) + len(young) + len(inno) == len(pool):                    # solo imprese di donne, di giovani o innovative
        answers = [(profile.get("women_majority"), "women_majority", "di donne")] if women else []
        if young:
            age = profile.get("founders_age")
            answers.append((None if age is None else age == "U35", "founders_age", "di giovani"))
        if inno:
            answers.append((profile.get("is_innovative_startup"), "is_innovative_startup", "innovative"))
        who = " o ".join(a[2] for a in answers)
        if any(a[0] is True for a in answers):
            return _check("team", "Soci", "OK", f"È per imprese {who}, come la tua.")
        if all(a[0] is False for a in answers):
            return _check("team", "Soci", "FAIL", f"La scheda ufficiale la riserva a imprese {who}.")
        return _check("team", "Soci", "UNKNOWN", f"È per imprese {who}: va confermato.", missing=next(a[1] for a in answers if a[0] is None))
    return None


def _subject_check(who: str, sents: List[str], profile: Dict[str, Any]) -> Check:
    f = relevance._fold(who)
    quote = _quote(who, 260)
    said = " . ".join(relevance._fold(s) for s in sents)
    if _ONE_NAMED.search(said) and not re.search(r"\bimprese\b|\bpmi\b|\baziende\b", said):
        return _check("who", "Chi può chiederla", "FAIL", f"È destinata a un soggetto preciso, non a imprese qualsiasi: {quote}")
    if not _GENERAL.search(f):
        if _SPECIAL_SUBJECT.search(f) or _FREELANCE.search(f) and profile.get("company_type") not in ("DITTA", None):
            return _check("who", "Chi può chiederla", "FAIL", f"Non è per un'impresa come la tua. L'ente scrive: {quote}")
        if not _FREELANCE.search(f):
            return _check("who", "Chi può chiederla", "UNKNOWN", f"Il testo dell'ente non nomina chiaramente le imprese: {quote}")
        return _check("who", "Chi può chiederla", "UNKNOWN", f"Vale solo se l'attività è una professione o un lavoro autonomo: {quote}")
    return _check("who", "Chi può chiederla", "OK", f"L'ente scrive che è per: {quote}")


# ------------------------------------------------------------------------------------------------ settore
_ANY_SECTOR = re.compile(r"tutti i settori|qualsiasi settore|ogni settore|artigian|industri|\bservizi\b|commercial(?!izz)|attivita economic|settori produttiv|produttiv|profession|manifattur")      # «commercializzazione dei prodotti agricoli» è un settore, non «tutti»


_ANY_REGISTER = re.compile(r"registro (?:delle )?imprese o (?:nel|al) registro")          # «nel Registro delle imprese o nel Registro delle imprese di pesca»: vale per tutti


def _sector_check(sents: List[str], profile: Dict[str, Any]) -> Optional[Check]:
    """«Imprese agricole», «sale cinematografiche», «filiera tessile»: un settore nominato tra chi può chiederla. Una frase che ne elenca molti non restringe nulla."""
    ateco = profile.get("ateco_code")
    bad: List[str] = []
    skip = False
    for s in sents:
        f = relevance._fold(s)
        f = re.sub(r"registro (?:delle imprese |nazionale |imprese )?(?:di |della )?pesca|albo (?:delle imprese |nazionale )?(?:degli )?autotrasport\w*", " ", f) if _ANY_REGISTER.search(f) else f
        if re.search(r"esclus|eccezion|\bnon\b", f):
            skip = True                                   # da qui in poi l'elenco è di chi NON può
        if skip:
            continue
        named = relevance.sectors_named(f)
        if not named:
            continue
        if _ANY_SECTOR.search(f) and len(named) < 3:
            return None
        if not ateco:
            return _check("sector", "Settore", "UNKNOWN", f"È per {', '.join(e['label'] for e in named[:2])}: indica il codice ATECO. L'ente scrive: {_quote(s, 160)}", missing="ateco_code")
        fails = relevance.sector_fails(f, ateco)
        if not fails:
            return None
        bad.append(_quote(s, 170))
    return _check("sector", "Settore", "FAIL", f"È per un altro settore. L'ente scrive: {bad[0]}") if bad else None


# ------------------------------------------------------------------------------------------------ l'esame
# ------------------------------------------------------------------------------------------------ gruppi alternativi (23/12)
# «Possono presentare domanda: - imprese costituite da oltre 5 anni - imprese da costituire o da non oltre 5 anni - imprese sociali»: ne basta UNO.
# Letti come requisiti tutti obbligatori, a chi doveva ancora aprire Cultura Cresce chiedeva 5 anni di attività, che valgono solo per il primo gruppo.
_LIST_START = re.compile(r":\s*(?=(?:[-–•]|[a-hA-H]\)|1\))\s+)")
_BULLET = re.compile(r"(?:^|(?<=[\s:;.]))(?:[-–•]|[a-hA-H]\)|\d\))\s+")
_ADMITS = re.compile(r"possono (?:presentare|partecipare|accedere|beneficiare|richiedere|fare)|beneficiari|destinatari|si rivolge|rivolt[oaie]\b|ammess[ie]|\bsoggetti\b")
_CUMULATIVE = re.compile(r"requisit|devono|\bdeve\b|caratteristich|condizion|in possesso")
_SUBJECT = re.compile(r"^(?:(?:le|i|gli|la|il)\s+|l')?(?:tutte le )?(?:imprese|impresa|pmi|mpmi|micro\w*|piccol\w+|medie|grandi|societa|persone|soggetti|liberi professionisti|professionisti|lavoratori|cittadini|enti|cooperative|consorzi|reti|"
                      r"start[- ]?up|aspiranti|team|gruppi|associazioni|fondazioni|ditte|organizzazioni|operatori|titolari|aziende|nuove imprese)\b")


_ONLY_STARTUP = re.compile(r"^(?:possono presentare domanda:? )?(?:le )?start[- ]?up innovativ\w*\b(?!\s*(?:e|o|ed|,)\s*(?:(?:le|alle)\s+)?(?:pmi|imprese|micro))")


def alternatives(who: str, semicolons: bool = False) -> Optional[tuple]:
    """(introduzione, gruppi, coda) se il testo elenca chi può fare domanda per gruppi; None se è una frase sola o un elenco di requisiti da avere tutti."""
    who = str(who or "")
    m = _LIST_START.search(who)
    if not m:
        # la sezione «A chi si rivolge» di Invitalia: un destinatario per riga, qui uniti con il punto e virgola
        rows = [p.strip(" ;.,") for p in who.split(";") if p.strip(" ;.,")]
        if semicolons and len(rows) >= 2 and all(_SUBJECT.match(relevance._fold(p)) and not _CUMULATIVE.search(relevance._fold(p)) for p in rows):
            return "Possono presentare domanda", rows, ""
        return None
    intro = who[:m.start()]
    lead = relevance._fold(re.split(r"(?<=[.;])\s+", intro)[-1])
    if not _ADMITS.search(lead) or _CUMULATIVE.search(lead):
        return None
    parts = [p.strip(" ;.,") for p in _BULLET.split(who[m.end():]) if p.strip(" ;.,")]
    tail = ""
    if parts:
        cut = re.search(r"(?<=[a-zà-ù\)])\.\s+(?=[A-ZÀ-Ù])", parts[-1])          # «… da almeno 2 anni. Le imprese devono …»: la frase dopo vale per tutti
        if cut:
            parts[-1], tail = parts[-1][:cut.start()], parts[-1][cut.end():]
    if len(parts) < 2 or not all(_SUBJECT.match(relevance._fold(p)) for p in parts):
        return None
    return intro, parts, tail


def _group_gate(part: str, profile: Dict[str, Any]) -> Optional[Check]:
    """Un gruppo riservato a una forma precisa (imprese sociali, persone fisiche, professionisti, reti) vale solo per chi è di quella forma."""
    f = relevance._fold(part)
    opening, kind = profile.get("company_status") == "DA_COSTITUIRE", profile.get("company_type")
    if re.match(r"(?:le |i |gli )?(?:imprese sociali|soggetti del terzo settore|enti|cooperative|consorzi|associazioni|fondazioni|organizzazioni)\b", f):
        legal = relevance._fold(str(profile.get("legal_form") or ""))
        ok = bool(re.search(r"coop|sociale|consorzi|associaz|fondaz", legal))
        return _check("group", "Forma richiesta", "OK" if ok else "FAIL" if legal else "UNKNOWN", f"Il gruppo è {_quote(part, 160)}" + (": il cliente ne fa parte." if ok else ": il cliente non risulta di quella forma." if legal else ": conferma che il cliente è di quella forma."))
    if re.match(r"(?:le )?(?:persone fisiche|aspiranti|cittadini)\b", f):
        return _check("group", "Chi può chiederla", "OK" if opening else "FAIL", "Il gruppo è di persone che devono ancora aprire" + ("." if opening else "; il cliente è un'impresa già aperta."))
    if re.match(r"(?:i )?(?:liberi professionisti|professionisti|lavoratori autonomi)\b", f):
        result = "OK" if kind == "DITTA" else "FAIL" if kind else "UNKNOWN"
        return _check("group", "Chi può chiederla", result, f"Il gruppo è di professionisti e autonomi: {_quote(part, 160)}")
    if re.match(r"(?:le )?reti\b", f):
        flag = profile.get("with_partners")
        return _check("group", "Partner", "FAIL" if flag is False else "UNKNOWN", f"Il gruppo è di reti di imprese: {_quote(part, 160)}", missing="with_partners" if flag is None else None)
    return None


def judge(sheet: Dict[str, Any], profile: Dict[str, Any], extra: Optional[List[str]] = None, today: Optional[date] = None, by_hand: bool = False) -> List[Check]:
    """I controlli su chi può chiedere la misura. Se l'ente elenca gruppi alternativi si prova ogni gruppo da solo e vale quello in cui l'impresa sta meglio:
    i requisiti degli altri gruppi non la riguardano. Con un gruppo solo (o una frase normale) è l'esame di sempre."""
    got = alternatives(sheet.get("who"), bool(sheet.get("inv_v")))
    if not got:
        return _judge_one(sheet, profile, extra, today, by_hand)
    intro, parts, tail = got
    # le altre frasi del bando che parlano di anni di attività appartengono a un gruppo preciso: non si sommano a quello scelto
    others = [t for t in extra or [] if not re.search(r"\b(?:ann[oi]|mes[ie])\b|costituend|da costituire", relevance._fold(t))]
    tried = []
    for part in parts:
        checks = _judge_one({**sheet, "who": f"{intro}: {part}. {tail}".strip()}, profile, others, today, by_hand)
        gate = _group_gate(part, profile)
        if gate:
            checks = [c for c in checks if c["id"] != "group"] + [gate]
        bad = sum(1 for c in checks if c["result"] == "FAIL")
        open_ = sum(1 for c in checks if c["result"] == "UNKNOWN" and c.get("decisive", True))
        tried.append(((bad, open_, bool(gate)), part, checks))
    (bad, _, _), part, checks = min(tried, key=lambda t: t[0])
    head = f"Il cliente rientra in uno dei {len(parts)} gruppi ammessi: {_quote(part, 190)}" if not bad else f"Nessuno dei {len(parts)} gruppi ammessi fa al caso. Il più vicino è {_quote(part, 190)}"
    if bad:
        first = next(c for c in checks if c["result"] == "FAIL")
        checks = [({**c, "detail": f"{head}: {c['detail']}"} if c is first else c) for c in checks]
    else:
        checks = [({**c, "detail": head} if c["id"] == "who" and c["result"] == "OK" else c) for c in checks]
    return checks


def _judge_one(sheet: Dict[str, Any], profile: Dict[str, Any], extra: Optional[List[str]] = None, today: Optional[date] = None, by_hand: bool = False) -> List[Check]:
    """Tutti i controlli su chi può chiedere la misura. ``sheet``: la scheda del catalogo (``who``, ``gives``, ``note``, ``applicant_type``…); ``extra``: altre frasi ufficiali su chi è ammesso.

    Il controllo «who» è sempre presente: OK solo se il testo c'è e nomina le imprese. Senza, nessuna misura può risultare adatta.
    ``by_hand``: il testo su chi è ammesso l'ha scelto una persona (bandi curati) e i limiti si controllano a parte: non si segnalano le condizioni generiche."""
    today = today or date.today()
    who = str(sheet.get("who") or "").strip() or " ".join(extra or [])[:3000].strip()
    kinds = [str(k) for k in sheet.get("applicant_type") or []]
    out: List[Check] = []
    # 21/12: la scheda intera, non solo la frase su chi può chiederla. Titolo, ente, codici ATECO, settori e dimensioni elencati dal file ufficiale:
    # «Contributo alle edicole» (ATECO 47.62) era «adatto» a un cinema perché la frase diceva solo «imprese»
    title, issuer = str(sheet.get("title") or ""), str(sheet.get("issuer") or sheet.get("manager") or "")
    for f in relevance.text_fails(title, issuer, "", profile, sheet) + relevance.meta_fails(sheet, profile):
        if f["id"] not in {c["id"] for c in out}:
            out.append(_check(f["id"], f["label"], "FAIL", f["detail"]))
    by_kind = _kinds_check(kinds, profile)
    if by_kind and by_kind["id"] not in {c["id"] for c in out}:
        out.append(by_kind)
    if sheet.get("who") and is_equity(sheet.get("form") or [], [str(sheet.get("who") or ""), str(sheet.get("gives") or ""), str(sheet.get("what_it_is") or "")]):
        out.append(_check("instrument", "Che cosa dà", "UNKNOWN", "Non è un contributo: l'ente compra una quota dell'impresa e ne diventa socio. Non si conta come soldi a fondo perduto."))
    if len(who) < 8:
        out.append(_check("who", "Chi può chiederla", "UNKNOWN", "Nei testi ufficiali letti non c'è scritto chi può chiederla: va trovato prima di proporla."))
        return out + general_checks(profile)
    who_sents = sentences(who) + ([] if by_hand or not sheet.get("who") else [s for t in extra or [] for s in sentences(t)])
    subject = _subject_check(who, who_sents, profile)
    out.append(subject)
    sector = _sector_check(who_sents, profile)
    if sector:
        out.append(sector)
    from app.core import catalog_meta
    if "sector" not in {c["id"] for c in out} and catalog_meta.sector_fit(profile.get("ateco_code"), sheet.get("sectors") or []) is None:
        out.append(_check("sector", "Settore", "UNKNOWN", f"La scheda indica i settori: {', '.join(sheet['sectors'][:4])}. Conferma che l'attività del cliente è tra questi."))

    opening, kind = profile.get("company_status") == "DA_COSTITUIRE", profile.get("company_type")
    staff, founded, revenue = profile.get("employees"), profile.get("founded_year"), profile.get("revenue_eur") or profile.get("turnover_eur")
    if opening:
        staff, revenue = (profile.get("size") or {}).get("employees"), 0
    seen = {c["id"] for c in out}
    either = bool(re.search(r"almeno una delle (?:seguenti )?|in alternativa|oppure|\bovvero\b", relevance._fold(who)))
    accepts = relevance.new_company_fit(sheet.get("title") or "", [who, str(sheet.get("gives") or ""), str(sheet.get("note") or ""), *(extra or [])]) == "SI"

    def add(c: Check) -> None:
        if c["id"] not in seen:
            seen.add(c["id"])
            out.append(c)

    # il resto della scheda dice a che serve la misura: la crisi e i danni possono stare anche lì
    context = who_sents + sentences(str(sheet.get("what_it_is") or "")) + [s for s in extra or []]
    region, province = profile.get("region"), profile.get("province")
    # anche il titolo dice a chi serve: «Fondo per il recupero di aziende in crisi» non è per una start-up appena nata
    crisis = any("crisi d'impresa" in relevance._fold(str(p)) for p in sheet.get("purpose") or []) or bool(_hit(_DISTRESS, relevance._fold(title), True))
    covered: set = set()
    for i, s in enumerate(context):
        f = relevance._fold(s)
        in_who = i < len(who_sents)
        said = rk.kind(s)
        if said in rk.NEVER:
            continue
        cited = _LAW_NAME.sub(" ", f)                     # «Codice della crisi d'impresa e dell'insolvenza» è il nome di una legge, non un requisito
        if (distress := _hit(_DISTRESS, cited, True)) and not _NOT_INSIDE.search(cited[:distress.start()]) and (in_who or crisis):
            covered.add(i)
            if opening:
                add(_check("distress", "Imprese in crisi", "FAIL", f"È per imprese già aperte e in difficoltà, non per chi deve aprire. L'ente scrive: {_quote(s)}"))
            elif (profile.get("net_result_eur") or 0) > 0:
                add(_check("distress", "Imprese in crisi", "FAIL", f"È per imprese in difficoltà; il tuo ultimo bilancio è in utile. L'ente scrive: {_quote(s)}"))
            else:
                add(_check("distress", "Imprese in crisi", "UNKNOWN", f"È solo per imprese in difficoltà economica: {_quote(s)}"))
        if said != rk.SPESA and _hit(_DAMAGED, f, True):
            covered.add(i)
            add(_check("damage", "Danni subiti", "FAIL" if opening else "UNKNOWN", ("È per imprese già aperte che hanno subito un danno: " if opening else "È solo per chi ha subito quel danno: ") + _quote(s)))
        if not in_who:
            continue
        m = None if _HIRING.search(f) else _people(_SWORN, f, True)
        if m and (need := _int(m.group(1) or m.group(2))):
            covered.add(i)
            more = re.search(r"superiore a|maggiore di|piu di|oltre", m.group(0))
            if opening and staff is None and need >= 10:
                staff = 0                                 # chi deve ancora aprire non ha dipendenti
            ok = None if staff is None else staff > need if more and "pari o" not in m.group(0) and "pari ad" not in m.group(0) else staff >= need
            if ok is not True:
                add(_check("min_staff", "Dipendenti", "UNKNOWN" if ok is None or (either and not opening) else "FAIL", f"Chiede almeno {need} dipendenti{'' if staff is None else f', i tuoi sono {staff}'}. L'ente scrive: {_quote(s, 190)}", missing="employees" if staff is None else None))
        m = None if _HIRING.search(f) else _people(_STAFF_MAX, f, False)
        if m and not _hit(_SWORN, f) and (top := _int(m.group(1) or m.group(2))):
            covered.add(i)
            if staff is None or staff > top:
                add(_check("max_staff", "Dipendenti", "UNKNOWN" if staff is None else "FAIL", f"Vale fino a {top} dipendenti: {_quote(s, 190)}", missing="employees" if staff is None else None))
        m = _hit(_TURNOVER_MIN, f)
        if m and (least := _money(m)) and least >= 1_000:
            covered.add(i)
            if opening or (revenue is not None and revenue < least):
                add(_check("turnover", "Fatturato", "FAIL", f"Chiede un fatturato che {'chi deve aprire non ha' if opening else 'la tua impresa non raggiunge'}: {_quote(s, 190)}"))
            elif revenue is None:
                add(_check("turnover", "Fatturato", "UNKNOWN", f"Chiede un fatturato minimo: {_quote(s, 190)}"))
        m = _TURNOVER_MAX.search(f)
        if m and not _hit(_TURNOVER_MIN, f) and (cap := _money(m)) and cap >= 1_000:
            covered.add(i)
            if revenue is not None and revenue > cap:
                add(_check("turnover", "Fatturato", "FAIL", f"Vale solo sotto un certo fatturato: {_quote(s, 190)}"))
            elif revenue is None:
                add(_check("turnover", "Fatturato", "UNKNOWN", f"Vale solo sotto un certo fatturato: {_quote(s, 190)}"))
        m = _hit(_FOUNDED_BEFORE, f)
        if m:
            covered.add(i)
            n = _int(m.group(1) or m.group(3)) or 1
            years = n / 12 if (m.group(2) or "").startswith("mes") else float(n)
            if opening:
                add(_check("min_age", "Anni di attività", "UNKNOWN" if accepts else "FAIL", f"Chiede un'impresa aperta da tempo: {_quote(s, 190)}"))
            elif not founded:
                add(_check("min_age", "Anni di attività", "UNKNOWN", f"Chiede un'impresa aperta da tempo: indica l'anno di apertura. {_quote(s, 190)}", missing="founded_year"))
            elif today.year - int(founded) < years:
                add(_check("min_age", "Anni di attività", "FAIL", f"Chiede un'impresa aperta da più tempo; la tua è del {founded}. {_quote(s, 190)}"))
            elif today.year - int(founded) - 1 < years:
                add(_check("min_age", "Anni di attività", "UNKNOWN", f"Conta la data esatta di apertura: {_quote(s, 190)}"))
        if _hit(_EXISTING, f, True):
            covered.add(i)
            if opening:
                add(_check("existing", "Impresa già aperta", "UNKNOWN" if accepts else "FAIL", ("Il testo accetta chi deve aprire ma chiede anche un'impresa già iscritta: va chiarito quando. " if accepts else "Chiede un'impresa già aperta. ") + _quote(s, 190)))
        if _hit(_SPECIAL_ASSET, f, True):
            covered.add(i)
            add(_check("asset", "Requisito particolare", "FAIL" if opening else "UNKNOWN", f"Serve un requisito che pochi hanno: {_quote(s, 190)}"))
        if _hit(_DONE, f, True):
            covered.add(i)
            add(_check("already", "Cosa deve essere già successo", "FAIL" if opening and not accepts else "UNKNOWN", f"È per chi ha già fatto qualcosa: {_quote(s, 190)}"))
        if _hit(_CAPITAL_ONLY, f, True) and not either and not re.search(r"societa di person|ditt|impres\w+ individual|cooperativ", f):
            covered.add(i)
            if kind != "CAPITALI":
                add(_check("legal_form", "Forma dell'impresa", "UNKNOWN" if kind is None else "FAIL", f"È per società di capitali (SRL, SPA): {_quote(s, 190)}", missing="company_type" if kind is None else None))
        if _ARTISAN.search(f) and not re.search(r"commerc|\bpmi\b|micro|piccol|industri|turis|agricol|servizi|profession", f):
            covered.add(i)
            add(_check("artisan", "Albo artigiani", "UNKNOWN", f"È per imprese iscritte all'albo degli artigiani: {_quote(s, 170)}"))
        for c in _other_requirements(f, s, profile, opening, accepts, either) + _project_requirements(f, s, profile, relevance._fold(title)):
            covered.add(i)
            add(c)
        if not by_hand and i not in covered and said not in rk.NOT_A_CONDITION and _CONDITION.search(f) and not _ROUTINE.search(f) and not (_WHERE.search(f) and not re.search(r"devono|possesso|requisit|aderi|iscritt", f)) \
                and not relevance._OPENING.search(f) and not rk.only_place(s, region, province) and not rk.only_large(s, relevance.size_code(profile)):
            if said == rk.ELENCO:
                add(_check("condition", "Altra condizione", "UNKNOWN", f"C'è un elenco di requisiti da confermare: {_quote(rk.with_list(s, context[i + 1:len(who_sents)]), 460)}"))
            elif said == rk.RIMANDO:
                add(_check("condition", "Requisiti scritti nel bando", "UNKNOWN", f"La scheda non li elenca e rimanda al testo del bando: leggili lì prima di confermare. {_quote(s)}"))
            else:
                add(_check("condition", "Altra condizione", "UNKNOWN", f"C'è una condizione da confermare: {_quote(s)}"))
    from app.core.catalog_meta import amount_range
    least = (amount_range(sheet.get("spend_range")) or {}).get("min")
    if least:                                             # la spesa minima del progetto scritta dall'ente: un requisito come gli altri
        plan = profile.get("plan_total_eur")
        if plan:
            add(_check("min_spend", "Spesa minima", "OK" if plan >= least else "FAIL", f"Chiede un progetto di almeno {relevance_eur(least)}; quello del cliente è di {relevance_eur(plan)}."))
        else:
            add(_check("min_spend", "Spesa minima", "UNKNOWN", f"Chiede un progetto di almeno {relevance_eur(least)}: conferma che quello del cliente arriva a tanto.", decisive=least >= 25_000, missing="project_value_eur"))
    folded_who = relevance._fold(who)
    if _COOP_REQ.search(folded_who) and not re.search(r"\bimprese\b(?! cooperativ)|\bpmi\b|\bsocieta\b(?! cooperativ)", _COOP_REQ.sub(" ", folded_who)):
        coop = "coop" in relevance._fold(str(profile.get("legal_form") or ""))
        add(_check("legal_form", "Forma dell'impresa", "OK" if coop else "FAIL" if kind else "UNKNOWN", "È una cooperativa, come chiede l'ente." if coop else f"È solo per società cooperative: {_quote(who, 190)}"))
    m = _FILIERA.search(relevance._fold(title))
    if m:                                                 # «filiera automotive», «filiera degli autobus»: serve farne parte, e la sola sigla ATECO non lo dice
        add(_check("supply_chain", "Filiera", "UNKNOWN", f"Vale solo per le imprese della {m.group(0)}: conferma che il cliente ne fa parte."))
    elif re.search(r"\bfilier[ae]\b(?! (?:produttiv|corta))", relevance._fold(title)):
        add(_check("supply_chain", "Filiera", "UNKNOWN", f"Vale solo per le imprese di una filiera precisa ({_quote(title, 120)}): conferma che il cliente ne fa parte."))
    if opening:                                           # chi deve ancora aprire: serve una frase che lo accetti, la casella non basta (stesso criterio dei bandi studiati)
        fit = relevance.new_company_fit(title, [who, str(sheet.get("gives") or ""), str(sheet.get("note") or ""), str(sheet.get("what_it_is") or ""), *(extra or [])], sheet.get("applicant_type"))
        add(_check("new_company", "Impresa da costituire", {"SI": "OK", "FORSE": "UNKNOWN", "CASELLA": "UNKNOWN"}.get(fit, "FAIL"),
                   {"SI": "Accetta anche chi deve ancora costituire l'impresa: è scritto nella scheda.", "FORSE": "È per nuove imprese: va confermato che si può fare domanda prima di costituirla.",
                    "CASELLA": "La scheda spunta «Impresa da costituire», ma nessuna frase lo conferma: va letto nel bando."}.get(fit, "Nei testi letti non c'è scritto che accetta chi deve ancora costituire l'impresa.")))
    # età dell'impresa e compagine (giovani, donne): le stesse regole dei bandi studiati, ora anche sulle schede del catalogo
    for c in relevance.founding_checks([str(sheet.get("title") or ""), who, str(sheet.get("what_it_is") or "")], profile, today):
        miss = c.pop("missing", None)
        add({**c, **({"missing": miss} if miss else {})})
    # «Sezione Start up», «nuove imprese» nella descrizione: un'impresa avviata da anni non ci rientra, o almeno va confermato
    founded = profile.get("founded_year")
    ftitle, fwhat = relevance._fold(title), relevance._fold(str(sheet.get("what_it_is") or ""))
    young_title = re.search(r"start[- ]?up", ftitle) and not re.search(r"innovativ", ftitle)
    if not opening and "company_age" not in seen and (young_title or relevance._NEW_COMPANY_NAME.search(fwhat)):
        old = founded and today.year - int(founded) > relevance.YOUNG_YEARS
        if young_title and old:
            add(_check("company_age", "Età dell'impresa", "FAIL", f"È una misura per imprese appena nate (start-up); la tua è del {founded}."))
        elif young_title or old or not founded:
            add(_check("company_age", "Età dell'impresa", "UNKNOWN", f"L'ente la presenta come misura per nuove imprese{f'; la tua è del {founded}' if founded else ''}: conferma che vale anche per il cliente.",
                       missing=None if founded else "founded_year"))
    ftitle2 = relevance._fold(title)                      # «Reti di impresa 2026»: il titolo basta a dire che da soli non si partecipa
    if _AGG_TITLE.search(ftitle2) and "partners" not in seen and not _ALONE_OK.search(relevance._fold(f"{who} {sheet.get('what_it_is') or ''}")):
        flag = profile.get("with_partners")
        add(_check("partners", "Partner", "FAIL" if flag is False else "OK" if flag else "UNKNOWN",
                   "È una misura per progetti fatti insieme ad altre imprese" + (": il cliente lo fa da solo." if flag is False else ": il cliente ha dei partner." if flag else ": indica se il cliente ne ha."),
                   missing="with_partners" if flag is None else None))
    if re.search(r"collocamento mirato|(?:assunzion\w+|inseriment\w+|lavorator\w+)[^.;]{0,60}disabil", ftitle2) and "hire_types" not in seen:
        types = profile.get("hire_types")          # «Dote Impresa Collocamento Mirato»: riguarda lavoratori con disabilità, assunti o da assumere
        add(_check("hire_types", "Lavoratori con disabilità", "OK" if types and "DISABILI" in types else "UNKNOWN",
                   "Riguarda lavoratori con disabilità: " + ("il cliente vuole assumerne." if types and "DISABILI" in types else "conferma che il cliente ne ha o ne assume."),
                   missing="hire_types" if types is None else None))
    # «Smart&Start … per start-up innovative»: se il nome o la frase su chi può chiederla dicono che è solo per loro, a chi non lo è non si propone
    only_startups = (re.search(r"(?:per|a favore (?:di|delle)) (?:le )?start[- ]?up innovativ", ftitle2) and not re.search(r"\bpmi\b|imprese", ftitle2)) or \
        any(_ONLY_STARTUP.match(relevance._fold(s)) for s in who_sents)
    if only_startups and profile.get("is_innovative_startup") is False:
        out = [c for c in out if c["id"] != "startup"] + [_check("startup", "Start-up innovativa", "FAIL", "È solo per le start-up innovative iscritte al registro speciale; il cliente non lo è.")]
    for c in _de_minimis_checks(sheet, profile):
        add(c)
    for c in general_checks(profile):
        add(c)
    out += [c for c in _place_checks(sheet, who_sents, profile.get("region"), profile.get("province"), profile.get("town")) if c["id"] not in seen]
    if subject["result"] == "OK" and any(c["result"] == "FAIL" for c in out):
        out.remove(subject)                               # «è per le imprese» accanto a un motivo di esclusione confonde
    return out


# ------------------------------------------------------------------------------------------------ comune, de minimis, partner, brevetti, assunzioni (23/12)
_ONE_TOWN = re.compile(r"\bcomune di (?!appartenenza|residenza|riferimento|competenza|ubicazione|cui\b)(.{2,60})")
_TOWN_END = re.compile(r"\s*(?:$|[-–—,;:().|/«»\"]|per\b|bando\b|contribut|avviso\b|a favore|entro\b|e\b)")


def _town_key(name: str) -> str:
    """«Reggio Emilia» e «Reggio nell'Emilia», «Reggio Calabria» e «Reggio di Calabria»: lo stesso comune."""
    words = re.sub(r"[-'’]", " ", relevance._fold(name)).split()
    return " ".join(w for w in words if w not in ("di", "del", "della", "dell", "d", "nell", "nel", "in", "sul", "sull"))


def _town_match(rest: str, town: str) -> str:
    """«Comune di Lodi - …» contro il comune del cliente. «Lodi» non prova «Lodi Vecchio»: in quel caso si controlla."""
    mine = relevance._fold(town).strip()
    if rest.startswith(mine):
        return "OK" if _TOWN_END.match(rest[len(mine):]) else "UNKNOWN"
    named = re.split(r"\s*(?:[-–—,;:()|/«»\"]|\bper\b|\bbando\b|\bavviso\b)", rest)[0]
    return "OK" if _town_key(named) == _town_key(mine) else "FAIL"


def _town_check(rest: str, town: Optional[str], quoted: str) -> Check:
    if not town:
        return _check("town", "Comune", "UNKNOWN", f"Vale solo in un comune preciso: indica il comune della sede operativa. {quoted}", missing="town")
    got = _town_match(rest, town)
    text = {"OK": f"La sede è a {town}, il comune scritto dall'ente. {quoted}", "FAIL": f"Vale in un altro comune; la sede è a {town}. {quoted}",
            "UNKNOWN": f"Controlla che {town} sia proprio il comune scritto dall'ente. {quoted}"}[got]
    return _check("town", "Comune", got, text)


_DE_MINIMIS = re.compile(r"de[- ]minimis")
_NOT_DE_MINIMIS = re.compile(r"non (?:e |sono )?(?:concess\w+ |erogat\w+ )?(?:in |soggett\w+ a(?:l)? )?(?:regime )?(?:di )?de[- ]minimis|(?:al di )?fuori d(?:al|ell'applicazione del) (?:regime )?de[- ]minimis|non in de[- ]minimis")


def _de_minimis_checks(sheet: Dict[str, Any], profile: Dict[str, Any]) -> List[Check]:
    from app.core import aids_register
    text = relevance._fold(" ".join(str(sheet.get(k) or "") for k in ("title", "who", "what_it_is", "gives", "note")))
    if not _DE_MINIMIS.search(text) or _NOT_DE_MINIMIS.search(text):
        return []
    top = aids_register.ceiling(profile.get("ateco_code"))["plafond_eur"]
    got = profile.get("de_minimis_received_eur")
    if got is None:
        return [_check("de_minimis", "De minimis", "UNKNOWN", f"È in de minimis (tetto di {relevance_eur(top)} in tre anni): indica quanto il cliente ha già ricevuto.", missing="de_minimis_received_eur")]
    left = top - float(got)
    if left <= 0:
        return [_check("de_minimis", "De minimis", "FAIL", f"Il tetto de minimis di {relevance_eur(top)} in tre anni è già usato: il cliente ha ricevuto {relevance_eur(float(got))}.")]
    return [_check("de_minimis", "De minimis", "OK", f"È in de minimis: restano {relevance_eur(left)} sul tetto di {relevance_eur(top)}.")]


_AGG = r"in forma (?:aggregata|associata|congiunta)|partenariat\w*|reti? (?:di |d')impres\w*|contratt\w+ di rete|aggregazion\w+ (?:di|tra) impres\w*"
_AGG_MUST = re.compile(rf"(?:esclusivamente|\bsolo\b|soltanto|obbligatori\w+|devono|deve|necessari\w+|riservat\w+)[^.;]{{0,90}}(?:{_AGG})|(?:{_AGG})[^.;]{{0,60}}(?:obbligatori|devono essere compost|composte? da almeno|di almeno (?:due|tre|quattro|cinque|\d))"
                       r"|almeno (?:due|tre|quattro|cinque|[2-9]) (?:imprese|soggetti|partner)")
_ALONE_OK = re.compile(r"forma singola|singolarmente|singol\w+ o\b|sia singol|anche (?:in )?(?:forma )?(?:aggregat|associat|partenariat|congiunt)|o in forma")
_AGG_TITLE = re.compile(rf"{_AGG}")
_HOLD = r"(?:titolar\w+|licenziatari\w*|in possesso|possiedono|detengono|depositari\w+|abbiano (?:depositato|registrato|ottenuto)|hanno depositato)"
_ASSETS = {"BREVETTO": re.compile(rf"{_HOLD}[^.;]{{0,60}}brevett\w+"), "MARCHIO": re.compile(rf"{_HOLD}[^.;]{{0,40}}\bmarch(?:io|i)\b(?! storic)"),
           "BIO": re.compile(r"(?:certificat\w+|in possesso)[^.;]{0,40}biologic\w+|(?:imprese|aziende|operatori|produttori) (?:agricol\w+ )?biologic\w+"),
           "DOP_IGP": re.compile(r"(?:produttori|consorzi|imprese|possesso|certificat\w+)[^.;]{0,50}\b(?:dop|igp)\b")}
_HIRE_ALTERNATIVE = re.compile(r"(?:\bo\b|oppure|e/o)\s+che assum")        # «nuovo insediamento e/o costituzione, o che assumeranno»
_NOT_HIRING = r"(?! (?:l'|la |il |gli |le |un |una )?(?:impegn|obblig|ruolo|funzion|veste|qualit|forma|responsabil|caratter|natura|rilev|denominaz))"      # «che assumono l'impegno» non assume nessuno
_HIRE_ONLY = re.compile(rf"che (?:assumono{_NOT_HIRING}|assumeranno{_NOT_HIRING}|procedono (?:all'|alle |a )assunzion\w*)|per (?:le )?(?:nuove )?assunzion\w+|per (?:ogni|ciascun\w*) (?:nuov\w+ )?assunzion\w+"
                        r"|\bassumono\b[^.;]{0,80}(?:tempo indeterminato|personale|lavorat|giovani|donne|contratt)")
_HIRE_MIXED = re.compile(r"investiment|progett|\bspese\b|formazion")        # «investimenti e nuove assunzioni»: assumere non è l'unica strada
_HIRE_CAT = {"U35": re.compile(r"giovani|under ?3\d|trentacinquesimo|trentesimo"), "DONNE": re.compile(r"\bdonne\b|lavoratrici"), "OVER50": re.compile(r"over ?50|(?:piu di|oltre i) 50 anni|cinquant"),
             "DISABILI": re.compile(r"disabil|svantaggiat|categorie protette")}


def _project_requirements(f: str, s: str, profile: Dict[str, Any], title: str) -> List[Check]:
    """Partner, brevetti o certificazioni, assunzioni: ciò che una frase su chi può chiederla chiede al progetto. Senza risposta si conferma, con una che non torna si esclude."""
    out: List[Check] = []
    quote = _quote(s, 190)
    if _hit(_AGG_MUST, f, True) and not _ALONE_OK.search(f):
        flag = profile.get("with_partners")
        precise = bool(re.search(r"almeno|universit|organism\w+ di ricerca|enti? di ricerca", f))
        result = "FAIL" if flag is False else "OK" if flag and not precise else "UNKNOWN"
        text = {"FAIL": "Chiede un progetto insieme ad altri; il cliente lo fa da solo.", "OK": "Chiede un progetto insieme ad altri: il cliente lo fa con dei partner.",
                "UNKNOWN": "Chiede un progetto insieme ad altri: " + ("controlla quanti e quali partner." if flag else "indica se il cliente ne ha.")}[result]
        out.append(_check("partners", "Partner", result, f"{text} {quote}", missing="with_partners" if flag is None else None))
    need = [k for k, rx in _ASSETS.items() if (m := _hit(rx, f, True)) and not _ALSO.search(f[:m.start()])]
    if need:
        from app.core.company_profile import CHOICES
        names = " o ".join(CHOICES["ip_assets"][k].split(",")[0].lower() for k in need)
        have = profile.get("ip_assets")
        result = "UNKNOWN" if have is None else "OK" if set(have) & set(need) else "FAIL"
        text = {"OK": f"Chiede {names}: il cliente ce l'ha.", "FAIL": f"Chiede {names}: il cliente non ce l'ha.", "UNKNOWN": f"Chiede {names}: indica se il cliente ce l'ha."}[result]
        out.append(_check("ip_assets", "Brevetti e certificazioni", result, f"{text} {quote}", missing="ip_assets" if have is None else None))
    if _hit(_HIRE_ONLY, f, True) and not _HIRE_MIXED.search(f) and not _HIRE_ALTERNATIVE.search(f):
        types, hires = profile.get("hire_types"), profile.get("hires")
        wanted = [k for k, rx in _HIRE_CAT.items() if rx.search(f"{f} {title}")]
        if hires == 0 or (types and "NESSUNO" in types):
            out.append(_check("hire_types", "Assunzioni", "FAIL", f"È per chi assume; il cliente non prevede assunzioni. {quote}"))
        elif wanted and types:
            out.append(_check("hire_types", "Assunzioni", "OK" if set(types) & set(wanted) else "FAIL",
                              ("Il cliente vuole assumere le persone che l'ente chiede. " if set(types) & set(wanted) else "Vale per assunzioni di persone diverse da quelle che il cliente vuole assumere. ") + quote))
        elif wanted or not (types or hires):
            out.append(_check("hire_types", "Assunzioni", "UNKNOWN", f"È per chi assume{' persone precise' if wanted else ''}: indica chi vuole assumere il cliente. {quote}", missing="hire_types"))
        else:
            out.append(_check("hire_types", "Assunzioni", "OK", f"È per chi assume: il cliente prevede assunzioni. {quote}"))
    return out


def relevance_eur(x: float) -> str:
    return f"{x:,.0f}".replace(",", ".") + " €"


def _other_requirements(f: str, s: str, profile: Dict[str, Any], opening: bool, accepts: bool, either: bool) -> List[Check]:
    """Start-up o PMI innovativa, dimensione, soci senza lavoro: requisiti che una frase su chi può chiederla mette e che prima passavano senza controllo.

    Prudenza a due vie: FAIL solo se la frase lo chiede in modo netto («riservato», «possono presentare domanda») e il profilo lo smentisce; in ogni altro caso
    «da confermare». Un premio («maggiorazione per le start-up innovative») o un elenco che include anche altri («comprese le start-up innovative») non è un requisito."""
    out: List[Check] = []
    if _BONUS.search(f):
        return out
    strong = bool(_STRONG.search(f)) and not either
    quote = _quote(s, 190)
    m = _hit(_INNOVATIVE, f, True)
    if m and not _ALSO.search(f[:m.start()]):
        if "pmi" in m.group(0) or "piccole e medie" in m.group(0):
            out.append(_check("startup", "PMI innovativa", "UNKNOWN", f"È per le PMI innovative iscritte alla sezione speciale del Registro delle imprese: va confermato. {quote}"))
        else:
            flag = profile.get("is_innovative_startup")
            if flag is True:
                out.append(_check("startup", "Start-up innovativa", "OK", "Il progetto diventerà start-up innovativa: l'iscrizione si fa dopo la costituzione." if opening else "Risulti start-up innovativa iscritta al registro."))
            elif flag is False:
                out.append(_check("startup", "Start-up innovativa", "FAIL" if strong else "UNKNOWN", f"È per le start-up innovative iscritte al registro speciale; il profilo dice di no. {quote}"))
            else:
                out.append(_check("startup", "Start-up innovativa", "UNKNOWN", f"È per le start-up innovative iscritte al registro speciale: indica nel profilo se lo sei. {quote}", missing="is_innovative_startup"))
    size = profile.get("size") or {}
    code = relevance.size_code(profile)
    if not _LARGE_TOO.search(f) and not opening:
        small = _hit(_SMALL_ONLY, f, True)
        sme = None if small else _hit(_SME_ONLY, f, True)
        hit = small or sme
        if hit and not _ALSO.search(f[:hit.start()]):
            micro = bool(small) and "piccol" not in small.group(0)
            allowed = ("MICRO",) if micro else ("MICRO", "SMALL") if small else ("MICRO", "SMALL", "MEDIUM")
            who = "microimprese" if micro else "micro e piccole imprese" if small else "PMI (micro, piccole e medie imprese)"
            if code in allowed:
                out.append(_check("size", "Dimensione", "OK", f"È per {who}: la tua è una {size.get('label', '').lower() or 'impresa ammessa'}."))
            elif code:
                out.append(_check("size", "Dimensione", "FAIL" if strong else "UNKNOWN", f"È per {who}; la tua è una {size.get('label', '').lower()}. {quote}"))
            else:
                out.append(_check("size", "Dimensione", "UNKNOWN", f"È per {who}: servono dipendenti e fatturato per dirlo. {quote}", missing="employees"))
    m = _hit(_UNEMPLOYED, f, True)
    if m and not _ALSO.search(f[:m.start()]):
        flag = profile.get("founders_unemployed")
        if flag is True:
            out.append(_check("unemployed", "Soci senza lavoro", "OK", "Chiede promotori disoccupati o inoccupati: il profilo dice di sì."))
        else:
            out.append(_check("unemployed", "Soci senza lavoro", "FAIL" if flag is False and strong else "UNKNOWN",
                              f"Chiede promotori disoccupati o inoccupati{': il profilo dice di no' if flag is False else ': indicalo nel profilo'}. {quote}", missing="founders_unemployed" if flag is None else None))
    return out


def general_checks(profile: Dict[str, Any]) -> List[Check]:
    """Ciò che vale per ogni aiuto pubblico, qualunque cosa scriva la scheda: senza DURC regolare l'ente non può pagare (DL 69/2013, art. 31) e la domanda è respinta."""
    if profile.get("company_status") != "DA_COSTITUIRE" and profile.get("durc_regular") is False:
        return [_check("durc", "DURC e imposte", "FAIL", "Il profilo dice che l'impresa non è in regola con DURC, contributi o imposte: nessun aiuto pubblico si può ricevere finché non si regolarizza.")]
    return []


# ------------------------------------------------------------------------------------------------ conferme dello studio
NOT_CONFIRMABLE = {"instrument", "unread", "availability", "window", "categories", "expense_types"}      # non sono fatti dell'impresa: li decide l'ente o la pagina ufficiale


def signature(check: Check) -> str:
    """L'impronta di un requisito: se l'ente cambia la frase, la conferma vecchia non vale più."""
    import hashlib
    return hashlib.sha256(f"{check.get('id')}|{check.get('detail')}".encode("utf-8")).hexdigest()[:16]


def confirmable(check: Check) -> bool:
    return check.get("result") == "UNKNOWN" and check.get("id") not in NOT_CONFIRMABLE


def apply_confirmations(checks: List[Check], answers: Optional[Dict[str, Any]]) -> List[Check]:
    """Le risposte dello studio su questo bando: «sì, l'impresa lo soddisfa» rende il requisito provato, «no» lo smentisce. Solo sulla stessa frase."""
    if not answers:
        return checks
    out = []
    for c in checks:
        a = answers.get(signature(c)) if confirmable(c) else None
        if a and a.get("answer") == "SI":
            c = {**c, "result": "OK", "confirmed": {"at": a.get("at"), "answer": "SI"}, "detail": f"Confermato dallo studio il {str(a.get('at') or '')[:10]}. {c['detail']}"}
        elif a and a.get("answer") == "NO":
            c = {**c, "result": "FAIL", "confirmed": {"at": a.get("at"), "answer": "NO"}, "detail": f"Lo studio ha risposto che l'impresa non lo soddisfa. {c['detail']}"}
        out.append(c)
    return out


def verdict(checks: List[Check]) -> str:
    """Sui soli requisiti: ADATTO se tutti sono provati, NON_ADATTO se uno è smentito, altrimenti DA_CONFERMARE. Non dice niente sull'importo."""
    reqs = [c for c in checks if c.get("id") not in ("categories", "expense_types")]
    if any(c["result"] == "FAIL" for c in reqs):
        return "NON_ADATTO"
    if not proven(reqs) or any(c["result"] == "UNKNOWN" and c.get("decisive", True) for c in reqs):
        return "DA_CONFERMARE"
    return "ADATTO"


def _place_checks(sheet: Dict[str, Any], who_sents: List[str], region: Optional[str], province: Optional[str] = None, town: Optional[str] = None) -> List[Check]:
    for s in who_sents:                                   # «con sede nel Comune di Mogliano Veneto» vale più dell'elenco delle regioni, che molti enti lasciano completo
        f = relevance._fold(s)
        m = _hit(_WHERE, f) or _hit(_PLACE_NARROW, f)
        named = relevance.regions_in(s[m.start():m.start() + 160]) if m and len(f) == len(s) else set()
        if named and region and region not in named | relevance.regions_in(s):
            return [_check("place", "Territorio", "FAIL", f"Vale in {' e '.join(sorted(named))}; la tua sede è in {region}. {_quote(s, 180)}")]
    listed = str(sheet.get("municipalities") or "")
    towns = [t.strip() for t in listed.split(",") if t.strip()]
    if towns:
        where = f"Vale solo {'nel comune di ' + towns[0] if len(towns) == 1 else 'in certi comuni: ' + ', '.join(towns[:4]) + ('…' if len(towns) > 4 else '')}."
        if not town:
            return [_check("town", "Comune", "UNKNOWN", f"{where} Indica il comune della sede operativa.", missing="town")]
        if _town_key(town) in {_town_key(t) for t in towns}:
            return [_check("town", "Comune", "OK", f"{town} è tra i comuni ammessi.")]
        cut = len(listed) in (400, 6000)                  # l'elenco salvato è tagliato: l'assenza non prova niente
        return [_check("town", "Comune", "UNKNOWN" if cut else "FAIL", f"{where} {'Controlla nel bando se c’è anche ' + town if cut else town + ' non è nell’elenco'}.")]
    for s in [str(sheet.get("title") or ""), str(sheet.get("issuer") or sheet.get("manager") or ""), *who_sents]:
        f = relevance._fold(s)
        m = _hit(_ONE_TOWN, f)
        if m:
            return [_town_check(m.group(1), town, _quote(s, 170))]
    for s in [str(sheet.get("title") or ""), *who_sents]:
        if _hit(_PLACE_NARROW, relevance._fold(s)):
            return [_check("town", "Zona", "UNKNOWN", f"Vale solo in una zona precisa: {_quote(s, 180)}")]
    title = relevance._fold(f"{sheet.get('title') or ''} {sheet.get('issuer') or sheet.get('manager') or ''}")
    local = re.search(r"\b(?:cciaa|camera di commercio|provincia di|comune di|unione (?:dei |di )?comuni|gal)\b", title)
    if not local and not relevance.province_named(title, province):       # «Corsi per imprese bergamasche»: l'ente locale è scritto nella descrizione
        text = relevance._fold(str(sheet.get("what_it_is") or ""))
        local = re.search(r"\b(?:la|della|dalla) camera di commercio\b", text)
        title = text if local else title
    if local and not (local.group(0).startswith(("cciaa", "camera", "provincia", "la ", "della ", "dalla ")) and relevance.province_named(title, province)):
        return [_check("town", "Zona", "UNKNOWN", "È di un ente locale: vale solo per le imprese del suo territorio. Controlla che la sede ci rientri.")]
    areas = [a for a in sheet.get("special_areas") or [] if a]
    return [_check("town", "Zona", "UNKNOWN", f"Vale solo in zone particolari ({', '.join(a.lower() if a != 'ZES' else a for a in areas[:3])}): controlla se la sede ci rientra.")] if areas else []


def proven(checks: List[Check]) -> bool:
    """L'ente scrive chi può chiederla e l'impresa è tra quelli: solo così si può parlare di misura adatta."""
    return any(c["id"] == "who" and c["result"] == "OK" for c in checks)
