"""Ricontrolla da dove vengono le regole pubblicate dei bandi e rimette «da confermare» quelle che non potevano essere pubblicate.

Le regole di un bando (percentuali, tetti) valgono per tutti gli studi. Fino al 18/12/2026 chi era solo iscritto poteva scriverle, oppure collegare al bando una pagina non ufficiale.
Chiuse le due strade, resta da guardare ciò che potrebbe essere già entrato. Qui:

- una regola decisa a mano da chi non gestisce QUANTO torna da confermare;
- una regola letta da un testo mandato da chi non gestisce QUANTO torna da confermare;
- una regola letta solo da pagine non ufficiali torna da confermare, e le frasi prese da quelle pagine tornano «da rivedere»;
- l'indirizzo ufficiale di un bando, se lo aveva scritto chi non gestisce QUANTO e non è il sito di un ente, si toglie: da solo renderebbe «ufficiale» tutto quel sito.

Non si cancella nulla: il valore resta scritto accanto alla regola e il titolare lo conferma o lo corregge dal Quartier Generale. Una regola da confermare non entra nei conti.
"""
from __future__ import annotations

import json
import logging
import os
import threading
from typing import Any, Dict, List, Optional, Set

from app.core import events, users
from app.core.db import connect

logger = logging.getLogger("quanto.rules_guard")
DONE = "rules.guard"
OUTSIDE = ("user:", "client:", "anonymous")             # chi arriva da fuori; gli altri nomi sono lavori interni («system», «pipeline»…)


def _managers(conn) -> Set[str]:
    rows = conn.execute("SELECT email, role FROM users").fetchall()
    return {f"user:{r['email']}" for r in rows if r["role"] == "MANAGER" or users.is_owner(r["email"])}


def _outsider(actor: str, managers: Set[str]) -> bool:
    return (actor or "").startswith(OUTSIDE) and actor not in managers


def _suspects(conn) -> Dict[str, Dict[str, str]]:
    """{bando: {regola: motivo}} delle regole pubblicate che non potevano esserlo."""
    from app.core import analysis
    managers = _managers(conn)
    reviewed: Dict[tuple, str] = {}                      # chi ha deciso per ultimo ogni regola
    sent: Dict[str, List[Dict[str, str]]] = {}           # regole pubblicate da testi mandati da fuori
    for e in conn.execute("SELECT op, actor, bando_id, details FROM events WHERE op IN ('ingestion.review', 'ingestion.extract') AND bando_id IS NOT NULL ORDER BY id").fetchall():
        d = json.loads(e["details"]) if e["details"] else {}
        if e["op"] == "ingestion.review" and d.get("rule_key"):
            reviewed[(e["bando_id"], d["rule_key"])] = e["actor"]
        elif e["op"] == "ingestion.extract" and isinstance(d.get("published"), dict) and _outsider(e["actor"], managers):
            sent.setdefault(e["bando_id"], []).append(d["published"])
    out: Dict[str, Dict[str, str]] = {}
    bandi = {r["bando_id"]: dict(r) for r in conn.execute("SELECT bando_id, source_url FROM bandi").fetchall()}
    labels: Dict[str, Dict[str, bool]] = {}              # di ogni bando, i nomi delle fonti in memoria e se sono ufficiali
    for s in conn.execute("SELECT bando_id, name, url, tier, origin FROM bando_sources").fetchall():
        mine = labels.setdefault(s["bando_id"], {})
        ok = analysis.is_official_source(dict(s), bandi.get(s["bando_id"]))
        for label in {analysis._label(dict(s)), analysis._label({**dict(s), "tier": "SECONDARIA"}), analysis._label({**dict(s), "tier": "UFFICIALE"})}:
            mine[label] = mine.get(label, False) or ok
    for r in conn.execute("SELECT bando_id, rule_key, value, origin, source_ref FROM rules WHERE status='PUBLISHED' AND origin <> 'CURATED_SOURCE'").fetchall():
        bid, key, known = r["bando_id"], r["rule_key"], labels.get(r["bando_id"], {})
        why = None
        if r["origin"] == "HUMAN_REVIEW":
            if r["source_ref"] != "Impostata dal manager" and _outsider(reviewed.get((bid, key), ""), managers):
                why = "decisa da chi non gestisce QUANTO"
        elif known.get(r["source_ref"] or "") is False:
            why = "letta da una pagina non ufficiale"
        elif not known.get(r["source_ref"] or "") and any(p.get(key) == r["value"] for p in sent.get(bid, [])):
            why = "letta da un testo mandato da chi non gestisce QUANTO"
        if not why and key == "contribution_rate_pct" and r["origin"] == "STRUCTURED_PARSING" and _own_share(conn, bid, r["value"]):
            why = "è la parte che deve mettere l'impresa, non il contributo dell'ente"
        if why:
            out.setdefault(bid, {})[key] = why
    out["__frasi__"] = {f"{bid}\n{label}": "" for bid, m in labels.items() for label, ok in m.items() if not ok}
    return out


def _own_share(conn, bando_id: str, value: str) -> bool:
    """La percentuale pubblicata compare nei testi solo come «contributo proprio dell'impresa» (il 25% del Fondo Salvaguardia era diventato un finto 25% a fondo perduto)."""
    from app.core import benefit_extract, ingestion
    own = other = False
    pattern = next(p for k, p, _c in ingestion.PROSE_PATTERNS if k == "contribution_rate_pct")
    for s in conn.execute("SELECT text FROM bando_sources WHERE bando_id=? AND text IS NOT NULL", (bando_id,)).fetchall():
        for m in pattern.finditer(s["text"]):
            if ingestion._pct(m.group(1)) == value:
                mine = bool(benefit_extract.OWN_SHARE.search(m.group(0)))
                own, other = own or mine, other or not mine
    return own and not other


def _foreign_addresses(conn) -> List[Dict[str, str]]:
    """I bandi la cui pagina ufficiale l'ha scritta per ultimo chi non gestisce QUANTO, se non è di un ente riconosciuto."""
    from app.core import official_sources
    managers, last = _managers(conn), {}
    for e in conn.execute("SELECT actor, bando_id FROM events WHERE op='ingestion.catalog' AND bando_id IS NOT NULL ORDER BY id").fetchall():
        last[e["bando_id"]] = e["actor"]
    out = []
    for bid in [b for b, actor in last.items() if _outsider(actor, managers)]:
        row = conn.execute("SELECT source_url, catalog_status FROM bandi WHERE bando_id=?", (bid,)).fetchone()
        if row and row["source_url"] and row["catalog_status"] != "CURATED" and not official_sources.is_official_for(row["source_url"]):
            out.append({"bando_id": bid, "source_url": row["source_url"]})
    return out


def last_report() -> Optional[Dict[str, Any]]:
    with connect() as conn:
        r = conn.execute("SELECT ts, details FROM events WHERE op=? ORDER BY id DESC LIMIT 1", (DONE,)).fetchone()
    return {"ts": r["ts"], **json.loads(r["details"])} if r and r["details"] else None


def run() -> Dict[str, Any]:
    """Il controllo completo. Si può ripetere: la seconda volta non trova più nulla, e non scrive altro nel diario se il risultato non è cambiato."""
    from app.core.archive import _refresh_status
    with connect() as conn:
        addresses = _foreign_addresses(conn)                 # prima gli indirizzi: da quelli dipende se una fonte è ufficiale
        for a in addresses:
            conn.execute("UPDATE bandi SET source_url=NULL WHERE bando_id=?", (a["bando_id"],))
        found = _suspects(conn)
        phrases = found.pop("__frasi__")
        n_req = 0
        for k in phrases:
            bid, label = k.split("\n", 1)
            n_req += conn.execute("UPDATE requirements SET kind='DA_REVISIONARE' WHERE bando_id=? AND source_ref=? AND origin='STRUCTURED_PARSING' AND kind<>'DA_REVISIONARE'", (bid, label)).rowcount
        rules = []
        for bid, keys in found.items():
            for key, why in keys.items():
                row = conn.execute("SELECT value FROM rules WHERE bando_id=? AND rule_key=? AND status='PUBLISHED'", (bid, key)).fetchone()
                if row is None:
                    continue
                conn.execute("UPDATE rules SET status='PENDING_REVIEW', value=NULL, passes=? WHERE bando_id=? AND rule_key=?", (json.dumps([row["value"]]), bid, key))
                rules.append({"bando_id": bid, "rule_key": key, "value": row["value"], "why": why})
            _refresh_status(conn, bid)
    out = {"suspended": len(rules), "phrases": n_req, "bandi": len({r["bando_id"] for r in rules}), "rules": rules[:60], "addresses": addresses[:60]}
    last = last_report()
    if rules or n_req or addresses or last is None:
        events.record(DONE, f"Controllo delle regole dei bandi: {len(rules)} rimesse da confermare, {n_req} frasi da rivedere, {len(addresses)} indirizzi tolti" if rules or n_req or addresses else "Controllo delle regole dei bandi: tutto a posto",
                      actor="system", status="WARN" if rules or n_req or addresses else "OK", details=out)
    return out


def start_in_background() -> None:
    """All'avvio del server, senza farlo aspettare. ``QUANTO_RULES_GUARD=0`` lo spegne."""
    if os.getenv("QUANTO_RULES_GUARD", "1") == "0":
        return

    def work() -> None:
        try:
            run()
        except Exception as exc:                        # senza database il sito deve partire lo stesso: si riprova di notte
            logger.warning("controllo delle regole rimandato: %s", type(exc).__name__)
    threading.Thread(target=work, name="rules-guard", daemon=True).start()
