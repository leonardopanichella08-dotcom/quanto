"""Chi usa QUANTO: una riga per iscritto, per il Quartier Generale (solo il titolare la vede).

Da dicembre 2026 l'accesso è libero e tutto è gratuito: conta sapere chi entra e cosa fa. Ogni riga mette insieme dati che QUANTO conserva già
(account, accessi e operazioni registrate) più i token messi da parte con il Confronto, che varranno quando i token conteranno.
Niente IP né dati dei clienti degli studi: solo i dati che l'iscritto ha dato e quanto usa il prodotto.
"""
from __future__ import annotations

from typing import Any, Dict, List

from app.core import tokens, users
from app.core.db import connect


def overview() -> Dict[str, Any]:
    with connect() as conn:
        rows = [dict(r) for r in conn.execute("SELECT * FROM users ORDER BY created_at DESC").fetchall()]
        logins = {r["actor"]: (r["n"], r["last"]) for r in conn.execute(
            "SELECT actor, COUNT(*) n, MAX(ts) last FROM events WHERE op='auth.login' AND status<>'DENIED' AND actor LIKE 'user:%' GROUP BY actor").fetchall()}
        acts = {r["actor"]: (r["n"], r["last"]) for r in conn.execute(
            "SELECT actor, COUNT(*) n, MAX(ts) last FROM events WHERE actor LIKE 'user:%' AND op<>'auth.login' GROUP BY actor").fetchall()}
        works = {r["owner"]: r["n"] for r in conn.execute("SELECT owner, COUNT(*) n FROM clients WHERE NOT archived GROUP BY owner").fetchall()}
    later = tokens.saved_for_later()
    people: List[Dict[str, Any]] = []
    for r in rows:
        if users.is_owner(r["email"]):
            continue
        actor = f"user:{r['email']}"
        n_log, last_log = logins.get(actor, (0, None))
        n_act, last_act = acts.get(actor, (0, None))
        saved = later.get(int(r["id"]), {"tokens": 0.0, "published": 0})
        people.append({"id": r["id"], "name": r["name"], "email": r["email"], "phone": r["phone"], "studio": r["studio_name"], "role": r["role"], "active": r["active"],
                       "signed_up_at": r["created_at"], "privacy_accepted_at": r["privacy_accepted_at"], "source": r["signup_source"], "device": r["signup_device"],
                       "tutorial_seen": bool(r["tutorial_seen_at"]), "logins": n_log, "last_seen_at": max(filter(None, [last_log, last_act, r["last_login_at"]]), default=None),
                       "actions": n_act, "clients": works.get(actor, 0), "future_tokens": saved["tokens"], "published": saved["published"]})
    return {"people": people, "totals": {"people": len(people), "with_phone": sum(1 for p in people if p["phone"]),
                                         "active_7d": sum(1 for p in people if p["last_seen_at"] and p["last_seen_at"] >= _days_ago(7)),
                                         "future_tokens": tokens.n1(sum(p["future_tokens"] for p in people)), "published": sum(p["published"] for p in people)},
            "free": not tokens.charging()}


def _days_ago(n: int) -> str:
    from datetime import datetime, timedelta, timezone
    return (datetime.now(timezone.utc) - timedelta(days=n)).isoformat()
