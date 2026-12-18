"""Dopo una correzione dei calcoli i budget salvati si rifanno da soli, con gli stessi valori. I certificati restano come sono."""
import json

from fastapi.testclient import TestClient

from app.core import budget_refresh, clients, events
from app.core.db import connect
from app.core.registry import Registry
from main import app

client = TestClient(app)
VOCE = {"item_id": "V1", "description": "Macchina", "category": "CAPITAL_ASSETS", "source_c_ref": "FATT-1", "amount_eur": 10000}
REGOLE = {"bando_id": "B-1", "bando_name": "Bando di prova", "rule_version_hash": "a8f3b129c9e840134012480a2"}


def _valida(project="PRJ-R", **extra):
    req = {"project_id": project, "grant_rules": REGOLE, "cost_items": [VOCE], **extra}
    r = client.post("/api/v2/budget/validate", json=req)
    assert r.status_code == 200, r.text
    return req, r.json()


def _vecchio(v, importo=1234.0):
    """Lo stesso risultato come lo avrebbe lasciato il motore di prima: altro importo, nessuna versione scritta."""
    v = json.loads(json.dumps(v))
    v["engine_version"], v["total_approved_eur"], v["items"][0]["computed_cost_eur"] = None, importo, importo
    return v


def test_un_budget_salvato_si_rifa_con_gli_stessi_valori_e_dice_che_cosa_e_cambiato():
    req, oggi = _valida()
    clients.put_state("local#1", "budget", {"request": req, "bandoId": "B-1", "validation": _vecchio(oggi)})
    prima = clients.get_state("local#1", "budget")
    assert budget_refresh.refresh_state("local#1") == "cambiato"
    dopo = clients.get_state("local#1", "budget")["value"]
    assert dopo["request"] == req and dopo["bandoId"] == "B-1" and dopo["validation"]["total_approved_eur"] == oggi["total_approved_eur"]
    assert dopo["validation"]["merkle_root"] == oggi["merkle_root"]
    assert dopo["refresh"]["before_eur"] == 1234.0 and dopo["refresh"]["after_eur"] == oggi["total_approved_eur"] and [i["item_id"] for i in dopo["refresh"]["items"]] == ["V1"]
    assert budget_refresh.refresh_state("local#1") == "nulla" and clients.get_state("local#1", "budget")["updated_at"] == prima["updated_at"]


def test_un_budget_invariato_non_mostra_avvisi_e_uno_che_oggi_non_si_legge_resta_com_era():
    req, oggi = _valida()
    clients.put_state("a#1", "budget", {"request": req, "validation": {**oggi, "engine_version": "vecchia"}})
    assert budget_refresh.refresh_state("a#1") == "invariato" and "refresh" not in clients.get_state("a#1", "budget")["value"]
    rotto = {"request": {**req, "cost_items": [{**VOCE, "amount_eur": "boh"}]}, "validation": _vecchio(oggi)}
    clients.put_state("a#2", "budget", rotto)
    assert budget_refresh.refresh_state("a#2") == "da_rivedere" and clients.get_state("a#2", "budget")["value"] == rotto
    clients.put_state("a#3", "budget", {"request": req, "validation": None})
    assert budget_refresh.refresh_state("a#3") == budget_refresh.refresh_state("a#4") == "nulla"


def test_un_budget_vecchio_con_persone_chiede_se_c_e_un_apprendista():
    persona = {"item_id": "P1", "description": "Addetta", "category": "PERSONNEL", "source_c_ref": "BP-1", "ccnl_code": "METALMECCANICA", "employee_level": "5", "ral_eur": 28000}
    req, oggi = _valida("PRJ-P", cost_items=[persona])
    for sc, versione, atteso in (("p#1", None, {"items": [], "ask_apprentices": True}), ("p#2", "dopo-il-16-12", None)):
        clients.put_state(sc, "budget", {"request": req, "validation": {**oggi, "engine_version": versione}})
        assert budget_refresh.refresh_state(sc) == "invariato" and clients.get_state(sc, "budget")["value"].get("refresh") == atteso


def test_un_budget_certificato_si_rifa_accanto_e_il_certificato_non_si_tocca():
    _, oggi = _valida("PRJ-CERT")
    vecchia = "ab" * 32
    with connect() as conn:                                                                    # la certificazione di allora, con i conti di allora
        conn.execute("UPDATE runs SET response_json=?, merkle_root=? WHERE project_id='PRJ-CERT'", (json.dumps({**_vecchio(oggi), "merkle_root": "0x" + vecchia}), "0x" + vecchia))
    prima = Registry.register("PRJ-CERT", vecchia)
    Registry.register("PRJ-SOLO-IMPRONTA", "cd" * 32)
    out = budget_refresh.run()
    assert out["certified"] == {"cambiato": 1, "senza_dati": 1}
    with connect() as conn:
        runs = conn.execute("SELECT merkle_root FROM runs WHERE project_id='PRJ-CERT' ORDER BY id").fetchall()
    assert [r["merkle_root"] for r in runs] == ["0x" + vecchia, oggi["merkle_root"]]
    assert Registry.lookup("PRJ-CERT") == prima and Registry.verify_chain(full=True).intact
    fatto = events.list_events(op="budget.refreshed")[0]
    assert fatto["project_id"] == "PRJ-CERT" and fatto["status"] == "OK"
    budget_refresh.run()                                                                       # una volta sola per versione del motore
    assert len(events.list_events(op=budget_refresh.DONE)) == 1


def test_all_avvio_il_server_rifa_i_budget_senza_che_nessuno_lo_chieda(monkeypatch):
    import threading
    monkeypatch.setenv("QUANTO_BUDGET_REFRESH", "1")
    with TestClient(app) as vivo:
        for t in threading.enumerate():
            if t.name == "budget-refresh":
                t.join(20)
        assert vivo.get("/api/v2/health").status_code == 200
    assert budget_refresh.last_report()["engine_version"] == budget_refresh.engine_version()
