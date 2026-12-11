"""Tabelle CCNL di Fonte B prese da documenti ufficiali, caricate da sole quando mancano.

Un contratto collettivo nominato nei documenti dell'azienda (busta paga, organico, nota integrativa) ma assente da Fonte B blocca ogni voce di
personale: qui ci sono, con la loro fonte, le tabelle che QUANTO sa ricostruire da documenti pubblici. Passano dallo stesso percorso di un
caricamento manuale (bozza → pubblicazione), restano versionate e il Quartier Generale le vede tra le Tabelle ufficiali.

Regola: un valore entra solo se è scritto in un documento ufficiale citato qui accanto. Dove la norma lascia una scelta, si prende il valore
più basso (un costo orario più basso non gonfia mai il contributo).
"""
from __future__ import annotations

import os
import re
from datetime import date
from typing import Any, Dict, List, Optional

from app.core import events, fonte_b, fonte_b_admin as admin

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


def enabled() -> bool:
    return os.environ.get("QUANTO_AUTO_FONTE_B", "1") != "0"


def recognize(text: Optional[str]) -> Optional[str]:
    """Il contratto che il testo nomina, tra quelli che QUANTO sa caricare. Uno solo, altrimenti nessuno."""
    if not text:
        return None
    low = text.lower()
    hits = [code for code, c in CATALOG.items() if c["words"] and any(re.search(w, low) for w in c["words"])]
    if "METALMECCANICA" in hits:                                # «industria metalmeccanica» batte un «commercio» citato di passaggio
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


def ensure_all(actor: str = "quanto") -> List[str]:
    """Tutte le tabelle conosciute che mancano. Si chiama all'avvio e ogni notte."""
    return [code for code in CATALOG if ensure(code, actor)]
