"""Tutti i requisiti o niente (21/12/2026). Un bando si consiglia solo se OGNI requisito di chi può chiederlo è provato per quell'impresa: basta uno smentito
e il bando non si usa, nemmeno per il budget. Non solo «già costituita o da costituire»: start-up innovativa, dimensione, soci disoccupati, cooperative,
filiera, codici ATECO, settore scritto nel titolo, spesa minima, età dell'impresa, DURC.

I casi vengono dalla verifica sul file nazionale del 21/12: «Contributo alle edicole» (ATECO 47.62) e «Accordi per l'innovazione nella filiera automotive»
risultavano adatti a un cinema da aprire, perché la frase «chi può chiederla» diceva solo «imprese»."""
from datetime import date

import pytest
from fastapi.testclient import TestClient

from app.core import catalog_meta, company_profile as cp, eligibility as el, open_data
from app.core.db import connect
from main import app
from tests.test_ammissione import CINEMA, OFFICINA, misura, sincronizza

client = TestClient(app)
TUTTE_LE_DIMENSIONI = ["Microimpresa", "Piccola Impresa", "Media Impresa", "Grande Impresa"]
GRANDE = {**OFFICINA, "employees": 400, "size": cp.size_class(400, 9e7), "revenue_eur": 9e7}
START_UP = {**OFFICINA, "region": "Lazio", "ateco_code": "62.01", "founded_year": 2024, "employees": 4, "size": cp.size_class(4, 3e5), "is_innovative_startup": True}


def esame(rec, profilo):
    return {c["id"]: c for c in el.judge(open_data.record_meta(rec, date.today().isoformat()), profilo)}


def esito(rec, profilo):
    return el.verdict(el.judge(open_data.record_meta(rec, date.today().isoformat()), profilo))


# ------------------------------------------------------------------------------------------------ i requisiti dell'impresa
def test_una_start_up_innovativa_e_un_requisito_non_un_dettaglio():
    solo = misura(1, "Bando start-up", "Possono presentare domanda esclusivamente le start-up innovative iscritte nella sezione speciale del Registro delle imprese.", Dimensione_beneficiari=TUTTE_LE_DIMENSIONI)
    assert esame(solo, {**OFFICINA, "is_innovative_startup": False})["startup"]["result"] == "FAIL" and esito(solo, {**OFFICINA, "is_innovative_startup": False}) == "NON_ADATTO"
    assert esame(solo, START_UP)["startup"]["result"] == "OK"
    manca = esame(solo, {k: v for k, v in OFFICINA.items() if k != "is_innovative_startup"})["startup"]
    assert manca["result"] == "UNKNOWN" and manca["missing"] == "is_innovative_startup"                    # il dato manca: si chiede, non si indovina
    for chi in ("Le imprese, comprese le start-up innovative.", "Le PMI. È prevista una maggiorazione del 10% per le start-up innovative."):
        assert "startup" not in esame(misura(1, "Bando", chi, Dimensione_beneficiari=TUTTE_LE_DIMENSIONI), OFFICINA), chi       # un premio o un elenco più largo non è un requisito


def test_una_pmi_innovativa_non_si_prova_dal_profilo_e_resta_da_confermare():
    rec = misura(1, "Bando PMI innovative", "Possono beneficiare le PMI innovative iscritte alla sezione speciale del Registro delle imprese.", Dimensione_beneficiari=TUTTE_LE_DIMENSIONI)
    assert esame(rec, OFFICINA)["startup"]["result"] == "UNKNOWN" and esito(rec, OFFICINA) == "DA_CONFERMARE"


def test_una_grande_impresa_non_chiede_un_bando_per_le_pmi():
    rec = misura(1, "Bando investimenti", "Possono beneficiare esclusivamente le PMI con sede in Italia.", Dimensione_beneficiari=TUTTE_LE_DIMENSIONI)
    assert esame(rec, GRANDE)["size"]["result"] == "FAIL" and esame(rec, OFFICINA)["size"]["result"] == "OK"
    piccole = misura(1, "Bando", "Il bando è riservato alle micro e piccole imprese.", Dimensione_beneficiari=TUTTE_LE_DIMENSIONI)
    assert esame(piccole, {**OFFICINA, "employees": 120, "size": cp.size_class(120, 2e7)})["size"]["result"] == "FAIL"
    tutte = misura(1, "Bando", "Possono beneficiare le imprese di qualsiasi dimensione, anche le grandi imprese.", Dimensione_beneficiari=TUTTE_LE_DIMENSIONI)
    assert "size" not in esame(tutte, GRANDE)


def test_chi_chiede_soci_disoccupati_lo_chiede_davvero():
    rec = misura(1, "Autoimpiego", "Possono presentare domanda esclusivamente persone disoccupate o inoccupate che vogliono avviare un'impresa. Possono fare domanda le persone fisiche che intendono costituire una nuova impresa.",
                 Dimensione_beneficiari=TUTTE_LE_DIMENSIONI)
    assert esame(rec, {**CINEMA, "founders_unemployed": False})["unemployed"]["result"] == "FAIL"
    assert esame(rec, {**CINEMA, "founders_unemployed": True})["unemployed"]["result"] == "OK"
    assert esame(rec, CINEMA)["unemployed"]["missing"] == "founders_unemployed"


def test_senza_durc_regolare_nessun_aiuto():
    rec = misura(1, "Bando", "Possono beneficiare le imprese di qualsiasi dimensione.", Dimensione_beneficiari=TUTTE_LE_DIMENSIONI)
    assert esame(rec, {**OFFICINA, "durc_regular": False})["durc"]["result"] == "FAIL" and esito(rec, {**OFFICINA, "durc_regular": False}) == "NON_ADATTO"
    assert "durc" not in esame(rec, {**OFFICINA, "durc_regular": True}) and "durc" not in esame(rec, {**CINEMA, "durc_regular": False})     # chi deve aprire non ha ancora un DURC


def test_un_fondo_per_cooperative_di_lavoratori_non_e_per_una_srl():
    rec = misura(1, "Fondo rotativo per il recupero di aziende in crisi", "A lavoratori dipendenti di aziende in crisi che si sono costituiti, o intendono costituirsi, in società cooperative.", Dimensione_beneficiari=TUTTE_LE_DIMENSIONI)
    assert esame(rec, START_UP)["legal_form"]["result"] == "FAIL" and esito(rec, START_UP) == "NON_ADATTO"
    assert esame(rec, {**START_UP, "legal_form": "Società cooperativa"})["legal_form"]["result"] == "OK"


def test_una_misura_di_una_filiera_chiede_di_farne_parte():
    rec = misura(1, "Accordi per l'innovazione nella filiera automotive", "Imprese di qualsiasi dimensione.", Dimensione_beneficiari=TUTTE_LE_DIMENSIONI)
    assert esame(rec, OFFICINA)["supply_chain"]["result"] == "UNKNOWN" and esito(rec, OFFICINA) == "DA_CONFERMARE"
    assert "supply_chain" not in esame(misura(1, "Bando per la filiera produttiva regionale", "Imprese di qualsiasi dimensione.", Dimensione_beneficiari=TUTTE_LE_DIMENSIONI), OFFICINA)


def test_le_edicole_non_sono_un_cinema_anche_se_la_frase_dice_solo_imprese():
    edicole = misura(1, "Contributo alle edicole", "Le imprese che esercitano la vendita al dettaglio di giornali.", Codici_ATECO="ATECO 2025: 47.62", Dimensione_beneficiari=TUTTE_LE_DIMENSIONI)
    assert any(c["result"] == "FAIL" for c in esame(edicole, CINEMA).values()) and esito(edicole, CINEMA) == "NON_ADATTO"
    assert esito(edicole, {**OFFICINA, "ateco_code": "47.62"}) != "NON_ADATTO"                              # l'edicola invece può


def test_una_spesa_minima_e_un_requisito_come_gli_altri():
    rec = misura(1, "Contratti di sviluppo", "Possono beneficiare le imprese di qualsiasi dimensione.", Spesa_Ammessa_Min=7_500_000, Dimensione_beneficiari=TUTTE_LE_DIMENSIONI)
    meta = open_data.record_meta(rec, date.today().isoformat())
    assert meta["spend_range"].startswith("Almeno") and catalog_meta.amount_range(meta["spend_range"]) == {"min": 7_500_000.0, "max": None}       # prima si perdeva
    assert esame(rec, OFFICINA)["min_spend"]["result"] == "UNKNOWN" and esito(rec, OFFICINA) == "DA_CONFERMARE"
    assert esame(rec, {**CINEMA, "plan_total_eur": 120_000})["min_spend"]["result"] == "FAIL"
    assert esame(rec, {**OFFICINA, "plan_total_eur": 8_000_000})["min_spend"]["result"] == "OK"


def test_una_sezione_start_up_non_e_per_un_impresa_aperta_vent_anni_fa():
    rec = misura(1, "Fondo Competitività - Sezione Start up", "Lo strumento si rivolge alle PMI.", Dimensione_beneficiari=TUTTE_LE_DIMENSIONI)
    assert esame(rec, OFFICINA)["company_age"]["result"] == "FAIL" and esito(rec, OFFICINA) == "NON_ADATTO"
    assert esame(rec, START_UP)["company_age"]["result"] == "UNKNOWN"                                        # nata nel 2024: va letto il limite vero


def test_un_ente_che_compra_quote_non_da_un_contributo_e_non_si_consiglia_da_solo():
    rec = misura(1, "Fondo per l'innovazione", "Possono beneficiare le PMI.", "Il fondo acquisisce partecipazioni di minoranza nel capitale di rischio delle imprese.",
                 Forma_agevolazione=["Capitale di rischio"], Dimensione_beneficiari=TUTTE_LE_DIMENSIONI)
    assert esame(rec, START_UP)["instrument"]["result"] == "UNKNOWN" and esito(rec, START_UP) == "DA_CONFERMARE"


# ------------------------------------------------------------------------------------------------ le risposte dello studio
def test_una_risposta_dello_studio_vale_solo_per_la_frase_a_cui_risponde():
    rec = misura(1, "Bando PMI innovative", "Possono beneficiare le PMI innovative iscritte alla sezione speciale del Registro delle imprese.", Dimensione_beneficiari=TUTTE_LE_DIMENSIONI)
    checks = el.judge(open_data.record_meta(rec, date.today().isoformat()), OFFICINA)
    aperto = next(c for c in checks if c["id"] == "startup")
    si = {el.signature(aperto): {"answer": "SI", "check_id": "startup", "label": aperto["label"], "at": "2026-12-21T10:00:00", "by": "studio"}}
    assert el.verdict(el.apply_confirmations(checks, si)) == "ADATTO"
    assert el.verdict(el.apply_confirmations(checks, {k: {**v, "answer": "NO"} for k, v in si.items()})) == "NON_ADATTO"
    cambiata = [{**c, "detail": c["detail"] + " (testo nuovo)"} if c["id"] == "startup" else c for c in checks]
    assert el.verdict(el.apply_confirmations(cambiata, si)) == "DA_CONFERMARE"                              # l'ente ha cambiato la frase: la risposta vecchia non vale


def test_le_spese_ammesse_non_decidono_mai_l_ammissione():
    base = [{"id": "who", "label": "Chi", "result": "OK", "decisive": True, "detail": "x"}]
    assert el.verdict(base + [{"id": "categories", "label": "Spese", "result": "FAIL", "decisive": True, "detail": "x"}]) == "ADATTO"
    assert el.verdict(base + [{"id": "size", "label": "Dimensione", "result": "FAIL", "decisive": True, "detail": "x"}]) == "NON_ADATTO"


def test_senza_spesa_massima_non_si_inventa_un_tetto():
    meta = {"form": ["Contributo/Fondo perduto"], "benefit_range": "Fino a 50.000 €", "costs": ["Impianti/Macchinari/Attrezzature"]}
    assert catalog_meta.provisional_estimate(meta, {"CAPITAL_ASSETS": 100_000.0}) is None
    assert catalog_meta.provisional_estimate({**meta, "spend_range": "Fino a 100.000 €"}, {"CAPITAL_ASSETS": 100_000.0})["ceiling_eur"] == 50_000.0


def test_le_regioni_ripetute_nel_file_ufficiale_si_contano_una_volta():
    meta = open_data.record_meta(misura(1, "Bando", "Imprese.", Regioni=["Veneto", "Veneto", "Trentino-Alto Adige/Südtirol", "Trentino-Alto Adige/Südtirol"]), date.today().isoformat())
    assert len(meta["regions"]) == 2


# ------------------------------------------------------------------------------------------------ la verifica prima del budget, dalle rotte
def scheda(nome):
    with connect() as conn:
        return conn.execute("SELECT bando_id FROM bandi WHERE name=?", (nome,)).fetchone()["bando_id"]


def cliente(nome, campi, headers=None):
    h = {**(headers or {}), "X-Client-Id": str(client.post("/api/v2/clients", json={"name": nome}, headers=headers or {}).json()["id"])}
    assert client.put("/api/v2/profile", json={"fields": campi}, headers=h).status_code == 200
    return h


OFFICINA_CAMPI = {"company_type": "CAPITALI", "company_status": "COSTITUITA", "region": "Veneto", "province": "PD", "ateco_code": "25.62", "founded_year": 2005, "employees": 40,
                  "is_innovative_startup": False, "durc_regular": True}


def test_il_budget_non_si_prepara_se_un_requisito_e_smentito():
    sincronizza(misura(501, "Bando start-up innovative", "Possono presentare domanda esclusivamente le start-up innovative iscritte nella sezione speciale del Registro delle imprese.",
                       Dimensione_beneficiari=TUTTE_LE_DIMENSIONI))
    bid = scheda("Bando start-up innovative")
    h = cliente("Officina", OFFICINA_CAMPI)
    v = client.post("/api/v2/profile/admission", json={"bando_id": bid}, headers=h).json()
    assert v["verdict"] == "NON_ADATTO" and v["can_budget"] is False and v["failed"] >= 1
    r = client.post("/api/v2/profile/template", json={"bando_id": bid, "scale_pct": 40}, headers=h)
    assert r.status_code == 422 and "non può chiedere" in r.text


def test_le_risposte_di_un_cliente_non_valgono_per_un_altro():
    sincronizza(misura(502, "Bando PMI innovative", "Possono beneficiare le PMI innovative iscritte alla sezione speciale del Registro delle imprese.", Dimensione_beneficiari=TUTTE_LE_DIMENSIONI))
    bid = scheda("Bando PMI innovative")
    uno, due = cliente("Uno", OFFICINA_CAMPI), cliente("Due", OFFICINA_CAMPI)
    v = client.post("/api/v2/profile/admission", json={"bando_id": bid}, headers=uno).json()
    sig = next(r["sig"] for r in v["requirements"] if r["id"] == "startup")
    dopo = client.post("/api/v2/profile/admission/confirm", json={"bando_id": bid, "sig": sig, "answer": "SI"}, headers=uno).json()
    assert dopo["verdict"] == "ADATTO"
    assert client.post("/api/v2/profile/admission", json={"bando_id": bid}, headers=due).json()["verdict"] == "DA_CONFERMARE"
    tolta = client.post("/api/v2/profile/admission/confirm", json={"bando_id": bid, "sig": sig, "answer": "TOGLI"}, headers=uno).json()
    assert tolta["verdict"] == "DA_CONFERMARE"


def test_la_verifica_vuole_un_cliente_e_un_requisito_vero():
    sincronizza(misura(503, "Bando qualunque", "Possono beneficiare le PMI.", Dimensione_beneficiari=TUTTE_LE_DIMENSIONI))
    bid = scheda("Bando qualunque")
    assert client.post("/api/v2/profile/admission", json={"bando_id": bid}).status_code == 422          # senza cliente non c'è un'impresa da confrontare
    h = cliente("Tre", OFFICINA_CAMPI)
    assert client.post("/api/v2/profile/admission/confirm", json={"bando_id": bid, "sig": "abcdef0123456789", "answer": "SI"}, headers=h).status_code == 422
    assert client.post("/api/v2/profile/admission/confirm", json={"bando_id": bid, "sig": "abcdef0123456789", "answer": "FORSE"}, headers=h).status_code == 422
    assert client.post("/api/v2/profile/admission", json={"bando_id": "NON-ESISTE"}, headers=h).status_code == 404


def test_un_bando_non_adatto_non_passa_nemmeno_dalle_voci_scritte_a_mano():
    """22/12: la bozza automatica era bloccata, ma nella pagina Budget si sceglieva il bando a mano e nessuno guardava i requisiti; lo stesso nel piano."""
    sincronizza(misura(504, "Bando solo start-up", "Possono presentare domanda esclusivamente le start-up innovative iscritte nella sezione speciale del Registro delle imprese.",
                       Dimensione_beneficiari=TUTTE_LE_DIMENSIONI))
    bid = scheda("Bando solo start-up")
    h = cliente("Quattro", OFFICINA_CAMPI)
    voce = {"item_id": "V1", "description": "Consulenza", "category": "CONSULTING", "source_c_ref": "DOC-1", "amount_eur": 1000}
    corpo = {"project_id": "PRJ-1", "grant_rules": {"bando_id": bid, "bando_name": "Bando solo start-up", "max_hourly_rate_personnel": 35.0, "max_consulting_percentage": 0.2,
                                                    "max_overhead_percentage": 0.07, "rule_version_hash": "a8f3b129c9e840134012480a2"}, "cost_items": [voce]}
    for rotta in ("/api/v2/budget/validate", "/api/v2/budget/export/pdf", "/api/v2/budget/export/xlsx"):
        r = client.post(rotta, json=corpo, headers=h)
        assert r.status_code == 422 and "non può chiedere" in r.text, (rotta, r.status_code, r.text[:200])
    assert client.post("/api/v2/budget/validate", json=corpo).status_code == 200                       # senza un cliente non c'è un'impresa da confrontare

    linea = {"fund_id": bid, "name": "Bando solo start-up", "allowed_categories": ["CONSULTING"], "coverage_pct": 0.5}
    spese = [{"item_id": "S1", "category": "CONSULTING", "amount_eur": 10_000}]
    piano = {"fiscal_year": 2026, "historical_expenses": spese, "available_funding_lines": [linea]}
    r = client.post("/api/v2/allocation/optimize", json=piano, headers=h)
    assert r.status_code == 409 and "non può chiedere" in r.text
    r = client.post("/api/v2/allocation/optimize", json={**piano, "available_funding_lines": [linea, {**linea, "fund_id": "LINEA-LIBERA", "name": "Linea dello studio"}]}, headers=h)
    assert r.status_code == 200 and "Fuori dal piano" in r.json()["summary"], r.text[:300]
    assert r.json()["funds_involved"] != [] and bid not in str(r.json()["allocation_plan"])

