"""Accesso libero (dicembre 2026): ci si registra con e-mail, password e telefono facoltativo e si entra subito, tutto gratis.
Il Quartier Generale resta solo del titolare; chi entra lascia i suoi dati e le sue operazioni, che il titolare vede negli «Iscritti»."""
import pytest
from fastapi.testclient import TestClient

from app.core import tokens, users
from main import app

client = TestClient(app)
PW = "Una-Password-Robusta-42"
OWNER = "titolare@studio.test"


@pytest.fixture
def aperto(monkeypatch):
    monkeypatch.setenv("QUANTO_AUTH_REQUIRED", "1")
    monkeypatch.setenv("QUANTO_OPEN_SIGNUP", "1")
    monkeypatch.setenv("QUANTO_OWNER_EMAIL", OWNER)
    users.create_user(OWNER, "Titolare", PW, "MANAGER", actor="test")
    return monkeypatch


def iscriviti(email="giulia@studio.test", **extra):
    body = {"email": email, "name": "Giulia Verdi", "password": PW, "studio_name": "Studio Verdi", "phone": "+39 333 1234567", "privacy": True, "source": "linkedin", **extra}
    return client.post("/api/v2/auth/register", json=body, headers={"User-Agent": "Mozilla/5.0 (iPhone; CPU iPhone OS 18_0)"})


def H(tok):
    return {"Authorization": f"Bearer {tok}"}


def owner_tok():
    return client.post("/api/v2/auth/login", json={"email": OWNER, "password": PW}).json()["access_token"]


def test_chi_si_registra_entra_subito_come_utente_e_il_tutorial_parte(aperto):
    r = iscriviti()
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["pending"] is False and d["access_token"] and d["user"]["role"] == "USER" and d["user"]["is_owner"] is False and d["user"]["tutorial_seen"] is False
    assert client.get("/api/v2/auth/me", headers=H(d["access_token"])).status_code == 200
    entra = client.post("/api/v2/auth/login", json={"email": "giulia@studio.test", "password": PW}).json()
    assert entra["user"]["tutorial_seen"] is False
    assert client.post("/api/v2/auth/me/tutorial-seen", headers=H(d["access_token"])).json() == {"seen": True}
    assert client.post("/api/v2/auth/login", json={"email": "giulia@studio.test", "password": PW}).json()["user"]["tutorial_seen"] is True


def test_il_telefono_e_facoltativo_ma_l_informativa_va_accettata(aperto):
    assert iscriviti(privacy=False).status_code == 422
    assert iscriviti(email="senza@studio.test", phone="").status_code == 200
    assert iscriviti(email="sbagliato@studio.test", phone="chiamami").status_code == 422


def test_nessun_iscritto_apre_il_quartier_generale_ne_prende_il_posto_del_titolare(aperto):
    tok = iscriviti().json()["access_token"]
    for path in ("/api/v2/hq/people", "/api/v2/hq/access-requests", "/api/v2/hq/users"):
        assert client.get(path, headers=H(tok)).status_code == 403
    assert iscriviti(email=OWNER).status_code == 422                      # nessuno si registra con l'indirizzo del titolare
    assert client.get("/api/v2/hq/people", headers=H(owner_tok())).status_code == 200


def test_il_titolare_vede_chi_entra_cosa_fa_e_i_token_messi_da_parte(aperto):
    d = iscriviti().json()
    uid = d["user"]["id"]
    tokens.reward_publish({"id": uid, "email": "giulia@studio.test"}, 7, "BANDO-A", 1)
    tokens.reward_publish({"id": uid, "email": "giulia@studio.test"}, 7, "BANDO-B", 2)
    tokens.reward_publish({"id": uid, "email": "giulia@studio.test"}, 7, "BANDO-A", 3)      # stesso cliente e bando: niente premio doppio
    p = client.get("/api/v2/hq/people", headers=H(owner_tok())).json()
    g = next(x for x in p["people"] if x["email"] == "giulia@studio.test")
    assert (g["phone"], g["studio"], g["source"], g["device"]) == ("+39 333 1234567", "Studio Verdi", "linkedin", "telefono")
    assert g["privacy_accepted_at"] and g["signed_up_at"] and g["future_tokens"] == 1.0 and g["published"] == 2
    assert p["totals"]["future_tokens"] == 1.0 and p["free"] is True
    assert all(x["email"] != OWNER for x in p["people"])
    o = client.get("/api/v2/tokens", headers=H(d["access_token"])).json()
    assert o["unlimited"] is True and o["saved_for_later"] == 1.0


def test_chi_era_in_attesa_entra_al_primo_accesso(aperto):
    aperto.setenv("QUANTO_OPEN_SIGNUP", "0")
    assert client.post("/api/v2/auth/register", json={"email": "vecchio@studio.test", "name": "In attesa", "password": PW}).json()["pending"] is True
    assert client.post("/api/v2/auth/login", json={"email": "vecchio@studio.test", "password": PW}).status_code == 403
    aperto.setenv("QUANTO_OPEN_SIGNUP", "1")
    r = client.post("/api/v2/auth/login", json={"email": "vecchio@studio.test", "password": PW})
    assert r.status_code == 200 and r.json()["user"]["role"] == "USER"


def test_la_homepage_sa_che_l_accesso_e_libero_e_gratuito(aperto):
    assert client.get("/api/v2/auth/signup-mode").json() == {"open": True, "free": True}


def test_troppe_iscrizioni_dalla_stessa_rete_si_fermano_e_dopo_un_ora_si_riparte(aperto):
    """Con l'accesso libero un programma poteva creare account senza fine. Il limite conta la rete, non la persona, e non salva l'indirizzo."""
    from datetime import datetime, timedelta, timezone

    from app.core import access
    from app.core.db import connect
    aperto.setenv("QUANTO_SIGNUPS_PER_HOUR", "3")
    assert [iscriviti(f"a{i}@studio.test").status_code for i in range(4)] == [200, 200, 200, 429]
    stop = iscriviti("a9@studio.test")
    assert "Riprova più tardi" in stop.json()["detail"] and stop.headers["retry-after"] == "3600"
    assert client.post("/api/v2/auth/login", json={"email": "a1@studio.test", "password": PW}).status_code == 200          # chi ha già un account entra
    access.count_signup("203.0.113.7")                                                                                     # un'altra rete non è toccata
    with connect() as conn:
        saved = [r["network"] for r in conn.execute("SELECT network FROM signup_hits").fetchall()]
        assert saved and all(len(n) == 64 and "203.0.113.7" not in n for n in saved)
        conn.execute("UPDATE signup_hits SET at=?", ((datetime.now(timezone.utc) - timedelta(minutes=61)).isoformat(timespec="seconds"),))
    assert iscriviti("a10@studio.test").status_code == 200
    with connect() as conn:
        assert conn.execute("SELECT COUNT(*) n FROM signup_hits").fetchone()["n"] == 1                                     # le righe vecchie si cancellano da sole
    aperto.setenv("QUANTO_SIGNUPS_PER_HOUR", "0")
    assert all(iscriviti(f"b{i}@studio.test").status_code == 200 for i in range(4))


def test_di_un_indirizzo_ipv6_conta_la_rete_di_casa():
    from app.core.access import _network
    assert _network("2001:db8:1:2::5") == _network("2001:db8:1:2:ffff::9") != _network("2001:db8:1:3::5")
    assert _network("::ffff:203.0.113.7") == _network("203.0.113.7") != _network("203.0.113.8")


def test_le_mail_di_benvenuto_da_inviare_sono_le_stesse_in_oggi_e_in_accessi(aperto):
    """Il caso del 18/12: «2 e-mail da inviare» nella pagina Oggi e poi, in Accessi, nessuna. Ora il numero è la lunghezza dell'elenco."""
    from app.core import access
    assert iscriviti().status_code == 200
    assert iscriviti(email="marco@studio.test", name="http://truffa.test vieni", studio_name="www.truffa.test").status_code == 200
    hq = H(owner_tok())
    d = client.get("/api/v2/hq/access-requests", headers=hq).json()
    assert [m["email"] for m in d["mails"]] == ["giulia@studio.test", "marco@studio.test"] and d["counts"]["mail_to_send"] == 2 and d["counts"]["to_decide"] == 0
    assert client.get("/api/v2/hq/overview", headers=hq).json()["access"]["mail_to_send"] == 2
    giulia, marco = d["mails"]
    assert (giulia["kind"], giulia["name"], giulia["studio"], giulia["phone"]) == ("BENVENUTO", "Giulia Verdi", "Studio Verdi", "+39 333 1234567")
    assert giulia["body"].startswith("Buongiorno Giulia,") and "Studio Verdi" in giulia["body"] and "giulia@studio.test" in giulia["body"] and PW not in giulia["body"]
    assert "truffa" not in marco["body"] and marco["body"].startswith("Buongiorno,")                # il nome lo scrive chi si iscrive: un indirizzo web non entra nella mail
    from urllib.parse import quote
    assert all(len(quote(m["body"].replace("\n", "\r\n"))) + len(quote(m["subject"])) < 1900 for m in d["mails"])     # oltre i 2.000 caratteri Windows taglia

    r = client.post(f"/api/v2/hq/access-requests/{giulia['id']}/mail-sent", json={"subject": giulia["subject"], "body": "Testo corretto a mano"}, headers=hq)
    assert r.status_code == 200 and r.json()["mail_sent_at"] and r.json()["mail_body"] == "Testo corretto a mano"
    r = client.post(f"/api/v2/hq/access-requests/{marco['id']}/mail-sent", json={"sent": False}, headers=hq).json()
    assert r["mail_skipped_at"] and not r["mail_sent_at"]                                             # «non inviare» non si scrive come «inviata»
    assert access.outbox() == [] and access.counts()["mail_to_send"] == 0


def test_chi_era_in_attesa_riceve_il_benvenuto_e_chi_e_spento_no(aperto):
    from app.core import access
    aperto.setenv("QUANTO_OPEN_SIGNUP", "0")
    assert client.post("/api/v2/auth/register", json={"email": "vecchio@studio.test", "name": "In attesa", "password": PW}).json()["pending"] is True
    assert access.outbox() == [] and access.counts()["to_decide"] == 1                                # prima si decide, poi si scrive
    aperto.setenv("QUANTO_OPEN_SIGNUP", "1")
    assert [m["email"] for m in access.outbox()] == ["vecchio@studio.test"] and access.counts()["to_decide"] == 0
    d = iscriviti().json()
    users.update_user(d["user"]["id"], actor="test", active=False)
    assert "giulia@studio.test" not in [m["email"] for m in access.outbox()]
