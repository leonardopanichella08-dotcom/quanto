"""Quartier Generale (HQ): memoria del sistema, timeline, dossier, bandi e database.

Sicurezza: l'accesso richiede il login utente (``require_hq``, sempre verificato sul server) ed è riservato al
titolare dell'account quando ``QUANTO_OWNER_EMAIL`` è configurata (vedi ``app.core.users``), altrimenti a chi ha
ruolo MANAGER. Il titolare può leggere tutto e correggere/eliminare i dati (bandi, fonti, regole, righe del
database) tranne il registro firmato (append-only).
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import tempfile
import time
from collections import defaultdict
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from app.core import bandi, events
from app.core import access, auth, budget_refresh, campaigns, db, rules_guard, users
from app.core.db import connect
from app.core.operations import OPERATIONS
from app.core.registry import Registry, current_public_key



# tabelle consultabili (whitelist) e colonne pesanti da riassumere
TABLES = ["anchors", "bandi", "company_profiles", "company_financials", "bando_meta", "rules", "requirements", "bando_sources", "bando_files", "bando_tombstones", "events", "runs", "documents"]
HEAVY = {"runs": ("request_json", "response_json"), "bando_sources": ("text",), "bando_meta": ("meta",), "bando_files": ("data",)}




















# ------------------------------------------------------------------ panoramica
def _count(conn, table: str) -> int:
    return int(conn.execute(f"SELECT COUNT(*) c FROM {table}").fetchone()["c"])  # nome tabella dalla whitelist


def operation_stats() -> Dict[str, Dict[str, Any]]:
    with connect() as conn:
        rows = conn.execute("SELECT op, COUNT(*) n, COALESCE(SUM((status<>'OK')::int),0) errs, AVG(duration_ms)::float8 avg_ms, MAX(ts) last_ts FROM events GROUP BY op").fetchall()
    return {r["op"]: {"count": r["n"], "errors": int(r["errs"] or 0), "avg_ms": round(r["avg_ms"], 1) if r["avg_ms"] is not None else None, "last_ts": r["last_ts"]} for r in rows}


def operations_catalog() -> List[Dict[str, Any]]:
    stats = operation_stats()
    return [{**o, "stats": stats.get(o["id"], {"count": 0, "errors": 0, "avg_ms": None, "last_ts": None})} for o in OPERATIONS]


NIGHT_JOBS = {"catalog-refresh": "aggiornamento del catalogo", "catalog-describe": "fonti ufficiali e schede", "catalog-check": "controllo dei bandi chiusi"}
NIGHT_MAX_HOURS = 30          # un giorno più un margine: GitHub può partire con qualche ora di ritardo


def night_jobs(now: Optional[datetime] = None) -> Dict[str, Any]:
    """I lavori notturni sono partiti davvero? Conta solo ciò che è arrivato in fondo su questo server, non quello che dice GitHub."""
    now = now or datetime.now(timezone.utc)
    last: Dict[str, str] = {}
    with connect() as conn:
        for r in conn.execute("SELECT ts, details FROM events WHERE op='cron.run' ORDER BY id DESC LIMIT 400").fetchall():
            d = json.loads(r["details"]) if r["details"] else {}
            if not d.get("by_hand"):
                last.setdefault(d.get("job", ""), r["ts"])
    late = [label for job, label in NIGHT_JOBS.items()
            if job not in last or (now - datetime.fromisoformat(last[job].replace("Z", "+00:00"))).total_seconds() > NIGHT_MAX_HOURS * 3600]
    runs = [last[j] for j in NIGHT_JOBS if j in last]
    return {"ok": not late, "late": late, "last_ts": max(runs) if runs else None, "secret_configured": bool(os.getenv("CRON_SECRET"))}


def overview() -> Dict[str, Any]:
    bandi.ensure_seeded()
    with connect() as conn:
        size = db.db_size_bytes(conn)
        counts = {t: _count(conn, t) for t in TABLES}
        projects = conn.execute("SELECT COUNT(DISTINCT project_id) c FROM events WHERE project_id IS NOT NULL").fetchone()["c"]
        validations = conn.execute("SELECT COUNT(*) c FROM runs WHERE kind='VALIDATE'").fetchone()["c"]
        last_validation = conn.execute("SELECT ts FROM runs WHERE kind='VALIDATE' ORDER BY id DESC LIMIT 1").fetchone()
        docs_by_kind = {r["kind"]: r["n"] for r in conn.execute("SELECT kind, COUNT(*) n FROM documents GROUP BY kind").fetchall()}
        events_by_day = [dict(r) for r in conn.execute("SELECT substr(ts,1,10) AS day, COUNT(*) AS n FROM events GROUP BY 1 ORDER BY 1 DESC LIMIT 14").fetchall()]
    chain = Registry.verify_chain()
    key = current_public_key()
    return {
        "counts": counts, "projects": projects, "validations": validations, "last_validation_ts": last_validation["ts"] if last_validation else None,
        "documents_by_kind": docs_by_kind, "events_by_day": list(reversed(events_by_day)),
        "storage": {"engine": "PostgreSQL", "size_bytes": size, "volatile": False,
                    "note": "Database PostgreSQL esterno: i dati restano anche quando il server si riavvia."},
        "registry": {"intact": chain.intact, "entries": chain.entries, "head_hash": chain.head_hash, "key_id": key["key_id"], "is_dev_key": key["is_dev_key"]},
        "auth": {"required": auth.auth_required(), "users": users.count_users(), "managers": users.count_users("MANAGER")},
        "access": access.counts(),
        "campaigns_new": campaigns.new_count(),
        "budget_refresh": budget_refresh.last_report(),
        "rules_guard": rules_guard.last_report(),
        "night_jobs": night_jobs(),
        "operations": operations_catalog(),
        "recent_events": events.list_events(limit=12),
    }


# ------------------------------------------------------------------ dossier
def projects_index() -> List[Dict[str, Any]]:
    with connect() as conn:
        rows = conn.execute(
            "SELECT project_id, COUNT(*) n, MIN(ts) first_ts, MAX(ts) last_ts, STRING_AGG(DISTINCT bando_id, ',') bandi "
            "FROM events WHERE project_id IS NOT NULL GROUP BY project_id ORDER BY last_ts DESC").fetchall()
    return [{"project_id": r["project_id"], "events": r["n"], "first_ts": r["first_ts"], "last_ts": r["last_ts"],
             "bandi": [b for b in (r["bandi"] or "").split(",") if b]} for r in rows]


def _run_summary(row) -> Dict[str, Any]:
    resp = json.loads(row["response_json"])
    return {"id": row["id"], "ts": row["ts"], "kind": row["kind"], "bando_id": row["bando_id"], "merkle_root": row["merkle_root"],
            "status": resp.get("status"), "conformity_score": resp.get("conformity_score"), "total_requested_eur": resp.get("total_requested_eur"),
            "total_approved_eur": resp.get("total_approved_eur"), "net_cost_to_entity_eur": resp.get("net_cost_to_entity_eur"),
            "items": len(resp.get("items", []) or resp.get("allocation_plan", []) or [])}


def project_dossier(project_id: str) -> Dict[str, Any]:
    with connect() as conn:
        runs = conn.execute("SELECT * FROM runs WHERE project_id=? ORDER BY id", (project_id,)).fetchall()
        docs = conn.execute("SELECT * FROM documents WHERE project_id=? ORDER BY id", (project_id,)).fetchall()
    att = Registry.lookup(project_id)
    return {
        "project_id": project_id,
        "timeline": list(reversed(events.list_events(project_id=project_id, limit=500))),
        "runs": [_run_summary(r) for r in runs],
        "documents": [{k: d[k] for k in ("id", "ts", "kind", "name", "sha256", "size_bytes", "bando_id")} for d in docs],
        "registration": ({"seq": att.seq, "registered_at": att.registered_at, "merkle_root": "0x" + att.merkle_root, "entry_hash": att.entry_hash,
                          "key_id": att.key_id} if att else None),
    }


def bando_dossier(bando_id: str) -> Optional[Dict[str, Any]]:
    detail = bandi.get_bando_detail(bando_id)
    if detail is None:
        return None
    with connect() as conn:
        projects = conn.execute("SELECT project_id, COUNT(*) n, MAX(ts) last_ts FROM runs WHERE bando_id=? AND project_id IS NOT NULL GROUP BY project_id ORDER BY last_ts DESC", (bando_id,)).fetchall()
    return {**detail, "timeline": list(reversed(events.list_events(bando_id=bando_id, limit=300))), "projects": [dict(p) for p in projects]}


def documents_index(kind: Optional[str] = None, limit: int = 200) -> List[Dict[str, Any]]:
    with connect() as conn:
        if kind:
            rows = conn.execute("SELECT * FROM documents WHERE kind=? ORDER BY id DESC LIMIT ?", (kind, limit)).fetchall()
        else:
            rows = conn.execute("SELECT * FROM documents ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
    out = []
    for r in rows:
        d = dict(r)
        d["meta"] = json.loads(d["meta"]) if d.get("meta") else None
        out.append(d)
    return out


def get_run(run_id: int) -> Optional[Dict[str, Any]]:
    with connect() as conn:
        row = conn.execute("SELECT * FROM runs WHERE id=?", (run_id,)).fetchone()
    if row is None:
        return None
    return {"id": row["id"], "ts": row["ts"], "kind": row["kind"], "project_id": row["project_id"], "bando_id": row["bando_id"],
            "merkle_root": row["merkle_root"], "request": json.loads(row["request_json"]), "response": json.loads(row["response_json"])}


# ------------------------------------------------------------------ database (sola lettura)
def db_tables() -> List[Dict[str, Any]]:
    bandi.ensure_seeded()
    out = []
    with connect() as conn:
        for t in TABLES:
            cols = db.table_columns(conn, t)
            out.append({"name": t, "rows": _count(conn, t), "columns": cols})
    return out


def db_rows(table: str, limit: int = 50, offset: int = 0) -> Dict[str, Any]:
    if table not in TABLES:
        raise KeyError(table)
    limit = max(1, min(limit, 200))
    with connect() as conn:
        total = _count(conn, table)
        pk = db.pk_columns(conn, table)
        order = ", ".join(f"{c} DESC" for c in pk) if pk else "1"
        rows = conn.execute(f"SELECT * FROM {table} ORDER BY {order} LIMIT ? OFFSET ?", (limit, max(0, offset))).fetchall()
    heavy = HEAVY.get(table, ())
    out = []
    for r in rows:
        d = dict(r)
        d["_rowid"] = db.encode_rowid(pk, r)
        for col in heavy:
            if isinstance(d.get(col), (bytes, bytearray, memoryview)):
                d[col] = f"[file di {len(d[col]):,} byte]".replace(",", ".")
            elif col in d and d[col] is not None:
                text = str(d[col])
                d[col] = f"[{len(text)} caratteri] {text[:120]}…" if len(text) > 120 else text
        out.append(d)
    return {"table": table, "total": total, "limit": limit, "offset": offset, "rows": out}
