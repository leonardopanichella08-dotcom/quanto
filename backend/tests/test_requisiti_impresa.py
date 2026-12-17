"""I requisiti scritti nei bandi si confrontano con l'impresa, e dal sito di Invitalia entrano solo gli incentivi aperti e per le imprese."""
import json
from datetime import date

import pytest

from app.core import bandi, catalog_meta, company_profile, matching, relevance
from app.core.db import connect

DAY = date(2026, 12, 8)
CAPEX = {"CAPITAL_ASSETS": 30000.0}
OLD = {"company_type": "CAPITALI", "company_status": "COSTITUITA", "founded_year": 2012, "region": "Abruzzo", "ateco_code": "25.62", "is_innovative_startup": False}


def ev(bando_id, spend=None, **over):
    bandi.ensure_seeded()
    return matching.evaluate(bando_id, {**OLD, **over}, spend or CAPEX, 2026, DAY)


def result(r, cid):
    return next((c["result"] for c in r["checks"] if c["id"] == cid), None)


def test_investimenti_sostenibili_e_chiuso_e_vale_solo_in_sette_regioni():
    r = ev("INVESTIMENTI-SOSTENIBILI-4.0-2026", region="Veneto")
    assert r["fit"] == "NON_ADATTO" and result(r, "availability") == "FAIL" and result(r, "territory") == "FAIL"
    assert result(ev("INVESTIMENTI-SOSTENIBILI-4.0-2026", region="Puglia"), "territory") == "OK"


def test_simest_non_e_per_chi_ha_appena_aperto_ne_per_una_ditta():
    sim = "SIMEST-FONDO-394-PNRR"
    assert ev(sim, founded_year=2026)["fit"] == ev(sim, founded_year=2025)["fit"] == "NON_ADATTO"
    ditta = ev(sim, company_type="DITTA")
    assert ditta["fit"] == "NON_ADATTO" and not any("bilanc" in c["detail"].lower() for c in ditta["checks"] if c["id"] == "statements")
    unknown = ev(sim)                                            # dell'estero non si sa nulla: si chiede, e non si somma
    assert unknown["fit"] == "DA_VERIFICARE" and "exports_10pct" in unknown["missing_profile"]
    assert ev(sim, exports_10pct=True)["fit"] == "ADATTO"
    assert result(ev(sim, exports_10pct=True, region="Veneto"), "grant_requirement") == "UNKNOWN"


def test_la_spesa_minima_esclude_un_progetto_troppo_piccolo():
    small = {"CAPITAL_ASSETS": 15000.0}
    pmi = {"size": company_profile.size_class(12, 2_000_000.0)}
    assert ev("NUOVA-SABATINI", **pmi)["fit"] == "ADATTO"
    assert ev("NUOVA-SABATINI", small, **pmi)["fit"] == "DA_VERIFICARE"                   # spese dell'anno: il progetto può essere più grande
    assert ev("NUOVA-SABATINI", small, spend_is_plan=True, **pmi)["fit"] == "NON_ADATTO"


def test_un_bando_per_pmi_chiede_la_dimensione_prima_di_entrare_nelle_somme():
    unknown = ev("NUOVA-SABATINI")                                # non si sa quante persone lavorano in azienda: si chiede, non si dà per scontato
    assert unknown["fit"] == "DA_VERIFICARE" and result(unknown, "size") == "UNKNOWN" and "employees" in unknown["missing_profile"]
    assert ev("NUOVA-SABATINI", size=company_profile.size_class(400, 90_000_000.0))["fit"] == "NON_ADATTO"


def test_i_lavori_nei_locali_non_contano_per_la_sabatini():
    assert ev("NUOVA-SABATINI", {"CAPITAL_ASSETS": 60000.0}, spend_is_plan=True, plan_works_eur=20000)["estimate"]["eligible_base_eur"] == 40000
    assert ev("NUOVA-SABATINI", spend_is_plan=True, plan_works_eur=20000)["fit"] == "NON_ADATTO"


def test_smart_start_vale_fino_a_60_mesi_e_non_36():
    r = ev("SMART-START-ITALIA", {"CAPITAL_ASSETS": 200000.0}, founded_year=2022, is_innovative_startup=True)
    assert result(r, "company_age") == "OK"
    assert result(ev("SMART-START-ITALIA", {"CAPITAL_ASSETS": 200000.0}, founded_year=2019, is_innovative_startup=True), "company_age") == "FAIL"
    assert result(ev("SMART-START-ITALIA", {"CAPITAL_ASSETS": 200000.0}, company_status="DA_COSTITUIRE", founded_year=None, is_innovative_startup=True), "new_company") == "OK"


@pytest.mark.parametrize("over, expected", [({}, set()), ({"ateco_code": "01.11"}, {"sector"}), ({"founders_age": "OVER40"}, {"team"}), ({"company_status": "COSTITUITA", "founded_year": 2024}, {"company_age"})])
def test_resto_al_sud_2_esclude_agricoltura_chi_ha_piu_di_35_anni_e_le_attivita_gia_avviate(over, expected):
    p = {"company_status": "DA_COSTITUIRE", "founders_age": "U35", "founders_unemployed": True, "ateco_code": "56.30", **over}
    for name in ("Resto al Sud 2.0", "Autoimpiego Centro-Nord"):
        assert {c["id"] for c in relevance.founding_checks([name], p, DAY) if c["result"] == "FAIL"} == expected
    work = relevance.founding_checks(["Resto al Sud 2.0"], {**p, "founders_unemployed": False}, DAY)
    assert any(c["id"] == "work" and c["result"] == "UNKNOWN" for c in work)               # chi lavora con un reddito molto basso può ancora rientrare


def page(who, what="È un incentivo.", state="Attivo", kind="Incentivi e strumenti per le imprese"):
    return f"Titolo\nCOS’È\n{what}\nA CHI SI RIVOLGE\n{who}\nAGEVOLAZIONI\nContributo\nStato incentivo o strumento\n{state}\nData apertura\n10/12/2025\n{kind}\n"


def test_dalle_pagine_di_invitalia_si_leggono_stato_destinatari_e_regioni():
    f = catalog_meta.invitalia_facts
    south = "Si rivolge alle piccole e medie imprese localizzate in Basilicata, Calabria, Campania, Molise, Puglia, Sardegna e Sicilia."
    assert f(page(south))["regions"] == ["Basilicata", "Calabria", "Campania", "Molise", "Puglia", "Sardegna", "Sicilia"]
    cloud = f(page("L’incentivo è rivolto a Pmi in tutta Italia.", "Dotazione di 150 milioni, di cui 71 milioni riservati alle regioni Abruzzo, Puglia e Sicilia."))
    assert "regions" not in cloud and "not_a_grant" not in cloud and cloud["state"] == "APERTO"
    assert f(page("Imprese.", state="Chiuso"))["official_state"] == "CHIUSO"
    assert f(page("Imprese di ogni dimensione.", "L’investimento minimo richiesto è di 20 milioni di euro, che si riduce a 7,5 milioni di euro per il turismo."))["min_spend_eur"] == 7_500_000
    for text in (page("Imprese.", kind="Soluzioni e strumenti per le PA"), page("Il progetto si rivolge ai docenti delle scuole."), page("Imprese di ogni dimensione.", "Per imprese confiscate alla criminalità."),
                 "Numero 112\nUna pagina senza stato"):
        assert f(text)["not_a_grant"] is True


def test_una_pagina_di_invitalia_non_ancora_verificata_non_si_propone():
    bandi.ensure_seeded()
    url = "https://www.invitalia.it/incentivi-e-strumenti/"
    rows = {"CAT-INV-OLD": ("Albo fornitori vecchio", {"read_v": 2}), "CAT-INV-OK": ("Voucher di prova", {"read_v": 2, "inv_v": 1, "state": "APERTO"}),
            "CAT-INV-BIG": ("Grandi investimenti di prova", {"read_v": 2, "inv_v": 1, "min_spend_eur": 7_500_000}), "CAT-INV-DUP": ("Smart&Start Italia", {"read_v": 2, "inv_v": 1})}
    with connect() as conn:
        for bid, (name, meta) in rows.items():
            conn.execute("INSERT INTO bandi (bando_id, name, issuer, source_url, deadline, extraction_status, catalog_meta, meta_at) VALUES (?,?,'Invitalia',?,'non indicata','NOT_STARTED',?,'2026-12-01') "
                         "ON CONFLICT (bando_id) DO NOTHING", (bid, name, url + bid, json.dumps(meta)))
        due = {r["bando_id"] for r in conn.execute(f"SELECT bando_id FROM bandi WHERE bando_id LIKE 'CAT-INV-%' AND {catalog_meta.NEEDS_READING}", (catalog_meta.TITLE_PATTERN,)).fetchall()}
    try:
        shown = {x["bando_id"] for x in catalog_meta.rank_for_profile({**OLD, "is_innovative_startup": True}, CAPEX)["items"]}
        assert shown & set(rows) == {"CAT-INV-OK"} and due == {"CAT-INV-OLD"}
    finally:
        with connect() as conn:
            conn.execute("DELETE FROM bandi WHERE bando_id LIKE 'CAT-INV-%'")


def test_una_misura_con_spesa_minima_o_due_anni_di_conti_non_va_a_un_bar_appena_aperto():
    url = "https://www.invitalia.it/incentivi-e-strumenti/economia-circolare"
    f = catalog_meta.too_small_or_young
    assert f(url, {}, 30_000, 2012) and f(url, {}, 900_000, date.today().year)
    assert not f(url, {}, 900_000, 2012) and not f("https://www.regione.it/economia-circolare", {}, 30_000, 2026)
    assert relevance.sector_fails("Cultura Cresce", "01.11") and not relevance.sector_fails("Cultura Cresce", "90.01")
