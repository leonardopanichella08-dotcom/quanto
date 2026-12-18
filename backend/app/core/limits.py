"""Quante operazioni pesanti può chiedere uno studio in un'ora.

Da quando l'accesso è libero, cercare, scaricare e studiare bandi consuma la rete e la memoria di tutti. I limiti sono larghi: chi lavora non li incontra, uno script che gira da solo sì.
Si contano le operazioni già scritte nel diario, quindi valgono anche con più server accesi insieme.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from app.core import events

PER_HOUR = {"bando.research.search": 80, "bando.research.confirm": 80, "bando.research.fetch": 400, "bando.research.analyze": 80, "bando.pipeline": 60, "bando.application": 80, "catalog.read_more": 60}


class TooMany(Exception):
    """L'operazione è giusta, ma è stata chiesta troppe volte nell'ultima ora."""


def check(op: str, actor: str) -> None:
    since = (datetime.now(timezone.utc) - timedelta(hours=1)).replace(microsecond=0).isoformat().replace("+00:00", "Z")
    if events.count_events_since(op, actor, since) >= PER_HOUR[op]:
        raise TooMany("Hai chiesto questa operazione troppe volte nell'ultima ora. Riprova tra poco: il lavoro fatto finora è salvato.")
