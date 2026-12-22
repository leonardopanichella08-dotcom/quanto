"""60 prove di utenti veri sui requisiti (21/12/2026): ogni prova è uno studio che si iscrive come sul sito, crea il cliente, scrive il profilo, apre la verifica
dei requisiti di una misura e prova a fare il budget. L'esito atteso è scritto a mano in ``sessanta_casi.ATTESI`` (sei imprese × dieci misure).

Per ogni prova si controlla:
1. il verdetto (adatto, da confermare, non adatto) e il requisito che decide;
2. un bando non adatto non apre il budget («non può chiedere»), uno adatto o da confermare sì (qui si ferma solo perché manca il bilancio);
3. da confermare: se lo studio risponde «sì» a ogni requisito aperto diventa adatto; se risponde «no» al primo diventa non adatto;
4. le risposte di uno studio non si vedono in un altro studio con la stessa impresa."""
import pytest
from fastapi.testclient import TestClient

from app.core import users
from app.core.db import connect
from main import app
from tests.sessanta_casi import ATTESI, IMPRESE, MISURE, VERDETTO
from tests.test_ammissione import sincronizza

client = TestClient(app, raise_server_exceptions=False)
PW, TITOLARE = "Una-Password-Robusta-42", "titolare@sessanta.test"


@pytest.fixture
def sito(monkeypatch):
    """Come su quantoeu.it: accesso richiesto, iscrizioni libere."""
    for k, v in {"QUANTO_AUTH_REQUIRED": "1", "QUANTO_OPEN_SIGNUP": "1", "QUANTO_OWNER_EMAIL": TITOLARE, "QUANTO_SIGNUPS_PER_HOUR": "0"}.items():
        monkeypatch.setenv(k, v)
    users.create_user(TITOLARE, "Titolare", PW, "MANAGER", actor="test")
    sincronizza(*MISURE.values())
    return monkeypatch


def studio(email):
    r = client.post("/api/v2/auth/register", json={"email": email, "name": "Studio", "password": PW, "privacy": True})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def cliente(h, impresa):
    r = client.post("/api/v2/clients", json={"name": f"Cliente {impresa}"}, headers=h)
    assert r.status_code in (200, 201), r.text
    h = {**h, "X-Client-Id": str(r.json()["id"])}
    dati = IMPRESE[impresa]
    assert client.put("/api/v2/profile", json={"fields": dati["campi"]}, headers=h).status_code == 200
    if dati.get("bilancio"):
        r = client.put("/api/v2/profile/financials/2025", json={"values": dati["bilancio"]}, headers=h)
        assert r.status_code == 200, r.text
    return h


def scheda(nome):
    with connect() as conn:
        return conn.execute("SELECT bando_id FROM bandi WHERE name=?", (nome,)).fetchone()["bando_id"]


def verifica(h, bid):
    r = client.post("/api/v2/profile/admission", json={"bando_id": bid}, headers=h)
    assert r.status_code == 200, r.text
    return r.json()


def rispondi(h, bid, sig, risposta):
    r = client.post("/api/v2/profile/admission/confirm", json={"bando_id": bid, "sig": sig, "answer": risposta}, headers=h)
    assert r.status_code == 200, r.text
    return r.json()


@pytest.mark.parametrize("impresa, misura", sorted(ATTESI), ids=[f"{i}-{m}" for i, m in sorted(ATTESI)])
def test_una_prova_di_utente(sito, impresa, misura):
    atteso, decide = ATTESI[(impresa, misura)]
    h = cliente(studio(f"{impresa}.{misura}@studio.test".replace("_", "-")), impresa)
    bid = scheda(MISURE[misura]["Titolo"])
    v = verifica(h, bid)
    righe = {r["id"]: r for r in v["requirements"]}
    assert v["verdict"] == VERDETTO[atteso], (v["verdict"], righe)
    assert decide in righe, (decide, list(righe))

    budget = client.post("/api/v2/profile/template", json={"bando_id": bid, "scale_pct": 40}, headers=h)
    if atteso == "NO":
        assert v["can_budget"] is False and v["failed"] >= 1
        assert righe[decide]["result"] == "FAIL" or any(r["result"] == "FAIL" for r in righe.values())
        assert budget.status_code == 422 and "non può chiedere" in budget.text                  # il budget non si prepara: la domanda verrebbe respinta
        return
    assert v["can_budget"] is True and "non può chiedere" not in budget.text                    # si ferma più avanti (manca il bilancio), non sui requisiti
    if atteso == "SI":
        assert v["pending"] == 0 and righe[decide]["result"] == "OK"
        return

    aperti = [r for r in v["requirements"] if r["result"] == "UNKNOWN" and r["confirmable"]]
    assert aperti and righe[decide]["result"] == "UNKNOWN"
    altro = cliente(studio(f"altro.{impresa}.{misura}@studio.test".replace("_", "-")), impresa)
    dopo = v
    for r in aperti:
        dopo = rispondi(h, bid, r["sig"], "SI")
    assert dopo["verdict"] == "ADATTO" and dopo["pending"] == 0                                 # lo studio ha confermato tutto: ora si consiglia
    assert verifica(altro, bid)["verdict"] == "DA_CONFERMARE"                                  # un altro studio non vede le risposte del primo
    no = rispondi(h, bid, aperti[0]["sig"], "NO")
    assert no["verdict"] == "NON_ADATTO" and no["can_budget"] is False
    bloccato = client.post("/api/v2/profile/template", json={"bando_id": bid, "scale_pct": 40}, headers=h)
    assert bloccato.status_code == 422 and "non può chiedere" in bloccato.text


def test_le_prove_sono_sessanta_e_coprono_tutte_le_imprese_e_le_misure():
    assert len(ATTESI) == 60 and {i for i, _ in ATTESI} == set(IMPRESE) and {m for _, m in ATTESI} == set(MISURE)
    esiti = [a for a, _ in ATTESI.values()]
    assert {"NO", "CONFERMA", "SI"} <= set(esiti)
