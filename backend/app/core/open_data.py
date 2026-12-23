"""Il catalogo nazionale degli incentivi, letto tutto e ogni giorno dal file ufficiale del Ministero.

Fino al 24/11/2026 QUANTO apriva una per una le pagine di incentivi.gov.it. Quel sito ha chiuso: il portale è diventato www.incentivitalia.gov.it, gli indirizzi sono cambiati
e ogni lettura falliva, mentre le misure restavano proposte con la scritta «oggi la pagina non ha risposto». Il nuovo portale pubblica ogni notte un file con tutte le misure
e tutti i campi (licenza CC BY 4.0): chi può chiederle, che cosa danno, dove, quando aprono e chiudono. Qui lo si scarica intero, una volta sola, e si aggiorna il catalogo:

- una misura già nota si ritrova dall'indirizzo nuovo o dal nome, e conserva il suo lavoro (studio, regole, clienti che l'hanno chiesta);
- una misura chiusa esce; una nuova entra; una che non è più nel catalogo nazionale non si propone più (ma non si cancella);
- le parole dell'ente su chi può chiederla (``who``) e su che cosa dà (``gives``) si salvano intere: le giudica ``eligibility``.

Se il file non arriva o è monco non si tocca nulla, e dopo un giorno e mezzo le misure risultano «non lette»: non si propongono come adatte.
"""
from __future__ import annotations

import html as htmllib
import json
import logging
import os
import re
import threading
from datetime import date, datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Tuple

from app.core import events, research
from app.core.company_profile import REGIONS
from app.core.db import connect

logger = logging.getLogger("quanto.open_data")

SITE = "https://www.incentivitalia.gov.it"
FILE_URL = SITE + "/open-data/incentivi/OpenData_Incentivi.json"
PAGE = SITE + "/incentivo/{id}"
ISSUER = "Incentivi Italia"
OLD_HOST = "incentivi.gov.it"
DONE = "catalog.open_data"
MIN_RECORDS = 2_000              # meno di così il file è monco: non si tocca il catalogo
MAX_BYTES = 90_000_000
FRESH_H = 36                     # il file è di ogni notte: oltre un giorno e mezzo non vale più come «letto»
TEXT_MAX = 6_000                 # caratteri conservati di ogni parte della scheda

_LOCK = threading.Lock()
_PARTS = re.compile(r"^\s*(?:Cos['’]?\s?[èeÈ]'?)?\s*(?P<what>.*?)\s*A chi si rivolge\s*(?P<who>.*?)\s*(?:Cosa prevede\s*(?P<gives>.*))?$", re.S | re.I)
_HIDDEN = re.compile(r"da non pubblicare|bando di prova|\btest\b.{0,20}\bincentiv", re.I)


def is_national(url: Optional[str]) -> bool:
    return "incentivitalia.gov.it/" in (url or "").lower()


_SMALL = set("a ad al allo alla ai agli alle di del dello della dei degli delle da dal dallo dalla dai dagli dalle in nel nello nella nei negli nelle con su sul sulla sui sugli sulle per tra fra il lo la i gli le l un uno una e ed o d dell all nell sull dall".split())


def _clean(value: Any) -> str:
    return re.sub(r"[ \t\r\f\v]+", " ", htmllib.unescape(str(value or ""))).strip()


def _list(value: Any) -> List[str]:
    return [c for c in (_clean(v) for v in (value or [])) if c]


def region_name(text: str) -> str:
    """«Friuli-Venezia Giulia», «Valle d'Aosta/Vallée d'Aoste»: il nome con cui QUANTO chiama la regione."""
    key = lambda s: re.sub(r"[^a-z]", "", s.split("/")[0].lower())          # noqa: E731
    return next((r for r in REGIONS if key(r) == key(text)), text)


def _eur(x: float) -> str:
    return f"{x:,.2f}".replace(",", "§").replace(".", ",").replace("§", ".").removesuffix(",00") + " €"


def money_range(lo: Any, hi: Any) -> Optional[str]:
    lo, hi = float(lo or 0), float(hi or 0)
    if hi <= 0:
        return f"Almeno {_eur(lo)}" if lo > 0 else None         # 21/12: «progetti da almeno 7,5 milioni» è un requisito, prima si perdeva
    return f"Fino a {_eur(hi)}" if lo <= 0 or lo >= hi else f"Da {_eur(lo)} a {_eur(hi)}"


def _towns(value: Any) -> str:
    """I comuni in cui vale la misura. Chi li ha spuntati tutti non ne ha scelto nessuno."""
    towns = [t.strip() for v in _list(value) for t in re.split(r"[;,]", v) if t.strip()]
    return ", ".join(towns)[:6000] if len(towns) <= 300 else ""


def split_description(text: str) -> Dict[str, str]:
    """«Cos'è … A chi si rivolge … Cosa prevede …»: le tre parti della scheda, senza perderne una parola."""
    text = _clean(text)
    m = _PARTS.match(text)
    if not m:
        return {"what": text}
    return {k: v.strip() for k, v in m.groupdict().items() if v and v.strip()}


def record_meta(r: Dict[str, Any], today: str) -> Dict[str, Any]:
    """La scheda di una misura con le stesse chiavi usate da tutto il catalogo (``catalog_meta``). Ciò che l'ente non scrive resta assente."""
    from app.core import catalog_meta, lifecycle
    parts = split_description(r.get("Descrizione"))
    ateco = _clean(r.get("Codici_ATECO"))
    every = "tutti i settori" in ateco.lower()
    codes = [] if every else list(dict.fromkeys(re.findall(r"(?<![\d.])\d{2}(?:\.\d{1,2}){0,2}(?![\d.])", ateco)))
    opens, closes = r.get("Data_apertura") or None, r.get("Data_chiusura") or None
    meta = {
        "od": str(r["idBando"]), "read_v": catalog_meta.READ_VERSION, "title": _clean(r.get("Titolo"))[:240], "what_it_is": catalog_meta._sentences(parts.get("what", ""), 700),
        "who": parts.get("who", "")[:TEXT_MAX], "gives": parts.get("gives", "")[:TEXT_MAX], "note": _clean(r.get("Note_di_apertura_chiusura"))[:1500],
        "purpose": _list(r.get("Obiettivo_Finalita")), "form": list(dict.fromkeys(_list(r.get("Forma_agevolazione")))), "costs": _list(r.get("Costi_Ammessi")), "applicant_type": _list(r.get("Tipologia_Soggetto")),
        "sizes": _list(r.get("Dimensione_beneficiari")), "sectors": _list(r.get("Settore_Attivita")), "regions": list(dict.fromkeys(region_name(x) for x in _list(r.get("Regioni")) if x.lower() != "estero")),
        "municipalities": _towns(r.get("Comuni")), "special_areas": [x for x in _list(r.get("Ambito_territoriale")) if x.lower() != "non applicabile"],
        "spend_range": money_range(r.get("Spesa_Ammessa_Min"), r.get("Spesa_Ammessa_Max")), "benefit_range": money_range(r.get("Agevolazione_Concedibile_Min"), r.get("Agevolazione_Concedibile_Max")),
        "manager": _clean(r.get("Soggetto_Concedente") or r.get("Amministrazione_responsabile"))[:200], "official_url": _url(r.get("Link_istituzionale")), "apply_url": _url(r.get("Link_piattaforma_domande")),
        "ateco": ateco[:200], "ateco_codes": codes, "opens": opens, "closes": closes, "summary_source": "scheda ufficiale di Incentivi Italia",
    }
    out = {k: v for k, v in meta.items() if v not in (None, "", [])}
    out.update(ateco_all=every, state=lifecycle.classify(opens, closes, today), grant_signals=catalog_meta.MIN_GRANT_SIGNALS)
    return out


def _url(text: Any) -> Optional[str]:
    u = _clean(text)
    return u if re.match(r"https?://[^\s/]+\.[a-z]{2,}", u, re.I) and len(u) < 900 else None


def download() -> List[Dict[str, Any]]:
    raw, _final, _ctype = research.http_get(FILE_URL, max_bytes=MAX_BYTES, timeout=90.0, limited=False)
    records = json.loads(raw.decode("utf-8-sig"))
    good = [r for r in records if isinstance(r, dict) and r.get("idBando") and _clean(r.get("Titolo"))] if isinstance(records, list) else []
    if len(good) < MIN_RECORDS:
        raise research.ResearchError(f"Il file degli incentivi ha solo {len(good)} misure: non lo uso")
    return good


def _key(name: str) -> str:
    from app.core import relevance
    return re.sub(r"[^a-z0-9]+", "", relevance._fold(name))


def _words(name: str) -> Tuple[str, ...]:
    from app.core import relevance
    return tuple(w for w in re.findall(r"[a-z0-9]+", relevance._fold(name)) if w not in _SMALL)


def _match(rows: List[Any], records: List[Dict[str, Any]]) -> Dict[str, Dict[str, Any]]:
    """{bando già in catalogo: misura del file}. Prima l'indirizzo nuovo, poi il nome, solo se è di una misura sola (due annualità con lo stesso nome non si scambiano)."""
    by_url = {PAGE.format(id=r["idBando"]): r for r in records}
    by_name: Dict[str, List[Dict[str, Any]]] = {}
    for r in records:
        by_name.setdefault(_key(_clean(r["Titolo"])[:200]), []).append(r)
    by_words: Dict[Tuple[str, ...], List[Dict[str, Any]]] = {}
    for r in records:
        by_words.setdefault(_words(_clean(r["Titolo"])), []).append(r)
    out: Dict[str, Dict[str, Any]] = {}
    taken: Dict[str, str] = {}
    for row in sorted(rows, key=lambda x: not is_national(x["source_url"])):                  # prima chi ha già l'indirizzo nuovo
        rec = by_url.get(row["source_url"] or "")
        if rec is None and not is_national(row["source_url"]):
            same = by_name.get(_key((row["name"] or "")[:200]), [])
            same = same or by_words.get(_words(row["name"] or ""), [])                      # i vecchi nomi venivano dall'indirizzo, senza articoli e preposizioni
            rec = same[0] if len(same) == 1 else None
        if rec is not None and rec["idBando"] not in taken:
            out[row["bando_id"]], taken[rec["idBando"]] = rec, row["bando_id"]
    return out


def _facts(meta: Dict[str, Any], today: str) -> Tuple[Dict[str, Any], Optional[str], Optional[str]]:
    from app.core import open_check, relevance
    closes, opens = meta.get("closes"), meta.get("opens")
    body = [meta.get(k) or "" for k in ("who", "gives", "what_it_is")]
    facts = {"opens": opens if opens and opens > today else None, "closes": closes if closes and closes >= today else None, "first_come": open_check.first_come_in([meta.get("note") or "", *body]),
             "new_company": "SI" if relevance.new_company_fit(meta.get("title", ""), body) == "SI" else None, "od": True}
    closed = closes if closes and closes < today else None
    return {k: v for k, v in facts.items() if v is not None}, closed, f"La data di chiusura nel catalogo nazionale è il {open_check.it_date(closed)}." if closed else None


def sync(records: Optional[List[Dict[str, Any]]] = None, actor: str = "cron") -> Dict[str, Any]:
    """Scarica il file e porta il catalogo a oggi. Non cancella nessuna voce."""
    from app.core import catalog_job, catalog_meta
    records = download() if records is None else records
    today, now = date.today().isoformat(), events.now_iso()
    records = [r for r in records if not _HIDDEN.search(f"{r.get('Titolo')} {r.get('Descrizione')}")]
    with connect() as conn:
        rows = conn.execute("SELECT bando_id, name, source_url, extraction_status, requested_by_clients FROM bandi WHERE catalog_status <> 'CURATED' AND (source_url LIKE ? OR source_url LIKE ?)",
                            (f"%{OLD_HOST}/%", "%incentivitalia.gov.it/%")).fetchall()
    found = _match(rows, records)
    updates, inserts, used, closed_n = [], [], set(), 0
    for bid, r in found.items():
        used.add(r["idBando"])
        meta = record_meta(r, today)
        facts, closed, why = _facts(meta, today)
        closed_n += bool(closed)
        updates.append((meta["title"][:200], ISSUER, PAGE.format(id=r["idBando"]), meta.get("closes") or "non indicata", catalog_meta._sentences(meta.get("what_it_is") or meta["title"]),
                        json.dumps(meta, ensure_ascii=False), now, json.dumps(facts, ensure_ascii=False), now, closed, why, bid))
    for r in records:
        if r["idBando"] in used or (r.get("Data_chiusura") or "9999") < today:
            continue
        meta, url = record_meta(r, today), PAGE.format(id=r["idBando"])
        if not meta.get("closes") and _old(meta):                                   # senza data di chiusura e aperta da anni con un anno passato nel nome: nessuna prova che sia aperta
            continue
        facts, _closed, _why = _facts(meta, today)
        inserts.append((catalog_job._bando_id(url, meta["title"]), meta["title"][:200], ISSUER, meta.get("closes") or "non indicata", url, "CATALOGED", "NOT_STARTED",
                        catalog_meta._sentences(meta.get("what_it_is") or meta["title"]), json.dumps(meta, ensure_ascii=False), now, json.dumps(facts, ensure_ascii=False), now))
    lost = [r["bando_id"] for r in rows if r["bando_id"] not in found and r["extraction_status"] == "NOT_STARTED" and not r["requested_by_clients"]]
    with connect() as conn:
        if updates:
            conn.executemany("UPDATE bandi SET name=?, issuer=?, source_url=?, deadline=?, summary=?, catalog_meta=?, meta_at=?, open_facts=?, checked_at=?, closed_on=?, closed_why=?, "
                             "extraction_status=CASE WHEN extraction_status='REJECTED' THEN 'NOT_STARTED' ELSE extraction_status END WHERE bando_id=?", updates)
        if inserts:
            conn.executemany("INSERT INTO bandi (bando_id, name, issuer, deadline, source_url, catalog_status, extraction_status, summary, catalog_meta, meta_at, open_facts, checked_at) "
                             "VALUES (?,?,?,?,?,?,?,?,?,?,?,?) ON CONFLICT (bando_id) DO NOTHING", inserts)
        if lost:                                                                    # non è più nel catalogo nazionale: resta in memoria, non si propone
            conn.executemany("UPDATE bandi SET extraction_status='REJECTED' WHERE bando_id=?", [(b,) for b in lost])
    report = {"records": len(records), "updated": len(updates), "new": len(inserts), "closed": closed_n, "gone": len(lost)}
    events.record(DONE, f"Catalogo nazionale letto per intero: {report['records']} misure, {report['new']} nuove, {report['closed']} chiuse, {report['gone']} non più presenti", actor=actor, details=report)
    return report


def _old(meta: Dict[str, Any]) -> bool:
    years = [int(y) for y in re.findall(r"\b(20[0-3]\d)\b", meta.get("title", ""))]
    return bool(years) and max(years) < date.today().year


def last_sync() -> Optional[str]:
    with connect() as conn:
        r = conn.execute("SELECT MAX(ts) t FROM events WHERE op=? AND status='OK'", (DONE,)).fetchone()
    return r["t"] if r else None


def due(hours: float = 20) -> bool:
    last = last_sync()
    return not last or last < (datetime.now(timezone.utc) - timedelta(hours=hours)).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def try_sync(actor: str = "cron", only_if_due: bool = False) -> Dict[str, Any]:
    """Come ``sync``, ma un sito che non risponde non ferma gli altri lavori: l'errore resta scritto nel diario e si vede nel Quartier Generale."""
    if os.getenv("QUANTO_OPEN_DATA", "1") == "0" or only_if_due and not due():
        return {"skipped": True}
    try:
        return sync(actor=actor)
    except Exception as exc:  # noqa: BLE001
        why = str(exc)[:200] if isinstance(exc, research.ResearchError) else type(exc).__name__
        events.record(DONE, f"Il file nazionale degli incentivi non si è potuto leggere: {why}", actor=actor, status="WARN", details={"error": why})
        return {"error": why}


def ensure_fresh() -> None:
    """Prima di proporre qualcosa: se il file non è di oggi o di ieri si riscarica subito (una decina di secondi, una volta al giorno). Se il sito non risponde si riprova dopo dieci minuti."""
    if os.getenv("QUANTO_OPEN_DATA", "1") == "0" or not due(FRESH_H):
        return
    with connect() as conn:
        failed = conn.execute("SELECT MAX(ts) t FROM events WHERE op=? AND status<>'OK'", (DONE,)).fetchone()["t"]
    if failed and failed >= (datetime.now(timezone.utc) - timedelta(minutes=10)).replace(microsecond=0).isoformat().replace("+00:00", "Z"):
        return
    with _LOCK:                                          # due ricerche insieme: la seconda aspetta la prima e trova il lavoro fatto
        try_sync(actor="system", only_if_due=True)


def start_in_background() -> None:
    """All'avvio del server, se l'ultima lettura è di ieri o non c'è mai stata. ``QUANTO_OPEN_DATA=0`` lo spegne."""
    if os.getenv("QUANTO_OPEN_DATA", "1") == "0":
        return

    def work() -> None:
        try:
            try_sync(actor="system", only_if_due=True)
        except Exception as exc:                        # senza database il sito deve partire lo stesso
            logger.warning("lettura del catalogo nazionale rimandata: %s", type(exc).__name__)
    threading.Thread(target=work, name="open-data", daemon=True).start()
