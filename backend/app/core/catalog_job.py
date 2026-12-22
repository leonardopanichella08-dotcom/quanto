"""Stadio 1 — catalogazione continua (schema FKOS): il catalogo dei bandi si aggiorna da solo, senza che nessuno lo chieda.

Solo metadati (nome, ente, scadenza, link): nessuna regola e nessun numero vengono toccati qui. Le voci arrivano dai cataloghi
istituzionali: il file quotidiano di Incentivi Italia (``open_data``, ex incentivi.gov.it) e la mappa del sito di Invitalia; se c'è un modello linguistico collegato, per alcune pagine
per volta legge ente e scadenza, e ogni dato è accettato solo se la frase di origine compare davvero nella pagina.
Il lavoro periodico è lanciato da Vercel Cron (vedi vercel.json) su ``/api/v2/cron/catalog-refresh``.
"""
from __future__ import annotations

import hashlib
import logging
import re
import urllib.parse
from datetime import date, datetime, timedelta, timezone
from typing import Any, Dict, List

from app.core import catalog_meta, discovery, events, lifecycle, llm, open_check, open_data, research
from app.core.db import connect

logger = logging.getLogger("quanto.catalog")

_LEADING_YEAR = re.compile(r"^(19|20)\d{2}\b")


def _bando_id(url: str, title: str) -> str:
    slug = re.sub(r"[^A-Za-z0-9]+", "-", title).strip("-").upper()[:36] or "VOCE"
    return f"CAT-{slug}-{hashlib.sha1(url.encode()).hexdigest()[:6].upper()}"


def cleanup_stale(actor: str = "cron") -> Dict[str, Any]:
    """Elimina dal catalogo nazionale (mai dai bandi curati) le voci ormai certamente chiuse:
    misure locali «una tantum» il cui nome inizia con un anno passato (es. «2021 Bando...»),
    o con una scadenza passata — e solo se nessuno le ha mai toccate (nessuna ricerca avviata,
    nessun cliente le ha richieste): un bando su cui è già stato fatto del lavoro non si cancella mai in automatico."""
    this_year = date.today().year
    today_iso = date.today().isoformat()
    with connect() as conn:
        rows = conn.execute(
            "SELECT bando_id, name, issuer, deadline, source_url, closed_on, closed_why, catalog_meta FROM bandi WHERE bando_id LIKE 'CAT-%' AND catalog_status != 'CURATED' "
            "AND extraction_status = 'NOT_STARTED' AND requested_by_clients = 0"
        ).fetchall()
        stale = []
        for r in rows:
            name, deadline = r["name"] or "", r["deadline"]
            m = _LEADING_YEAR.match(name)
            by_name = bool(m) and int(m.group(0)[:4]) < this_year
            by_deadline = bool(deadline) and re.fullmatch(r"\d{4}-\d{2}-\d{2}", deadline) is not None and deadline < today_iso
            # Nessuna data dichiarata dalla pagina e il nome cita solo anni passati: nessuna prova che sia aperto, quindi chiuso.
            years = [int(y) for y in re.findall(r"\b(20[0-3]\d)\b", name)]
            undated = deadline in (None, "non indicata")
            by_old_year = undated and bool(years) and max(years) < this_year and (deadline == "non indicata" or "incentivitalia.gov.it" not in (r["source_url"] or ""))
            declared = '"official_state": "CHIUSO"' in (r["catalog_meta"] or "")
            if r["closed_on"] or declared or by_name or by_deadline or by_old_year:
                stale.append(r["bando_id"])
                why = r["closed_why"] or (f"La scadenza era il {open_check.it_date(deadline)}." if by_deadline else "La pagina ufficiale lo dà chiuso." if declared else "È una misura di un anno passato.")
                # il registro delle chiuse: così la voce non rientra la notte dopo dalla mappa del sito
                conn.execute("INSERT INTO closed_bandi (bando_id, name, issuer, source_url, closed_on, closed_why, removed_at) VALUES (?,?,?,?,?,?,?) ON CONFLICT (bando_id) DO UPDATE SET "
                             "closed_on=excluded.closed_on, closed_why=excluded.closed_why, removed_at=excluded.removed_at",
                             (r["bando_id"], name, r["issuer"], r["source_url"], r["closed_on"] or (deadline if by_deadline else None), why, events.now_iso()))
        if stale:
            placeholders = ",".join("?" * len(stale))
            for table in ("rules", "requirements", "bando_sources", "application_docs", "application_runs", "bandi"):
                conn.execute(f"DELETE FROM {table} WHERE bando_id IN ({placeholders})", stale)
    if stale:
        events.record("catalog.cleanup", f"Eliminate {len(stale)} voci del catalogo ormai chiuse (misure passate, mai toccate)", actor=actor,
                      details={"deleted": len(stale)})
    return {"deleted": len(stale)}


def recently_closed() -> set:
    """Gli indirizzi tolti perché chiusi nell'ultimo mese: non si reinseriscono. Dopo un mese la voce si riguarda, perché una misura può riaprire."""
    since = (datetime.now(timezone.utc) - timedelta(days=open_check.TOMBSTONE_DAYS)).isoformat()
    with connect() as conn:
        return {research.normalize_url(r["source_url"]) for r in conn.execute("SELECT source_url FROM closed_bandi WHERE source_url IS NOT NULL AND removed_at >= ?", (since,)).fetchall()}


def night_check(budget_s: float = 45.0, actor: str = "cron") -> Dict[str, Any]:
    """Il controllo di ogni notte: si rileggono le pagine ufficiali e i bandi chiusi escono dal catalogo. Chi ha già un lavoro su uno di questi lo ritrova, segnato come chiuso."""
    from app.core import budget_refresh, ccnl_sources, rules_guard
    loaded = ccnl_sources.ensure_all(actor)                  # anche le tabelle CCNL che mancano: si caricano dalle fonti ufficiali
    out = open_check.nightly(budget_s=budget_s, actor=actor)
    return {**out, "deleted": cleanup_stale(actor)["deleted"], "ccnl_loaded": loaded, "budgets": budget_refresh.run(), "rules_guard": rules_guard.run()}


def refresh(enrich: int = 15, actor: str = "cron") -> Dict[str, Any]:
    report: Dict[str, Any] = {"catalogs": {}, "inserted": 0, "enriched": 0, "errors": []}
    closed = recently_closed()
    report["national"] = open_data.try_sync(actor=actor)            # il catalogo nazionale, tutto, dal file ufficiale della notte
    if report["national"].get("error"):
        report["errors"].append(f"Incentivi Italia: {report['national']['error']}")
    report["inserted"] += report["national"].get("new", 0)
    for cat in discovery.CATALOGS:
        if cat.get("sitemap") is None and "sitemap" in cat:
            continue
        try:
            items = discovery.load_catalog(cat, force=True)
        except research.ResearchError as exc:
            report["errors"].append(f"{cat['name']}: {exc}")
            continue
        rows: List[tuple] = [(_bando_id(u, t), t.title()[:200], cat["name"], u, "CATALOGED", "NOT_STARTED") for u, t in items if research.normalize_url(u) not in closed]
        with connect() as conn:
            before = conn.execute("SELECT COUNT(*) c FROM bandi WHERE catalog_status='CATALOGED' AND bando_id LIKE 'CAT-%'").fetchone()["c"]
            conn.executemany("INSERT INTO bandi (bando_id, name, issuer, source_url, catalog_status, extraction_status) VALUES (?,?,?,?,?,?) ON CONFLICT (bando_id) DO NOTHING", rows)
            after = conn.execute("SELECT COUNT(*) c FROM bandi WHERE catalog_status='CATALOGED' AND bando_id LIKE 'CAT-%'").fetchone()["c"]
        report["catalogs"][cat["name"]] = {"listed": len(items), "new": after - before}
        report["inserted"] += after - before
    client = llm.get_client()
    if client is not None and enrich > 0:
        with connect() as conn:
            todo = conn.execute("SELECT bando_id, source_url, issuer FROM bandi WHERE bando_id LIKE 'CAT-%' AND deadline IS NULL AND issuer IN (?,?) ORDER BY bando_id LIMIT ?",
                                (discovery.CATALOGS[0]["name"], discovery.CATALOGS[1]["name"], enrich)).fetchall()
        for r in todo:
            try:
                doc = research.fetch_document(r["source_url"])
                meta = llm.extract_metadata(client, doc["text"])
            except Exception as exc:
                report["errors"].append(f"{r['bando_id']}: {type(exc).__name__}")
                continue
            with connect() as conn:
                conn.execute("UPDATE bandi SET name=COALESCE(?, name), issuer=COALESCE(?, issuer), deadline=COALESCE(?, deadline) WHERE bando_id=?",
                             (meta.get("name"), meta.get("issuer"), meta.get("deadline") or "non indicata", r["bando_id"]))
            report["enriched"] += 1
    report["lifecycle"] = lifecycle.scan_catalog(limit=60, budget_s=25.0)            # prima si leggono le date, poi si eliminano le voci chiuse
    report["described"] = catalog_meta.describe_batch(limit=200, workers=24, budget_s=25.0, actor=actor)
    report["deleted"] = cleanup_stale(actor)["deleted"]
    events.record("catalog.refresh", f"Catalogo aggiornato: {report['inserted']} voci nuove, {report['enriched']} arricchite, {report['deleted']} eliminate perché ormai chiuse"
                  + (f", {len(report['errors'])} errori" if report["errors"] else ""),
                  status="WARN" if report["errors"] and not report["inserted"] else "OK", actor=actor, details=report)
    return report
