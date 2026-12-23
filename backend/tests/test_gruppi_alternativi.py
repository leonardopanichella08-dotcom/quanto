"""Gruppi alternativi, settori e risposte che escludono (23/12/2026).

Il caso: un'impresa da costituire in Campania vedeva Cultura Cresce con «Chiede un'impresa aperta da tempo: imprese costituite da oltre 5 anni». La scheda elenca tre
gruppi alternativi (avviso, Capo A, B e C): quel requisito è solo del primo. Lo studio ha risposto «No» e il bando risultava «non può chiederlo», restando in elenco."""
import json
from datetime import date

from fastapi.testclient import TestClient

from app.core import catalog_meta, eligibility as el, open_data
from app.core.db import connect
from main import app
from tests.test_ammissione import CINEMA, OFFICINA, misura, sincronizza

client = TestClient(app)
PICCOLE = ["Microimpresa", "Piccola Impresa", "Media Impresa"]
CAMPANIA = {**CINEMA, "region": "Campania"}
CULTURA = ("Possono presentare domanda di ammissione alle agevolazioni: - Imprese costituite da oltre 5 anni - Imprese da costituire o costituite da non oltre 5 anni "
           "- Imprese sociali e soggetti del Terzo Settore, costituiti da almeno 2 anni")


def scheda(titolo, chi, **altro):
    return misura(1, titolo, chi, Dimensione_beneficiari=PICCOLE, Tipologia_Soggetto=["Impresa da costituire - Altro", "Impresa"], **altro)


def esame(chi, profilo):
    return {c["id"]: c for c in el.judge(open_data.record_meta(scheda("Cultura Cresce", chi), date.today().isoformat()), profilo)}


def test_i_tre_gruppi_si_riconoscono():
    intro, gruppi, coda = el.alternatives(CULTURA)
    assert len(gruppi) == 3 and gruppi[1].startswith("Imprese da costituire") and coda == ""


def test_chi_deve_aprire_entra_nel_suo_gruppo_e_non_gli_si_chiedono_cinque_anni():
    esito = esame(CULTURA, CAMPANIA)
    assert not any(c["result"] == "FAIL" for c in esito.values()), esito
    assert "min_age" not in esito and "non oltre 5 anni" in esito["who"]["detail"] and "uno dei 3 gruppi" in esito["who"]["detail"]


def test_ogni_impresa_va_nel_gruppo_giusto():
    vecchia = {**OFFICINA, "region": "Campania", "ateco_code": "59.14", "founded_year": date.today().year - 12}
    assert "oltre 5 anni" in esame(CULTURA, vecchia)["who"]["detail"]
    giovane = {**vecchia, "founded_year": date.today().year - 2}
    assert "non oltre 5 anni" in esame(CULTURA, giovane)["who"]["detail"]
    al_limite = {**vecchia, "founded_year": date.today().year - 5, "legal_form": "SRL"}           # al limite decide la data: non lo risolve il gruppo delle imprese sociali
    assert any(c["result"] == "UNKNOWN" for c in esame(CULTURA, al_limite).values())


def test_se_nessun_gruppo_va_bene_si_esclude_e_lo_dice():
    chi = "Possono presentare domanda: - Imprese costituite da oltre 5 anni - Cooperative sociali iscritte all'albo"
    primo = next(c for c in esame(chi, CAMPANIA).values() if c["result"] == "FAIL")
    assert primo["detail"].startswith("Nessuno dei 2 gruppi ammessi")


def test_un_elenco_di_requisiti_resta_tutto_obbligatorio():
    for chi in ("Le imprese devono possedere i seguenti requisiti: - imprese con almeno 50 dipendenti - imprese con fatturato non inferiore a 500.000 euro",
                "Possono presentare domanda le imprese in possesso dei seguenti requisiti: - imprese attive da almeno 3 anni - imprese con almeno 50 dipendenti"):
        assert el.alternatives(chi) is None, chi
        assert any(c["result"] == "FAIL" for c in esame(chi, CAMPANIA).values()), chi


def test_un_no_dello_studio_toglie_subito_la_misura_dalla_ricerca():
    sincronizza(misura(701, "Bando PMI innovative", "Possono beneficiare le PMI innovative iscritte alla sezione speciale del Registro delle imprese.", Dimensione_beneficiari=PICCOLE))
    h = {"X-Client-Id": str(client.post("/api/v2/clients", json={"name": "Cinema"}).json()["id"])}
    base = {"company_status": "COSTITUITA", "company_type": "CAPITALI", "region": "Campania", "founded_year": 2018, "employees": 3}
    r = client.post("/api/v2/new-business/search", json=base, headers=h).json()["result"]
    assert "Bando PMI innovative" in [x["name"] for x in r["items"]]
    with connect() as conn:
        bid = conn.execute("SELECT bando_id FROM bandi WHERE name='Bando PMI innovative'").fetchone()["bando_id"]
    sig = next(x["sig"] for x in client.post("/api/v2/profile/admission", json={"bando_id": bid}, headers=h).json()["requirements"] if x["id"] == "startup")
    assert client.post("/api/v2/profile/admission/confirm", json={"bando_id": bid, "sig": sig, "answer": "NO"}, headers=h).status_code == 200
    dopo = client.get("/api/v2/new-business", headers=h).json()["saved"]["result"]
    assert "Bando PMI innovative" not in [x["name"] for x in dopo["items"]]
    assert dopo["excluded"][0]["name"] == "Bando PMI innovative" and dopo["excluded"][0]["by_studio"]
    assert client.post("/api/v2/profile/admission/confirm", json={"bando_id": bid, "sig": sig, "answer": "SI"}, headers=h).status_code == 200
    poi = client.get("/api/v2/new-business", headers=h).json()["saved"]["result"]
    assert next(x for x in poi["items"] if x["name"] == "Bando PMI innovative")["group"] == "DA_STUDIARE"
    nuovo = client.post("/api/v2/new-business/search", json=base, headers=h).json()["result"]
    assert "Bando PMI innovative" in [x["name"] for x in nuovo["items"]]


def test_il_cinema_e_cultura_anche_se_per_l_ateco_e_comunicazione():
    """Con il codice 59.14 Cultura Cresce veniva esclusa: «la scheda indica i settori: Cultura. La tua attività è ict»."""
    assert catalog_meta.sector_fit("59.14", ["Cultura"]) is True and catalog_meta.sector_fit("58.11", ["Cultura"]) is True
    assert catalog_meta.sector_fit("62.01", ["Cultura"]) is False and catalog_meta.sector_fit("25.62", ["Cultura"]) is False
    assert catalog_meta.sector_fit("10.71", ["Artigianato"]) is None and catalog_meta.sector_fit("62.01", ["Artigianato"]) is False
    rec = scheda("Cultura Cresce", CULTURA, Settore_Attivita=["Cultura"])
    esito = el.judge(open_data.record_meta(rec, date.today().isoformat()), CAMPANIA)
    assert el.verdict(esito) == "ADATTO", esito


def test_i_gruppi_scritti_sulla_pagina_invitalia_e_una_sola_scheda_per_misura():
    """La stessa misura c'era due volte: dal file nazionale e dalla pagina di Invitalia, che scrive i gruppi con il punto e virgola."""
    righe = "Imprese costituite da oltre 5 anni; Imprese da costituire o costituite da non oltre 5 anni; Imprese sociali e soggetti del Terzo Settore, costituiti da almeno 2 anni"
    assert len(el.alternatives(righe, True)[1]) == 3 and el.alternatives(righe) is None
    assert el.alternatives("Imprese attive; le imprese devono essere in regola", True) is None
    esito = el.judge({"title": "Cultura Cresce", "who": righe, "inv_v": 1, "regions": ["Campania"], "applicant_type": ["Impresa"]}, CAMPANIA)
    assert "min_age" not in [c["id"] for c in esito] and not any(c["result"] == "FAIL" for c in esito), esito
    sincronizza(scheda("Cultura Cresce - PN Cultura 21-27", CULTURA, Settore_Attivita=["Cultura"], Regioni=["Campania"]))
    with connect() as conn:
        conn.execute("INSERT INTO bandi (bando_id, name, issuer, source_url, catalog_status, extraction_status, deadline, summary, catalog_meta, meta_at) "
                     "VALUES ('CAT-INV','Cultura Cresce','Invitalia','https://www.invitalia.it/incentivi-e-strumenti/cultura-cresce','CATALOGED','NOT_STARTED','non indicata','s',?,'2026-12-23T00:00:00+00:00')",
                     (json.dumps({"who": righe, "inv_v": 1, "regions": ["Campania"], "state": "APERTO", "read_v": 2, "grant_signals": 3}),))
    out = catalog_meta.rank_for_profile(CAMPANIA, {"CAPITAL_ASSETS": 100_000.0})
    assert [x["name"] for x in out["items"] if x["name"].startswith("Cultura Cresce")] == ["Cultura Cresce - PN Cultura 21-27"]


def test_un_impresa_di_dodici_anni_non_perde_il_bando_per_il_limite_dell_altro_gruppo():
    sincronizza(scheda("Cultura Cresce - PN Cultura 21-27", CULTURA, Settore_Attivita=["Cultura"], Regioni=["Campania"]))
    vecchia = {**OFFICINA, "region": "Campania", "ateco_code": "59.14", "founded_year": date.today().year - 12}
    out = catalog_meta.rank_for_profile(vecchia, {"CAPITAL_ASSETS": 100_000.0})
    voce = next(x for x in out["items"] if x["name"].startswith("Cultura Cresce"))
    assert not any("non più di" in t or "nuove imprese" in t for t in voce["to_check"]), voce["to_check"]


def test_solo_per_start_up_innovative_vuol_dire_escluso_per_chi_non_lo_e():
    no = {**CAMPANIA, "is_innovative_startup": False}
    for titolo, chi in (("Smart&Start Italia - finanziamento per start-up innovative", "Imprese con sede in Italia."),
                        ("Smart&Start Italia", "Start-up innovative, localizzate su tutto il territorio nazionale.")):
        rec = scheda(titolo, chi)
        assert el.verdict(el.judge(open_data.record_meta(rec, date.today().isoformat()), no)) == "NON_ADATTO", titolo
        si = el.judge(open_data.record_meta(rec, date.today().isoformat()), {**CAMPANIA, "is_innovative_startup": True})
        assert not any(c["id"] == "startup" and c["result"] == "FAIL" for c in si)
    rec = scheda("Bando innovazione", "Start-up innovative e PMI con sede in Italia.")
    assert not any(c["id"] == "startup" and c["result"] == "FAIL" for c in el.judge(open_data.record_meta(rec, date.today().isoformat()), no))

