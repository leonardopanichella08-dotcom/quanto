"""Il modello di budget da compilare: le voci tipiche di una domanda, con sopra i dati che il cliente ha già dato.

Chi ha risposto alle domande (regione, ATECO, età, persone da assumere, spese previste) non le riscrive: la pagina Budget le legge da qui.
Chi deve ancora aprire non ha un bilancio né una busta paga: non gli si chiedono, e il budget parte dalle spese che prevede.
Il programma non inventa cifre: ogni importo è quello del cliente oppure resta vuoto. Solo a richiesta propone come ripartire la sua stima (``budget_split``)."""
from __future__ import annotations

from typing import Any, Dict, List, Optional

from app.core import admission, bandi, budget_split, ccnl_sources, clients, company_profile as cp, expense_types, fonte_b, matching, new_business

# voce che il cliente capisce (le stesse di «Nuova impresa») → le righe di dettaglio che una domanda chiede di solito
_ROWS: Dict[str, List[tuple]] = {
    "attrezzature": [("CAP_ATTREZZ", "Macchinari e attrezzature"), ("CAP_ARREDI", "Arredi"), ("CAP_HARDWARE", "Computer e dispositivi"), ("CAP_AUTOMEZZI", "Automezzi")],
    "lavori": [("CAP_IMMOBILI", "Opere edili e adeguamento dei locali"), ("CAP_IMPIANTI", "Impianti")],
    "software": [("CAP_SOFTWARE", "Software e licenze"), ("CAP_IMMATERIALI", "Sito, app o piattaforma"), ("CAP_CLOUD", "Cloud e hosting")],
    "persone": [],                                        # le persone si scrivono una per una: il controllo vuole retribuzione, tempo e durata
    "consulenze": [("CONS_MARKETING", "Marketing e comunicazione"), ("CONS_TECNICHE", "Consulenze tecniche"), ("CONS_LEGALI", "Consulenze legali e notaio"),
                   ("CONS_FISCALI", "Commercialista e consulente del lavoro"), ("CONS_PI", "Brevetti e marchi"), ("CONS_CERTIF", "Certificazioni e perizie")],
    "gestione": [("OH_AFFITTI", "Affitto"), ("OH_ENERGIA", "Energia e gas"), ("OH_TELEFONIA", "Telefono e internet"), ("OH_ASSICURAZ", "Assicurazioni"),
                 ("OH_PUBBLICITA", "Pubblicità e fiere"), ("OH_GENERALI", "Merci, materiali e altre spese")],
    "formazione": [("TRN_CORSI", "Corsi di formazione")],
}
# come si può avere una persona sul progetto. ``amount`` = come si chiama la sua cifra; ``fee`` = un compenso (niente contratto, contributi né TFR);
# ``table`` = la tabella la decide il tipo di assunzione; ``rates`` = aliquota dell'azienda da scegliere, perché quella del contratto sarebbe troppo alta.
HIRING: List[Dict[str, Any]] = [
    {"key": "PERMANENT", "label": "Tempo indeterminato", "hint": ""},
    {"key": "FIXED_TERM", "label": "Tempo determinato", "hint": "con scadenza; l’azienda paga l’1,4% di contributi in più."},
    {"key": "SEASONAL", "label": "Stagionale", "hint": "per le attività stagionali riconosciute; a termine, senza l’1,4% in più."},
    {"key": "APPRENTICE", "label": "Apprendistato", "hint": "contributi ridotti, con l’aliquota da scegliere.", "rate_required": True,
     "rates": [{"value": 0.0311, "label": "3,11% · fino a 9 dipendenti, 1° anno"}, {"value": 0.0461, "label": "4,61% · fino a 9 dipendenti, 2° anno"},
               {"value": 0.1161, "label": "11,61% · negli altri casi"}]},
    {"key": "COORDINATED", "label": "Collaborazione (co.co.co.)", "hint": "gestione separata dell’INPS, senza TFR.", "table": ccnl_sources.COLLABORATION,
     "rates": [{"value": 0.16, "label": "16% · ha già un’altra pensione o è pensionato"}], "default_rate": "23,35% · non ha un’altra pensione"},
    {"key": "OCCASIONAL", "label": "Prestazione occasionale", "hint": "un compenso, senza contributi da dipendente né TFR.", "fee": True, "amount": "Compenso annuo"},
    {"key": "INTERNSHIP", "label": "Tirocinio", "hint": "un’indennità, non uno stipendio. Non tutti i bandi la pagano.", "fee": True, "amount": "Indennità annua"},
]

_FORM = {"DITTA": "Ditta o professionista", "PERSONE": "Società di persone", "CAPITALI": "Società di capitali"}
_AGE = {"U35": "meno di 35 anni", "U40": "da 35 a 39 anni", "OVER40": "40 anni o più"}


def has_accounts(owner: str) -> bool:
    """Ci sono i costi di almeno un esercizio: la bozza dai conti dell'azienda ha da dove partire (stessa prova di ``matching.budget_template``)."""
    fin = cp._load_financials(owner)
    return any(any(fin[y][0].get(cp.FIN_KEY[c]) is not None for c in matching.CATEGORIES) for y in fin)


def _answers(owner: str) -> Dict[str, Any]:
    saved = (clients.get_state(owner, new_business.STATE) or {}).get("value") or {}
    return saved.get("answers") or {}


def _yes(value: Any) -> Optional[str]:
    return None if value is None else "sì" if value else "no"


def _facts(owner: str, answers: Dict[str, Any], vals: Dict[str, Any]) -> List[Dict[str, str]]:
    """Ciò che il cliente ha già detto, pronto da leggere. Un dato mai dato non compare: non si riempie con una supposizione."""
    to_found = vals.get("company_status") == "DA_COSTITUIRE"
    solo = vals.get("company_type") == "DITTA"
    hires = answers.get("hires")
    rows = [
        ("Impresa", "deve ancora aprire" if to_found else f"aperta nel {vals['founded_year']}" if vals.get("founded_year") else None),
        ("Forma", _FORM.get(vals.get("company_type"))),
        ("Regione", " · ".join(str(x) for x in (vals.get("region"), vals.get("province")) if x) or None),
        ("Comune", vals.get("town")),
        ("ATECO", vals.get("ateco_code")),
        ("Età del titolare" if solo else "Età dei soci", _AGE.get(vals.get("founders_age"))),
        ("Titolare donna" if solo else "Maggioranza di donne", _yes(vals.get("women_majority"))),
        ("Senza lavoro", _yes(vals.get("founders_unemployed"))),
        ("Start-up innovativa", _yes(answers.get("innovative"))),
        ("Dipendenti oggi", None if to_found else vals.get("employees")),
        ("Da assumere", hires),
    ]
    return [{"label": label, "value": str(value)} for label, value in rows if value is not None and value != ""]


def form(owner: str, bando_id: str) -> Dict[str, Any]:
    """Il modello per questo cliente e questo bando: dati già noti, spese previste, righe da compilare (con ciò che il bando non paga)."""
    detail = bandi.get_bando_detail(bando_id)
    if detail is None:
        raise KeyError(bando_id)
    rules = matching._rules(detail)
    allowed = [c for c in (rules.get("eligible_categories") or list(matching.CATEGORIES)) if c in matching.CATEGORIES]
    excluded = set(rules.get("excluded_expense_types") or [])
    vals, answers = cp.profile_values(owner), _answers(owner)
    spend = answers.get("spend") or {}
    to_found, accounts = vals.get("company_status") == "DA_COSTITUIRE", has_accounts(owner)
    groups = []
    for key, voice in new_business.SPEND.items():
        rows = []
        for code, label in _ROWS[key]:
            spec = expense_types.TYPES[code]
            rows.append({"code": code, "label": label, "asset_nature": spec["asset_nature"] if voice["category"] == "CAPITAL_ASSETS" else None,
                         "subtype": spec["subtype"], "excluded": code in excluded})
        groups.append({"key": key, "label": voice["label"], "category": voice["category"], "planned_eur": spend.get(key) or None,
                       "allowed": voice["category"] in allowed, "rows": rows,
                       "needs_rate": bool(rules.get("equipment_depreciation_only")) and voice["category"] == "CAPITAL_ASSETS"})
    hires = answers.get("hires")
    ccnl_sources.ensure_quietly()                               # le tabelle che mancano ci sono già alla prima apertura, senza aspettare il giro notturno
    levels = fonte_b.load().ccnl_codes()
    return {
        "bando_id": bando_id, "bando_name": detail["name"],
        "mode": "PLAN" if to_found or not accounts else "ACCOUNTS", "to_found": to_found,
        "answered": bool(answers), "facts": _facts(owner, answers, vals), "groups": groups,
        "hires": int(hires) if hires not in (None, "") else 0,
        "planned_total_eur": round(sum(float(v or 0) for v in spend.values()), 2) or None,
        "blocked": admission.blocked(owner, bando_id) or None,
        "activity": budget_split.chosen(owner, vals.get("ateco_code")), "activities": budget_split.options(),
        "contracts": ccnl_sources.contracts(levels),            # tutti i contratti, per settore: nessuno è già scelto
        "hiring": HIRING,
    }
