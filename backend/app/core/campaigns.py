"""Richieste di campagna marketing tramite QUANTO: per ora si raccoglie solo la richiesta, la campagna la organizza il titolare."""
from __future__ import annotations

from typing import Any, Dict, List

from app.core import events
from app.core.db import connect

STATUSES = ("NUOVA", "IN_CORSO", "CHIUSA")


class CampaignError(ValueError):
    pass


def create(user: Dict[str, Any], audience: str, area: str, days: int, note: str = "") -> Dict[str, Any]:
    """I recapiti sono quelli del profilo in questo momento. Una sola richiesta aperta per studio."""
    if not (user.get("phone") or "").strip():
        raise CampaignError("Aggiungi il telefono dello studio e salva: serve a chi risponderà alla campagna")
    if not audience.strip() or not area.strip():
        raise CampaignError("Scrivi a chi ti rivolgi e in quale zona")
    if days not in (15, 30, 60, 90):
        raise CampaignError("Durata non valida")
    with connect() as conn:
        conn.lock(8_200_000 + user["id"])
        if conn.execute("SELECT 1 FROM campaign_requests WHERE user_id=? AND status<>'CHIUSA'", (user["id"],)).fetchone():
            raise CampaignError("Hai già una richiesta aperta")
        conn.execute("INSERT INTO campaign_requests (user_id, created_at, studio_name, email, phone, audience, area, days, note, status) VALUES (?,?,?,?,?,?,?,?,?,'NUOVA')",
                     (user["id"], events.now_iso(), user.get("studio_name") or user["name"], user["email"], user["phone"], audience.strip()[:300], area.strip()[:200], days, note.strip()[:1000]))
    events.record("campaign.request", "Nuova richiesta di campagna marketing", actor=f"user:{user['email']}")
    return mine(user["id"])[0]


def mine(user_id: int) -> List[Dict[str, Any]]:
    with connect() as conn:
        return [dict(r) for r in conn.execute("SELECT id, created_at, audience, area, days, note, status FROM campaign_requests WHERE user_id=? ORDER BY id DESC", (user_id,)).fetchall()]


def list_all() -> List[Dict[str, Any]]:
    with connect() as conn:
        return [dict(r) for r in conn.execute("SELECT * FROM campaign_requests ORDER BY CASE status WHEN 'NUOVA' THEN 0 WHEN 'IN_CORSO' THEN 1 ELSE 2 END, id DESC").fetchall()]


def new_count() -> int:
    with connect() as conn:
        return int(conn.execute("SELECT COUNT(*) c FROM campaign_requests WHERE status='NUOVA'").fetchone()["c"])


def set_status(request_id: int, status: str, actor: str) -> Dict[str, Any]:
    if status not in STATUSES:
        raise CampaignError("Stato non valido")
    with connect() as conn:
        r = conn.execute("UPDATE campaign_requests SET status=? WHERE id=? RETURNING *", (status, request_id)).fetchone()
    if r is None:
        raise KeyError(request_id)
    events.record("campaign.status", f"Richiesta di campagna {request_id}: {status}", actor=actor)
    return dict(r)
