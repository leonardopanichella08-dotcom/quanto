"""Rifà i budget già salvati quando cambiano le regole di calcolo, con gli stessi valori scritti dallo studio.

Un budget salvato porta con sé il risultato del giorno in cui fu controllato. Se poi il motore viene corretto (16/12/2026: apprendisti, occasionali, IVA indetraibile…)
quel risultato resta vecchio finché qualcuno non tocca una voce. Qui lo si rifà da soli: stesse voci, stesse regole del bando, stessa data delle tabelle ufficiali.

- **Budget dei lavori**: si aggiornano al loro posto, e chi li apre legge che cosa è cambiato.
- **Budget certificati**: si salva accanto il calcolo nuovo. Il certificato non si tocca: il registro è in sola aggiunta e racconta ciò che fu certificato quel giorno.

Un budget che con le regole di oggi non si può leggere (manca un dato) resta com'era e si conta a parte: non si inventa il dato.
"""
from __future__ import annotations

import json
import logging
import os
import threading
from typing import Any, Dict, List, Optional

from pydantic import ValidationError

from app.core import events
from app.core.db import connect
from app.core.deterministic_engine import engine_version
from app.core.registry import Registry
from app.models.schemas import BudgetValidationRequest

logger = logging.getLogger("quanto.budget_refresh")
DONE = "budget.refresh"


def _ready(request: Dict[str, Any]) -> Dict[str, Any]:
    """Come la pagina del Budget: una persona senza RAL resta nell'elenco ma non entra nel calcolo."""
    def ok(it: Dict[str, Any]) -> bool:
        try:
            return it.get("category") != "PERSONNEL" or float(it.get("ral_eur") or 0) > 0
        except (TypeError, ValueError):
            return True                                                     # un valore strano lo giudica il modello, non lo si scarta in silenzio
    return {**request, "cost_items": [it for it in request.get("cost_items") or [] if ok(it)]}


def _recompute(request: Dict[str, Any], old: Dict[str, Any], day: str) -> Dict[str, Any]:
    """Il calcolo di oggi sugli stessi valori, con le tabelle ufficiali del giorno del primo calcolo: così cambia solo ciò che dipende dalle regole."""
    from app.core.budget_service import validate_budget
    body = BudgetValidationRequest.model_validate({**_ready(request), "reference_date": request.get("reference_date") or old.get("reference_date") or day})
    return validate_budget(body, llm=_Silent()).model_dump(mode="json")


class _Silent:
    """Nessun modello linguistico a pagamento per un ricalcolo automatico: il riassunto si scrive con il testo fisso."""
    def complete(self, system: str, user: str) -> str:
        raise RuntimeError("non usato nei ricalcoli")


def difference(old: Dict[str, Any], new: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """Che cosa è cambiato nei conti, o ``None``. Non conta l'impronta: cambia anche solo per una frase riscritta."""
    before = {i["item_id"]: i for i in old.get("items") or []}
    items = [{"item_id": i["item_id"], "before_eur": before[i["item_id"]].get("computed_cost_eur"), "after_eur": i["computed_cost_eur"],
              "before_status": before[i["item_id"]].get("status"), "after_status": i["status"]}
             for i in new["items"] if i["item_id"] in before
             and (before[i["item_id"]].get("computed_cost_eur") != i["computed_cost_eur"] or before[i["item_id"]].get("status") != i["status"])]
    if not items and all(old.get(k) == new[k] for k in ("total_approved_eur", "status")):
        return None
    return {"before_eur": old.get("total_approved_eur"), "after_eur": new["total_approved_eur"], "before_status": old.get("status"), "after_status": new["status"], "items": items}


def refresh_state(scope: str) -> str:
    """Il budget salvato di un lavoro. Ritorna «nulla» (non c'è, o è già di oggi), «invariato», «cambiato» o «da_rivedere»."""
    with connect() as conn:
        r = conn.execute("SELECT value, updated_at FROM client_state WHERE scope=? AND key='budget'", (scope,)).fetchone()
    value = json.loads(r["value"]) if r else None
    old = value.get("validation") if isinstance(value, dict) else None
    if not old or not value.get("request") or old.get("engine_version") == engine_version():
        return "nulla"
    try:
        new = _recompute(value["request"], old, r["updated_at"][:10])
    except (ValidationError, ValueError):
        return "da_rivedere"
    diff = difference(old, new)
    note = diff
    if not old.get("engine_version") and any(i.get("category") == "PERSONNEL" and i.get("contract_type") in (None, "PERMANENT") for i in value["request"]["cost_items"]):
        # prima del 16/12/2026 «apprendista» non si poteva scegliere: un apprendista è scritto come tempo indeterminato e costa troppo. Dai valori non si capisce: si chiede
        note = {**(diff or {"items": []}), "ask_apprentices": True}
    value = {**value, "validation": new, **({"refresh": note} if note else {})}
    with connect() as conn:                                                 # solo se nel frattempo lo studio non ha salvato altro: il suo lavoro vince sempre
        done = conn.execute("UPDATE client_state SET value=? WHERE scope=? AND key='budget' AND updated_at=?", (json.dumps(value, ensure_ascii=False), scope, r["updated_at"])).rowcount
    return "nulla" if not done else "cambiato" if diff else "invariato"


def refresh_registered(merkle_root: str) -> str:
    """Un budget certificato: il calcolo di oggi si salva come esecuzione nuova dello stesso progetto. Il registro non si tocca."""
    with connect() as conn:
        r = conn.execute("SELECT * FROM runs WHERE kind='VALIDATE' AND merkle_root IN (?,?) ORDER BY id DESC LIMIT 1", (merkle_root, "0x" + merkle_root)).fetchone()
    if r is None:
        return "senza_dati"                                                 # registrata solo l'impronta: i valori non sono mai passati da qui
    request, old = json.loads(r["request_json"]), json.loads(r["response_json"])
    if old.get("engine_version") == engine_version():
        return "nulla"
    if request.get("truncated") or old.get("truncated"):
        return "senza_dati"
    try:
        new = _recompute(request, old, r["ts"][:10])
    except (ValidationError, ValueError):
        return "da_rivedere"
    diff = difference(old, new)
    if diff is None:
        return "invariato"
    with connect() as conn:
        if conn.execute("SELECT 1 FROM runs WHERE kind='VALIDATE' AND project_id=? AND merkle_root=?", (r["project_id"], new["merkle_root"])).fetchone():
            return "cambiato"                                               # già rifatto da un altro server o in un giro interrotto
    run_id = events.save_run("VALIDATE", r["project_id"], r["bando_id"], request, new, new["merkle_root"], owner=r["owner"])
    events.record("budget.refreshed", "Budget certificato rifatto con le regole di oggi: il certificato di allora resta nel registro", project_id=r["project_id"], bando_id=r["bando_id"],
                  actor="system", run_id=run_id, details={**diff, "certified_root": "0x" + merkle_root, "merkle_root": new["merkle_root"]})
    return "cambiato"


def last_report() -> Optional[Dict[str, Any]]:
    with connect() as conn:
        r = conn.execute("SELECT ts, details FROM events WHERE op=? ORDER BY id DESC LIMIT 1", (DONE,)).fetchone()
    return {"ts": r["ts"], **json.loads(r["details"])} if r and r["details"] else None


def run() -> Dict[str, Any]:
    """Tutti i budget salvati, una volta per ogni versione del motore. Si può interrompere e ripetere: ogni budget si salva per conto suo."""
    last = last_report()
    if last and last.get("engine_version") == engine_version():
        return last
    with connect() as conn:
        scopes: List[str] = [r["scope"] for r in conn.execute("SELECT scope FROM client_state WHERE key='budget' ORDER BY scope").fetchall()]
    out: Dict[str, Any] = {"engine_version": engine_version(), "saved": {}, "certified": {}}
    for group, work, keys in (("saved", refresh_state, scopes), ("certified", refresh_registered, [a.merkle_root for a in Registry.entries()])):
        for key in keys:
            try:
                esito = work(key)
            except Exception as exc:                                        # un budget rovinato non deve fermare gli altri
                logger.warning("ricalcolo non riuscito: %s", type(exc).__name__)
                esito = "da_rivedere"
            out[group][esito] = out[group].get(esito, 0) + 1
    events.record(DONE, f"Budget rifatti con le regole di oggi: {len(scopes)} salvati, {sum(out['certified'].values())} certificati", actor="system", details=out)
    return out


def start_in_background() -> None:
    """All'avvio del server, senza farlo aspettare. ``QUANTO_BUDGET_REFRESH=0`` lo spegne."""
    if os.getenv("QUANTO_BUDGET_REFRESH", "1") == "0":
        return

    def work() -> None:
        try:
            run()
        except Exception as exc:                                            # senza database il sito deve partire lo stesso: si riprova di notte
            logger.warning("ricalcolo dei budget rimandato: %s", type(exc).__name__)
    threading.Thread(target=work, name="budget-refresh", daemon=True).start()
