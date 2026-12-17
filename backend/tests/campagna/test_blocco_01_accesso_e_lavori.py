"""Blocco 1 (prove 1-100): registrazione, accesso, ruoli, sicurezza e separazione tra lavori e studi."""
import base64
import json
import time

import psycopg
import pytest
from fastapi.testclient import TestClient

from app.core import auth, users
from app.core.db import connect
from main import app
from tests.campagna.conftest import TITOLARE
from tests.campagna.profili import PASSWORD, esegui, prove

client = TestClient(app)
NUOVA = "Nuova-Password-Robusta-77"


def iscrivi(u, **extra):
    corpo = {"email": u.email, "name": u.nome, "password": PASSWORD, "studio_name": f"Studio {u.nome}", "privacy": True, "source": "campagna", **extra}
    return client.post("/api/v2/auth/register", json=corpo)


def sessione(u):
    r = iscrivi(u)
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def lavoro(h, nome):
    r = client.post("/api/v2/clients", json={"name": nome}, headers=h)
    assert r.status_code == 201, r.text
    return {**h, "X-Client-Id": str(r.json()["id"])}


def entra(u, password=PASSWORD):
    return client.post("/api/v2/auth/login", json={"email": u.email, "password": password})


def titolare():
    try:
        users.create_user(TITOLARE, "Titolare", PASSWORD, "MANAGER", actor="test")
    except users.UserError:
        pass
    return {"Authorization": f"Bearer {users.issue_token(users.authenticate(TITOLARE, PASSWORD))['access_token']}"}


# ------------------------------------------------------------------------------------------------ scenari
def registrazione_libera(utenti, v):
    """Chi si iscrive entra subito come utente normale, anche se scrive l'e-mail in maiuscolo; password deboli, e-mail sbagliate e doppioni si rifiutano, e nessuno si prende l'account del titolare."""
    scritture = (str, str.upper, lambda e: f"  {e} ", str.title)
    for u in utenti:
        r = iscrivi(u, email=scritture[v % 4](u.email))
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["user"]["email"] == u.email and d["user"]["role"] == "USER" and d["user"]["is_owner"] is False and d["pending"] is False
        h = {"Authorization": f"Bearer {d['access_token']}"}
        assert client.get("/api/v2/auth/me", headers=h).json()["email"] == u.email
        assert client.get("/api/v2/hq/overview", headers=h).status_code == 403
        doppia = iscrivi(u, email=u.email.upper())
        assert doppia.status_code == 422 and "access_token" not in doppia.text                    # una seconda registrazione non apre l'account di un altro
    deboli = ("corta", "aaaaaaaaaaaaaaa", "password1234", f"Debole{v}-2026-x", "solamentelettere", "", "123456789012")
    for pw in deboli:
        assert iscrivi(utenti[0], email=f"debole{v}@campagna.test", password=pw).status_code == 422, pw
    assert iscrivi(utenti[0], email=f"senza{v}@campagna.test", privacy=False).status_code == 422
    assert iscrivi(utenti[0], email=TITOLARE).status_code == 422
    for email in ("senzachiocciola", "a@b", "a b@c.it", "", "@campagna.test"):
        assert iscrivi(utenti[0], email=email).status_code == 422, email


def tentativi_di_accesso(utenti, v):
    """Cinque password sbagliate bloccano quell'account per un po' e solo quello; a un'e-mail mai iscritta si risponde come a una password sbagliata, così non si scopre chi è cliente."""
    vittima, vicino, altro = utenti
    for u in (vittima, vicino):
        sessione(u)
    sbagli = 1 + v % 4                                                                            # sotto la soglia si rientra e il conto riparte da zero
    for _ in range(sbagli):
        assert entra(vittima, "Password-Sbagliata-1").status_code == 401
    assert entra(vittima).status_code == 200
    esiti = [entra(vittima, f"Password-Sbagliata-{k}").status_code for k in range(users.MAX_FAILURES)]
    assert esiti[:-1] == [401] * (users.MAX_FAILURES - 1) and esiti[-1] == 429
    chiuso = entra(vittima)                                                                       # la password giusta non basta finché dura il blocco
    assert chiuso.status_code == 429 and int(chiuso.headers["Retry-After"]) > 0 and "minuti" in chiuso.json()["detail"]
    assert entra(vicino).status_code == 200                                                       # il blocco riguarda un solo account
    ignoto = entra(altro)                                                                         # non registrato: stessa risposta di una password sbagliata
    assert ignoto.status_code == 401 and ignoto.json() == entra(vicino, "Password-Sbagliata-9").json()


def cambio_password(utenti, v):
    """Cambiare la password o uscire da tutti i dispositivi chiude davvero ogni sessione aperta; un cambio non riuscito non butta fuori nessuno."""
    for u in utenti:
        vecchio = sessione(u)
        secondo = {"Authorization": f"Bearer {entra(u).json()['access_token']}"}                  # un secondo dispositivo
        if v % 2:
            assert client.post("/api/v2/auth/me/sign-out-everywhere", headers=vecchio).status_code == 200
        else:
            assert client.post("/api/v2/auth/change-password", json={"current_password": "Sbagliata-Davvero-1", "new_password": NUOVA}, headers=vecchio).status_code == 401
            assert client.post("/api/v2/auth/change-password", json={"current_password": PASSWORD, "new_password": "corta"}, headers=vecchio).status_code == 422
            assert client.get("/api/v2/auth/me", headers=secondo).status_code == 200              # un cambio non riuscito non butta fuori nessuno
            assert client.post("/api/v2/auth/change-password", json={"current_password": PASSWORD, "new_password": NUOVA}, headers=vecchio).status_code == 200
        for h in (vecchio, secondo):
            for rotta in ("/api/v2/auth/me", "/api/v2/clients", "/api/v2/profile", "/api/v2/fonte-c/documents"):
                assert client.get(rotta, headers=h).status_code == 401, rotta
        assert entra(u, NUOVA if v % 2 == 0 else PASSWORD).status_code == 200
        if v % 2 == 0:
            assert entra(u).status_code == 401


def lavori_dello_stesso_studio(utenti, v):
    """Uno studio passa da un cliente all'altro: niente di un cliente deve comparire nell'altro."""
    for u in utenti:
        h = sessione(u)
        aziende = []
        for k in range(max(2, u.clienti)):
            hl = lavoro(h, f"{u.impresa} {k}")
            marchio = f"SEGNO-{u.numero}-{k}-{v}"
            assert client.put("/api/v2/profile", json={"fields": {"legal_name": marchio, "ateco_code": u.ateco, "region": u.regione}}, headers=hl).status_code == 200
            assert client.put("/api/v2/profile/financials/2025", json={"values": {"revenue_eur": 100_000 + k}}, headers=hl).status_code == 200
            assert client.put("/api/v2/clients/current/state/allocation", json={"value": {"segno": marchio}}, headers=hl).status_code == 200
            assert client.post("/api/v2/fonte-c/documents", json={"doc_type": "OTHER", "filename": f"{marchio}.pdf", "content_base64": base64.b64encode(b"%PDF-1.4 " + marchio.encode()).decode()},
                               headers=hl).status_code == 201
            aziende.append((hl, marchio, k))
        for hl, marchio, k in aziende:
            viste = [client.get(x, headers=hl) for x in ("/api/v2/profile", "/api/v2/clients/current/state/allocation", "/api/v2/fonte-c/documents", "/api/v2/profile/facts", "/api/v2/profile/consistency")]
            tutto = " ".join(r.text for r in viste)
            assert all(r.status_code == 200 for r in viste) and marchio in tutto
            assert not [m for _, m, j in aziende if j != k and m in tutto]
            assert viste[0].json()["financials"][0]["values"]["revenue_eur"] == 100_000 + k
        nuovo = lavoro(h, f"Vuoto {u.numero}")                                                    # un lavoro appena creato nasce vuoto, anche subito dopo averne usato un altro
        assert client.get("/api/v2/profile", headers=nuovo).json()["financials"] == [] and client.get("/api/v2/fonte-c/documents", headers=nuovo).json() == []
        assert client.get("/api/v2/clients/current/state/allocation", headers=nuovo).json()["value"] is None
        nomi = [c["name"] for c in client.get("/api/v2/clients", headers=h).json()]
        primo, secondo = aziende[0][0]["X-Client-Id"], f"{u.impresa} 1"
        assert len(nomi) == len(set(nomi)) == len(aziende) + 1
        assert client.patch(f"/api/v2/clients/{primo}", json={"name": secondo.upper()}, headers=h).status_code == 422      # due clienti con lo stesso nome non si distinguono più
        assert client.patch(f"/api/v2/clients/{primo}", json={"name": f"{u.impresa} 0", "note": "ok"}, headers=h).status_code == 200


def studi_diversi(utenti, v):
    """Tre studi. Il terzo prova a leggere, scrivere, scaricare ed eliminare ciò che è degli altri due, conoscendone gli identificativi."""
    teste = [sessione(u) for u in utenti]
    dati = []
    for h, u in zip(teste[:2], utenti[:2]):
        hl = lavoro(h, u.impresa)
        client.put("/api/v2/profile", json={"fields": {"legal_name": u.impresa}}, headers=hl)
        doc = client.post("/api/v2/fonte-c/documents", json={"doc_type": "OTHER", "filename": "riservato.pdf", "content_base64": base64.b64encode(b"%PDF-1.4 segreto").decode()}, headers=hl).json()["id"]
        dati.append((hl["X-Client-Id"], doc, u))
    spia = teste[2]
    suo = lavoro(spia, utenti[2].impresa)
    for cid, doc, u in dati:
        finto = {**spia, "X-Client-Id": cid}
        for metodo, rotta, corpo in (("GET", "/api/v2/profile", None), ("PUT", "/api/v2/profile", {"fields": {"legal_name": "PRESO"}}), ("GET", "/api/v2/fonte-c/documents", None),
                                     ("GET", "/api/v2/clients/current/state/budget", None), ("PUT", "/api/v2/clients/current/state/budget", {"value": 1}), ("GET", "/api/v2/applications", None),
                                     ("GET", "/api/v2/profile/aids", None), ("GET", "/api/v2/profile/staff", None)):
            assert client.request(metodo, rotta, json=corpo, headers=finto).status_code == 404, rotta
        for h in (spia, suo):
            for metodo, rotta in (("GET", f"/api/v2/fonte-c/documents/{doc}"), ("GET", f"/api/v2/fonte-c/documents/{doc}/file"), ("DELETE", f"/api/v2/fonte-c/documents/{doc}"),
                                  ("GET", f"/api/v2/fonte-c/documents/{doc}/expenses"), ("GET", f"/api/v2/fonte-c/documents/{doc}/draft-items")):
                assert client.request(metodo, rotta, headers=h).status_code == 404, rotta
        assert client.patch(f"/api/v2/clients/{cid}", json={"name": "PRESO"}, headers=spia).status_code == 404
        assert client.delete(f"/api/v2/clients/{cid}", params={"confirm": u.impresa}, headers=spia).status_code == 404
    assert [c["name"] for c in client.get("/api/v2/clients", headers=spia).json()] == [utenti[2].impresa]
    esportati = client.get("/api/v2/auth/me/export", headers=spia).text
    assert not any(u.email in esportati or u.impresa in esportati for u in utenti[:2])
    for (cid, _, u), h in zip(dati, teste):                                                       # e i proprietari ritrovano tutto com'era
        ov = client.get("/api/v2/profile", headers={**h, "X-Client-Id": cid}).json()
        assert next(f["value"] for f in ov["fields"] if f["key"] == "legal_name") == u.impresa


RISERVATE = (("GET", "/api/v2/hq/overview"), ("GET", "/api/v2/hq/people"), ("GET", "/api/v2/hq/users"), ("GET", "/api/v2/hq/datacenter"), ("GET", "/api/v2/hq/db/tables"), ("GET", "/api/v2/hq/timeline"),
             ("POST", "/api/v2/hq/ask"), ("GET", "/api/v2/marketing/overview"), ("GET", "/api/v2/campaigns/all"), ("POST", "/api/v2/fonte-b/datasets"), ("DELETE", "/api/v2/hq/archive/X"),
             ("DELETE", "/api/v2/hq/db/table/events"), ("POST", "/api/v2/pattern/import"), ("GET", "/api/v2/hq/manual.pdf"), ("GET", "/api/v2/hq/files"), ("POST", "/api/v2/hq/template-examples"))


def ruoli(utenti, v):
    """Utente, Manager non titolare, titolare: solo il titolare apre il Quartier Generale, e nessuno si promuove da solo."""
    normale = sessione(utenti[0])
    users.create_user(utenti[1].email, utenti[1].nome, PASSWORD, "MANAGER", actor="test")
    manager = {"Authorization": f"Bearer {entra(utenti[1]).json()['access_token']}"}
    capo = titolare()
    for metodo, rotta in (RISERVATE[(v + k) % len(RISERVATE)] for k in range(6)):
        for h, attesi in ((normale, {403}), (manager, {403}), ({}, {401})):
            assert client.request(metodo, rotta, json={"question": "quanti utenti"} if metodo == "POST" else None, headers=h).status_code in attesi, (rotta, h)
    for rotta in ("/api/v2/hq/overview", "/api/v2/hq/users", "/api/v2/hq/people"):
        assert client.get(rotta, headers=capo).status_code == 200
    r = client.patch("/api/v2/auth/me", json={"role": "MANAGER", "is_owner": True}, headers=normale)
    assert client.get("/api/v2/auth/me", headers=normale).json()["role"] == "USER", r.text
    assert iscrivi(utenti[2], role="MANAGER", is_owner=True).json().get("user", {}).get("role", "USER") == "USER"
    uid = client.get("/api/v2/auth/me", headers=normale).json()["id"]
    assert client.patch(f"/api/v2/hq/users/{uid}", json={"active": False}, headers=capo).status_code == 200
    assert client.get("/api/v2/auth/me", headers=normale).status_code == 401                      # un account spento dal titolare smette subito di funzionare


def intestazioni_ostili(utenti, v):
    """L'intestazione che sceglie il cliente può contenere qualsiasi cosa: un valore strano non apre dati di altri e non manda in errore il server."""
    h = sessione(utenti[0])
    lavoro(h, utenti[0].impresa)
    cattive = ("abc", "-1", "1.5", "0", "999999999", "99999999999999999999999999", "²", "1 OR 1=1", "1;DROP TABLE clients", "%00", "１２", "0x10", "1e3", "+1", " 7", "null", "٣", "'", "1,2", "⅓")
    for testo in (cattive[(v * 2 + k) % len(cattive)] for k in range(6)):
        r = client.get("/api/v2/profile", headers={**h, "X-Client-Id": testo.encode("utf-8")})
        assert r.status_code in (400, 404), (testo, r.status_code)
    for u in utenti[1:]:
        hu = sessione(u)
        assert client.put("/api/v2/clients/current/state/budget", json={"value": 1}, headers=hu).status_code == 400             # senza un lavoro scelto non si salva da nessuna parte
        hl = lavoro(hu, u.impresa)
        assert client.put("/api/v2/clients/current/state/inventata", json={"value": 1}, headers=hl).status_code == 422
        assert client.put("/api/v2/clients/current/state/budget", json={"value": "x" * 2_100_000}, headers=hl).status_code == 422
        assert client.get("/api/v2/clients", headers=hu).status_code == 200


def b64(x):
    return base64.urlsafe_b64encode(json.dumps(x).encode()).rstrip(b"=").decode()


def gettoni_falsi(utenti, v):
    """Il token di accesso ritoccato a mano: cambiare una lettera, l'identità, il ruolo o l'algoritmo lo rende carta straccia."""
    for u in utenti:
        r = iscrivi(u).json()
        tok, uid = r["access_token"], r["user"]["id"]
        pezzi = tok.split(".")
        corpo = json.loads(base64.urlsafe_b64decode(pezzi[-2] + "=" * (-len(pezzi[-2]) % 4))) if len(pezzi) > 1 else {}
        falsi = [tok[:-2] + ("AA" if tok[-2:] != "AA" else "BB"), tok + "x", ".".join(pezzi[:-1]) + ".", "", "null", "Bearer", tok[::-1],
                 ".".join([b64({"alg": "none"}), b64({"sub": "1", "typ": "user", "role": "MANAGER", "tv": 0, "exp": 9999999999}), ""]),
                 ".".join([*pezzi[:-2], b64({**corpo, "sub": str(uid + 1)}), pezzi[-1]]), ".".join([*pezzi[:-2], b64({**corpo, "role": "MANAGER", "exp": 9999999999}), pezzi[-1]])]
        for falso in (falsi[(v + k) % len(falsi)] for k in range(5)):
            assert client.get("/api/v2/auth/me", headers={"Authorization": f"Bearer {falso}"}).status_code == 401, falso
        scaduto = auth.sign_claims({"sub": str(uid), "typ": "user", "role": "USER", "tv": 0, "exp": int(time.time()) - 1 - v})
        assert client.get("/api/v2/auth/me", headers={"Authorization": f"Bearer {scaduto}"}).status_code == 401
        assert client.get("/api/v2/auth/me", headers={"Authorization": f"Bearer {tok}"}).status_code == 200


def dove_compare(testo):
    """Tutte le tabelle e colonne del database in cui si legge ancora ``testo``: la prova più severa di una cancellazione."""
    trovati = []
    with connect() as conn:
        colonne = conn.execute("SELECT table_name, column_name FROM information_schema.columns WHERE table_schema='public' AND data_type IN ('text','character varying','jsonb','json')").fetchall()
        for c in colonne:
            n = conn.execute(f'SELECT COUNT(*) n FROM "{c["table_name"]}" WHERE strpos(lower(CAST("{c["column_name"]}" AS TEXT)), ?) > 0', (testo.lower(),)).fetchone()["n"]
            if n:
                trovati.append((c["table_name"], c["column_name"], n))
    return trovati


def eliminazioni(utenti, v):
    """Un lavoro eliminato o un account chiuso non lasciano dati: si cerca in tutto il database."""
    for u in utenti:
        h = sessione(u)
        hl = lavoro(h, u.impresa)
        segno = f"CANCELLAMI-{u.numero}"
        for testa in (hl, h):                                                                     # anche i dati messi senza scegliere un cliente
            client.put("/api/v2/profile", json={"fields": {"legal_name": segno}}, headers=testa)
            client.put("/api/v2/profile/financials/2025", json={"values": {"revenue_eur": 1000}}, headers=testa)
            assert client.post("/api/v2/fonte-c/documents", json={"doc_type": "OTHER", "filename": f"{segno}.pdf", "content_base64": base64.b64encode(b"%PDF-1.4").decode()}, headers=testa).status_code == 201
        client.put("/api/v2/clients/current/state/budget", json={"value": {"nota": segno}}, headers=hl)
        cid = hl["X-Client-Id"]
        if v % 2 == 0:
            assert client.delete(f"/api/v2/clients/{cid}", params={"confirm": "un altro nome"}, headers=h).status_code == 422
            assert client.delete(f"/api/v2/clients/{cid}", params={"confirm": u.impresa.upper()}, headers=h).status_code == 200
            assert client.get("/api/v2/profile", headers=hl).status_code == 404
            with connect() as conn:
                assert conn.execute("SELECT COUNT(*) n FROM client_documents WHERE owner=?", (f"user:{u.email}#{cid}",)).fetchone()["n"] == 0
                assert conn.execute("SELECT COUNT(*) n FROM client_state WHERE scope=?", (f"user:{u.email}#{cid}",)).fetchone()["n"] == 0
        assert client.request("DELETE", "/api/v2/auth/me", json={"password": "Sbagliata-Davvero-1", "confirm_email": u.email}, headers=h).status_code == 401
        assert client.request("DELETE", "/api/v2/auth/me", json={"password": PASSWORD, "confirm_email": "altro@campagna.test"}, headers=h).status_code == 422
        assert client.request("DELETE", "/api/v2/auth/me", json={"password": PASSWORD, "confirm_email": u.email.upper()}, headers=h).status_code == 200
        assert client.get("/api/v2/auth/me", headers=h).status_code == 401 and entra(u).status_code == 401
        resti = [x for x in dove_compare(segno) if x[0] != "events"]
        assert resti == [], resti
        assert [x for x in dove_compare(u.email) if x[0] not in ("events",)] == []
    with connect() as conn:                                                                       # nel diario resta l'operazione, non la persona (tranne il tentativo di rientrare fatto qui sopra)
        for u in utenti:
            righe = conn.execute("SELECT op FROM events WHERE strpos(summary, ?) > 0 OR strpos(actor, ?) > 0", (u.email, u.email)).fetchall()
            assert [r["op"] for r in righe] == [], righe


@prove(1, (registrazione_libera, 12), (tentativi_di_accesso, 10), (cambio_password, 12), (lavori_dello_stesso_studio, 15), (studi_diversi, 15), (ruoli, 12), (intestazioni_ostili, 8), (gettoni_falsi, 8),
       (eliminazioni, 8))
def test_blocco_01(prova):
    esegui(prova)
