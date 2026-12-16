"""Riassunto e dossier di QUANTO, generati al momento: chi li scarica (dalla Guida o dal Quartier Generale) ha sempre l'ultima versione.

Prima erano due PDF rifatti a mano su un computer: restavano indietro a ogni modifica. Ora il testo di base sta in ``docs/`` e il resto si legge dal sistema:
- le modifiche della logica dal manuale dei processi (``data/manuale_processi.md``): i capitoli aggiunti dopo il testo di base entrano da soli;
- i numeri del codice (operazioni, migrazioni, tabelle, test) dal codice in funzione;
- i numeri del catalogo dal database, con la data di lettura.
Il PDF si tiene in memoria per un giorno. Se la generazione non riesce si consegna la copia salvata, che lo dice nel nome del file.
"""
from __future__ import annotations

import importlib.util
import io
import json
import logging
import re
import threading
from datetime import date
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

log = logging.getLogger("quanto.documents")
BACKEND = Path(__file__).resolve().parents[2]
DOCS = BACKEND.parent / "docs"
DATA = BACKEND / "app" / "data"
FONTS = DATA / "fonts"
BASE_CHAPTER = 27                # ultimo capitolo del manuale già raccontato nel testo del dossier (31.27): quelli dopo entrano da soli
MONTHS = "gennaio febbraio marzo aprile maggio giugno luglio agosto settembre ottobre novembre dicembre".split()
FILES = {"riassunto": {"title": "Riassunto di QUANTO", "what": "Il documento breve: cosa fa QUANTO e perché conviene a uno studio.", "name": "QUANTO_riassunto",
                       "script": DOCS / "riassunto" / "build_riassunto.py", "saved": DATA / "docs" / "QUANTO_riassunto.pdf"},
         "dossier": {"title": "Dossier completo v5.0", "what": "Il documento lungo: ogni funzione, come lavora e cosa manca.", "name": "QUANTO_dossier",
                     "script": DOCS / "dossier" / "build_dossier.py", "saved": DATA / "docs" / "QUANTO_v4_2_documento_completo.pdf"}}
_cache: Dict[str, Tuple[date, bytes]] = {}
_lock = threading.Lock()


def it_date(d: date) -> str:
    return f"{d.day} {MONTHS[d.month - 1]} {d.year}"


def register_fonts() -> None:
    """DejaVu (licenza libera) sta nel repository: stesso PDF su ogni computer e sul server."""
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    if "Body" in pdfmetrics.getRegisteredFontNames():
        return
    for name, file in (("Mono", "DejaVuSansMono"), ("Body-B", "DejaVuSansCondensed-Bold"), ("Body-I", "DejaVuSansCondensed-Oblique"),
                       ("Body-BI", "DejaVuSansCondensed-BoldOblique"), ("Body", "DejaVuSansCondensed")):
        pdfmetrics.registerFont(TTFont(name, str(FONTS / f"{file}.ttf")))
    pdfmetrics.registerFontFamily("Body", normal="Body", bold="Body-B", italic="Body-I", boldItalic="Body-BI")


def chapters(after: int = 0) -> List[Dict[str, Any]]:
    """I capitoli del manuale con un numero maggiore di ``after``: titolo, data e righe di testo."""
    out: List[Dict[str, Any]] = []
    for ln in (DATA / "manuale_processi.md").read_text(encoding="utf-8").splitlines():
        m = re.match(r"## (\d+)\.\s+(.+?)(?:\s+\(([^()]*\d{4})\))?\s*$", ln)
        if m:
            out.append({"n": int(m.group(1)), "title": m.group(2), "date": m.group(3), "lines": []})
        elif ln.startswith("## "):
            out.append({"n": 0, "title": ln[3:], "date": None, "lines": []})
        elif out:
            out[-1]["lines"].append(ln)
    return [c for c in out if c["n"] > after]


def facts(live: bool = True) -> Dict[str, Any]:
    """I numeri dei documenti. ``live`` legge anche il database; se non risponde restano gli ultimi numeri salvati, con la loro data."""
    out = json.loads((DOCS / "dossier" / "facts.json").read_text(encoding="utf-8"))
    counted = DATA / "conteggi.json"                       # lo scrive il Dockerfile contando i test a ogni pubblicazione
    if counted.exists():
        out.update(json.loads(counted.read_text(encoding="utf-8")))
    out["today"] = it_date(date.today())
    last = chapters()[-1]
    out["last_change"] = f"«{last['title']}»" + (f" ({last['date']})" if last["date"] else "")
    from app.core.schema import MIGRATIONS
    out["migrations"] = len(MIGRATIONS)
    try:
        from main import app
        out["endpoints"] = sum(1 for p, ops in app.openapi()["paths"].items() if p.startswith("/api/v2") for k in ops if k in ("get", "post", "put", "patch", "delete"))
    except ImportError:                                    # fuori dal server (script lanciato altrove)
        pass
    if live:
        try:
            out.update(_database())
        except Exception:  # noqa: BLE001 - un numero non letto non deve togliere il documento: resta l'ultimo, con la sua data
            log.exception("Numeri del catalogo non letti")
    return out


def _database() -> Dict[str, Any]:
    """Solo numeri del catalogo, che sono pubblici: quanti studi, clienti o esecuzioni ci sono non si scrive in un documento che leggono tutti."""
    from app.core import bandi
    from app.core.db import connect
    s = bandi.catalog_stats()
    with connect() as conn:
        one = lambda q: int(conn.execute(q).fetchone()["c"])  # noqa: E731
        return {"tables": one("SELECT COUNT(*) c FROM information_schema.tables WHERE table_schema = current_schema() AND table_type = 'BASE TABLE' AND table_name <> 'schema_migrations'"),
                "catalog_total": s["total"], "catalog_open": s["open_dated"], "catalog_undated": s["undated"], "studied": s["studied"], "bandi": one("SELECT COUNT(*) c FROM bandi"),
                "rules": one("SELECT COUNT(*) c FROM rules"), "requirements": one("SELECT COUNT(*) c FROM requirements"), "sources": one("SELECT COUNT(*) c FROM bando_sources"),
                "online_on": it_date(date.today())}


def _load(script: Path):
    """Un modulo nuovo a ogni generazione: i costruttori tengono le pagine in una lista globale, che così non si mescola tra due richieste."""
    spec = importlib.util.spec_from_file_location(f"quanto_doc_{script.stem}", script)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def generate(key: str, live: bool = True) -> bytes:
    buf = io.BytesIO()
    _load(FILES[key]["script"]).render(buf, facts(live))
    return buf.getvalue()


def get(key: str) -> Tuple[str, bytes]:
    """Nome del file e PDF di oggi. KeyError se il documento non esiste."""
    f = FILES[key]
    today = date.today()
    with _lock:
        hit = _cache.get(key)
        if not hit or hit[0] != today:
            try:
                hit = _cache[key] = (today, generate(key))
            except Exception:  # noqa: BLE001 - meglio la copia salvata, dichiarata, che nessun documento
                log.exception("Documento %s non generato: consegno la copia salvata", key)
                return f"{f['name']}_copia_salvata.pdf", f["saved"].read_bytes()
    return f"{f['name']}_{today.isoformat()}.pdf", hit[1]


def listing() -> List[Dict[str, Optional[str]]]:
    last = chapters()[-1]
    return [{"key": k, "title": f["title"], "what": f["what"], "last_change": last["title"], "last_change_on": last["date"]} for k, f in FILES.items()]
