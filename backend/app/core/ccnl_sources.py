"""Tabelle CCNL di Fonte B prese da documenti ufficiali, caricate da sole quando mancano.

Un contratto collettivo nominato nei documenti dell'azienda (busta paga, organico, nota integrativa) ma assente da Fonte B blocca ogni voce di
personale: qui ci sono, con la loro fonte, le tabelle che QUANTO sa ricostruire da documenti pubblici. Passano dallo stesso percorso di un
caricamento manuale (bozza → pubblicazione), restano versionate e il Quartier Generale le vede tra le Tabelle ufficiali.

Regola: un valore entra solo se è scritto in un documento ufficiale citato qui accanto. Dove la norma lascia una scelta, si prende il valore
più basso (un costo orario più basso non gonfia mai il contributo).
"""
from __future__ import annotations

import logging
import os
import re
from datetime import date
from typing import Any, Dict, List, Optional

from app.core import events, fonte_b, fonte_b_admin as admin

COLLABORATION = "COLLABORAZIONE"                   # la tabella dei co.co.co.: la sceglie il tipo di assunzione, non il contratto

# ---------------------------------------------------------------------------------------------------------- le fonti
UE_HOURS = ("Reg. (UE) 2021/1060, art. 55, par. 2: costo orario = costi annui lordi per l'impiego / 1 720 ore per chi lavora a tempo pieno",
            "https://eur-lex.europa.eu/legal-content/IT/TXT/?uri=CELEX:32021R1060")
TFR_LAW = "Codice civile, art. 2120 (quota annua = retribuzione / 13,5) e L. 297/1982, art. 3 (meno lo 0,50% versato all'INPS)"
INPS_TERZIARIO = ("INPS, circolare n. 117 del 20/10/2022, allegato 1 (aziende del terziario): IVS 33% di cui 9,19% del lavoratore → 23,81% del datore; "
                  "NASpI 1,31% + 0,30%; Fondo garanzia TFR 0,20%; CUAF 0,68%; maternità 0,24%; malattia 2,44%. Esclusi FIS e INAIL, che dipendono "
                  "dalla dimensione e dalla voce di tariffa: il costo resta prudente",
                  "https://www.inps.it/content/dam/inps-site/it/scorporati/circolari-e-messaggi/2022/10/Circolare_13970/Allegati/14969_Circolare-numero-117-del-20-10-2022_Allegato-n-1.pdf")
MIN_LAV_DD94 = ("Ministero del Lavoro, decreto direttoriale n. 94 del 26/10/2026: costo medio orario dell'industria metalmeccanica e dell'installazione di "
                "impianti, da giugno 2026 (ore annue mediamente lavorate, INPS, INAIL e TFR per livello)",
                "https://lavoro.gov.it/temi-e-priorita-rapporti-di-lavoro-e-relazioni-industriali/focus/decreto-direttoriale-94-del-26102026")

# terziario: 23,81 + 1,31 + 0,30 + 0,20 + 0,68 + 0,24 + 2,44
_TERZIARIO_PCT = "28,98%"
_TFR_PCT = "6,91%"                       # 1/13,5 = 7,407% − 0,50%

# metalmeccanica, impiegati e operai (tabelle allegate al DD 94/2026): TFR = trattamento di fine rapporto / (elementi retributivi + oneri aggiuntivi)
_MET_LEVELS = ("D1", "D2", "C1", "C2", "C3", "B1", "B2", "B3", "A1")
_MET_TFR = ("7,26%", "7,28%", "7,28%", "7,28%", "7,29%", "7,30%", "7,31%", "7,32%", "7,32%")

CATALOG: Dict[str, Dict[str, Any]] = {
    "COMMERCIO": {
        "name": "CCNL Commercio, Terziario, Distribuzione e Servizi (Confcommercio)",
        "words": [r"\bterziario\b", r"distribuzione e (?:dei )?servizi", r"\bcommercio\b", r"confcommercio"],
        "version": "norme-2022-10", "valid_from": date(2022, 10, 20),
        "source": f"{UE_HOURS[0]}. {TFR_LAW}. {INPS_TERZIARIO[0]}", "url": INPS_TERZIARIO[1], "ref": "Reg. UE 2021/1060 art. 55; c.c. art. 2120; INPS circ. 117/2022 all. 1",
        "note": "Il Ministero del Lavoro non pubblica una tabella del costo del lavoro per il Terziario dal 2010: i tre valori vengono dalle norme citate.",
        "rows": [(lv, 1720, _TERZIARIO_PCT, _TFR_PCT) for lv in ("Quadro", "1", "2", "3", "4", "5", "6", "7")],
    },
    "METALMECCANICA": {
        "name": "CCNL Industria metalmeccanica e installazione di impianti — impiegati",
        "words": [r"metalmeccanic", r"installazione di impianti", r"federmeccanica"],
        "version": "DD94-2026-impiegati", "valid_from": date(2026, 6, 1),
        "source": MIN_LAV_DD94[0], "url": MIN_LAV_DD94[1], "ref": "DD n. 94 del 26/10/2026, tabelle impiegati (INPS 29,36% + INAIL 4,417%, arrotondato per difetto a 33,77%)",
        "note": "Per gli operai vale METALMECCANICA_OPERAI (INPS 31,58%).",
        "rows": [(lv, 1592, "33,77%", tfr) for lv, tfr in zip(_MET_LEVELS, _MET_TFR)],
    },
    "METALMECCANICA_OPERAI": {
        "name": "CCNL Industria metalmeccanica e installazione di impianti — operai",
        "words": [],                                            # si sceglie solo a mano: la busta paga non sempre dice operaio o impiegato
        "version": "DD94-2026-operai", "valid_from": date(2026, 6, 1),
        "source": MIN_LAV_DD94[0], "url": "https://lavoro.gov.it/temi-e-priorita-rapporti-di-lavoro-e-relazioni-industriali/focus/tabelle-operai-all-dd-94-del-26102026",
        "ref": "DD n. 94 del 26/10/2026, tabelle operai (INPS 31,58% + INAIL 4,417%, arrotondato per difetto a 35,99%)", "note": None,
        "rows": [(lv, 1592, "35,99%", tfr) for lv, tfr in zip(_MET_LEVELS[:6], _MET_TFR[:6])],
    },
}


# ---------------------------------------------------------------------------------------------------------- tutti gli altri contratti
# Il costo di una persona dipende da retribuzione, contributi del settore, TFR e ore: il nome del contratto decide il minimo di paga e il livello, non la formula.
# Perciò ogni contratto si può scegliere: dove manca una tabella del Ministero vale la regola del settore, con un solo livello «*» che accetta quello scritto.
INPS_GENERALE = ("INPS, circolare n. 117 del 20/10/2022, allegato 1: IVS 33% di cui 9,19% del lavoratore → 23,81% del datore; NASpI 1,31% + 0,30%; "
                 "Fondo garanzia TFR 0,20%. Sono le voci dovute da ogni datore privato: cassa integrazione, malattia, maternità, assegni, INAIL e fondi di "
                 "settore restano fuori, quindi il costo calcolato è di solito più basso di quello vero", INPS_TERZIARIO[1])
INPS_AGRICOLI = ("INPS, contributi 2026 degli operai agricoli: 30,50% di cui 8,84% del lavoratore → 21,66% del datore (le altre voci restano fuori)",
                 "https://www.inps.it/it/it/inps-comunica/notizie/dettaglio-news-page.news.2026.04.lavoratori-agricoli-le-aliquote-contributive-2026.html")
INPS_SEPARATA = ("INPS, circolare n. 8 del 03/02/2026: collaboratori coordinati e continuativi senza altra copertura, 35,03%, per due terzi a carico del "
                 "committente → 23,35%. Nessun TFR",
                 "https://www.inps.it/content/dam/inps-site/it/scorporati/circolari-e-messaggi/2026/02/Circolare_15153/Allegati/16573_Circolare-numero-8-del-03-02-2026.pdf")
ADDIZIONALE = ("Legge 28 giugno 2012, n. 92, art. 2, commi 28 e 29: contributo addizionale 1,4% sui contratti non a tempo indeterminato; non si applica "
               "a stagionali (DPR 1525/1963), sostituzioni, apprendisti",
               "https://www.lavoro.gov.it/archivio-doc-pregressi/Strumenti_normativa/2012/20120628_L_92.pdf")

_GENERAL_PCT, _AGRI_PCT, _SEPARATE_PCT = "25,62%", "21,66%", "23,35%"

SERVICES = "Commercio, turismo e studi"
INDUSTRY = "Industria e trasporti"
CRAFTS = "Artigianato"
OTHER_SERVICES = "Servizi, sanità, sociale e cultura"
OTHER = "Agricoltura e altro"


def _generic(group: str, label: str, pct: str, source: tuple, words: Optional[List[str]] = None, tfr: str = _TFR_PCT) -> Dict[str, Any]:
    return {"name": f"Costo del lavoro — {label}", "label": label, "group": group, "words": words or [], "version": "norme-2026", "valid_from": date(2026, 1, 1),
            "source": f"{UE_HOURS[0]}. {TFR_LAW}. {source[0]}", "url": source[1], "ref": source[0].split(":")[0],
            "note": "Il livello scritto non cambia il calcolo. Il minimo di paga va controllato sul contratto.", "rows": [("*", 1720, pct, tfr)]}


def _services(label: str, words: Optional[List[str]] = None) -> Dict[str, Any]:
    return _generic(SERVICES, label, _TERZIARIO_PCT, (INPS_TERZIARIO[0] + ". L. 88/1989, art. 49: commercio, turismo, pubblici esercizi e professioni sono nel terziario",
                                                       INPS_TERZIARIO[1]), words)


def _other(group: str, label: str, words: Optional[List[str]] = None) -> Dict[str, Any]:
    return _generic(group, label, _GENERAL_PCT, INPS_GENERALE, words)


CATALOG.update({
    "PUBBLICI_ESERCIZI": _services("Bar, ristoranti e catering (pubblici esercizi)", [r"pubblici esercizi", r"ristorazione"]),
    "ALBERGHI": _services("Alberghi e strutture ricettive (turismo)", [r"albergh"]),
    "STUDI_PROFESSIONALI": _services("Studi professionali", [r"studi professionali"]),
    "DISTRIBUZIONE_MODERNA": _services("Grande distribuzione (Federdistribuzione)", [r"federdistribuzione", r"distribuzione moderna"]),
    "ALTRO_TERZIARIO": _services("Altro contratto di commercio o turismo"),
    "ALIMENTARE": _other(INDUSTRY, "Industria alimentare"),
    "CHIMICO": _other(INDUSTRY, "Chimica e farmaceutica"),
    "TESSILE_MODA": _other(INDUSTRY, "Tessile, abbigliamento e moda"),
    "LEGNO_ARREDO": _other(INDUSTRY, "Legno e arredamento"),
    "GOMMA_PLASTICA": _other(INDUSTRY, "Gomma e plastica"),
    "GRAFICA_EDITORIA": _other(INDUSTRY, "Grafica ed editoria"),
    "EDILIZIA": _other(INDUSTRY, "Edilizia", [r"\bedilizia\b", r"imprese edili"]),
    "LOGISTICA_TRASPORTI": _other(INDUSTRY, "Logistica, trasporto merci e spedizioni", [r"logistica"]),
    "TELECOMUNICAZIONI": _other(INDUSTRY, "Telecomunicazioni"),
    "METALMECCANICA_ARTIGIANA": _other(CRAFTS, "Metalmeccanica artigiana", [r"metalmeccanic\w* artigian", r"artigian\w* metalmeccanic"]),
    "ALIMENTARE_ARTIGIANI": _other(CRAFTS, "Alimentare e panificazione artigiana", [r"panificazione"]),
    "ACCONCIATURA_ESTETICA": _other(CRAFTS, "Parrucchieri ed estetica", [r"acconciatura"]),
    "ARTIGIANATO": _other(CRAFTS, "Altro contratto artigiano"),
    "PULIZIE_MULTISERVIZI": _other(OTHER_SERVICES, "Pulizie e multiservizi", [r"multiservizi", r"imprese di pulizia"]),
    "COOPERATIVE_SOCIALI": _other(OTHER_SERVICES, "Cooperative sociali", [r"cooperative sociali"]),
    "SANITA_PRIVATA": _other(OTHER_SERVICES, "Sanità e assistenza privata"),
    "ISTRUZIONE_PRIVATA": _other(OTHER_SERVICES, "Scuole e formazione private"),
    "CULTURA_SPORT": _other(OTHER_SERVICES, "Cultura, sport e tempo libero", [r"federculture"]),
    "VIGILANZA": _other(OTHER_SERVICES, "Vigilanza privata", [r"vigilanza privata"]),
    "CREDITO_ASSICURAZIONI": _other(OTHER_SERVICES, "Banche e assicurazioni"),
    "AGRICOLTURA": _generic(OTHER, "Agricoltura", _AGRI_PCT, INPS_AGRICOLI),
    "ALTRO": _other(OTHER, "Altro contratto (industria o altro settore)"),
    COLLABORATION: _generic(OTHER, "Collaborazione coordinata e continuativa", _SEPARATE_PCT, INPS_SEPARATA, tfr="0%"),
})
for _code, _label, _group in (("COMMERCIO", "Commercio, terziario e servizi (Confcommercio)", SERVICES),
                              ("METALMECCANICA", "Metalmeccanica industria — impiegati", INDUSTRY),
                              ("METALMECCANICA_OPERAI", "Metalmeccanica industria — operai", INDUSTRY)):
    CATALOG[_code].update(label=_label, group=_group)


def contracts(levels: Dict[str, List[str]]) -> List[Dict[str, Any]]:
    """I contratti tra cui scegliere, per settore e nell'ordine del catalogo. ``levels`` vuoto = il livello si scrive a mano (ed è facoltativo)."""
    order = {code: n for n, code in enumerate(CATALOG)}
    groups = [SERVICES, INDUSTRY, CRAFTS, OTHER_SERVICES, OTHER]
    out = [{**describe(code), "levels": [] if lv == ["*"] else lv} for code, lv in levels.items() if code != COLLABORATION]
    return sorted(out, key=lambda c: (groups.index(c["group"]) if c["group"] in groups else len(groups), order.get(c["code"], len(order)), c["code"]))


def ensure_quietly(actor: str = "quanto") -> None:
    """Come ``ensure_all``, per chi sta aprendo una pagina: un intoppo nel caricamento non la rompe (due richieste insieme, per esempio)."""
    try:
        ensure_all(actor)
    except Exception:
        logging.getLogger("quanto").warning("Tabelle dei contratti non caricate", exc_info=True)


def describe(code: str) -> Dict[str, str]:
    """Nome leggibile e settore di un contratto; per quelli caricati a mano dal Quartier Generale si usa la sigla."""
    c = CATALOG.get(code) or {}
    return {"code": code, "label": c.get("label") or code.replace("_", " ").capitalize(), "group": c.get("group") or "Altre tabelle caricate"}


def enabled() -> bool:
    return os.environ.get("QUANTO_AUTO_FONTE_B", "1") != "0"


def recognize(text: Optional[str]) -> Optional[str]:
    """Il contratto che il testo nomina, tra quelli che QUANTO sa caricare. Uno solo, altrimenti nessuno."""
    if not text:
        return None
    low = text.lower()
    hits = [code for code, c in CATALOG.items() if c["words"] and any(re.search(w, low) for w in c["words"])]
    if "METALMECCANICA_ARTIGIANA" in hits:
        hits = ["METALMECCANICA_ARTIGIANA"]
    elif "METALMECCANICA" in hits:                              # «industria metalmeccanica» batte un «commercio» citato di passaggio
        hits = ["METALMECCANICA"]
    return hits[0] if len(hits) == 1 else None


def _csv(rows: List[tuple]) -> bytes:
    return ("level;standard_hours;social_charges_pct;tfr_pct\n" + "".join(f"{lv};{h};{s};{t}\n" for lv, h, s, t in rows)).encode()


def ensure(code: str, actor: str = "quanto") -> Optional[Dict[str, Any]]:
    """Carica e pubblica la tabella del contratto se manca in Fonte B. None se c'è già o se QUANTO non la conosce."""
    code = (code or "").strip().upper()
    c = CATALOG.get(code)
    if c is None or not enabled() or code in fonte_b.load().ccnl_codes():
        return None
    try:
        d = admin.create_draft("CCNL", code, c["name"], c["version"], c["valid_from"], None, c["source"], c["url"], c["ref"], f"{code.lower()}.csv",
                               _csv(c["rows"]), actor=actor, notes=c["note"], official=True)
    except admin.FonteBFileError:                               # la stessa versione c'è già (magari ancora in bozza): non si duplica
        return None
    out = admin.publish(d["id"], actor, attest_official=True)
    events.record("fonte_b.auto_load", f"Tabella CCNL {code} caricata da sola dalla fonte ufficiale: {c['ref']}", actor=actor,
                  details={"id": d["id"], "code": code, "rows": len(c["rows"])})
    return out


def ensure_surcharge(actor: str = "quanto") -> bool:
    """La maggiorazione del tempo determinato, dalla legge: senza, ogni contratto a termine era respinto."""
    if not enabled() or fonte_b.load().param("fixed_term_surcharge_pct") is not None:
        return False
    try:
        d = admin.create_draft("PARAMS", "TEMPO_DETERMINATO", "Contributo addizionale sui contratti a termine", "L92-2012", date(2013, 1, 1), None, ADDIZIONALE[0],
                               ADDIZIONALE[1], "L. 92/2012 art. 2 commi 28-29", "addizionale.csv", b"param_key;value\nfixed_term_surcharge_pct;1,4%\n",
                               actor=actor, official=True)
    except admin.FonteBFileError:
        return False
    admin.publish(d["id"], actor, attest_official=True)
    events.record("fonte_b.auto_load", "Contributo addizionale del tempo determinato caricato dalla legge 92/2012", actor=actor, details={"id": d["id"]})
    return True


def ensure_all(actor: str = "quanto") -> List[str]:
    """Tutte le tabelle conosciute che mancano. Si chiama all'avvio, ogni notte e quando si apre un modello di budget."""
    if not enabled():
        return []
    ensure_surcharge(actor)
    present = set(fonte_b.load().ccnl_codes())
    return [code for code in CATALOG if code not in present and ensure(code, actor)]
