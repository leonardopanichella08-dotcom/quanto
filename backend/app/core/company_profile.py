"""Profilo aziendale: i dati dell'impresa e i suoi bilanci per esercizio, ricavati dai documenti caricati o inseriti a mano.

Tre regole, uguali per ogni dato:
- **di dove viene**: ogni valore ricorda se è letto da un documento (con quale) o inserito dall'utente. Un valore inserito a mano non viene mai
  sovrascritto da una nuova lettura dei documenti;
- **solo ciò che è sicuro**: dai documenti entrano nel profilo i campi letti con sicurezza o confermati da una persona; le righe ancora in verifica
  non entrano, e il totale dell'anno viene segnalato come parziale finché non si verificano;
- **niente valori inventati**: un dato mancante resta mancante e finisce nell'elenco «da completare». La stima dell'anno dopo parte dai dati veri; la
  variazione di ogni voce è quella del modello dell'utente (cliente, CFO, studio), altrimenti quella che risulta dai suoi due ultimi bilanci, e per ognuna
  si dice da dove viene e perché, con i numeri dei documenti.
"""
from __future__ import annotations

import json
import unicodedata
import re
from datetime import date
from typing import Any, Dict, List, Optional, Tuple

from app.core import events, expense_types, numeri
from app.core.db import connect
from app.core.fonte_c import service as fonte_c

CATEGORIES = ("PERSONNEL", "CAPITAL_ASSETS", "CONSULTING", "OVERHEAD", "TRAINING")
CATEGORY_LABEL = {"PERSONNEL": "Personale", "CAPITAL_ASSETS": "Beni strumentali", "CONSULTING": "Consulenze", "OVERHEAD": "Spese generali", "TRAINING": "Formazione"}
FIN_KEY = {"PERSONNEL": "personnel_eur", "CAPITAL_ASSETS": "capital_assets_eur", "CONSULTING": "consulting_eur", "OVERHEAD": "overhead_eur", "TRAINING": "training_eur"}

REGIONS = ["Abruzzo", "Basilicata", "Calabria", "Campania", "Emilia-Romagna", "Friuli Venezia Giulia", "Lazio", "Liguria", "Lombardia", "Marche", "Molise",
           "Piemonte", "Puglia", "Sardegna", "Sicilia", "Toscana", "Trentino-Alto Adige", "Umbria", "Valle d'Aosta", "Veneto"]
_PROVINCES = {
    "Abruzzo": "AQ CH PE TE", "Basilicata": "MT PZ", "Calabria": "CZ CS KR RC VV", "Campania": "AV BN CE NA SA", "Emilia-Romagna": "BO FE FC MO PR PC RA RE RN",
    "Friuli Venezia Giulia": "GO PN TS UD", "Lazio": "FR LT RI RM VT", "Liguria": "GE IM SP SV", "Lombardia": "BG BS CO CR LC LO MN MI MB PV SO VA",
    "Marche": "AN AP FM MC PU", "Molise": "CB IS", "Piemonte": "AL AT BI CN NO TO VB VC", "Puglia": "BA BT BR FG LE TA", "Sardegna": "CA NU OR SS SU CI OG OT VS",
    "Sicilia": "AG CL CT EN ME PA RG SR TP", "Toscana": "AR FI GR LI LU MS PI PT PO SI", "Trentino-Alto Adige": "BZ TN", "Umbria": "PG TR",
    "Valle d'Aosta": "AO", "Veneto": "BL PD RO TV VE VR VI",
}
PROVINCE_REGION = {sigla: region for region, siglas in _PROVINCES.items() for sigla in siglas.split()}

# (etichetta, tipo, serve per la completezza?)
PROFILE_FIELDS: Dict[str, Tuple[str, str, bool]] = {
    "legal_name": ("Ragione sociale", "text", True),
    "vat_number": ("Partita IVA", "vat", True),
    "legal_form": ("Forma giuridica", "text", True),
    "company_type": ("Che tipo di impresa è", "company_type", True),
    "company_status": ("Impresa già costituita o da costituire", "company_status", False),
    "ateco_code": ("Codice ATECO", "ateco", True),
    "region": ("Regione della sede", "region", True),
    "province": ("Provincia della sede", "province", False),
    "founded_year": ("Anno di costituzione", "year", False),
    "employees": ("Numero di dipendenti", "count", True),
    "is_innovative_startup": ("Start-up innovativa iscritta al registro", "bool", True),
    "ateco_secondary": ("Codici ATECO secondari", "text", False),
    "founders_age": ("Età della maggioranza dei soci (o del titolare)", "founders_age", False),
    "women_majority": ("L'impresa è a prevalenza femminile (soci o titolare)", "bool", False),
    "founders_unemployed": ("Un socio o promotore è disoccupato o inoccupato", "bool", False),
    "exports_10pct": ("Almeno il 10% del fatturato viene dall'estero o da clienti che esportano", "bool", False),
    "durc_regular": ("L'impresa è regolare con DURC, contributi e imposte", "bool", False),
    # 23/12: le sei domande che decidono se un bando si può chiedere. Si fanno solo quando almeno una misura ancora in gara dipende dalla risposta
    "town": ("Comune della sede operativa", "text", False),
    "project_value_eur": ("Valore previsto del progetto", "money", False),
    "de_minimis_received_eur": ("Aiuti de minimis degli ultimi tre anni, anche delle società collegate", "money", False),
    "with_partners": ("Il progetto si fa con altre imprese o università", "bool", False),
    "ip_assets": ("Brevetti, marchi e certificazioni", "ip_assets", False),
    "hire_types": ("Chi vuole assumere", "hire_types", False),
}
CHOICES: Dict[str, Dict[str, str]] = {
    "ip_assets": {"BREVETTO": "Brevetto, depositato o concesso", "MARCHIO": "Marchio registrato", "BIO": "Certificazione biologica", "DOP_IGP": "DOP o IGP", "NESSUNO": "Nessuno di questi"},
    "hire_types": {"U35": "Giovani sotto i 35 anni", "DONNE": "Donne", "OVER50": "Persone con più di 50 anni", "DISABILI": "Persone con disabilità o svantaggiate", "ALTRI": "Altre persone", "NESSUNO": "Nessuna assunzione"},
}
QUESTION_KEYS = ("town", "project_value_eur", "de_minimis_received_eur", "with_partners", "ip_assets", "hire_types")

# I tre tipi di impresa cambiano quali dati servono: le società di capitali hanno il bilancio; le società di persone e le ditte individuali hanno la dichiarazione dei redditi.
COMPANY_TYPES = {"CAPITALI": "Società di capitali (SRL, SRLS, SPA…)", "PERSONE": "Società di persone (SNC, SAS, società semplice)", "DITTA": "Ditta individuale o libero professionista"}
COMPANY_STATUS = {"COSTITUITA": "Già costituita (iscritta al Registro delle imprese)", "DA_COSTITUIRE": "Nuova impresa o da costituire"}
TAX_FIN_REQUIRED = ["revenue_eur", "personnel_eur"]          # con la dichiarazione dei redditi bastano ricavi e costo del personale: il resto è facoltativo
TAX_LABELS = {"revenue_eur": "Ricavi o compensi dichiarati", "personnel_eur": "Spese per lavoro dipendente e collaboratori", "capital_assets_eur": "Acquisti di beni strumentali e ammortamenti",
              "consulting_eur": "Spese per servizi e consulenze", "overhead_eur": "Altre spese (affitti, utenze, generali)", "training_eur": "Formazione",
              "net_result_eur": "Reddito (o perdita) dichiarato", "total_costs_eur": "Totale spese deducibili", "employees_avg": "Numero medio di dipendenti"}
QUICK_SET = ["company_type", "region", "province", "ateco_code", "employees", "company_status", "founded_year", "founders_age", "women_majority", "founders_unemployed", "exports_10pct", "durc_regular", "is_innovative_startup", "town", "project_value_eur", "de_minimis_received_eur", "with_partners", "ip_assets", "hire_types"]
FOUNDERS_AGES = {"U35": "Meno di 35 anni", "U40": "Da 35 a 39 anni", "OVER40": "40 anni o più"}      # una sola domanda: «meno di 35» implica «meno di 40», non si chiede due volte

# Parole diverse per chi non ha il bilancio: nelle frasi che l'app scrive, «bilancio» diventa «dichiarazione dei redditi» (società di persone e ditte individuali).
_PERSONS_WORDS = [("Ricavata dai tuoi bilanci", "Ricavata dalle tue dichiarazioni dei redditi"), ("dai due ultimi bilanci", "dalle due ultime dichiarazioni dei redditi"), ("dai suoi due ultimi bilanci", "dalle sue due ultime dichiarazioni dei redditi"),
                  ("Mancano i dati di bilancio: carica un bilancio nel profilo o inserisci i costi dell'ultimo esercizio", "Mancano i dati della dichiarazione dei redditi: inserisci ricavi e spese di personale dell'ultimo periodo d'imposta"),
                  ("Manca il bilancio di un esercizio precedente al", "Manca la dichiarazione dei redditi di un anno precedente al"), ("L'ultimo bilancio disponibile è del", "L'ultima dichiarazione disponibile è del"),
                  ("tra i due esercizi", "tra i due anni"), ("dall'ultimo bilancio", "dall'ultima dichiarazione"), ("dal bilancio", "dalla dichiarazione dei redditi"), ("dai bilanci", "dalle dichiarazioni dei redditi"),
                  ("Nel bilancio", "Nella dichiarazione dei redditi"), ("nel bilancio", "nella dichiarazione dei redditi"), ("Bilancio ", "Dichiarazione "), ("del bilancio", "della dichiarazione dei redditi"),
                  ("ultimo bilancio", "ultima dichiarazione dei redditi"), ("il bilancio", "la dichiarazione dei redditi"), ("un bilancio", "una dichiarazione dei redditi"), ("i bilanci", "le dichiarazioni dei redditi"),
                  ("bilanci", "dichiarazioni dei redditi"), ("bilancio", "dichiarazione dei redditi")]


def company_type_of(owner: str) -> Optional[str]:
    """Il tipo di impresa dell'azienda (scelto o dedotto dalla forma giuridica), senza ricalcolare tutto il profilo."""
    data, _src = _load_profile(owner)
    return data.get("company_type") or infer_company_type(data.get("legal_form"))


def say(owner: str, text: str) -> str:
    """La frase come la deve leggere questa impresa: per società di persone e ditte «bilancio» diventa «dichiarazione dei redditi»."""
    if not isinstance(text, str) or "ilanci" not in text and "ilancio" not in text:
        return text
    if company_type_of(owner) not in ("PERSONE", "DITTA"):
        return text
    for old, new in _PERSONS_WORDS:
        text = text.replace(old, new)
    return text


def localize(owner: str, obj: Any, keys=("explanation", "revenue_explanation", "people_message", "assets_message", "why", "cautions", "to_quantify", "checks", "text", "problems", "document_label", "growth_origin_label", "warnings", "notes", "detail", "message", "note", "reason", "basis", "summary", "missing", "assumption", "label_origin", "label")) -> Any:
    """Applica ``say`` ai soli testi che l'app scrive (non ai nomi dei file né ai dati dell'utente)."""
    if company_type_of(owner) not in ("PERSONE", "DITTA"):
        return obj

    def walk(o: Any, under: bool = False) -> Any:
        if isinstance(o, dict):
            return {k: walk(v, under or k in keys) for k, v in o.items()}
        if isinstance(o, list):
            return [walk(v, under) for v in o]
        return say(owner, o) if under and isinstance(o, str) else o
    return walk(obj)


def infer_company_type(legal_form: Optional[str]) -> Optional[str]:
    """Dal testo della forma giuridica (visura): società di capitali, società di persone o ditta/professionista. None se non si riconosce: si chiede."""
    t = re.sub(r"[^A-Z]", "", unicodedata.normalize("NFKD", str(legal_form or "")).encode("ascii", "ignore").decode().upper())                  # solo lettere: «S.R.L.», «S.r.l.» e «SRL» sono la stessa cosa; apostrofi e punti non contano
    if not t:
        return None
    if any(x in t for x in ("RESPONSABILITALIMITATA", "SRLS", "SRL", "SAPA", "PERAZIONI", "SPA", "CONSORTILE", "COOPERATIVA")):
        return "CAPITALI"
    if t == "SS" or any(x in t for x in ("NOMECOLLETTIVO", "SNC", "ACCOMANDITASEMPLICE", "SAS", "SOCIETASEMPLICE", "STUDIOASSOCIATO", "ASSOCIAZIONEPROFESSIONALE")):
        return "PERSONE"
    if any(x in t for x in ("INDIVIDUALE", "DITTA", "LIBEROPROFESSION", "PROFESSIONISTA", "ARTIGIAN", "COLTIVATOREDIRETTO", "LAVORATOREAUTONOMO")):
        return "DITTA"
    return None


def required_for(company_type: Optional[str]) -> Dict[str, Any]:
    """Quali dati servono davvero, secondo il tipo di impresa: meno dati dove il documento di partenza è più povero."""
    persons = company_type in ("PERSONE", "DITTA")
    return {"skip_profile": {"is_innovative_startup", "legal_form", "exports_10pct"} if persons else set(), "fin_required": TAX_FIN_REQUIRED if persons else FIN_REQUIRED,
            "document": "DICHIARAZIONE_REDDITI" if persons else "BILANCIO", "document_label": "dichiarazione dei redditi" if persons else "bilancio", "period_label": "periodo d'imposta" if persons else "esercizio"}
FIN_FIELDS: Dict[str, Tuple[str, str]] = {
    "revenue_eur": ("Ricavi delle vendite e delle prestazioni", "money"),
    "net_result_eur": ("Utile (perdita) dell'esercizio", "money"),
    "total_costs_eur": ("Totale costi della produzione", "money"),
    "employees_avg": ("Numero medio di dipendenti", "count"),
    "public_aid_eur": ("Contributi pubblici ricevuti nell'esercizio (anche de minimis)", "money"),
    "de_minimis_aid_eur": ("Aiuti de minimis ricevuti nell'esercizio (dalla nota integrativa)", "money"),
    **{FIN_KEY[c]: (f"Costi: {CATEGORY_LABEL[c].lower()}", "money") for c in CATEGORIES},
}
FIN_REQUIRED = ["revenue_eur", *FIN_KEY.values()]
REGISTRY_TO_PROFILE = {"company_name": "legal_name", "vat_number": "vat_number", "legal_form": "legal_form", "ateco_code": "ateco_code", "province": "province",
                       "founded_year": "founded_year", "employees": "employees"}


class ProfileError(ValueError):
    pass


# ------------------------------------------------------------------------------------------------ validazione
def _clean(kind: str, value: Any) -> Any:
    if value is None or (isinstance(value, str) and not value.strip()):
        return None
    if kind == "text":
        return str(value).strip()[:200]
    if kind == "vat":
        digits = re.sub(r"^IT", "", re.sub(r"\s", "", str(value).upper()))
        if not re.fullmatch(r"\d{11}", digits):
            raise ProfileError("La partita IVA ha 11 cifre")
        return digits
    if kind == "ateco":
        v = str(value).strip().replace(",", ".")
        if not re.fullmatch(r"\d{2}(\.\d{2}(\.\d{1,2})?)?", v):
            raise ProfileError("Il codice ATECO ha il formato 62.01 (o 62.01.00)")
        return v
    if kind == "region":
        key = lambda t: " ".join(t.replace("-", " ").lower().split())          # «Friuli-Venezia Giulia» è il nome ufficiale: vale come senza trattino
        m = [r for r in REGIONS if key(r) == key(str(value))]
        if not m:
            raise ProfileError("Regione non riconosciuta")
        return m[0]
    if kind == "province":
        v = str(value).strip().upper()
        if v not in PROVINCE_REGION:
            raise ProfileError("Sigla di provincia non riconosciuta (es. MI, RM, TO)")
        return v
    if kind == "year":
        try:
            y = int(str(value).strip())
        except ValueError:
            raise ProfileError("Anno non valido") from None
        if not 1800 <= y <= date.today().year:
            raise ProfileError("Anno non valido")
        return y
    if kind == "count":
        try:
            n = numeri.leggi(value, 1_000_000)                     # «1.200» sono milleduecento dipendenti, non uno
        except ValueError:
            raise ProfileError("Numero non valido") from None
        if n is None or n < 0:
            raise ProfileError("Numero non valido")
        return int(n)
    if kind == "company_type":
        v = str(value).strip().upper()
        if v not in COMPANY_TYPES:
            raise ProfileError("Scegli società di capitali, società di persone o ditta individuale")
        return v
    if kind == "founders_age":
        v = str(value).strip().upper()
        if v not in FOUNDERS_AGES:
            raise ProfileError("Scegli meno di 35 anni, da 35 a 39 o 40 e oltre")
        return v
    if kind == "company_status":
        v = str(value).strip().upper()
        if v not in COMPANY_STATUS:
            raise ProfileError("Scegli già costituita o da costituire")
        return v
    if kind == "bool":
        if isinstance(value, bool):
            return value
        v = str(value).strip().lower()
        if v in ("true", "si", "sì", "1", "yes"):
            return True
        if v in ("false", "no", "0"):
            return False
        raise ProfileError("Rispondi sì o no")
    if kind in CHOICES:
        picked = value if isinstance(value, (list, tuple)) else str(value).split(",")
        codes = [str(v).strip().upper() for v in picked if str(v).strip()]
        if any(v not in CHOICES[kind] for v in codes):
            raise ProfileError("Scelta non riconosciuta")
        real = [v for v in dict.fromkeys(codes) if v != "NESSUNO"]
        return real or (["NESSUNO"] if codes else None)
    if kind == "money":
        try:
            x = numeri.leggi(value)                                # «85.000» è ottantacinquemila; nan e infinito non sono importi
        except ValueError:
            raise ProfileError("Importo non valido") from None
        return None if x is None else round(x, 2)
    raise ProfileError("Tipo di dato sconosciuto")


# ------------------------------------------------------------------------------------------------ lettura e scrittura
def _load_profile(owner: str) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    with connect() as conn:
        r = conn.execute("SELECT data, sources FROM company_profiles WHERE owner=?", (owner,)).fetchone()
    return (json.loads(r["data"]), json.loads(r["sources"])) if r else ({}, {})


def _save_profile(owner: str, data: Dict[str, Any], sources: Dict[str, Any]) -> None:
    with connect() as conn:
        conn.execute("INSERT INTO company_profiles (owner, data, sources, updated_at) VALUES (?,?,?,?) ON CONFLICT (owner) DO UPDATE SET data=excluded.data, sources=excluded.sources, "
                     "updated_at=excluded.updated_at", (owner, json.dumps(data, ensure_ascii=False), json.dumps(sources, ensure_ascii=False), events.now_iso()))


def _load_financials(owner: str) -> Dict[int, Tuple[Dict[str, Any], Dict[str, Any]]]:
    with connect() as conn:
        rows = conn.execute("SELECT fiscal_year, data, sources FROM company_financials WHERE owner=? ORDER BY fiscal_year", (owner,)).fetchall()
    return {r["fiscal_year"]: (json.loads(r["data"]), json.loads(r["sources"])) for r in rows}


def _save_financials(owner: str, year: int, data: Dict[str, Any], sources: Dict[str, Any]) -> None:
    with connect() as conn:
        conn.execute("INSERT INTO company_financials (owner, fiscal_year, data, sources, updated_at) VALUES (?,?,?,?,?) ON CONFLICT (owner, fiscal_year) DO UPDATE SET "
                     "data=excluded.data, sources=excluded.sources, updated_at=excluded.updated_at",
                     (owner, year, json.dumps(data), json.dumps(sources), events.now_iso()))


def _clean_named(field: Tuple[Any, ...], raw: Any) -> Any:
    """Come ``_clean``, ma l'errore dice quale casella: chi salva venti importi insieme deve sapere quale correggere."""
    try:
        return _clean(field[1], raw)
    except ProfileError as exc:
        raise ProfileError(f"{field[0]}: {str(exc)[:1].lower()}{str(exc)[1:]}") from None if str(exc) in ("Importo non valido", "Numero non valido", "Anno non valido") else exc


def update_profile(owner: str, updates: Dict[str, Any], actor: Optional[str] = None) -> None:
    """Valori inseriti dall'utente. Vuoto = cancella il valore. La provincia, se la regione non c'è, ne ricava la regione."""
    data, sources = _load_profile(owner)
    for key, raw in updates.items():
        if key not in PROFILE_FIELDS:
            raise ProfileError(f"Campo sconosciuto: {key}")
        value = _clean_named(PROFILE_FIELDS[key], raw)
        if value is None:
            data.pop(key, None); sources.pop(key, None)
        else:
            data[key] = value; sources[key] = {"origin": "MANUAL"}
    if "province" in updates and data.get("province") and "region" not in updates and sources.get("region", {}).get("origin") != "MANUAL":
        data["region"] = PROVINCE_REGION[data["province"]]; sources["region"] = {"origin": "DERIVED", "from": "province"}
    _save_profile(owner, data, sources)
    events.record("profile.update", f"Profilo aziendale aggiornato ({', '.join(PROFILE_FIELDS[k][0] for k in sorted(updates))})", actor=actor or owner)


def update_financials(owner: str, year: int, updates: Dict[str, Any], actor: Optional[str] = None) -> None:
    if not 1990 <= year <= date.today().year + 1:
        raise ProfileError("Esercizio non valido")
    all_fin = _load_financials(owner)
    data, sources = all_fin.get(year, ({}, {}))
    for key, raw in updates.items():
        if key not in FIN_FIELDS:
            raise ProfileError(f"Campo sconosciuto: {key}")
        value = _clean_named(FIN_FIELDS[key], raw)
        if value is None:
            data.pop(key, None); sources.pop(key, None)
        else:
            data[key] = value; sources[key] = {"origin": "MANUAL"}
    _save_financials(owner, year, data, sources)
    events.record("profile.financials", f"Dati dell'esercizio {year} aggiornati ({', '.join(sorted(updates))})", actor=actor or owner)


# ------------------------------------------------------------------------------------------------ lettura dai documenti
def _usable(doc: Dict[str, Any], key: str) -> Optional[Dict[str, Any]]:
    for f in doc["fields"]:
        if f["field_key"] == key and f["status"] in fonte_c.USABLE:
            return f
    return None


def sync_from_documents(owner: str, actor: Optional[str] = None) -> Dict[str, Any]:
    """Rilegge i documenti dell'utente e aggiorna profilo e bilanci. I valori inseriti a mano restano."""
    docs = [fonte_c.get(d["id"], owner) for d in fonte_c.list_documents(owner)]
    docs = [d for d in docs if d and d["status"] != "FAILED"]
    data, sources = _load_profile(owner)
    changed = {"profile": [], "years": {}}
    live = {d["id"] for d in docs}

    def orphan(src: Dict[str, Any]) -> bool:               # valore letto da un documento che l'utente ha poi eliminato
        return src.get("origin") in ("DOCUMENT", "DERIVED") and src.get("document_id") is not None and src["document_id"] not in live

    for key in [k for k, v in sources.items() if orphan(v)]:
        data.pop(key, None); sources.pop(key, None)
        changed["profile"].append(key)
    for year, (fdata, fsrc) in _load_financials(owner).items():
        gone = [k for k, v in fsrc.items() if not k.startswith("_") and orphan(v)]
        for k in gone:
            fdata.pop(k, None); fsrc.pop(k, None)
        if fsrc.get("_partial", {}).get("document_id") not in live:
            fsrc.pop("_partial", None)
        if gone:
            if fdata:
                _save_financials(owner, year, fdata, fsrc)
            else:
                with connect() as conn:
                    conn.execute("DELETE FROM company_financials WHERE owner=? AND fiscal_year=?", (owner, year))

    def put(store: Dict[str, Any], src: Dict[str, Any], key: str, value: Any, doc_id: int, bucket: List[str]) -> None:
        if src.get(key, {}).get("origin") == "MANUAL":
            return
        if store.get(key) != value:
            bucket.append(key)
        store[key] = value; src[key] = {"origin": "DOCUMENT", "document_id": doc_id}

    for d in sorted((x for x in docs if x["doc_type"] == "COMPANY_REGISTRY"), key=lambda x: x["id"]):
        for fkey, pkey in REGISTRY_TO_PROFILE.items():
            f = _usable(d, fkey)
            if not f:
                continue
            try:
                value = _clean(PROFILE_FIELDS[pkey][1], f["value"])
            except ProfileError:
                continue                                   # un valore letto in modo non valido non entra nel profilo: resta da compilare
            if value is not None:
                put(data, sources, pkey, value, d["id"], changed["profile"])
        if data.get("province") and sources.get("region", {}).get("origin") != "MANUAL" and data["province"] in PROVINCE_REGION:
            put(data, sources, "region", PROVINCE_REGION[data["province"]], d["id"], changed["profile"])
            sources["region"] = {"origin": "DERIVED", "from": "province", "document_id": d["id"]}
    _save_profile(owner, data, sources)

    latest: Dict[int, Dict[str, Any]] = {}          # per esercizio vale il bilancio caricato per ultimo
    for d in docs:
        if d["doc_type"] != "BALANCE_SHEET":
            continue
        fy = _usable(d, "fiscal_year")
        if fy:
            y = int(fy["value"])
            if y not in latest or d["id"] > latest[y]["id"]:
                latest[y] = d
    fin_all = _load_financials(owner)
    for year, d in sorted(latest.items()):
        fdata, fsrc = fin_all.get(year, ({}, {}))
        bucket: List[str] = []
        sums: Dict[str, float] = {}
        pending = 0
        for f in d["fields"]:
            if f["field_key"] != "expense_line":
                continue
            p = f["parsed"]
            if f["status"] in fonte_c.USABLE and p.get("category") == "OTHER":
                continue                                       # «Altro»: già assegnata, non è una delle cinque categorie di spesa
            if f["status"] in fonte_c.USABLE and p.get("category"):
                sums[p["category"]] = round(sums.get(p["category"], 0.0) + float(p["amount_eur"]), 2)
            else:
                pending += 1
        for cat, amount in sums.items():
            put(fdata, fsrc, FIN_KEY[cat], amount, d["id"], bucket)
        for fkey in ("revenue_eur", "net_result_eur", "total_costs_eur", "employees_avg", "de_minimis_aid_eur"):
            f = _usable(d, fkey)
            if f:
                try:
                    put(fdata, fsrc, fkey, _clean(FIN_FIELDS[fkey][1], f["value"]), d["id"], bucket)
                except ProfileError:
                    continue
        if pending:
            fsrc["_partial"] = {"document_id": d["id"], "pending_lines": pending}
        else:
            fsrc.pop("_partial", None)
        _save_financials(owner, year, fdata, fsrc)
        changed["years"][year] = bucket
    # esercizi senza un bilancio PDF: bilancio di verifica del gestionale (costi per categoria) e bilancio XBRL (totali)
    structured: Dict[int, Dict[str, Any]] = {}
    for d in sorted((x for x in docs if x["doc_type"] == "OTHER"), key=lambda x: x["id"]):
        for f in d["fields"]:
            if f["field_key"] not in ("trial_balance_line", "xbrl_balance") or f["status"] not in fonte_c.USABLE or not f.get("parsed"):
                continue
            pr = f["parsed"]
            slot = structured.setdefault(pr["year"], {"tb": {}, "tb_doc": None, "x": {}, "x_doc": None})
            if f["field_key"] == "trial_balance_line":
                if slot["tb_doc"] != d["id"]:
                    slot["tb"], slot["tb_doc"] = {}, d["id"]                        # per esercizio vale il documento caricato per ultimo
                slot["tb"][pr["category"]] = round(slot["tb"].get(pr["category"], 0.0) + pr["amount_eur"], 2)
            else:
                slot["x"], slot["x_doc"] = pr, d["id"]
    fin_all = _load_financials(owner)
    for year, slot in sorted(structured.items()):
        if year in latest:                                                            # un bilancio PDF c'è già: ha le righe e la nota integrativa
            continue
        fdata, fsrc = fin_all.get(year, ({}, {}))
        bucket: List[str] = []
        if slot["tb_doc"]:
            for cat, amount in slot["tb"].items():
                if cat in FIN_KEY:
                    put(fdata, fsrc, FIN_KEY[cat], amount, slot["tb_doc"], bucket)
            put(fdata, fsrc, "total_costs_eur", round(sum(slot["tb"].values()), 2), slot["tb_doc"], bucket)
        if slot["x_doc"]:
            x = slot["x"]
            for k in ("revenue_eur", "net_result_eur", "total_costs_eur"):
                if x.get(k) is not None:
                    put(fdata, fsrc, k, x[k], slot["x_doc"], bucket)
            if x.get("personnel_eur") is not None and FIN_KEY["PERSONNEL"] not in fdata:
                put(fdata, fsrc, FIN_KEY["PERSONNEL"], x["personnel_eur"], slot["x_doc"], bucket)
        if bucket:
            _save_financials(owner, year, fdata, fsrc)
            changed["years"][year] = bucket
    events.record("profile.sync", f"Profilo riletto da {len(docs)} documenti: {len(changed['profile'])} dati aziendali, {len(changed['years'])} esercizi", actor=actor or owner)
    return changed


# ------------------------------------------------------------------------------------------------ dimensione dell'impresa
def year_lines(owner: str, year: int) -> Dict[str, Any]:
    """Le righe di costo dell'esercizio ``year`` come stanno nei bilanci caricati (una per voce), con categoria e voce di spesa; più quelle categorie che nel profilo
    hanno solo un totale inserito a mano. ``pending`` = righe ancora da verificare, escluse. Serve a tutto ciò che deve ragionare per voce e non per categoria."""
    fin = _load_financials(owner)
    if year not in fin:
        return {"year": year, "lines": [], "pending": 0, "documents": []}
    fdata, fsrc = fin[year]
    lines: List[Dict[str, Any]] = []
    docs: List[int] = []
    pending = 0
    for did in sorted({s.get("document_id") for k, s in fsrc.items() if not k.startswith("_") and s.get("origin") == "DOCUMENT" and s.get("document_id")}):
        try:
            ex = fonte_c.balance_expenses(did, owner)
        except (KeyError, fonte_c.DocumentError):
            tb = fonte_c.trial_balance_lines(did, year, owner)             # un bilancio di verifica del gestionale
            if tb:
                docs.append(did)
                lines += [{"description": ln["description"], "category": ln["category"], "expense_type": ln.get("expense_type") or expense_types.classify_type(ln["description"], ln["category"]),
                           "amount": float(ln["amount_eur"]), "ref": f"DOC-FC-{did}"} for ln in tb if ln["category"] != "OTHER"]
            continue
        if ex["fiscal_year"] != year:
            continue
        docs.append(did)
        pending += len(ex["needs_review"]) + len(ex["needs_category"])
        lines += [{"description": ln["description"], "category": ln["category"], "expense_type": ln.get("expense_type") or expense_types.classify_type(ln["description"], ln["category"]),
                   "amount": float(ln["amount_eur"]), "ref": f"DOC-FC-{did}"} for ln in ex["lines"]]
    covered = {ln["category"] for ln in lines}
    for c in CATEGORIES:                                    # totali inseriti a mano, senza righe di dettaglio: una voce sola per categoria
        if c not in covered and fdata.get(FIN_KEY[c]):
            lines.append({"description": f"{CATEGORY_LABEL[c]} (totale annuo)", "category": c, "expense_type": expense_types.GENERIC[c], "amount": float(fdata[FIN_KEY[c]]), "ref": f"PROFILO-{year}"})
    return {"year": year, "lines": lines, "pending": pending, "documents": docs}


def expense_breakdown(owner: str, year: Optional[int] = None) -> Dict[str, Any]:
    """Le spese dell'ultimo esercizio (o di ``year``) per voce di spesa: quanto, da quante righe, da quali documenti. Somma per categoria = il totale della categoria nel profilo."""
    fin = _load_financials(owner)
    years = [y for y in sorted(fin) if any(fin[y][0].get(FIN_KEY[c]) is not None for c in CATEGORIES)]
    if year is None and not years:
        raise ProfileError("Mancano i dati di bilancio: carica un bilancio nel profilo o inserisci i costi dell'ultimo esercizio")
    y = year if year is not None else years[-1]
    data = year_lines(owner, y)
    by_type: Dict[str, Dict[str, Any]] = {}
    for ln in data["lines"]:
        t = by_type.setdefault(ln["expense_type"], {"code": ln["expense_type"], "label": expense_types.label(ln["expense_type"]), "category": ln["category"], "amount_eur": 0.0, "lines": 0})
        t["amount_eur"] = round(t["amount_eur"] + ln["amount"], 2)
        t["lines"] += 1
    rows = sorted(by_type.values(), key=lambda r: -r["amount_eur"])
    return {"year": y, "types": rows, "pending_lines": data["pending"], "documents": data["documents"],
            "by_category": {c: round(sum(r["amount_eur"] for r in rows if r["category"] == c), 2) for c in CATEGORIES}}


def size_class(employees: Optional[int], revenue_eur: Optional[float]) -> Optional[Dict[str, Any]]:
    """Micro / piccola / media / grande secondo la raccomandazione UE 2003/361 (soglie di dipendenti e fatturato). Senza il totale di bilancio e senza
    guardare le imprese collegate: per questo è una classificazione indicativa."""
    if employees is None:
        return None
    tiers = [("MICRO", "Microimpresa", 10, 2_000_000), ("SMALL", "Piccola impresa", 50, 10_000_000), ("MEDIUM", "Media impresa", 250, 50_000_000)]
    for code, label, max_emp, max_rev in tiers:
        if employees < max_emp and (revenue_eur is None or revenue_eur <= max_rev):
            return {"code": code, "label": label, "is_sme": True, "provisional": revenue_eur is None,
                    "note": "Indicativa: soglie UE su dipendenti e fatturato, senza il totale di bilancio e senza le imprese collegate. Verifica i requisiti formali con visura e cassetto fiscale del cliente." + ("" if revenue_eur is not None else " Manca il fatturato.")}
    by_revenue = employees < 250                                       # la regola UE è «fatturato O totale di bilancio»: con meno di 250 dipendenti il solo fatturato non basta a dire «grande»
    return {"code": "LARGE", "label": "Grande impresa", "is_sme": False, "provisional": by_revenue,
            "note": "Oltre le soglie UE delle PMI." if not by_revenue else
                    "Il fatturato supera 50 milioni, ma con meno di 250 dipendenti si resta PMI se il totale dell'attivo non supera 43 milioni: controlla lo stato patrimoniale."}


# ------------------------------------------------------------------------------------------------ panoramica e completezza
def overview(owner: str) -> Dict[str, Any]:
    data, sources = _load_profile(owner)
    fin = _load_financials(owner)
    years = sorted(fin)
    with_data = [y for y in years if any(fin[y][0].get(k) is not None for k in (*FIN_REQUIRED, "net_result_eur", "total_costs_eur", "employees_avg"))]
    last_year = with_data[-1] if with_data else None           # un esercizio con i soli aiuti dichiarati (de minimis) non è «l'ultimo bilancio»
    last = fin[last_year][0] if last_year else {}

    effective = dict(data)
    eff_src = dict(sources)
    if effective.get("employees") is None and last.get("employees_avg") is not None:       # dipendenti dall'ultimo bilancio se la visura non li dice
        effective["employees"] = last["employees_avg"]; eff_src["employees"] = {"origin": "DOCUMENT", "document_id": fin[last_year][1].get("employees_avg", {}).get("document_id"), "from": f"bilancio {last_year}"}

    if effective.get("company_type") is None and infer_company_type(effective.get("legal_form")):         # il tipo si deduce dalla forma giuridica della visura: nessuna domanda in più
        effective["company_type"] = infer_company_type(effective.get("legal_form")); eff_src["company_type"] = {"origin": "DERIVED", "from": "forma giuridica"}
    ctype = effective.get("company_type")
    need = required_for(ctype)
    fin_required = need["fin_required"]
    fields = []
    missing: List[Dict[str, Any]] = []
    for key, (label, kind, required) in PROFILE_FIELDS.items():
        required = required and key not in need["skip_profile"]
        filled = key in effective and effective[key] is not None
        fields.append({"key": key, "label": label, "kind": kind, "required": required, "value": effective.get(key), "source": eff_src.get(key)})
        if required and not filled:
            missing.append({"scope": "profile", "key": key, "label": label})
    financials = []
    for y in years:
        fdata, fsrc = fin[y]
        financials.append({"fiscal_year": y, "values": fdata, "sources": {k: v for k, v in fsrc.items() if not k.startswith("_")}, "partial": fsrc.get("_partial")})
    labels = TAX_LABELS if need["document"] == "DICHIARAZIONE_REDDITI" else {k: v[0] for k, v in FIN_FIELDS.items()}
    if last_year is not None:
        for key in fin_required:
            if last.get(key) is None:
                missing.append({"scope": "financial", "key": key, "year": last_year, "label": labels.get(key, FIN_FIELDS[key][0])})
    else:
        missing.append({"scope": "financial", "key": "balance", "year": None, "label": (f"Nessuna dichiarazione dei redditi: inserisci ricavi e spese di personale dell'ultimo periodo d'imposta" if need["document"] == "DICHIARAZIONE_REDDITI" else f"Nessun bilancio: carica il documento o inserisci i dati dell'ultimo esercizio")})
    total = sum(1 for f in fields if f["required"]) + len(fin_required)
    done = sum(1 for f in fields if f["required"] and f["value"] is not None) + (sum(1 for k in fin_required if last.get(k) is not None) if last_year is not None else 0)
    by_key = {f["key"]: f for f in fields}
    quick = [{"key": k, "label": by_key[k]["label"], "kind": by_key[k]["kind"], "value": by_key[k]["value"], "answered": by_key[k]["value"] is not None, "source": by_key[k]["source"]}
             for k in QUICK_SET if k in by_key and not (k in need["skip_profile"])]
    docs = fonte_c.list_documents(owner)
    return {"fields": fields, "financials": financials, "last_year": last_year, "missing": missing, "completeness_pct": round(100 * done / total),
            "size": size_class(effective.get("employees"), last.get("revenue_eur")), "documents": {"total": len(docs), "to_review": sum(d["to_review"] for d in docs)},
            "fin_fields": [{"key": k, "label": labels.get(k, v[0]), "kind": v[1], "required": k in fin_required} for k, v in FIN_FIELDS.items()], "regions": REGIONS,
            "company_type": ctype, "choices": {k: [{"value": v, "label": t} for v, t in opts.items()] for k, opts in CHOICES.items()}, "founders_ages": [{"value": k, "label": v} for k, v in FOUNDERS_AGES.items()], "company_types": [{"value": k, "label": v} for k, v in COMPANY_TYPES.items()], "company_statuses": [{"value": k, "label": v} for k, v in COMPANY_STATUS.items()],
            "document": {"kind": need["document"], "label": need["document_label"], "period": need["period_label"]}, "quick": {"fields": quick, "answered": sum(1 for q in quick if q["answered"]), "total": len(quick)}}


def profile_values(owner: str, with_plan: bool = True) -> Dict[str, Any]:
    """Il profilo come semplice dizionario (con i dipendenti dall'ultimo bilancio se mancano), per l'abbinamento ai bandi."""
    ov = overview(owner)
    out = {f["key"]: f["value"] for f in ov["fields"] if f["value"] is not None}
    out["size"] = ov["size"]
    if ov["financials"]:                                       # l'ultimo utile o perdita: un risparmio d'imposta vale solo se ci sono imposte da pagare
        result = max(ov["financials"], key=lambda f: f["fiscal_year"])["values"].get("net_result_eur")
        if result is not None:
            out["net_result_eur"] = result
    if out.get("company_type") in ("PERSONE", "DITTA") and out.get("is_innovative_startup") is None:
        out["is_innovative_startup"] = False                   # la start-up innovativa è una società di capitali: per le altre non è una domanda
    age = out.get("founders_age")
    if age:                                                    # un'unica risposta, due fatti: sotto i 35 anni implica sotto i 40
        out["founders_under35"] = age == "U35"
        out["founders_under40"] = age in ("U35", "U40")
    if out.get("project_value_eur"):
        out["plan_total_eur"] = out["project_value_eur"]        # decide i bandi con una spesa minima
    if out.get("de_minimis_received_eur") is None:              # i bilanci degli ultimi tre esercizi lo dicono: si calcola, non si chiede
        last3 = [f["values"].get("de_minimis_aid_eur") for f in sorted(ov["financials"], key=lambda f: f["fiscal_year"])[-3:]]
        if len(last3) == 3 and all(v is not None for v in last3):
            out["de_minimis_received_eur"] = round(sum(float(v) for v in last3), 2)
    from app.core import admission
    out["confirmed"] = admission.load(owner)                    # le risposte dello studio sui requisiti dei bandi, solo per questo lavoro
    if with_plan and "#" in owner:
        # chi deve ancora aprire, o non ha ancora conti: valgono le risposte date su spese, assunzioni e progetto, come nella ricerca
        from app.core import new_business
        answers = new_business.saved_answers(owner)
        booked = any(f["values"].get(FIN_KEY[c]) is not None for f in ov["financials"] for c in CATEGORIES)
        if answers and (out.get("company_status") == "DA_COSTITUIRE" or not booked):
            out = new_business.plan_facts(out, answers)
    return out


# ------------------------------------------------------------------------------------------------ stima dell'anno successivo
REVENUE = "REVENUE"
GROWTH_KEYS = (*CATEGORIES, REVENUE)
GROWTH_LABEL = {**CATEGORY_LABEL, REVENUE: "Ricavi"}
ORIGIN_LABEL = {"USER_INPUT": "Inserita da te", "TEMPLATE": "Dal tuo modello", "DERIVED": "Ricavata dai tuoi bilanci", "NONE": "Nessun dato"}
HIGH_GROWTH = 0.25
MAX_HORIZON = 10                             # oltre dieci anni una percentuale composta non stima più niente (e con +500% esce dai numeri rappresentabili)
MIN_GROWTH, MAX_GROWTH = -0.95, 5.0          # gli stessi limiti valgono per la percentuale scritta dall'utente e per quella ricavata dai bilanci


def _check_growth(growth: Dict[str, float]) -> None:
    unknown = [k for k in growth if k not in GROWTH_KEYS]
    if unknown:
        raise ProfileError(f"Categoria sconosciuta: {', '.join(sorted(unknown))}")
    for k, g in growth.items():
        if not isinstance(g, (int, float)) or g != g:
            raise ProfileError(f"Percentuale non valida per {GROWTH_LABEL[k]}")
        if not MIN_GROWTH <= g <= MAX_GROWTH:
            raise ProfileError(f"Variazione non plausibile per {GROWTH_LABEL[k]}")


def get_forecast_template(owner: str) -> Optional[Dict[str, Any]]:
    with connect() as conn:
        r = conn.execute("SELECT growth, label, note, updated_at FROM forecast_templates WHERE owner=?", (owner,)).fetchone()
    if r is None:
        return None
    return {"growth": json.loads(r["growth"]), "label": r["label"], "note": r["note"], "updated_at": r["updated_at"]}


def save_forecast_template(owner: str, growth: Dict[str, float], label: str = "", note: str = "", actor: Optional[str] = None) -> Dict[str, Any]:
    """Il modello di previsione dell'utente: le percentuali annue indicate dal cliente, dal suo CFO o stimate dallo studio. Sostituisce quello precedente."""
    growth = {k: float(v) for k, v in growth.items() if v is not None}
    _check_growth(growth)
    if not growth:
        raise ProfileError("Indica almeno una percentuale")
    label = (label or "").strip()[:80]
    with connect() as conn:
        conn.execute("INSERT INTO forecast_templates (owner, growth, label, note, updated_at) VALUES (?,?,?,?,?) ON CONFLICT (owner) DO UPDATE SET growth=excluded.growth, "
                     "label=excluded.label, note=excluded.note, updated_at=excluded.updated_at",
                     (owner, json.dumps(growth), label, (note or "").strip()[:500], events.now_iso()))
    events.record("profile.forecast_template", f"Modello di previsione salvato ({len(growth)} voci" + (f", «{label[:40]}»" if label else "") + ")", actor=actor or owner)
    return get_forecast_template(owner)  # type: ignore[return-value]


def delete_forecast_template(owner: str, actor: Optional[str] = None) -> None:
    with connect() as conn:
        conn.execute("DELETE FROM forecast_templates WHERE owner=?", (owner,))
    events.record("profile.forecast_template", "Modello di previsione eliminato", actor=actor or owner)


def _eur(x: float) -> str:
    s = f"{x:,.0f}" if abs(x - round(x)) < 0.005 else f"{x:,.2f}"
    return s.replace(",", "§").replace(".", ",").replace("§", ".") + " €"


def _pct(x: float) -> str:
    return f"{x * 100:+.1f}".replace(".", ",") + "%"


def _share(x: float) -> str:
    return f"{x * 100:.1f}".replace(".", ",") + "%"


def _years_word(n: int) -> str:
    return "1 anno" if n == 1 else f"{n} anni"


def _explain(key: str, base_year: int, b: float, prev_year: Optional[int], p: Optional[float], suggested: Optional[float], origin: str, applied: float, year: int, amount: float,
             tpl: Optional[Dict[str, Any]], rev: Optional[Tuple[float, float]], emp: Optional[Tuple[float, float]]) -> List[str]:
    """Perché questa percentuale, con i numeri dei bilanci. Ogni frase usa solo valori letti dai documenti o inseriti dall'utente."""
    label = GROWTH_LABEL[key].lower()
    out: List[str] = []
    if p is not None and suggested is not None and prev_year is not None:
        gap = base_year - prev_year
        out.append(f"Nel bilancio {prev_year} la voce «{label}» era {_eur(p)}, nel {base_year} {_eur(b)}: {_pct(suggested)}" + (f" all'anno (media su {_years_word(gap)})" if gap > 1 else "") + ".")
    if rev and key != REVENUE and p and rev[0] > 0 and rev[1] > 0:
        rg = rev[1] / rev[0] - 1
        w0, w1 = p / rev[0], b / rev[1]
        g = suggested if suggested is not None else b / p - 1
        verdict = "in linea con i ricavi" if abs(g - rg) <= 0.03 else ("cresce meno dei ricavi: pesa meno sul fatturato" if g < rg else "cresce più dei ricavi: pesa di più sul fatturato")
        out.append(f"Nello stesso periodo i ricavi sono passati da {_eur(rev[0])} a {_eur(rev[1])} ({_pct(rg)}); questa voce valeva il {_share(w0)} dei ricavi nel {prev_year} e il {_share(w1)} nel {base_year}: {verdict}.")
    if emp and key in ("PERSONNEL", REVENUE) and p and emp[0] > 0 and emp[1] > 0:
        label_pp = "costo medio per addetto" if key == "PERSONNEL" else "ricavi per addetto"
        out.append(f"Gli addetti medi sono passati da {numeri.cifra(emp[0])} a {numeri.cifra(emp[1])} ({_pct(emp[1] / emp[0] - 1)}); {label_pp} da {_eur(p / emp[0])} a {_eur(b / emp[1])}.")
    if origin == "USER_INPUT":
        out.append(f"Applico {_pct(applied)} all'anno: la percentuale che hai inserito tu in questo calcolo" + (f" (dai bilanci risulterebbe {_pct(suggested)})." if suggested is not None else "."))
    elif origin == "TEMPLATE" and tpl is not None:
        who = f"«{tpl['label']}»" if tpl.get("label") else "salvato"
        out.append(f"Applico {_pct(applied)} all'anno, come nel tuo modello {who}" + (f" (dai bilanci risulterebbe {_pct(suggested)})." if suggested is not None else "."))
        if tpl.get("note"):
            out.append(f"Nota del modello: {tpl['note']}")
    elif origin == "DERIVED":
        out.append(f"Non c'è una tua percentuale per questa voce: applico la stessa variazione annua che risulta dai due ultimi bilanci ({_pct(applied)}). Puoi cambiarla qui sotto o salvarla in un tuo modello.")
    else:
        out.append(f"Manca il bilancio di un esercizio precedente al {base_year} con questa voce, quindi non posso ricavare una variazione: resta uguale al {base_year} (0%). Inserisci una percentuale tua o i dati dell'anno prima.")
    n = year - base_year
    out.append(f"Dal {base_year} al {year} ({_years_word(n)}): da {_eur(b)} a {_eur(amount)}.")
    if abs(applied) > HIGH_GROWTH:
        out.append(f"Attenzione: {_pct(applied)} ogni anno è una variazione molto alta e, ripetuta su più anni, diventa difficile da sostenere. Punto di attenzione per la tua diagnosi consulenziale: verificala con i dati del cliente.")
    return out


def forecast(owner: str, year: int, growth: Optional[Dict[str, float]] = None) -> Dict[str, Any]:
    """Spese per categoria (e ricavi) dell'esercizio ``year``: ultimo bilancio disponibile (≤ year-1) × (1 + variazione annua)^anni.
    La variazione di ogni voce viene, in quest'ordine: dal valore passato a questa chiamata, dal modello salvato dall'utente, dai suoi due ultimi bilanci.
    Ogni riga dice da dove viene la percentuale e perché, con i numeri dei documenti."""
    overrides = {k: v for k, v in (growth or {}).items() if v is not None}
    _check_growth(overrides)
    tpl = get_forecast_template(owner)
    fin = _load_financials(owner)
    candidates = [y for y in sorted(fin) if y < year and any(fin[y][0].get(FIN_KEY[c]) is not None for c in CATEGORIES)]
    if not candidates:
        raise ProfileError("Mancano i dati di bilancio: carica un bilancio nel profilo o inserisci i costi dell'ultimo esercizio")
    base_year = candidates[-1]
    if year - base_year > MAX_HORIZON:
        raise ProfileError(f"L'ultimo esercizio con i costi è il {base_year}: una stima oltre {MAX_HORIZON} anni non è attendibile. Scegli un anno entro il {base_year + MAX_HORIZON}.")
    base, base_src = fin[base_year]
    docs = {d["id"]: d["filename"] for d in fonte_c.list_documents(owner)}
    odd: List[str] = []                                            # variazioni tra due bilanci fuori da ogni plausibilità: si dicono, non si applicano

    def source(y: int, k: str) -> Dict[str, Any]:
        s = fin[y][1].get(k) or {}
        return {"year": y, "origin": s.get("origin"), "document_id": s.get("document_id"), "filename": docs.get(s.get("document_id"))}

    def row_for(key: str, field: str) -> Optional[Dict[str, Any]]:
        b = base.get(field)
        if b is None:
            return None
        earlier = sorted((y for y in fin if y < base_year and (fin[y][0].get(field) or 0) > 0), reverse=True)
        prev_year = earlier[0] if earlier else None
        p = fin[prev_year][0][field] if prev_year is not None else None
        suggested = round((b / p) ** (1 / (base_year - prev_year)) - 1, 3) if p and b >= 0 and prev_year is not None else None
        if suggested is not None and not MIN_GROWTH <= suggested <= MAX_GROWTH:
            # da 2.000 € a 180.000 € in un anno è un investimento una tantum o una riga letta male: proiettarlo moltiplicherebbe il costo per novanta ogni anno
            odd.append(f"{GROWTH_LABEL[key]}: dal {prev_year} al {base_year} si passa da {_eur(p)} a {_eur(b)}. È un salto troppo grande per essere una tendenza: "
                       "la stima tiene il valore dell'ultimo anno. Se la crescita continua, scrivi tu la percentuale.")
            suggested = None
        if key in overrides:
            origin, applied = "USER_INPUT", overrides[key]
        elif tpl and key in tpl["growth"]:
            origin, applied = "TEMPLATE", tpl["growth"][key]
        elif suggested is not None:
            origin, applied = "DERIVED", suggested
        else:
            origin, applied = "NONE", 0.0
        amount = round(b * (1 + applied) ** (year - base_year), 2)
        rev = emp = None
        if prev_year is not None:
            r0, r1 = fin[prev_year][0].get("revenue_eur"), base.get("revenue_eur")
            rev = (r0, r1) if r0 and r1 else None
            e0, e1 = fin[prev_year][0].get("employees_avg"), base.get("employees_avg")
            emp = (e0, e1) if e0 and e1 else None
        origin_label = ORIGIN_LABEL[origin]
        if origin == "TEMPLATE" and tpl and tpl["label"]:
            origin_label = f"Dal tuo modello · {tpl['label']}"
        return {"category": key, "label": GROWTH_LABEL[key], "baseline_eur": b, "previous_eur": p, "previous_year": prev_year, "suggested_growth": suggested,
                "growth_applied": applied, "growth_origin": origin, "growth_origin_label": origin_label, "growth_is_assumption": origin in ("DERIVED", "NONE"),
                "forecast_eur": amount, "explanation": _explain(key, base_year, b, prev_year, p, suggested, origin, applied, year, amount, tpl, rev, emp),
                "base_source": source(base_year, field), "previous_source": source(prev_year, field) if prev_year is not None else None}

    rows, missing, warnings = [], [], []
    for cat in CATEGORIES:
        r = row_for(cat, FIN_KEY[cat])
        if r is None:
            missing.append({"category": cat, "label": CATEGORY_LABEL[cat], "year": base_year})
        else:
            rows.append(r)
    revenue = row_for(REVENUE, "revenue_eur")
    partial = base_src.get("_partial")
    if partial:
        there = "c'è" if partial['pending_lines'] == 1 else "ci sono"
        warnings.append(f"Nel bilancio {base_year} {there} {numeri.quanti(partial['pending_lines'], 'riga ancora da verificare', 'righe ancora da verificare')}: i totali per categoria sono parziali.")
    if year - base_year > 1:
        warnings.append(f"L'ultimo bilancio disponibile è del {base_year}: la stima del {year} proietta {numeri.quanti(year - base_year, 'anno', 'anni')}.")
    warnings += odd
    total_base, total_fc = round(sum(r["baseline_eur"] for r in rows), 2), round(sum(r["forecast_eur"] for r in rows), 2)
    summary = None
    if revenue and revenue["baseline_eur"] > 0 and revenue["forecast_eur"] > 0:
        summary = {"revenue_base_eur": revenue["baseline_eur"], "revenue_forecast_eur": revenue["forecast_eur"], "cost_ratio_base": round(total_base / revenue["baseline_eur"], 4),
                   "cost_ratio_forecast": round(total_fc / revenue["forecast_eur"], 4)}
    return {"fiscal_year": year, "base_year": base_year, "categories": rows, "revenue": revenue, "missing": missing, "warnings": warnings, "summary": summary,
            "template": tpl, "total_baseline_eur": total_base, "total_forecast_eur": total_fc}
