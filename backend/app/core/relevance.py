"""Un bando è PERTINENTE per un'azienda solo se può davvero riguardarla: territorio, settore e tipo di soggetto.

Prima il giudizio «da verificare» bastava che non ci fosse una percentuale o che mancasse un dato: così un bando sugli autobus elettrici del PNRR finiva tra i
possibili per un negozio di abbigliamento. Qui si decide con segni scritti nel bando (il nome, chi può presentare domanda, la scheda del catalogo), mai per
somiglianza: se il bando nomina un settore e l'ATECO dell'azienda non ci rientra, o se è riservato a enti pubblici, famiglie o associazioni, NON è adatto, e il
motivo si legge in chiaro. Se il bando non nomina nessun settore, non si esclude nulla.
"""
from __future__ import annotations

import re
from typing import Any, Dict, List, Optional, Set, Tuple

from app.core.company_profile import REGIONS

# --- territorio: province e capoluoghi che compaiono nei nomi («Camera di commercio di Chieti e Pescara», «Comune di Bari»…)
_PLACES: Dict[str, List[str]] = {
    "Abruzzo": ["l'aquila", "teramo", "pescara", "chieti", "abruzzo"],
    "Basilicata": ["matera", "basilicata"],
    "Calabria": ["catanzaro", "cosenza", "crotone", "reggio calabria", "vibo valentia", "calabria"],
    "Campania": ["napoli", "salerno", "caserta", "avellino", "benevento", "campania"],
    "Emilia-Romagna": ["bologna", "modena", "parma", "emilia", "ravenna", "forli", "cesena", "rimini", "ferrara", "piacenza", "romagna"],
    "Friuli Venezia Giulia": ["trieste", "udine", "gorizia", "pordenone", "friuli", "fvg"],
    "Lazio": ["roma", "latina", "frosinone", "viterbo", "rieti", "lazio"],
    "Liguria": ["genova", "savona", "la spezia", "imperia", "liguria"],
    "Lombardia": ["milano", "como", "bergamo", "brescia", "cremona", "lecco", "mantova", "monza", "pavia", "sondrio", "varese", "lombardia"],
    "Marche": ["ancona", "pesaro", "urbino", "macerata", "ascoli", "marche"],
    "Molise": ["campobasso", "isernia", "molise"],
    "Piemonte": ["torino", "alessandria", "asti", "biella", "cuneo", "novara", "verbania", "vercelli", "verbano", "ossola", "piemonte"],
    "Puglia": ["bari", "taranto", "brindisi", "lecce", "foggia", "barletta", "andria", "trani", "puglia"],
    "Sardegna": ["cagliari", "sassari", "nuoro", "oristano", "sud sardegna", "gallura", "sardegna"],
    "Sicilia": ["palermo", "catania", "messina", "agrigento", "enna", "caltanissetta", "ragusa", "siracusa", "trapani", "sicilia"],
    "Toscana": ["firenze", "pisa", "livorno", "lucca", "arezzo", "siena", "grosseto", "pistoia", "prato", "carrara", "toscana"],
    "Trentino-Alto Adige": ["trento", "bolzano", "trentino", "alto adige", "sudtirol"],
    "Umbria": ["perugia", "terni", "umbria"],
    "Valle d'Aosta": ["aosta", "valle d'aosta", "vallee d'aoste"],
    "Veneto": ["venezia", "verona", "padova", "vicenza", "treviso", "belluno", "rovigo", "veneto"],
}
_PLACE_RX = [(region, re.compile(r"(?<![a-z])(?:" + "|".join(re.escape(p) for p in names) + r")(?![a-z])")) for region, names in _PLACES.items()]
# capoluoghi che in italiano sono anche parole comuni («potenza installata», «fermo restando», «lodi», «massa»): contano solo dopo un ente («Camera di commercio di Ancona, Fermo e Macerata»)
_AFTER_BODY = re.compile(r"(?<![a-z])(?:comun[ei]|provinci[ae]|citta|camera di commercio|cciaa|confindustria|confcommercio|questura|prefettura)(?![a-z])[^.;:()]{0,50}?(?<![a-z])(potenza|fermo|lodi|massa)(?![a-z])")
_COMMON_WORD_PLACES = {"potenza": "Basilicata", "fermo": "Marche", "lodi": "Lombardia", "massa": "Toscana"}
# parole che sembrano un territorio e non lo sono: «America Latina», «marche da bollo», e la banca che gestisce il Fondo di garanzia in tutta Italia
_NOT_PLACES = re.compile(r"america latina|marche (?:da bollo|collettive|e brevetti|e modelli)|marche d'impresa|banca del mezzogiorno")


def _fold(text: str) -> str:
    import unicodedata
    return unicodedata.normalize("NFKD", (text or "").lower().replace("’", "'")).encode("ascii", "ignore").decode()


# misure il cui nome indica una zona e non una regione. Elenchi ed età dalle pagine ufficiali di Invitalia (lette l'8/12/2026).
_SOUTH = {"Abruzzo", "Basilicata", "Calabria", "Campania", "Molise", "Puglia", "Sardegna", "Sicilia"}
_ZES = _SOUTH | {"Marche", "Umbria"}                          # la ZES unica comprende anche Marche e Umbria (stesso elenco di ``measures.ZES_UNICA``)
_AREAS = [(re.compile(r"(?:resto|cresci) al sud|decontribuzione sud|mezzogiorno"), _SOUTH), (re.compile(r"(?<![a-z])zes(?![a-z])|zona economica speciale"), _ZES),
          (re.compile(r"centro[\s-]*nord"), set(_PLACES) - _SOUTH)]
_UNDER_35 = re.compile(r"resto al sud 2|autoimpiego centro[\s-]*nord")


def regions_in(text: str) -> Set[str]:
    """Regioni nominate nel testo, direttamente, con una loro provincia o capoluogo, o con la zona («Centro-Nord»)."""
    t = re.sub(r"(?:friuli[^a-z]*)?venezia giulia", " fvg ", _fold(text))   # «Venezia» dentro il nome della regione non è la provincia veneta
    t = _NOT_PLACES.sub(" ", t)
    found = {region for region, rx in _PLACE_RX if rx.search(t)}
    rest, m = t, _AFTER_BODY.search(t)
    while m:                                               # «Comuni di Lodi e Potenza»: si toglie il nome trovato e si ricerca
        found.add(_COMMON_WORD_PLACES[m.group(1)])
        rest = rest[:m.start(1)] + rest[m.end(1):]
        m = _AFTER_BODY.search(rest)
    for rx, area in _AREAS:
        if rx.search(t):
            found |= area
    return found


_TAA = "Trentino-Alto Adige"
_TRENTO = re.compile(r"(?<![a-z])(?:trento|trentino|trentin[aei])(?![a-z])")
_BOLZANO = re.compile(r"(?<![a-z])(?:bolzano|bozen|alto adige|altoatesin[oaei]|sudtirol\w*)(?![a-z])")
PROVINCE_NAMES = {"TN": "Trento", "BZ": "Bolzano"}


def only_province(text: str) -> Optional[str]:
    """«TN» o «BZ» se il testo nomina una sola delle due province autonome. Ognuna ha i suoi bandi e le sue regole: quello di Trento non vale a Bolzano,
    anche se la regione è la stessa. ``None`` se le nomina entrambe, se dice «Trentino-Alto Adige» o se non ne parla."""
    t = re.sub(r"trentino(?:[\s/-]+(?:alto adige|sudtirol\w*))+", " ", _fold(text))
    trento, bolzano = bool(_TRENTO.search(t)), bool(_BOLZANO.search(t))
    return None if trento == bolzano else "TN" if trento else "BZ"


def province_gap(text: str, profile: Dict[str, Any]) -> Optional[Tuple[str, str]]:
    """Per un'impresa del Trentino-Alto Adige: («FAIL» o «UNKNOWN», frase) se il bando è di una sola provincia autonoma e non è la sua, o la sua non si conosce."""
    only = only_province(text) if profile.get("region") == _TAA else None
    mine = profile.get("province") if profile.get("province") in PROVINCE_NAMES else None          # una provincia di un'altra regione contraddice la regione: si chiede
    if only is None or mine == only:
        return None
    if not mine:
        return "UNKNOWN", f"Vale solo per la provincia di {PROVINCE_NAMES[only]}: indica la provincia della tua sede nel profilo."
    return "FAIL", f"Vale solo per la provincia di {PROVINCE_NAMES[only]}; la tua sede è in provincia di {PROVINCE_NAMES[mine]}."


_CODE_NAMES = dict(x.split("=") for x in (
    "AQ=l'aquila CH=chieti PE=pescara TE=teramo MT=matera PZ=potenza CZ=catanzaro CS=cosenza KR=crotone RC=reggio_calabria VV=vibo AV=avellino BN=benevento CE=caserta NA=napoli SA=salerno "
    "BO=bologna FE=ferrara FC=forli MO=modena PR=parma PC=piacenza RA=ravenna RE=reggio_emilia RN=rimini GO=gorizia PN=pordenone TS=trieste UD=udine FR=frosinone LT=latina RI=rieti RM=roma VT=viterbo "
    "GE=genova IM=imperia SP=spezia SV=savona BG=bergamo BS=brescia CO=como CR=cremona LC=lecco LO=lodi MN=mantova MI=milano MB=monza PV=pavia SO=sondrio VA=varese AN=ancona AP=ascoli FM=fermo MC=macerata PU=pesaro "
    "CB=campobasso IS=isernia AL=alessandria AT=asti BI=biella CN=cuneo NO=novara TO=torino VB=verban VC=vercelli BA=bari BT=barletta BR=brindisi FG=foggia LE=lecce TA=taranto CA=cagliari NU=nuoro OR=oristano SS=sassari "
    "AG=agrigento CL=caltanissetta CT=catania EN=enna ME=messina PA=palermo RG=ragusa SR=siracusa TP=trapani AR=arezzo FI=firenze GR=grosseto LI=livorno LU=lucca MS=massa PI=pisa PT=pistoia PO=prato SI=siena "
    "BZ=bolzano TN=trento PG=perugia TR=terni AO=aosta BL=belluno PD=padova RO=rovigo TV=treviso VE=venezia VR=verona VI=vicenza").split())


def province_named(folded: str, province: Optional[str]) -> bool:
    """La provincia dell'impresa è scritta nel testo (già semplificato con ``_fold``)."""
    name = _CODE_NAMES.get(str(province or "").upper(), "").replace("_", " ")
    return bool(name) and re.search(r"(?<![a-z])" + re.escape(name), folded) is not None


def area_names(regions: List[str]) -> List[str]:
    """«Centro-Nord» o «Mezzogiorno» al posto di una fila di regioni."""
    given = set(regions)
    if given == _ZES:
        return ["ZES unica (Mezzogiorno, Marche e Umbria)"]
    if given == _SOUTH:
        return ["Mezzogiorno"]
    if given == set(_PLACES) - _SOUTH:
        return ["Centro-Nord"]
    return sorted(given)


# --- settore: parole che dicono a quale attività è rivolto il bando -> prefissi ATECO ammessi (senza punti)
_MANUF = [f"{d:02d}" for d in range(1, 34)]
SECTOR_LEXICON: List[Dict[str, Any]] = [
    {"label": "trasporti e mezzi di trasporto", "rx": r"autobus|trasporto pubblico|trasporto passeggeri|\btpl\b|ferrovi|trasporto marittimo|armator|aeroport|autotrasport|trasporto merci|trasporto stradale",
     "ateco": ["29", "30", "49", "50", "51", "52", "53"]},
    {"label": "agricoltura, pesca e agroalimentare", "rx": r"agricol|agroalimentar|zootecn|allevament|\bpesca\b|acquacoltura|forestal|vitivinicol|\bismea\b|\bmasaf\b|ministero dell.agricoltura|\bpsr\b|\bfeasr\b|filiera del vino",
     "ateco": ["01", "02", "03", "10", "11", "12", "55"]},
    {"label": "semiconduttori ed elettronica", "rx": r"semiconduttor|microelettronic|\bchips?\b", "ateco": ["26", "27", "28", "62"]},
    {"label": "turismo e ricettività", "rx": r"turism|ricettiv|albergh|agenzie di viaggio|tour operator|termal|stabilimenti balneari", "ateco": ["55", "56", "79", "90", "91", "92", "93", "96"]},
    {"label": "cultura e spettacolo", "rx": r"ministero della cultura|spettacolo dal vivo|teatr|musei|culturali e creative|cultura cresce", "ateco": ["58", "59", "60", "73", "74", "90", "91", "92", "93", "4761", "4762"]},
    {"label": "cinema e audiovisivo", "rx": r"cinema|audiovisiv|film commission", "ateco": ["58", "59", "60", "73", "74", "90"]},
    {"label": "libri ed editoria", "rx": r"ad alta voce|\blettura\b|editoria\b|filiera del libro|\blibrerie\b|case editrici", "ateco": ["17", "18", "58", "4649", "4761", "4762", "74", "90", "91"]},
    {"label": "automobili e veicoli", "rx": r"automotive|autoveicol|filiera dell.auto", "ateco": ["13", "22", "24", "25", "26", "27", "28", "29", "30", "33", "45", "62", "71", "72"]},
    {"label": "tessile, moda e pelle", "rx": r"tessil|filiera della moda|settore moda|conciari|calzatur|abbigliamento", "ateco": ["13", "14", "15", "20", "22", "28", "32", "46", "47", "74"]},
    {"label": "edilizia", "rx": r"comparto (?:dell.)?edil|imprese edili|settore edil", "ateco": ["41", "42", "43", "71"]},
    {"label": "sanità e assistenza", "rx": r"sanitari[ao]|socio-?sanitar|ospedal|assistenza sociale|farmacie", "ateco": ["21", "32", "86", "87", "88", "4773", "4774"]},
    {"label": "ricerca industriale e produzione", "broad": True, "rx": r"ricerca industriale|sviluppo sperimentale|\bhorizon\b|\btrl\b|ricerca e sviluppo|ricerca,? sviluppo e innovazione|progetti di ricerca|contratti? di sviluppo|programmi? di sviluppo industriale",
     "not_rx": r"credito d.?imposta",                       # il credito d'imposta per ricerca e sviluppo spetta a ogni settore: non è un bando per l'industria
     "ateco": _MANUF + ["35", "36", "37", "38", "39", "58", "59", "60", "61", "62", "63", "69", "70", "71", "72", "73", "74", "85", "86", "87", "88"]},
    {"label": "sport", "rx": r"impianti sportivi|natator|\boratori\b|societ[aà] sportive|palestr|\bsport\b", "ateco": ["93", "85"]},
    {"label": "commercio e servizi alla persona", "rx": r"distrett[oi] del commercio|centri commerciali naturali|esercizi commerciali|negozi di vicinato|commercio al dettaglio|botteghe",
     "ateco": ["45", "46", "47", "55", "56", "79", "82", "95", "96", "68", "73"]},
]
for _e in SECTOR_LEXICON:
    _e["_rx"] = re.compile(_e["rx"], re.I)

_APPLICANT_ONLY_PUBLIC = re.compile(r"\b(pubblich[ae] amministrazion\w*|enti locali|comuni|unioni di comuni|scuole|universit[aà]|enti del terzo settore|associazioni|parrocchie|oratori|persone fisiche|"
                                    r"cittadini|famiglie|studenti|enti pubblici|gestori del servizio|aziende di trasporto|istituti scolastici|enti di ricerca)\b", re.I)
_APPLICANT_BUSINESS = re.compile(r"\b(impres\w*|pmi|societ[aà]|ditt\w*|professionist\w*|lavorator\w* autonom\w*|start-?up|microimpres\w*|aziend\w*|liberi professionisti|cooperative|artigian\w*)\b", re.I)


def _digits(ateco: Optional[str]) -> str:
    return re.sub(r"\D", "", str(ateco or ""))


def sectors_named(folded: str) -> List[Dict[str, Any]]:
    """I settori nominati in un testo già semplificato (``_fold``)."""
    return [e for e in SECTOR_LEXICON if e["_rx"].search(folded) and not (e.get("not_rx") and re.search(e["not_rx"], folded))]


def sector_fails(text: str, ateco: Optional[str]) -> List[str]:
    """Settori nominati dal bando ai quali l'ATECO dell'azienda non appartiene. Vuoto se il bando non nomina settori o se l'ATECO è ignoto."""
    d = _digits(ateco)
    if not d:
        return []
    named = sectors_named(_fold(text))
    if not named:
        return []
    named = [e for e in named if not e.get("broad")] or named         # «Contratti di sviluppo agroalimentari»: conta l'agroalimentare, non lo sviluppo
    if any(d.startswith(p) for e in named for p in e["ateco"]):
        return []
    return [e["label"] for e in named]


def ateco_allowed(ateco: Optional[str], codes: List[str]) -> Optional[bool]:
    """L'attività rientra tra i codici ammessi? None se l'impresa ha scritto solo la divisione («62») e il bando ne ammette una parte («62.01»): si chiede, non si esclude."""
    mine, allowed = _digits(ateco), [_digits(c) for c in codes if _digits(c)]
    if not mine or not allowed or any(mine.startswith(c) for c in allowed):
        return True if mine and allowed else None
    return None if any(c.startswith(mine) for c in allowed) else False


def size_code(profile: Dict[str, Any]) -> Optional[str]:
    """La dimensione dell'impresa quando è certa. Oltre 50 milioni di fatturato ma con meno di 250 addetti decide il totale dell'attivo: finché non si sa, non si esclude."""
    size = profile.get("size") or {}
    return None if size.get("code") == "LARGE" and size.get("provisional") else size.get("code")


def applicant_fails(text: str) -> Optional[str]:
    """Il testo su chi può presentare domanda nomina solo enti pubblici, famiglie, scuole, associazioni e nessuna impresa: non è per un'azienda."""
    m = _APPLICANT_ONLY_PUBLIC.search(text or "")
    if m and not _APPLICANT_BUSINESS.search(text or ""):
        return m.group(1)
    return None


def meta_fails(meta: Dict[str, Any], profile: Dict[str, Any]) -> List[Dict[str, str]]:
    """Esclusioni dalla scheda del catalogo (regioni, soggetti, dimensione, ATECO, settori elencati)."""
    from app.core import catalog_meta
    out: List[Dict[str, str]] = []
    region, size, ateco = profile.get("region"), size_code(profile), profile.get("ateco_code")
    if meta.get("official_state") == "CHIUSO":
        out.append({"id": "closed", "label": "Apertura", "detail": "La pagina ufficiale lo indica come chiuso."})
    if meta.get("inv_v") and meta.get("not_a_grant"):
        out.append({"id": "applicant", "label": "Chi può presentare domanda", "detail": "La pagina ufficiale non lo presenta come un incentivo per un'impresa come la tua."})
    regions = meta.get("regions") or []
    if regions and region and region.lower() not in [x.lower() for x in regions]:
        out.append({"id": "territory", "label": "Territorio", "detail": f"La scheda ufficiale lo riserva a {', '.join(regions[:3])}; la tua sede è in {region}."})
    kinds = [str(x).lower() for x in (meta.get("applicant_type") or [])]
    if profile.get("company_status") == "DA_COSTITUIRE":
        kinds = []                                            # per chi deve ancora aprire decide new_company_fit
    if kinds and not [k for k in kinds if "impresa" in k and "da costituire" not in k]:
        out.append({"id": "applicant", "label": "Chi può presentare domanda", "detail": f"La scheda ufficiale lo riserva a: {', '.join(meta['applicant_type'][:3])}. Non a un'impresa già costituita."})
    if catalog_meta._size_ok(meta.get("sizes") or [], size) is False:
        out.append({"id": "size", "label": "Dimensione", "detail": f"La scheda ammette solo: {', '.join(meta['sizes'][:3])}."})
    codes = meta.get("ateco_codes") or []
    if codes and ateco and ateco_allowed(ateco, codes) is False:
        out.append({"id": "ateco", "label": "Settore (ATECO)", "detail": f"La scheda ammette solo i codici {', '.join(codes[:6])}; il tuo è {ateco}."})
    listed = [s for s in (meta.get("sectors") or [])]
    d = _digits(ateco)
    if listed and 0 < len(listed) <= 10 and d[:2].isdigit():
        word = catalog_meta.SECTOR_OF_DIVISION.get(int(d[:2]))
        if word and catalog_meta.sector_fit(ateco, listed) is False:
            out.append({"id": "sector", "label": "Settore", "detail": f"La scheda indica i settori: {', '.join(listed[:4])}. La tua attività è «{word}»."})
    return out


# --- enti locali: un bando di un Comune, di un GAL, di un'Unione dei comuni o di una Camera di commercio vale solo per le imprese di quel territorio.
# Se il nome non si colloca (il Comune non è un capoluogo noto) e la scheda ufficiale non dice la regione, il bando NON si propone: prima serviva una prova
# contraria per escluderlo, ora serve una prova positiva per mostrarlo (un Comune della Basilicata non deve comparire a un'impresa abruzzese).
_LOCAL_ENTITY = re.compile(r"(?<![a-z])(comune|unione dei comuni|unione montana|comunita montana|municipio|gruppo di azione locale|gal|camera di commercio|cciaa)(?![a-z])\s*(?:di |del |della |dei |delle )?([a-z' ]{0,60})")
_PLACE_STOP = {"bando", "bandi", "avviso", "avvisi", "contributi", "contributo", "per", "a", "al", "sostegno", "misure", "misura", "incentivi", "incentivo", "erogazione", "concessione", "e", "ed",
               "il", "la", "le", "lo", "in", "agevolazioni", "fondo", "progetto", "anno", "occupazione", "territorio", "imprese", "attivita", "commerciali", "economiche", "nuove",
               "voucher", "sovvenzioni", "finanziamenti", "economico", "sviluppo", "rilancio", "interventi", "intervento", "programma"}


def local_entity(name: str, issuer: str) -> Optional[str]:
    """«Comune di Corleto Perticara», «GAL Sulcis»…: l'ente locale nominato dal bando (in parole semplici), oppure None."""
    m = _LOCAL_ENTITY.search(_fold(f"{name} {issuer}"))
    if not m:
        return None
    words = []
    for w in m.group(2).split():
        if w in _PLACE_STOP or w.isdigit():
            break
        words.append(w)
    kind = {"cciaa": "Camera di commercio", "gal": "GAL"}.get(m.group(1), m.group(1).capitalize())
    return (kind + (" di " if kind in ("Comune", "Municipio", "Camera di commercio") else " ") + " ".join(words).title()).strip() if words else kind


def locality_fails(name: str, issuer: str, meta: Optional[Dict[str, Any]], profile: Dict[str, Any]) -> List[Dict[str, str]]:
    """Un bando di un ente locale si propone solo se il suo territorio è la regione dell'impresa: dal nome (capoluoghi e province) o dalla scheda ufficiale."""
    if regions_in(f"{name} {issuer}"):
        return []                                                     # il territorio si legge dal nome: decide il controllo «Territorio»
    entity = local_entity(name, issuer)
    if not entity:
        return []
    listed = [str(x).lower() for x in ((meta or {}).get("regions") or [])]
    region = profile.get("region")
    if 0 < len(listed) < 15:                                          # un bando comunale che le spunta tutte non dice dov'è il comune
        return []                                                     # la scheda ufficiale dice la regione: decide meta_fails (esclude se non è la tua)
    where = f" ({region})" if region else ""
    return [{"id": "territory", "label": "Territorio",
             "detail": f"È un bando di un ente locale ({entity}) e non risulta nella tua regione{where}: vale solo per le imprese di quel territorio, per questo non lo propongo."}]


def in_region(name: str, issuer: str, meta: Optional[Dict[str, Any]], region: Optional[str]) -> bool:
    """Prova POSITIVA che il bando riguarda la regione dell'impresa: la regione (o una sua provincia o capoluogo) nel nome o nell'ente, oppure nella scheda ufficiale."""
    if not region:
        return False
    if region in regions_in(f"{name} {issuer}"):
        return True
    return region.lower() in [str(x).lower() for x in ((meta or {}).get("regions") or [])]


def text_fails(name: str, issuer: str, applicants: str, profile: Dict[str, Any], meta: Optional[Dict[str, Any]] = None) -> List[Dict[str, str]]:
    """Esclusioni dai testi del bando: territorio (anche da provincia o da un ente locale), settore nominato, soggetti ammessi."""
    out: List[Dict[str, str]] = []
    region, ateco = profile.get("region"), profile.get("ateco_code")
    named = regions_in(f"{name} {issuer}")
    if named and region and region not in named:
        out.append({"id": "territory", "label": "Territorio", "detail": f"Bando di {' / '.join(sorted(named))}; la tua sede è in {region}."})
    gap = province_gap(f"{name} {issuer}", profile)
    if gap and gap[0] == "FAIL":
        out.append({"id": "territory", "label": "Territorio", "detail": gap[1]})
    out += locality_fails(name, issuer, meta, profile)
    bad = sector_fails(f"{name} {issuer} {applicants}", ateco)
    if bad:
        out.append({"id": "sector", "label": "Settore", "detail": f"Il bando è rivolto a: {', '.join(bad)}. Il tuo codice ATECO {ateco} non rientra."})
    who = applicant_fails(f"{name} {applicants}")
    if who:
        out.append({"id": "applicant", "label": "Chi può presentare domanda", "detail": f"Il bando è riservato a «{who}»: non a un'impresa come la tua."})
    return out


# --- impresa giovane: «costituite da non più di 60 mesi», «compagine a prevalenza giovanile o femminile» (ON Tasso Zero, Smart&Start, autoimpiego…)
_AGE_LIMIT = re.compile(r"(?:costituit[ea]|iscritt[ea] al registro delle imprese|attiv[ea])\s+da\s+(?:non\s+pi[uù]\s+di|meno\s+di|al\s+massimo|massimo|non\s+oltre)\s+(\d{1,3})\s+(mesi|anni)", re.I)
_AGE_LIMIT_2 = re.compile(r"entro\s+(?:i\s+)?(\d{1,3})\s+(mesi|anni)\s+dalla\s+(?:data\s+di\s+)?costituzione", re.I)
_NEW_COMPANY_NAME = re.compile(r"(?<![a-z])(nuove imprese|nuova impresa|neo-?impres\w*|imprese neocostituite|neocostituit\w*|autoimpiego|autoimprenditorialit\w*)(?![a-z])")
# chi non ha ancora costituito l'impresa: serve una frase che lo ammetta. «ATS da costituire» parla di un raggruppamento, non di una nuova impresa.
_OPENING = re.compile(r"(?:impres\w+|societa|persone fisiche)[^.;]{0,60}?(?:da costituire|costituend\w+|non ancora costituit\w+)|persone fisiche che costituiscono|(?:costituend\w+) (?:impres\w+|societa)"
                      r"|(?:intend\w+|vogli\w+|vuole|impegn\w+ a)\s+(?:a\s+)?(?:costituire|avviare|aprire)\s+(?:un[ao']?\s*)?(?:nuov\w+\s+)?(?:impres\w+|societa|start-?up|attivita (?:imprenditorial|di lavoro autonomo|d'impresa)\w*)"
                      r"|avvi(?:o|are)\s+(?:di\s+)?(?:un'\s*)?(?:nuov\w+\s+)?iniziativ\w+ (?:economic|imprenditorial)\w*|aspirant\w+ imprenditor\w+|futur\w+ imprenditor\w+|autoimpiego|autoimprenditorialit\w*")
_OPENING_NOT = re.compile(r"raggruppament|\bati\b|\bats\b|\brti\b|consorz|partenariat|rete di imprese|\bnon (?:sono|possono|e) |esclus")
_NEWISH = re.compile(r"nuov[ae] (?:micro ?)?impres|neo-?\s?impres|neo-?\s?costituit|creazione d.{0,5}impres|avvio d.{0,12}(?:impres|attivit)|start-?\s?up|microcredito|nuova imprenditorialit")


def new_company_fit(head: str, body: List[str], kinds: Optional[List[str]] = None) -> Optional[str]:
    """La misura accetta chi deve ancora aprire? «SI» se è scritto in una frase, «CASELLA» se la scheda spunta solo «Impresa da costituire», «FORSE» se il nome parla di nuove imprese,
    None se nessun testo lo dice. La casella da sola non prova niente: il Fondo Salvaguardia, per imprese in crisi con oltre 250 dipendenti, le aveva spuntate tutte."""
    for sent in re.split(r"(?<=[.;])\s+|\n", _fold(". ".join([head, *[b for b in body if b]]))):
        if _OPENING.search(sent) and not _OPENING_NOT.search(sent):
            return "SI"
    if any("da costituire" in str(k).lower() for k in kinds or []):
        return "CASELLA"
    return "FORSE" if _NEWISH.search(_fold(head)) else None


_SAID_LIMIT = re.compile(r"innovativ", re.I)
YOUNG_YEARS = 5                 # «nuove imprese» senza un limite scritto: in Italia il limite più largo è 60 mesi


def audience(name: str, texts: List[str], kinds: Optional[List[str]] = None) -> str:
    """Per chi è la misura, in parole semplici: chi deve aprire, imprese nate da poco, start-up innovative o imprese già aperte."""
    head, body = _fold(name), " ".join(t for t in texts if t)
    flat = head.replace("-", "").replace(" ", "")
    opening = new_company_fit(name, texts, kinds) == "SI"
    if "startup" in flat and (_SAID_LIMIT.search(name) or _SAID_LIMIT.search(body)):
        return "Start-up innovative, anche da costituire" if opening else "Start-up innovative"
    limit = None if _ALSO_OLD.search(body) else _AGE_LIMIT.search(body) or _AGE_LIMIT_2.search(body)
    young = bool(limit) or bool(_NEW_COMPANY_NAME.search(head)) or "startup" in flat
    if opening:
        return "Chi deve aprire o ha aperto da poco" if young else "Anche chi deve ancora aprire"
    if young:
        return f"Imprese nate da non più di {limit.group(1)} {limit.group(2).lower()}" if limit else "Imprese nate da poco"
    return "Imprese già aperte"


_TEAM = re.compile(r"(compagine|soci|composte|costituite|partecipat\w*|titolar\w*)[^.;]{0,160}?(prevalen\w*|maggioranza|oltre la met[aà]|totalmente|interamente)", re.I)
_TEAM_BONUS = re.compile(r"premial|punteggi|priorit|maggiorazion|\briserva\b|quota riservata|incremento", re.I)
_TEAM_RULE = re.compile(r"compagine|compost[ae]|riservat|esclusivamente|soltanto|devono essere|deve essere", re.I)
_TEAM_ALSO = re.compile(r"\b(comprese|incluse|inclusi|compresi)\b", re.I)


_ALSO_OLD = re.compile(r"costituite da (?:oltre|pi[uù] di) \d+ (?:anni|mesi)", re.I)         # «Imprese costituite da oltre 5 anni» accanto a «da non oltre 5 anni»: valgono tutte


_WOMEN_NAME, _YOUNG_NAME = re.compile(r"femminil|\bdonne\b|\bdonna\b|imprenditric"), re.compile(r"giovan|\bunder ?(?:30|35|36|40)\b")
_HIRING_NAME = re.compile(r"assun|occupazion|tirocin|formazion|lavorator|scuol|studen")          # qui giovani e donne sono le persone da assumere, non i soci


def _team_in_name(name: str, profile: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """«Imprenditoria femminile», «Giovani imprenditori»: la compagine è già nel nome della misura."""
    low = _fold(name)
    women, young = bool(_WOMEN_NAME.search(low)), bool(_YOUNG_NAME.search(low))
    if not (women or young) or _HIRING_NAME.search(low):
        return None
    answers = [(profile.get("women_majority"), "women_majority")] if women else []
    if young:
        age = profile.get("founders_age")
        answers.append((None if age is None else age == "U35" or (age == "U40" and "40" in low), "founders_age"))
    who = " o ".join(w for w, on in (("donne", women), ("giovani", young)) if on)
    if any(v is True for v, _k in answers):
        return {"id": "team", "label": "Soci", "decisive": True, "result": "OK", "detail": f"È una misura per {who}: la compagine corrisponde."}
    if all(v is False for v, _k in answers):
        return {"id": "team", "label": "Soci", "decisive": True, "result": "FAIL", "detail": f"È una misura per imprese di {who}: la compagine indicata è diversa."}
    return {"id": "team", "label": "Soci", "decisive": True, "result": "UNKNOWN", "missing": next(k for v, k in answers if v is None), "detail": f"È una misura per imprese di {who}: indica chi sono i soci."}


def _self_employment_checks(profile: Dict[str, Any], today) -> List[Dict[str, Any]]:
    """Resto al Sud 2.0 e Autoimpiego Centro-Nord (pagine e FAQ di Invitalia, 8/12/2026): 18-35 anni, senza lavoro, niente agricoltura e pesca, attività avviata
    nel mese della domanda o in quello prima e non ancora operativa."""
    age, jobless, founded = profile.get("founders_age"), profile.get("founders_unemployed"), profile.get("founded_year")
    out = [{"id": "team", "label": "Soci", "decisive": True, "result": "UNKNOWN" if age is None else "OK" if age == "U35" else "FAIL", **({"missing": "founders_age"} if age is None else {}),
            "detail": "La misura è per chi ha tra 18 e 35 anni non compiuti ed è senza lavoro o con redditi molto bassi."}]
    if not jobless:
        out.append({"id": "work", "label": "Lavoro", "decisive": True, "result": "UNKNOWN", **({"missing": "founders_unemployed"} if jobless is None else {}),
                    "detail": "Chi guida l'impresa dev'essere senza lavoro, oppure con un reddito da lavoro molto basso."})
    if _digits(profile.get("ateco_code"))[:2] in ("01", "02", "03"):
        out.append({"id": "sector", "label": "Settore", "decisive": True, "result": "FAIL", "detail": "Sono esclusi agricoltura, pesca e acquacoltura."})
    rule = "La domanda si fa nel mese in cui apri la partita IVA o l'impresa, o in quello dopo, prima di iniziare a lavorare."
    if profile.get("company_status") != "DA_COSTITUIRE":
        first = today.year - 1 if today.month == 1 else today.year
        late = bool(founded) and int(founded) < first
        out.append({"id": "company_age", "label": "Età dell'impresa", "decisive": True, "result": "FAIL" if late else "UNKNOWN", **({} if founded else {"missing": "founded_year"}),
                    "detail": rule + (f" La tua è del {founded}." if late else "")})
    else:
        out.append({"id": "company_age", "label": "Quando fare domanda", "decisive": False, "result": "UNKNOWN", "detail": rule})
    return out


def founding_checks(texts: List[str], profile: Dict[str, Any], today=None) -> List[Dict[str, Any]]:
    """Requisiti sull'impresa stessa, letti nel testo: da quanto è costituita e chi sono i soci. Ogni controllo dice la frase da cui viene.

    FAIL solo se il dato del profilo smentisce il requisito scritto (un'impresa del 2010 e un bando «costituite da non più di 60 mesi»).
    Se il dato manca, il controllo è da chiarire (e il bando resta «da verificare», mai sommato). Se il testo non lo dice, non si inventa un limite."""
    from datetime import date as _date
    today = today or _date.today()
    out: List[Dict[str, Any]] = []
    status = profile.get("company_status") or "COSTITUITA"
    if texts and _UNDER_35.search(_fold(texts[0])):
        return _self_employment_checks(profile, today)
    joined = " ".join(t for t in texts if t)
    m = None if _ALSO_OLD.search(joined) else _AGE_LIMIT.search(joined) or _AGE_LIMIT_2.search(joined)
    founded = profile.get("founded_year")
    if m and status != "DA_COSTITUIRE":
        n, unit = int(m.group(1)), m.group(2).lower()
        limit_m = n * 12 if unit.startswith("ann") else n
        said = f"«{_sentence_around(joined, m.start())}»"
        if not founded:
            out.append({"id": "company_age", "label": "Età dell'impresa", "decisive": True, "result": "UNKNOWN", "missing": "founded_year",
                        "detail": f"Il bando è per imprese costituite da non più di {n} {unit}: indica l'anno di costituzione nel profilo. {said}"})
        else:
            youngest = (today.year - int(founded) - 1) * 12 + today.month        # costituita il 31 dicembre di quell'anno: l'età più bassa possibile
            oldest = (today.year - int(founded)) * 12 + today.month              # costituita il 1° gennaio
            if youngest > limit_m:
                out.append({"id": "company_age", "label": "Età dell'impresa", "decisive": True, "result": "FAIL",
                            "detail": f"Il bando è per imprese costituite da non più di {n} {unit}; la tua è del {founded}. {said}"})
            elif oldest <= limit_m:
                out.append({"id": "company_age", "label": "Età dell'impresa", "decisive": True, "result": "OK", "detail": f"Costituita nel {founded}: entro i {n} {unit} richiesti."})
            else:
                out.append({"id": "company_age", "label": "Età dell'impresa", "decisive": True, "result": "UNKNOWN",
                            "detail": f"Il bando chiede al massimo {n} {unit} dalla costituzione e la tua impresa è del {founded}: conta la data esatta di costituzione."})
    elif not m and status != "DA_COSTITUIRE" and _NEW_COMPANY_NAME.search(_fold(" ".join(texts[:2]))):
        old = f" La tua è del {founded}." if founded else ""
        if founded and today.year - int(founded) > YOUNG_YEARS:
            out.append({"id": "company_age", "label": "Età dell'impresa", "decisive": True, "result": "FAIL", "detail": f"È una misura per nuove imprese.{old}"})
            return out
        out.append({"id": "company_age", "label": "Età dell'impresa", "decisive": True, "result": "UNKNOWN", **({} if founded else {"missing": "founded_year"}),
                    "detail": f"Il bando è per nuove imprese ma il testo letto non dice entro quanti anni dalla costituzione.{old} Va letto nel bando prima di contarlo."})
    for sent in re.split(r"(?<=[.;])\s+", joined):
        if not _TEAM.search(sent) or _TEAM_BONUS.search(sent) or not _TEAM_RULE.search(sent) or _TEAM_ALSO.search(sent):
            continue                                        # «comprese le imprese femminili» o un punteggio in più non sono un requisito
        low = sent.lower()
        young = bool(re.search(r"giovan|under\s*35|35 anni|36 anni", low))
        women = bool(re.search(r"donne|femminil", low))
        if not (young or women):
            continue
        age, fem = profile.get("founders_age"), profile.get("women_majority")
        ok_young = None if age is None else age == "U35"
        ok_women = None if fem is None else bool(fem)
        need = [x for x, on in ((ok_young, young), (ok_women, women)) if on]
        said = f"«{sent.strip()[:220]}»"
        who = " o ".join(w for w, on in (("giovani", young), ("donne", women)) if on)
        if any(x is True for x in need):
            out.append({"id": "team", "label": "Soci", "decisive": True, "result": "OK", "detail": f"La compagine richiesta ({who}) corrisponde al profilo."})
        elif all(x is False for x in need):
            out.append({"id": "team", "label": "Soci", "decisive": True, "result": "FAIL", "detail": f"Il bando chiede una compagine in prevalenza di {who}: il profilo dice di no. {said}"})
        else:
            missing = [k for k, on, v in (("founders_age", young, ok_young), ("women_majority", women, ok_women)) if on and v is None]
            out.append({"id": "team", "label": "Soci", "decisive": True, "result": "UNKNOWN", "missing": missing[0] if missing else None,
                        "detail": f"Il bando chiede una compagine in prevalenza di {who}: indicalo nel profilo. {said}"})
        break
    if texts and not any(c["id"] == "team" for c in out):
        named = _team_in_name(texts[0], profile)
        if named:
            out.append(named)
    return out


def _sentence_around(text: str, pos: int) -> str:
    start = max(text.rfind(".", 0, pos), text.rfind(";", 0, pos)) + 1
    end_candidates = [i for i in (text.find(".", pos), text.find(";", pos)) if i != -1]
    end = min(end_candidates) if end_candidates else len(text)
    return text[start:end].strip()[:220]


# --- segnali degli studi: il giudizio sbaglia? Si registra, un manager decide se aggiungere una parola al dizionario
def record_signal(owner: str, bando_id: str, signal: str, engine_fit: Optional[str], profile: Dict[str, Any]) -> Dict[str, Any]:
    """«Non è per questa azienda» o «invece è per lei», in forma anonima (l'utente è un codice, l'azienda solo ATECO a due cifre e regione). Una volta per utente e bando."""
    import hashlib
    from app.core import events
    from app.core.db import connect
    if signal not in ("NOT_FOR_ME", "FOR_ME"):
        raise ValueError("Segnale non valido")
    who = hashlib.sha256(f"quanto-signal|{owner.split('#')[0]}".encode()).hexdigest()[:12]
    division = _digits(profile.get("ateco_code"))[:2] or None
    with connect() as conn:
        if conn.execute("SELECT 1 FROM bandi WHERE bando_id=?", (bando_id,)).fetchone() is None:
            raise KeyError(bando_id)
        conn.execute("INSERT INTO relevance_signals (bando_id, owner_hash, signal, engine_fit, ateco_division, region, created_at) VALUES (?,?,?,?,?,?,?) "
                     "ON CONFLICT (bando_id, owner_hash, signal) DO UPDATE SET engine_fit=excluded.engine_fit, ateco_division=excluded.ateco_division, region=excluded.region, created_at=excluded.created_at",
                     (bando_id, who, signal, engine_fit, division, profile.get("region"), events.now_iso()))
    events.record("relevance.signal", f"Segnale di pertinenza {signal} su {bando_id}", actor="studio", bando_id=bando_id)
    return {"ok": True}


def withdraw_signal(owner: str, bando_id: str) -> Dict[str, Any]:
    """Annulla la segnalazione di questo utente su questo bando (qualunque fosse): il conteggio anonimo torna come prima."""
    import hashlib
    from app.core import events
    from app.core.db import connect
    who = hashlib.sha256(f"quanto-signal|{owner.split('#')[0]}".encode()).hexdigest()[:12]
    with connect() as conn:
        n = conn.execute("DELETE FROM relevance_signals WHERE bando_id=? AND owner_hash=?", (bando_id, who)).rowcount
    if n:
        events.record("relevance.signal", f"Segnalazione di pertinenza annullata su {bando_id}", actor="studio", bando_id=bando_id)
    return {"ok": True, "removed": int(n or 0)}


def signal_summary(min_studios: int = 1) -> List[Dict[str, Any]]:
    """Per il Quartier Generale: i bandi su cui gli studi non sono d'accordo con il giudizio, con quanti studi e per quali settori."""
    from app.core.db import connect
    with connect() as conn:
        rows = conn.execute("SELECT s.bando_id, b.name, s.signal, COUNT(*) AS studios, MAX(s.engine_fit) AS engine_fit FROM relevance_signals s LEFT JOIN bandi b ON b.bando_id=s.bando_id "
                            "GROUP BY s.bando_id, b.name, s.signal HAVING COUNT(*) >= ? ORDER BY COUNT(*) DESC, s.bando_id LIMIT 100", (min_studios,)).fetchall()
    return [{"bando_id": r["bando_id"], "name": r["name"], "signal": r["signal"], "studios": int(r["studios"]), "engine_fit": r["engine_fit"]} for r in rows]
