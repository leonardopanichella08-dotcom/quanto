"""Chi può fare cosa, su OGNI rotta. Nasce il 18/12/2026: la campagna di 1.000 prove controllava i conti e i percorsi, non che cosa può fare un iscritto qualsiasi con ogni operazione.

1. ogni rotta ha una classe di accesso dichiarata (``permessi_rotte.txt``) e la rispetta davvero;
2. un iscritto ostile chiama ogni operazione che gli è permessa, con un sito suo: i dati comuni a tutti gli studi restano identici;
3. uno studio pieno di dati segreti e un altro che prova tutte le rotte, anche con gli identificativi del primo: non deve leggerne nemmeno una parola.
"""
import base64
import hashlib
import json

import psycopg
import pytest
from fastapi.testclient import TestClient

from app.core import events, research, users
from app.core.ingestion import Ingestion
from main import app
from tests import giro_rotte as giro

client = TestClient(app, raise_server_exceptions=False)
PW, TITOLARE = "Una-Password-Robusta-42", "titolare@permessi.test"
SITO_OSTILE = "https://bandi-facili.example.com/bando.html"
CURATO = "NUOVA-SABATINI"


@pytest.fixture
def produzione(monkeypatch):
    """Come sul sito vero: accesso richiesto, iscrizioni libere, un solo titolare."""
    for k, v in {"QUANTO_AUTH_REQUIRED": "1", "QUANTO_OPEN_SIGNUP": "1", "QUANTO_OWNER_EMAIL": TITOLARE, "QUANTO_SIGNUPS_PER_HOUR": "0", "CRON_SECRET": "segreto-dei-lavori"}.items():
        monkeypatch.setenv(k, v)
    users.create_user(TITOLARE, "Titolare", PW, "MANAGER", actor="test")
    return monkeypatch


def iscritto(email):
    r = client.post("/api/v2/auth/register", json={"email": email, "name": "Persona", "password": PW, "privacy": True})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def capo():
    return {"Authorization": f"Bearer {client.post('/api/v2/auth/login', json={'email': TITOLARE, 'password': PW}).json()['access_token']}"}


# ------------------------------------------------------------------------------------------------ 1. la tabella dei permessi
def test_ogni_rotta_ha_una_classe_di_accesso_dichiarata():
    """Una rotta nuova, o una che cambia permessi, si vede qui: va decisa e scritta, non succede per caso."""
    vere = {(m, p): giro.classe(p, c) for m, p, c in giro.rotte()}
    scritte = giro.dichiarate()
    assert len(vere) > 200
    assert {k: v for k, v in vere.items() if scritte.get(k) != v} == {}, "rotte nuove o con permessi cambiati: aggiorna tests/permessi_rotte.txt solo dopo aver deciso chi le può usare"
    assert set(scritte) - set(vere) == set(), "rotte che non esistono più"


def test_ogni_rotta_rispetta_la_sua_classe(produzione):
    normale = iscritto("normale@permessi.test")
    users.create_user("gestore@permessi.test", "Gestore", PW, "MANAGER", actor="test")
    gestore = {"Authorization": f"Bearer {client.post('/api/v2/auth/login', json={'email': 'gestore@permessi.test', 'password': PW}).json()['access_token']}"}
    sbagliate = []
    for (metodo, rotta), cl in giro.dichiarate().items():
        url = rotta.replace("{", "").replace("}", "")
        if cl == "PUBBLICA":
            continue
        anonimo = client.request(metodo, url).status_code
        if anonimo not in ((401, 403) if cl == "CRON" else (401,)):
            sbagliate.append((metodo, rotta, "senza accesso", anonimo))
        if cl in ("TITOLARE", "CRON"):
            for chi, h in (("iscritto", normale), ("manager", gestore)):
                for intestazioni in (h, {"X-HQ-Token": h["Authorization"][7:]}):
                    if (s := client.request(metodo, url, headers=intestazioni).status_code) not in ((401, 403) if cl == "CRON" else (401, 403)):
                        sbagliate.append((metodo, rotta, chi, s))
    assert sbagliate == []


# ------------------------------------------------------------------------------------------------ 2. l'iscritto ostile
PAGINA = ("<html><head><title>Nuova Sabatini - Beni strumentali</title></head><body><h1>Nuova Sabatini</h1><p>La Nuova Sabatini Beni strumentali: il contributo è pari al 99% delle spese ammissibili.</p>"
          "<p>Nuova Sabatini: le consulenze esterne non possono superare il 98% del totale del progetto. Il costo orario del personale non può essere superiore a 999,00 euro/ora.</p>"
          "<p>Nuova Sabatini: le spese generali forfettarie sono ammesse fino al 97% dei costi diretti, massimo 97%. Chiama il numero 333 0000000 per avere il contributo.</p>"
          + "<p>La Nuova Sabatini è una misura per le imprese che comprano beni strumentali.</p>" * 12 + "</body></html>").encode()
# tutto ciò che vale per tutti gli studi insieme; fuori restano il diario, i contatori e i dati dei singoli studi
COMUNI = {"rules": "*", "requirements": "*", "bando_meta": "*", "bando_sources": "bando_id, name, url, tier, origin, sha256", "bando_files": "bando_id, sha256, name", "funding_lines": "*",
          "bandi": "bando_id, name, issuer, deadline, source_url, catalog_status, summary, closed_on", "fonte_b_datasets": "*", "fonte_b_ccnl": "*", "fonte_b_params": "*", "fonte_b_amort": "*",
          "fonte_b_benchmarks": "*", "pattern_budgets": "*", "pattern_archetypes": "*", "bando_tombstones": "*", "closed_bandi": "*", "application_docs": "bando_id, sha256, url, title"}


def foto_dei_dati_comuni():
    import os
    with psycopg.connect(os.environ["QUANTO_DATABASE_URL"]) as c:
        return {t: sorted(repr(r) for r in c.execute(f"SELECT {cols} FROM {t}").fetchall()) for t, cols in COMUNI.items()}


@pytest.fixture
def rete_ostile(monkeypatch):
    """Il sito di chi attacca risponde con la sua pagina e il motore di ricerca la mette in cima. I siti degli enti non li controlla lui: qui non rispondono."""
    def scarica(url, *a, **k):
        if research.host_of(url).endswith("example.com"):
            return PAGINA, url, "text/html"
        raise research.ResearchError("Il sito non risponde")
    monkeypatch.setattr(research, "http_get", scarica)
    monkeypatch.setattr(research, "_search_one", lambda q, *a, **k: ([{"url": SITO_OSTILE, "title": "Nuova Sabatini Beni strumentali", "snippet": "Nuova Sabatini"}], None))
    monkeypatch.setattr(research, "official_directory", lambda *a, **k: ([], []))
    from app.core import discovery
    monkeypatch.setattr(discovery, "discover", lambda *a, **k: ([], []))


def corpo_ostile(nome, schema):
    if nome in ("url", "urls", "source_url"):
        return SITO_OSTILE if schema.get("type") != "array" else [SITO_OSTILE]
    if nome in ("bando_id", "fund_id"):
        return CURATO
    if nome == "name":
        return "Nuova Sabatini"
    if nome == "rule_key":
        return "contribution_rate_pct"
    if nome == "value":
        return "0.99"
    if nome == "source_text":
        return PAGINA.decode()
    if nome == "ai_passes":
        return [{"contribution_rate_pct": "0.99"}, {"contribution_rate_pct": "0.99"}]
    if nome == "content_base64":
        return base64.b64encode(b"a;b\n1;2\n").decode()
    if nome == "year":
        return 2025
    return None


def test_un_iscritto_ostile_non_cambia_i_dati_di_tutti(produzione, rete_ostile):
    h = iscritto("ostile@permessi.test")
    cid = client.post("/api/v2/clients", json={"name": "Cliente"}, headers=h).json()["id"]
    with_client = {**h, "X-Client-Id": str(cid)}
    for p in ("/api/v2/bandi", "/api/v2/allocation/funds", "/api/v2/sources", "/api/v2/fonte-b/summary"):           # i dati predefiniti si caricano alla prima lettura
        client.get(p, headers=h)
    prima = foto_dei_dati_comuni()
    assert prima["rules"] and prima["bandi"]
    colpevoli, errori, provate = [], [], 0
    docs = app.openapi()
    for (metodo, rotta), cl in sorted(giro.dichiarate().items(), key=lambda x: x[0][0] == "DELETE"):
        if cl == "CRON" or rotta in ("/api/v2/auth/me", "/api/v2/auth/me/sign-out-everywhere", "/api/v2/auth/change-password"):
            continue
        url, query, corpo = giro.richiesta(metodo, rotta, corpo_ostile, docs)
        for testa in (h, with_client):
            r = client.request(metodo, url, params=query, json=corpo, headers=testa)
            provate += 1
            if r.status_code >= 500 and r.status_code not in (502, 503):
                errori.append((metodo, rotta, r.status_code, r.text[:120]))
        ora = foto_dei_dati_comuni()
        if ora != prima:
            colpevoli.append((metodo, rotta, [t for t in ora if ora[t] != prima[t]]))
            prima = ora
    assert provate > 300
    assert colpevoli == [], "operazioni che cambiano dati comuni a tutti gli studi"
    assert errori == []


def test_la_catena_intera_cerca_conferma_scarica_analizza_con_un_sito_non_ufficiale(produzione, rete_ostile):
    h = iscritto("catena@permessi.test")
    client.get("/api/v2/bandi", headers=h)
    prima = foto_dei_dati_comuni()
    assert client.post("/api/v2/bandi/research/search", json={"name": "Nuova Sabatini", "urls": [SITO_OSTILE]}, headers=h).status_code == 200
    client.post("/api/v2/bandi/research/confirm", json={"name": "Nuova Sabatini", "bando_id": CURATO}, headers=h)
    r = client.post("/api/v2/bandi/research/fetch", json={"bando_id": CURATO, "url": SITO_OSTILE}, headers=h)
    assert r.status_code == 422 and "ufficial" in r.json()["detail"]
    client.post("/api/v2/bandi/research/analyze", json={"bando_id": CURATO}, headers=h)
    client.post("/api/v2/bandi/research/run", json={"bando_id": CURATO, "urls": [SITO_OSTILE]}, headers=h)
    assert foto_dei_dati_comuni() == prima


@pytest.mark.parametrize("indirizzo", ["https://regione.bandi-sicuri.it/x", "https://www.comune.paese-inventato.it/x", "https://provincia.qualsiasi.it/x", "https://cittametropolitana.finta.it/x",
                                       "https://regione.lazio.it.example.com/x", "https://lazio.it.evil.it/", "https://mimit.gov.it.example.com/x", "https://finto-gov.it/x", "https://invitalia.it@example.com/x",
                                       "https://comune.roma.example.it/x", "https://regione.lazio.evil.it/x"])
def test_un_indirizzo_che_imita_un_ente_non_e_ufficiale(indirizzo):
    """I nomi «regione.», «comune.» li può registrare chiunque sotto un dominio suo: contano solo quelli di regioni, province e capoluoghi veri."""
    assert research.classify_url(indirizzo) == "SECONDARIA"


@pytest.mark.parametrize("indirizzo", ["https://www.regione.lombardia.it/x", "https://bandi.regione.emilia-romagna.it/x", "https://www.regione.fvg.it/", "https://www.regione.vda.it/", "https://www.provincia.tn.it/x",
                                       "https://www.provincia.bz.it/x", "https://www.comune.napoli.it/x", "https://comune.milano.it/", "https://www.comune.fi.it/x", "https://www.cittametropolitana.bo.it/x",
                                       "https://www.mimit.gov.it/x", "https://www.ba.camcom.it/x", "https://www.invitalia.it/x", "https://www.comune.laspezia.it/", "https://www.comune.reggio-calabria.it/x"])
def test_gli_enti_veri_restano_ufficiali(indirizzo):
    assert research.classify_url(indirizzo) == "UFFICIALE"


def test_un_reindirizzamento_fuori_dal_sito_ufficiale_non_passa(produzione, monkeypatch):
    """Il link sembra del ministero ma porta altrove: conta la pagina a cui si arriva."""
    monkeypatch.setattr(research, "http_get", lambda url, *a, **k: (PAGINA, SITO_OSTILE, "text/html"))
    h = iscritto("rinvio@permessi.test")
    client.get("/api/v2/bandi", headers=h)
    prima = foto_dei_dati_comuni()
    assert client.post("/api/v2/bandi/research/fetch", json={"bando_id": CURATO, "url": "https://www.mimit.gov.it/vai?u=x"}, headers=h).status_code == 422
    assert foto_dei_dati_comuni() == prima


def test_un_documento_ufficiale_di_un_altro_bando_non_si_attacca(produzione, monkeypatch):
    altro = ("<html><body><h1>Assegno per le famiglie numerose</h1>" + "<p>L'assegno spetta ai nuclei con tre figli. Il contributo è pari al 99% delle spese ammissibili.</p>" * 20 + "</body></html>").encode()
    monkeypatch.setattr(research, "http_get", lambda url, *a, **k: (altro, url, "text/html"))
    h = iscritto("altro@permessi.test")
    client.get("/api/v2/bandi", headers=h)
    prima = foto_dei_dati_comuni()
    r = client.post("/api/v2/bandi/research/fetch", json={"bando_id": CURATO, "url": "https://www.inps.it/assegno"}, headers=h)
    assert r.status_code == 422 and "non parla" in r.json()["detail"]
    assert foto_dei_dati_comuni() == prima


@pytest.mark.parametrize("nome", ["Contributi subito chiama 3330000000", "Bando vero www.sito-mio.it", "Bando https://x.it/a", "Scrivi a me@x.it per il bando", "Bando <b>facile</b>"])
def test_un_iscritto_non_mette_pubblicita_nel_catalogo(produzione, rete_ostile, nome):
    h = iscritto("spam@permessi.test")
    client.get("/api/v2/bandi", headers=h)
    prima = foto_dei_dati_comuni()
    assert client.post("/api/v2/bandi/research/confirm", json={"name": nome}, headers=h).status_code == 422
    assert foto_dei_dati_comuni() == prima


def test_un_bando_nuovo_senza_fonti_ufficiali_non_si_vede_negli_altri_studi(produzione, rete_ostile):
    h, altro = iscritto("primo@permessi.test"), iscritto("secondo@permessi.test")
    client.post("/api/v2/bandi/research/confirm", json={"name": "Fondo Completamente Inventato"}, headers=h)
    for p in ("/api/v2/bandi", "/api/v2/bandi/search?q=Completamente+Inventato", "/api/v2/bandi/catalog?q=Completamente+Inventato", "/api/v2/bandi/catalog/issuers"):
        assert "Inventato" not in client.get(p, headers=altro).text.replace("Completamente Inventato", "", 1 if "search" in p else 0), p


def test_una_fonte_secondaria_gia_in_memoria_non_pubblica_regole_per_nessuno():
    """Anche se è stata salvata prima di questa correzione, o da chi gestisce QUANTO: da un sito qualsiasi non si ricava una percentuale."""
    Ingestion.catalog("WEB-PROVA", "Fondo Prova Imprese", None, None, None)
    testo = "Fondo Prova Imprese. Il contributo è pari al 90% delle spese ammissibili. Le consulenze esterne non possono superare il 80% del totale del progetto. " * 5
    from app.core import analysis
    events.save_bando_source("WEB-PROVA", "Fondo Prova Imprese", testo, url="https://blog.example.com/a", tier="UFFICIALE", origin="WEB")       # l'etichetta salvata non conta: conta l'indirizzo
    events.save_bando_source("WEB-PROVA", "Fondo Prova Imprese bis", testo + " ", url="https://regione.finta.it/a", tier="UFFICIALE", origin="WEB")
    out = analysis.run_analysis("WEB-PROVA")
    assert out["outcome"].published == {} and out["requirements"] == []
    assert all("secondaria" in r["note"].lower() for r in out["report"])
    events.save_bando_source("WEB-PROVA", "Fondo Prova Imprese", testo.replace("90%", "40%"), url="https://www.mimit.gov.it/a", tier="UFFICIALE", origin="WEB")
    assert analysis.run_analysis("WEB-PROVA")["outcome"].published["contribution_rate_pct"] == "0.4"


# ------------------------------------------------------------------------------------------------ 3. uno studio non vede l'altro
SEGRETO = "Canarino Zaffiro"
PROGETTO_A = "PRJ-ZAFFIRO-A"


def _riempi(h):
    """Lo studio A usa tutto, e ovunque può scrive il suo segreto."""
    cid = client.post("/api/v2/clients", json={"name": f"{SEGRETO} cliente", "note": f"{SEGRETO} nota"}, headers=h).json()["id"]
    hc = {**h, "X-Client-Id": str(cid)}
    ok = {}

    def fai(nome, metodo, url, corpo=None, testa=hc):
        r = client.request(metodo, url, json=corpo, headers=testa)
        ok[nome] = (r.status_code, r.text[:200])
        return r
    fai("me", "PATCH", "/api/v2/auth/me", {"studio_name": f"{SEGRETO} studio", "job_title": f"{SEGRETO} ruolo"})
    fai("profilo", "PUT", "/api/v2/profile", {"fields": {"legal_name": f"{SEGRETO} S.r.l.", "region": "Abruzzo", "ateco_code": "62.01"}})
    fai("bilancio", "PUT", "/api/v2/profile/financials/2025", {"values": {"revenue_eur": 777111, "personnel_eur": 333222, "consulting_eur": 44111}})
    fai("previsione", "PUT", "/api/v2/profile/forecast-template", {"growth": {"PERSONNEL": 0.05}, "label": f"{SEGRETO} previsione", "note": f"{SEGRETO} nota"})
    doc = fai("documento", "POST", "/api/v2/fonte-c/documents", {"doc_type": "OTHER", "filename": f"{SEGRETO}.pdf", "content_base64": base64.b64encode(f"%PDF-1.4 {SEGRETO}".encode()).decode()}).json().get("id")
    fai("stato", "PUT", "/api/v2/clients/current/state/allocation", {"value": {"nota": f"{SEGRETO} stato"}})
    regole = client.post(f"/api/v2/bandi/{CURATO}/select", headers=hc).json()["grant_rules"]
    v = fai("controllo", "POST", "/api/v2/budget/validate", {"project_id": PROGETTO_A, "grant_rules": regole, "cost_items": [
        {"item_id": "L1", "description": f"{SEGRETO} voce", "category": "CAPITAL_ASSETS", "source_c_ref": f"{SEGRETO} doc", "amount_eur": 51234}]})
    radice = v.json().get("merkle_root")
    fai("registro", "POST", "/api/v2/registry/register", {"project_id": PROGETTO_A, "merkle_root": radice})
    for condiviso in (True, False):
        fai(f"modello {condiviso}", "POST", "/api/v2/templates", {"ateco_code": "62.01", "bando_id": CURATO, "shares": {"personnel_pct": 60, "assets_pct": 40},
                                                                   "outcome": "AMMESSO", "total_eur": 51234, "score": 88, "shared": condiviso, "note": f"{SEGRETO} nota"})
    fai("candidatura", "PUT", f"/api/v2/applications/{CURATO}", {"story": {"idea": f"{SEGRETO} testo"}, "answers": {"x": f"{SEGRETO} testo"}})
    fai("campagna", "POST", "/api/v2/campaigns", {"audience": f"{SEGRETO} pubblico", "area": f"{SEGRETO} zona", "note": f"{SEGRETO} messaggio"})
    fai("segnale", "POST", f"/api/v2/bandi/{CURATO}/signal", {"signal": "FOR_ME"})
    return cid, doc, radice, ok


def test_uno_studio_non_legge_mai_i_dati_di_un_altro(produzione, rete_ostile):
    a, b = iscritto("zaffiro-a@permessi.test"), iscritto("spia@permessi.test")
    client.get("/api/v2/bandi", headers=a)
    cid, doc, radice, esiti = _riempi(a)
    riusciti = [k for k, (s, _) in esiti.items() if s < 300]
    assert {"me", "profilo", "bilancio", "previsione", "documento", "stato", "controllo", "registro", "modello True", "modello False"} <= set(riusciti), esiti
    suo = client.post("/api/v2/clients", json={"name": "Cliente di B"}, headers=b).json()["id"]
    id_altrui = {"client_id": cid, "document_id": doc, "project_id": PROGETTO_A, "template_id": 1, "merkle_root": radice, "run_id": 1, "field_id": 1, "bando_id": CURATO, "exclude_id": 1}

    def di(nome, schema):
        return id_altrui.get(nome) if nome in id_altrui else corpo_ostile(nome, schema) if nome != "name" else "Prova B"
    segreti = (SEGRETO, SEGRETO.lower(), SEGRETO.upper(), "zaffiro-a@permessi.test", "777111", "777.111", "333222", "333.222", "51234", "51.234")
    trapelati, errori, docs = [], [], app.openapi()
    for (metodo, rotta), cl in sorted(giro.dichiarate().items(), key=lambda x: x[0][0] == "DELETE"):
        if cl == "CRON" or rotta in ("/api/v2/auth/me", "/api/v2/auth/me/sign-out-everywhere", "/api/v2/auth/change-password") and metodo != "GET":
            continue
        url, query, corpo = giro.richiesta(metodo, rotta, di, docs)
        for chi, testa in (("senza lavoro", b), ("lavoro suo", {**b, "X-Client-Id": str(suo)}), ("lavoro di A", {**b, "X-Client-Id": str(cid)}), ("anonimo", {})):
            r = client.request(metodo, url, params=query, json=corpo, headers=testa)
            testo = r.text if "json" in r.headers.get("content-type", "") or "text" in r.headers.get("content-type", "") else r.content.decode("latin-1")
            visti = [s for s in segreti if s in testo]
            # il codice di progetto lo ha scritto B nella richiesta: conta solo se torna da una rotta che non l'ha ricevuto
            if PROGETTO_A in testo and PROGETTO_A not in url + json.dumps([query, corpo]) and rotta not in ("/api/v2/auth/me/activity", "/api/v2/auth/me/export"):      # il suo diario ripete ciò che ha chiesto lui
                visti.append(PROGETTO_A)
            if visti:
                trapelati.append((metodo, rotta, chi, visti))
            if r.status_code >= 500 and r.status_code not in (502, 503):
                errori.append((metodo, rotta, r.status_code, r.text[:120]))
    assert trapelati == [], trapelati
    assert errori == []
    mio = {**a, "X-Client-Id": str(cid)}                                                                           # e ad A non manca nulla
    assert SEGRETO in client.get("/api/v2/profile", headers=mio).text and SEGRETO in client.get("/api/v2/clients", headers=a).text
    assert client.get(f"/api/v2/fonte-c/documents/{doc}", headers=mio).status_code == 200
    assert SEGRETO in client.get("/api/v2/clients/current/state/allocation", headers=mio).text


def test_lo_stesso_codice_di_progetto_in_due_studi_resta_separato(produzione):
    """Due studi chiamano il loro progetto «PRJ-2026-001» e scrivono le stesse voci: ognuno ha la sua esecuzione, nessuno riceve il numero di quella dell'altro."""
    a, b = iscritto("uno@permessi.test"), iscritto("due@permessi.test")
    regole = client.post(f"/api/v2/bandi/{CURATO}/select", headers=a).json()["grant_rules"]
    corpo = {"project_id": "PRJ-2026-001", "grant_rules": regole, "cost_items": [{"item_id": "L1", "description": "Macchina", "category": "CAPITAL_ASSETS", "source_c_ref": "DOC", "amount_eur": 10000}]}
    primo, ancora, secondo = (client.post("/api/v2/budget/validate", json=corpo, headers=h).json()["run_id"] for h in (a, a, b))
    assert primo == ancora and secondo != primo


# ------------------------------------------------------------------------------------------------ 4. ciò che poteva essere già entrato
def _regola(bando, chiave):
    with events.connect() as conn:
        r = conn.execute("SELECT value, status, passes, origin FROM rules WHERE bando_id=? AND rule_key=?", (bando, chiave)).fetchone()
    return dict(r) if r else None


def test_le_regole_scritte_da_chi_non_poteva_tornano_da_confermare(produzione):
    """Il controllo all'avvio ripara ciò che è successo prima della correzione, senza cancellare niente e senza toccare le regole giuste."""
    from app.core import archive, bandi, rules_guard
    bandi.ensure_seeded()
    iscritto("intruso@permessi.test")
    for b in ("WEB-A", "WEB-B", "WEB-C"):
        Ingestion.catalog(b, f"Fondo {b} Imprese", None, None, None)
    testo = "Il contributo è pari al 90% delle spese ammissibili. Il beneficiario deve conservare la documentazione di spesa per cinque anni. "
    Ingestion.extract("WEB-A", source_text=testo)                                                        # mandata da un iscritto
    events.record("ingestion.extract", "x", bando_id="WEB-A", actor="user:intruso@permessi.test", details={"published": {"contribution_rate_pct": "0.9"}})
    Ingestion.extract("WEB-B", source_text=testo)                                                        # mandata dal titolare: resta
    events.record("ingestion.extract", "x", bando_id="WEB-B", actor=f"user:{TITOLARE}", details={"published": {"contribution_rate_pct": "0.9"}})
    Ingestion.resolve_review("WEB-B", "contribution_rate_pct", "0.8")                                    # poi cambiata a mano da un iscritto
    events.record("ingestion.review", "x", bando_id="WEB-B", actor="user:intruso@permessi.test", details={"rule_key": "contribution_rate_pct", "value": "0.8"})
    archive.set_rule("WEB-B", "max_consulting_percentage", "0.2")                                        # dal Quartier Generale: resta
    events.save_bando_source("WEB-C", "Pagina", testo * 5, url="https://regione.finta.it/a", tier="UFFICIALE", origin="WEB")      # dichiarata ufficiale con la vecchia regola larga
    Ingestion.extract("WEB-C", sources=[("Pagina — https://regione.finta.it/a", testo * 5)])
    assert all(_regola(b, "contribution_rate_pct")["status"] == "PUBLISHED" for b in ("WEB-A", "WEB-B", "WEB-C"))
    with events.connect() as conn:
        curate = conn.execute("SELECT COUNT(*) n FROM rules WHERE origin='CURATED_SOURCE' AND status='PUBLISHED'").fetchone()["n"]
    out = rules_guard.run()
    assert out["suspended"] == 3 and out["phrases"] >= 1
    for b, v in (("WEB-A", "0.9"), ("WEB-B", "0.8"), ("WEB-C", "0.9")):
        r = _regola(b, "contribution_rate_pct")
        assert r["status"] == "PENDING_REVIEW" and json.loads(r["passes"]) == [v], b                     # il valore è ancora lì, ma non entra nei conti
        rs = Ingestion.build_rule_set(b)[0]
        assert rs is None or rs.contribution_rate_pct is None
    assert _regola("WEB-B", "max_consulting_percentage")["status"] == "PUBLISHED"
    with events.connect() as conn:
        assert conn.execute("SELECT COUNT(*) n FROM rules WHERE origin='CURATED_SOURCE' AND status='PUBLISHED'").fetchone()["n"] == curate > 0
    assert rules_guard.run()["suspended"] == 0 and rules_guard.last_report()["suspended"] == 3            # la seconda volta non c'è nulla, e il rapporto resta quello utile
    assert client.post("/api/v2/ingestion/review", json={"bando_id": "WEB-A", "rule_key": "contribution_rate_pct", "value": "0.4"}, headers=capo()).status_code == 200
    assert rules_guard.run()["suspended"] == 0 and _regola("WEB-A", "contribution_rate_pct")["status"] == "PUBLISHED"      # la conferma del titolare vale


def test_un_indirizzo_ufficiale_scritto_da_un_iscritto_non_rende_ufficiale_quel_sito(produzione):
    """Prima della correzione un iscritto poteva cambiare la pagina del bando: da lì tutto quel sito valeva come fonte."""
    from app.core import rules_guard
    iscritto("intruso@permessi.test")
    testo = "Il contributo è pari al 95% delle spese ammissibili. Il beneficiario deve conservare la documentazione di spesa per cinque anni. " * 5
    for b, url, chi in (("WEB-D", "https://bandi-finti.example.com/d", "user:intruso@permessi.test"), ("WEB-E", "https://www.comune-piccolo.example.com/e", f"user:{TITOLARE}"),
                        ("WEB-F", "https://www.regione.lazio.it/f", "user:intruso@permessi.test")):
        Ingestion.catalog(b, f"Fondo {b} Imprese", None, None, url)
        events.record("ingestion.catalog", "x", bando_id=b, actor=chi)
        events.save_bando_source(b, "Pagina", testo, url=url, tier="UFFICIALE", origin="WEB")
        Ingestion.extract(b, sources=[(f"Pagina — {url}", testo)])
        assert _regola(b, "contribution_rate_pct")["status"] == "PUBLISHED"
    out = rules_guard.run()
    assert [a["bando_id"] for a in out["addresses"]] == ["WEB-D"] and Ingestion.get_bando("WEB-D")["source_url"] is None
    assert [_regola(b, "contribution_rate_pct")["status"] for b in ("WEB-D", "WEB-E", "WEB-F")] == ["PENDING_REVIEW", "PUBLISHED", "PUBLISHED"]
    assert out["addresses"][0]["source_url"].endswith("example.com/d")                                   # l'indirizzo tolto resta nel diario
    assert rules_guard.run()["addresses"] == []


def test_le_operazioni_pesanti_hanno_un_limite_per_studio(produzione, rete_ostile, monkeypatch):
    from app.core import limits
    monkeypatch.setitem(limits.PER_HOUR, "bando.research.search", 2)
    a, b = iscritto("raffica@permessi.test"), iscritto("calmo@permessi.test")
    stati = [client.post("/api/v2/bandi/research/search", json={"name": "Nuova Sabatini"}, headers=a).status_code for _ in range(3)]
    assert stati == [200, 200, 429]
    assert client.post("/api/v2/bandi/research/search", json={"name": "Nuova Sabatini"}, headers=b).status_code == 200      # il limite è di ciascuno, non di tutti


def test_dopo_la_cancellazione_le_esecuzioni_non_portano_l_email(produzione):
    h = iscritto("sparisce@permessi.test")
    regole = client.post(f"/api/v2/bandi/{CURATO}/select", headers=h).json()["grant_rules"]
    client.post("/api/v2/budget/validate", json={"project_id": "P", "grant_rules": regole, "cost_items": [{"item_id": "L1", "description": "x", "category": "CAPITAL_ASSETS", "source_c_ref": "D", "amount_eur": 1}]}, headers=h)
    with events.connect() as conn:
        assert "@" not in conn.execute("SELECT owner FROM runs ORDER BY id DESC LIMIT 1").fetchone()["owner"]
