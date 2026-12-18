"""I tre agenti (Agevolazioni, Allocazione, Confronto): chi si assume persona per persona, bandi regionali collegati, consiglio verificato con le regole del bando, tasso di ammissione, segnali di pertinenza."""
import json
from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient

from app.core import bandi, measures, relevance, template_examples as te, template_learning as tl
from app.core.db import connect
from app.core.ingestion import Ingestion
from main import app

client = TestClient(app)
PROFILE = {"company_type": "CAPITALI", "company_status": "COSTITUITA", "region": "Puglia", "employees": 8, "durc_regular": True}
D = date(2026, 10, 24)
RETAIL = {"region": "Abruzzo", "ateco_code": "47.71.10", "size": {"code": "MICRO", "is_sme": True, "label": "Microimpresa"}}
BANDO = "BANDO-AGENTI"


# ------------------------------------------------------------------------------------------------ Agevolazioni
def test_each_person_gets_the_single_richest_measure_that_fits_the_company_and_the_person():
    r = measures.assign(PROFILE, [{"age": "UNDER35", "gender": "M", "unemployed": "GE24", "year": 2026},       # giovane disoccupato da due anni: Bonus Giovani, 650 € × 24 mesi (sede in ZES)
                                  {"age": "OVER35", "gender": "F", "unemployed": "12_24", "year": 2026, "home_zes": "SI"}], D)    # donna oltre i 35 che abita al Sud: solo Bonus Donne, 800 € × 12 mesi
    a, b = r["positions"][0]["best"], r["positions"][1]["best"]
    assert (a["id"], a["months"], a["value_eur"], a["sure"]) == ("BONUS_GIOVANI_2026", 24, 15600, True)
    assert (b["id"], b["months"], b["value_eur"], b["sure"]) == ("BONUS_DONNE_2026", 12, 9600, True)
    assert r["total_eur"] == 25200 and r["counted"] == 2 and {i["id"] for i in r["items"]} == {"BONUS_GIOVANI_2026", "BONUS_DONNE_2026"}
    assert "BONUS_DONNE_2026" in {x["id"] for x in r["positions"][0]["rejected"]}                  # e dice perché le altre non valgono per lei


def test_two_different_exonerations_for_two_different_people_are_both_counted():
    """Prima un solo esonero per gruppo contava sempre: due persone con due esoneri diversi ne perdevano uno."""
    r = measures.assign(PROFILE, [{"age": "UNDER35", "gender": "M", "unemployed": "GE24", "year": 2026}, {"age": "OVER35", "gender": "F", "unemployed": "GE24", "year": 2026, "home_zes": "SI"}], D)
    sel = measures.selection(PROFILE, [{"id": i["id"], "hires": i["hires"], "months": i["months"], "caps": i["caps"], "assigned": True} for i in r["items"]], D)
    assert sel["total_max_eur"] == 15600 + 19200 and sel["counted"] == 2 and all(x["counted"] and x["exact"] for x in sel["items"])
    old = measures.selection(PROFILE, [{"id": "BONUS_GIOVANI_2026", "hires": 1}, {"id": "BONUS_DONNE_2026", "hires": 1}], D)          # senza assegnazione resta la regola prudente
    assert sum(1 for x in old["items"] if x["counted"]) == 1


def test_a_person_with_missing_data_is_shown_but_never_summed():
    r = measures.assign(PROFILE, [{"age": "OVER35"}, {}], D)
    first = r["positions"][0]["best"]
    assert first["sure"] is False and first["to_check"] and r["items"] == [] and r["total_eur"] == 0 and r["uncertain_max_eur"] > 0
    nobody = measures.assign(PROFILE, [{"age": "OVER35", "gender": "M", "unemployed": "LT6", "year": 2026}], D)["positions"][0]
    assert nobody["best"] is None and nobody["message"]                                              # nessuna misura vale: lo dice


def test_assign_respects_company_conditions_and_the_endpoint_validates():
    r = measures.assign({**PROFILE, "durc_regular": False}, [{"age": "UNDER35", "gender": "F", "unemployed": "GE24", "year": 2026}], D)
    assert r["positions"][0]["best"] is None and r["positions"][0]["rejected"]
    ok = client.post("/api/v2/profile/measures/assign", json={"positions": [{"age": "UNDER35", "gender": "F", "unemployed": "GE24", "year": "2026"}, {"year": ""}]})
    assert ok.status_code == 200 and len(ok.json()["positions"]) == 2
    assert client.post("/api/v2/profile/measures/assign", json={"positions": [{} for _ in range(51)]}).status_code == 422


def test_exonerations_2026_never_count_for_a_hire_in_the_following_year():
    """Il piano è dell'anno dopo: gli esoneri 2026 valgono solo per chi è assunto entro il 31/12/2026. Prima si sommavano comunque."""
    later = measures.assign(PROFILE, [{"age": "UNDER35", "gender": "M", "unemployed": "GE24", "year": 2027}], D)["positions"][0]
    assert later["best"] is None and "31/12/2026" in later["message"] and "31/12/2026" in next(r["why"] for r in later["rejected"] if r["id"] == "BONUS_GIOVANI_2026")
    unknown = measures.assign(PROFILE, [{"age": "UNDER35", "gender": "M", "unemployed": "GE24"}], D)
    assert unknown["positions"][0]["best"]["sure"] is False and "l'anno di assunzione" in unknown["positions"][0]["best"]["to_check"] and unknown["total_eur"] == 0


def test_a_certain_measure_counts_and_a_richer_uncertain_one_is_shown_apart():
    r = measures.assign(PROFILE, [{"age": "UNDER35", "unemployed": "GE24", "year": 2026, "home_zes": "SI"}], D)          # sesso non indicato: il Bonus Giovani è certo, il Bonus Donne forse
    p = r["positions"][0]
    assert p["best"]["id"] == "BONUS_GIOVANI_2026" and p["best"]["sure"] and r["total_eur"] == 15600
    assert p["better_if"]["id"] == "BONUS_DONNE_2026" and p["better_if"]["missing"] == ["il sesso"]


def test_il_bonus_donne_guarda_dove_abita_la_lavoratrice_non_la_sede_dell_impresa():
    """Circolare INPS 57/2026, par. 4, lettera D. Prima una sede in Puglia bastava per promettere 800 € al mese."""
    donna = {"age": "OVER35", "gender": "F", "unemployed": "GE24", "year": 2026}

    def vale(regione, **casa):
        return measures.assign({**PROFILE, "region": regione, "employees": 40}, [{**donna, **casa}], D)
    assert vale("Puglia")["total_eur"] == vale("Puglia", home_zes="NO")["total_eur"] == vale("Lombardia")["total_eur"] == 650 * 24
    assert vale("Lombardia", home_zes="SI")["total_eur"] == vale("Puglia", home_zes="SI")["total_eur"] == 800 * 24
    assert "800 €" in vale("Puglia")["positions"][0]["best"]["hint"] and vale("Puglia", home_zes="NO")["positions"][0]["best"]["hint"] is None
    due = measures.assign({**PROFILE, "employees": 40}, [{**donna, "home_zes": "SI"}, donna], D)
    voce = due["items"][0]
    assert voce["caps"] == [800, 650] and measures.selection(PROFILE, due["items"], D)["total_max_eur"] == (800 + 650) * 24 == due["total_eur"]
    falso = measures.selection(PROFILE, [{**voce, "caps": [99999, 99999]}], D)                        # dalla pagina non può arrivare un tetto inventato
    assert falso["total_max_eur"] == 650 * 48


def test_chi_lavora_da_poco_puo_rientrare_per_un_altra_categoria_e_non_si_esclude():
    """Le circolari ammettono anche chi ha 15-24 anni o è senza diploma, senza i 6 mesi. Prima QUANTO rispondeva «non vale»."""
    p = measures.assign(PROFILE, [{"age": "UNDER35", "gender": "M", "unemployed": "LT6", "year": 2026}], D)
    b = p["positions"][0]["best"]
    assert b["id"] == "BONUS_GIOVANI_2026" and b["months"] == 12 and b["sure"] is False and "15 e 24 anni" in b["to_check"][0] and p["total_eur"] == 0


def test_the_age_of_the_check_is_reported_so_a_stale_one_is_visible():
    quando = date.fromisoformat(measures.VERIFIED_ON)
    presto, tardi = (measures.for_company(PROFILE, quando + timedelta(days=d)) for d in (16, 46))
    assert presto["verified_age_days"] == 16 and presto["stale"] is False and tardi["stale"] is True


def test_regional_measures_are_linked_to_the_open_bandi_of_the_catalog_that_concern_the_company():
    with connect() as conn:
        for bid, name, issuer, dl in (("CAT-TIR-PUG", "Avviso tirocini extracurriculari Regione Puglia", "Regione Puglia", "2099-12-31"),
                                      ("CAT-TIR-LOM", "Avviso tirocini Regione Lombardia", "Regione Lombardia", "2099-12-31"),
                                      ("CAT-TIR-OLD", "Avviso tirocini Regione Puglia 2019", "Regione Puglia", "2019-12-31")):
            conn.execute("INSERT INTO bandi (bando_id, name, issuer, source_url, catalog_status, extraction_status, deadline, summary, catalog_meta, meta_at) VALUES (?,?,?,?,?,?,?,?,?,?)",
                         (bid, name, issuer, "https://example.test/" + bid, "CATALOGED", "NOT_STARTED", dl, "s", json.dumps({}), "2026-11-07T00:00:00+00:00"))
    found = bandi.open_by_terms(["tirocini", "garanzia giovani"], PROFILE)
    assert [f["bando_id"] for f in found] == ["CAT-TIR-PUG"]                          # solo aperti e della sua regione
    assert bandi.open_by_terms([], PROFILE) == [] and bandi.open_by_terms(["ab"], PROFILE) == []


def test_names_with_punctuation_are_found_and_regional_links_need_the_region():
    with connect() as conn:
        for bid, name in (("CAT-OCC-PUG", "Incentivi all'occupazione Regione Puglia 2026"), ("CAT-SS", "Smart&Start Italia")):
            conn.execute("INSERT INTO bandi (bando_id, name, issuer, source_url, catalog_status, extraction_status, deadline, summary, catalog_meta, meta_at) VALUES (?,?,?,?,?,?,?,?,?,?)",
                         (bid, name, "Ente", "https://example.test/" + bid, "CATALOGED", "NOT_STARTED", "2099-12-31", "s", json.dumps({}), "2026-11-07T00:00:00+00:00"))
    assert [f["bando_id"] for f in bandi.open_by_terms(["incentivi all'occupazione"], PROFILE)] == ["CAT-OCC-PUG"]
    assert "CAT-SS" in [f["bando_id"] for f in bandi.open_by_terms(["smart&start"], PROFILE)]              # trovato anche lo Smart&Start curato: giusto
    body = client.get("/api/v2/profile/measures").json()                 # nessun profilo: la regione manca, i bandi regionali non si mostrano
    tir = next(i for f in body["families"] for i in f["items"] if i["id"] == "TIROCINIO_GARANZIA_GIOVANI")
    assert tir["linked"] == [] and "regione" in tir["linked_note"]


def test_regional_links_do_not_match_unrelated_bandi_that_share_a_word():
    """«Voucher occupazionali» non è il «Voucher Doppia Transizione»; il bonus per trasformare un tirocinio non è la «trasformazione digitale»."""
    with connect() as conn:
        for bid, name in (("CAT-VDT", "Bando Voucher Doppia Transizione 2026 Puglia"), ("CAT-TD", "Avviso trasformazione digitale delle PMI pugliesi"),
                          ("CAT-VOC", "Voucher occupazionali Regione Puglia"), ("CAT-TT", "Bonus per la trasformazione dei tirocini in contratti Puglia")):
            conn.execute("INSERT INTO bandi (bando_id, name, issuer, source_url, catalog_status, extraction_status, deadline, summary, catalog_meta, meta_at) VALUES (?,?,?,?,?,?,?,?,?,?)",
                         (bid, name, "Regione Puglia", "https://example.test/" + bid, "CATALOGED", "NOT_STARTED", "2099-12-31", "s", json.dumps({}), "2026-11-07T00:00:00+00:00"))
    voucher = [f["bando_id"] for f in bandi.open_by_terms(measures.BY_ID["VOUCHER_OCCUPAZIONALI"]["search"], PROFILE)]
    transf = [f["bando_id"] for f in bandi.open_by_terms(measures.BY_ID["BONUS_TRASFORMAZIONE_TIROCINIO"]["search"], PROFILE)]
    assert voucher == ["CAT-VOC"] and transf == ["CAT-TT"]


# ------------------------------------------------------------------------------------------------ Confronto
def _shares(**kw):
    base = {k: 0.0 for k in tl.SHARES}
    base.update({"personnel_pct": 0.40, "assets_pct": 0.35, "consulting_pct": 0.20, "training_pct": 0.05})
    base.update(kw)
    return base


def test_the_recommendation_is_checked_against_the_rules_of_the_bando_and_brought_inside_the_caps():
    rules = {"eligible_categories": ["PERSONNEL", "CAPITAL_ASSETS", "CONSULTING"], "max_consulting_percentage": 0.15}
    sh = _shares()
    assert te.verify_shares(rules, sh)["outcome"] == "NON_CONFORME"
    fitted = tl._fit(rules, sh)
    assert te.verify_shares(rules, fitted)["outcome"] == "CONFORME" and abs(sum(fitted.values()) - 1) < 1e-4
    assert fitted["consulting_pct"] <= 0.15 + 1e-6 and fitted["training_pct"] == 0          # la voce non ammessa esce, le consulenze scendono al tetto
    assert tl.rules_check(None, sh)["available"] is False and "regole" in tl.rules_check("NON-ESISTE", sh)["message"]


def _seed_templates(n=3, outcomes=None):
    Ingestion.catalog(BANDO, "Bando per i test degli agenti", "Regione", None, None)
    for i in range(n):
        client.post("/api/v2/templates", json={"ateco_code": "01.11", "bando_id": BANDO, "shares": {"personnel_pct": 0.1, "assets_pct": 0.5, "consulting_pct": 0.2, "research_pct": 0.1, "overhead_pct": 0.1},
                                               "outcome": (outcomes or ["BOZZA"] * n)[i], "shared": True})


def test_recommend_and_draft_carry_a_rules_check(monkeypatch):
    _seed_templates(3)
    monkeypatch.setattr(tl, "_rules_of", lambda b: {"eligible_categories": ["PERSONNEL", "CAPITAL_ASSETS"], "max_consulting_percentage": 0.05})
    r = tl.recommend("anonymous", "01.11", BANDO, draft={"personnel_pct": 0.5, "assets_pct": 0.5})
    assert r["rules_check"]["available"] and r["rules_check"]["outcome"] != "CONFORME"
    assert r["comparison"]["rules_check"]["available"] and r["comparison"]["rules_check"]["outcome"] == "CONFORME"
    monkeypatch.setattr(tl, "_rules_of", lambda b: None)
    assert tl.recommend("anonymous", "01.11", BANDO)["rules_check"]["available"] is False


def test_win_rate_needs_three_decided_outcomes_and_never_counts_examples():
    _seed_templates(4, ["AMMESSO", "PRESENTATO", "AMMESSO", "NON_AMMESSO"])
    w = tl.win_rate("anonymous", BANDO, "01.11")
    assert w["wins"] == 2 and w["decided"] == 3 and w["rate_pct"] == 67 and "ammessi su 3" in w["text"]
    assert tl.win_rate("anonymous", "NON-ESISTE", "01.11") is None
    r = client.get(f"/api/v2/templates/win-rate?bando_id={BANDO}&ateco_code=01.11")
    assert r.status_code == 200 and r.json()["win_rate"]["decided"] == 3


def test_win_rate_is_absent_with_fewer_than_three_decided_outcomes():
    _seed_templates(3, ["AMMESSO", "PRESENTATO", "BOZZA"])
    assert tl.win_rate("anonymous", BANDO, "01.11") is None


# ------------------------------------------------------------------------------------------------ Allocazione
def test_studios_can_signal_a_wrong_relevance_verdict_anonymously_and_hq_sees_the_summary():
    with connect() as conn:
        conn.execute("INSERT INTO bandi (bando_id, name, issuer, source_url, catalog_status, extraction_status, deadline, summary, catalog_meta, meta_at) VALUES (?,?,?,?,?,?,?,?,?,?)",
                     ("CAT-SEGNALE", "Avviso generico 2026", "Ente", "https://example.test/x", "CATALOGED", "NOT_STARTED", "2099-12-31", "s", "{}", "2026-11-07T00:00:00+00:00"))
    assert relevance.record_signal("studio@example.test", "CAT-SEGNALE", "NOT_FOR_ME", "DA_VERIFICARE", RETAIL) == {"ok": True}
    relevance.record_signal("studio@example.test", "CAT-SEGNALE", "NOT_FOR_ME", "DA_VERIFICARE", RETAIL)           # lo stesso studio conta una volta sola
    relevance.record_signal("altro@example.test", "CAT-SEGNALE", "NOT_FOR_ME", "ADATTO", RETAIL)
    s = relevance.signal_summary()
    assert s[0]["bando_id"] == "CAT-SEGNALE" and s[0]["studios"] == 2 and s[0]["signal"] == "NOT_FOR_ME"
    with pytest.raises(ValueError):
        relevance.record_signal("studio@example.test", "CAT-SEGNALE", "BOH", None, RETAIL)
    with pytest.raises(KeyError):
        relevance.record_signal("studio@example.test", "NON-ESISTE", "FOR_ME", None, RETAIL)
    assert client.post("/api/v2/bandi/CAT-SEGNALE/signal", json={"signal": "FOR_ME"}).status_code == 200


def test_the_agent_states_are_accepted_per_work():
    job = client.post("/api/v2/clients", json={"name": "Lavoro agenti"}).json()["id"]
    h = {"X-Client-Id": str(job)}
    for key, value in (("measure_positions", {"positions": [{"age": "UNDER35"}]}), ("agent_seen", {"allocation": {"fit": ["A"], "at": "2026-11-09"}})):
        assert client.put(f"/api/v2/clients/current/state/{key}", json={"value": value}, headers=h).status_code == 200
        assert client.get(f"/api/v2/clients/current/state/{key}", headers=h).json()["value"] == value


# ------------------------------------------------------------------------------------------------ verifica del 10 novembre (seconda): budget solo dove serve, territorio provato, studio che dice cosa fare
def test_an_automatic_tax_credit_or_a_guarantee_never_has_a_budget_and_is_called_agevolazione():
    from app.core import funding_modes as fm
    assert fm.from_forms(["Credito d'imposta"]) == {"budget": False, "noun": "agevolazione", "form": "Credito d'imposta"}
    assert fm.from_forms(["Garanzia"])["budget"] is False and fm.from_forms(["Contributo/Fondo perduto"])["budget"] is True
    assert fm.from_forms([], "Agevolazioni fiscali finalizzate all'assunzione di dipendenti detenuti")["noun"] == "agevolazione"
    assert fm.from_forms([], "Avviso per le imprese")["budget"] is None                      # non si sa: si saprà con lo studio
    assert fm.describe("CREDITO_AUTOMATICO")["budget"] is False and fm.describe("PROGETTO_INVESTIMENTO")["budget"] is True and fm.describe("SPESE_CORRENTI")["budget"] is True


def test_the_draft_budget_is_refused_for_an_agevolazione_without_budget():
    from app.core import bandi as b, company_profile as cp, matching
    b.ensure_seeded()
    d = b.get_bando_detail("IPERAMMORTAMENTO-2026")
    assert d["access"]["budget"] is False and d["access"]["noun"] == "agevolazione"
    with pytest.raises(cp.ProfileError) as e:
        matching.budget_template("chiunque", "IPERAMMORTAMENTO-2026", 100)
    assert "non chiede un budget" in str(e.value)
    r = client.get("/api/v2/bandi/IPERAMMORTAMENTO-2026").json()
    assert r["access"]["budget"] is False and r["study"]["budget"] is False and r["study"]["budget_ready"] is False


def test_a_bando_of_a_municipality_outside_the_company_region_is_never_proposed():
    """Un'impresa abruzzese non deve vedere il bando del Comune di Corleto Perticara (Basilicata), anche se il Comune non è un capoluogo noto."""
    abruzzo = {"region": "Abruzzo", "ateco_code": "47.71"}
    name = "Comune Di Corleto Pertica Bando Occupazione E Territorio Lassunzione Da Parte Di Imprese"
    assert relevance.local_entity(name, "") == "Comune di Corleto Pertica"
    assert [f["id"] for f in relevance.text_fails(name, "incentivi.gov.it", "", abruzzo)] == ["territory"]
    assert relevance.text_fails("Comune di Pescara: contributi alle imprese", "", "", abruzzo) == []                 # capoluogo noto, nella sua regione
    assert relevance.text_fails("Comune di Lanciano contributi commercio", "", "", abruzzo, {"regions": ["Abruzzo"]}) == []   # la scheda ufficiale lo colloca
    assert relevance.text_fails("Comune di Matera contributi", "", "", abruzzo)[0]["id"] == "territory"
    assert relevance.text_fails("Contributi CCIAA Irpinia Sannio", "", "", abruzzo)[0]["id"] == "territory"
    assert relevance.in_region("Voucher Regione Abruzzo", "", None, "Abruzzo") and not relevance.in_region("Agevolazioni fiscali nazionali", "", None, "Abruzzo")
    with connect() as conn:
        conn.execute("INSERT INTO bandi (bando_id, name, issuer, source_url, catalog_status, extraction_status, deadline, summary, catalog_meta, meta_at) VALUES (?,?,?,?,?,?,?,?,?,?)",
                     ("CAT-CORLETO", name, "incentivi.gov.it", "https://example.test/c", "CATALOGED", "NOT_STARTED", "2099-12-31", "s", "{}", "2026-11-07T00:00:00+00:00"))
        conn.execute("INSERT INTO bandi (bando_id, name, issuer, source_url, catalog_status, extraction_status, deadline, summary, catalog_meta, meta_at) VALUES (?,?,?,?,?,?,?,?,?,?)",
                     ("CAT-DETENUTI", "Agevolazioni fiscali finalizzate all'assunzione di dipendenti detenuti o internati", "incentivi.gov.it", "https://example.test/d", "CATALOGED", "NOT_STARTED", "2099-12-31", "s", "{}", "2026-11-07T00:00:00+00:00"))
    terms = measures.BY_ID["INCENTIVI_OCCUPAZIONE_FSE"]["search"]
    assert bandi.open_by_terms(terms, abruzzo, 10, regional=True) == []                      # né il Comune lucano né la misura nazionale: per una misura regionale serve la prova della regione
    detenuti = [x for x in bandi.open_by_terms(terms, abruzzo, 10) if x["bando_id"] == "CAT-DETENUTI"]
    assert detenuti and detenuti[0]["noun"] == "agevolazione" and detenuti[0]["budget"] is False


def test_the_study_state_says_what_can_be_done_and_proposes_a_retry_only_when_it_helps():
    from app.core import pipeline
    with connect() as conn:
        conn.execute("INSERT INTO bandi (bando_id, name, issuer, source_url, catalog_status, extraction_status, deadline, summary, catalog_meta, meta_at) VALUES (?,?,?,?,?,?,?,?,?,?)",
                     ("CAT-MAI", "Avviso mai studiato", "Ente", "https://example.test/m", "CATALOGED", "NOT_STARTED", "2099-12-31", "s", "{}", "2026-11-07T00:00:00+00:00"))
    never = pipeline.study_state("CAT-MAI")
    assert never["studied"] is False and never["budget_ready"] is False and never["retry"] is False and "Non ancora studiato" in never["verdict"]
    cur = pipeline.study_state("IPERAMMORTAMENTO-2026")                                     # curato: studiato, niente da rifare, niente budget
    assert cur["studied"] and cur["retry"] is False and "non chiede un budget" in cur["verdict"]


# ------------------------------------------------------------------------------------------------ terza verifica dell'utente (10 novembre 2026)
def test_an_investment_financing_is_a_bando_with_budget_even_if_its_text_talks_about_liquidity():
    """«Finanziamento agevolato per la realizzazione di investimenti…» risultava «garanzia» dalle parole del testo: la scheda e il nome dicono che è un bando a progetto."""
    from app.core import funding_modes as fm
    name = "Finanziamento agevolato per la realizzazione di investimenti per l'innovazione digitale e/o per la transizione ecologica"
    texts = [name, "Il finanziamento sostiene la liquidità. Garanzia sui finanziamenti: esenzione. Capitale circolante."]
    plain = fm.classify(None, texts)
    assert fm.MODES[plain["primary"]]["budget"] is False                                     # le sole parole sbagliano
    r = fm.classify(None, texts, forms=["Finanziamento agevolato"], name=name)
    assert r["primary"] == "PROGETTO_INVESTIMENTO" and r["modes"][0]["budget"] is True and "Scheda ufficiale" in r["modes"][0]["evidence"][0] and r["reconciled"]
    guarantee = fm.classify("GARANZIA_PUBBLICA", ["Fondo di garanzia per le PMI", "garanzia pubblica sui finanziamenti"], forms=["Garanzia"], name="Fondo di garanzia per le PMI")
    assert guarantee["primary"] == "GARANZIA_LIQUIDITA"                                       # la scheda conferma: resta senza budget
    liquidity = fm.classify(None, ["Finanziamento per esigenze di liquidità", "capitale circolante e liquidità"], forms=["Finanziamento agevolato"], name="Finanziamento per esigenze di liquidità")
    assert liquidity["primary"] == "GARANZIA_LIQUIDITA"
    credit = fm.classify("CREDITO_D_IMPOSTA", ["Credito d'imposta per investimenti in beni strumentali"], forms=["Finanziamento agevolato"], name="Credito d'imposta per investimenti in beni strumentali")
    assert credit["primary"] == "CREDITO_AUTOMATICO"                                          # «credito d'imposta» nel nome: resta un'agevolazione


def test_a_new_company_bando_is_not_adatto_for_an_old_company_and_asks_the_year_when_unknown():
    text = "Le agevolazioni sono rivolte alle micro e piccole imprese costituite da non più di 60 mesi, la cui compagine societaria sia composta, per oltre la metà numerica dei soci, da giovani tra i 18 e i 35 anni ovvero da donne."
    old = relevance.founding_checks(["ON - Oltre Nuove imprese a tasso zero", text], {"founded_year": 2010}, D)
    age = next(c for c in old if c["id"] == "company_age")
    assert age["result"] == "FAIL" and "60 mesi" in age["detail"] and "2010" in age["detail"]
    young = next(c for c in relevance.founding_checks(["ON", text], {"founded_year": 2024}, D) if c["id"] == "company_age")
    assert young["result"] == "OK"
    unknown = next(c for c in relevance.founding_checks(["ON", text], {}, D) if c["id"] == "company_age")
    assert unknown["result"] == "UNKNOWN" and unknown["missing"] == "founded_year"
    team = next(c for c in relevance.founding_checks(["ON", text], {"founded_year": 2024, "founders_age": "OVER40", "women_majority": False}, D) if c["id"] == "team")
    assert team["result"] == "FAIL"
    ok = next(c for c in relevance.founding_checks(["ON", text], {"founded_year": 2024, "founders_age": "OVER40", "women_majority": True}, D) if c["id"] == "team")
    assert ok["result"] == "OK"
    assert relevance.founding_checks(["Bando innovazione", "Possono partecipare le PMI, comprese le imprese a prevalenza femminile."], {"women_majority": False}, D) == []
    assert relevance.founding_checks(["Bando innovazione", "Punteggio aggiuntivo per le imprese composte in prevalenza da giovani."], {"founders_age": "OVER40"}, D) == []
    named = relevance.founding_checks(["Contributi alle nuove imprese del territorio", ""], {"founded_year": D.year - 2}, D)
    assert named and named[0]["result"] == "UNKNOWN"                                           # il testo non dice il limite: per un'impresa di due anni resta da verificare
    assert relevance.founding_checks(["Contributi alle nuove imprese del territorio", ""], {"founded_year": 2010}, D)[0]["result"] == "FAIL"     # ma una del 2010 non è una nuova impresa
    assert relevance.founding_checks(["ON", text], {"company_status": "DA_COSTITUIRE"}, D) == [] or all(c["id"] != "company_age" for c in relevance.founding_checks(["ON", text], {"company_status": "DA_COSTITUIRE"}, D))


def test_the_catalog_search_covers_the_schede_not_yet_read_and_a_page_that_fails_does_not_block_the_queue(monkeypatch):
    from app.core import catalog_meta
    profile = {"region": "Abruzzo", "ateco_code": "47.71", "size": {"code": "MICRO", "is_sme": True}}
    with connect() as conn:
        for bid, name in (("CAT-NONLETTA", "Contributi per la digitalizzazione delle PMI abruzzesi"), ("CAT-NONLETTA-LUCANA", "Comune di Corleto Pertica contributi alle imprese"),
                          ("CAT-NONLETTA-OLD", "Nuove imprese: imprese costituite da non più di 12 mesi")):
            conn.execute("INSERT INTO bandi (bando_id, name, issuer, source_url, catalog_status, extraction_status, deadline, summary, catalog_meta, meta_at) VALUES (?,?,?,?,?,?,?,?,?,?)",
                         (bid, name, "Ente", f"https://example.test/{bid}", "CATALOGED", "NOT_STARTED", "2099-12-31", None, None, None))
    ranked = catalog_meta.rank_for_profile({**profile, "founded_year": 2001}, {"OVERHEAD": 1000.0}, limit=5000)
    ids = {x["bando_id"]: x for x in ranked["items"]}
    assert "CAT-NONLETTA" in ids and ids["CAT-NONLETTA"]["unread"] is True and "scheda da leggere" in ids["CAT-NONLETTA"]["to_check"]
    assert "CAT-NONLETTA-LUCANA" not in ids and "CAT-NONLETTA-OLD" not in ids                 # territorio non provato; impresa troppo vecchia per il bando
    assert ranked["unread_candidates"] >= 1 and ranked["without_description"] >= 3
    monkeypatch.setattr(catalog_meta, "_fetch", lambda url: (None, "Timeout"))
    rep = catalog_meta.describe_batch(limit=5000, workers=4, budget_s=10.0)
    assert rep["errors"] >= 3
    with connect() as conn:
        seed = json.loads(conn.execute("SELECT catalog_meta FROM bandi WHERE bando_id='CAT-NONLETTA'").fetchone()["catalog_meta"])
    assert seed["read_errors"] == 1 and seed["read_error_at"]                                # segnata: al prossimo giro si legge dopo le altre
    r = client.post("/api/v2/bandi/catalog/read-more")
    assert r.status_code == 200 and set(r.json()) >= {"read", "errors", "remaining"}


def test_a_relevance_signal_can_be_withdrawn():
    with connect() as conn:
        conn.execute("INSERT INTO bandi (bando_id, name, issuer, source_url, catalog_status, extraction_status, deadline, summary, catalog_meta, meta_at) VALUES (?,?,?,?,?,?,?,?,?,?)",
                     ("CAT-ANNULLA", "Avviso da annullare", "Ente", "https://example.test/a", "CATALOGED", "NOT_STARTED", "2099-12-31", "s", "{}", "2026-11-07T00:00:00+00:00"))
    relevance.record_signal("pentito@example.test", "CAT-ANNULLA", "NOT_FOR_ME", "ADATTO", RETAIL)
    assert any(x["bando_id"] == "CAT-ANNULLA" for x in relevance.signal_summary())
    assert relevance.withdraw_signal("pentito@example.test", "CAT-ANNULLA")["removed"] == 1
    assert not any(x["bando_id"] == "CAT-ANNULLA" for x in relevance.signal_summary())
    assert client.post("/api/v2/bandi/CAT-ANNULLA/signal", json={"signal": "NOT_FOR_ME"}).status_code == 200
    assert client.delete("/api/v2/bandi/CAT-ANNULLA/signal").json()["removed"] == 1


def test_the_draft_asks_only_what_the_bando_needs_and_says_which_document_to_upload():
    from app.core import matching
    plan = {"missing": ["Nessuna spesa di consulenze nei documenti.", "Nessuna spesa di formazione nei documenti.",
                        "Gli investimenti previsti per il 2026 (acquisti di beni): nei documenti non c'è un piano degli investimenti. Senza, i beni strumentali del budget sono solo i costi ricorrenti (licenze, cloud)."]}
    only_consulting = matching._missing_for(plan, ["CONSULTING", "OVERHEAD"], {"needs_project": False}, 2026, ["Dichiarazione 2025.pdf"])
    assert [m["id"] for m in only_consulting] == ["cat-CONSULTING"]                       # formazione e beni: il bando non li ammette, non si chiedono
    assert only_consulting[0]["required"] is False and only_consulting[0]["read"] == ["Dichiarazione 2025.pdf"] and only_consulting[0]["upload"][0]["doc_type"] == "OTHER"
    project = matching._missing_for(plan, ["CAPITAL_ASSETS"], {"needs_project": True}, 2026, [])
    assert project[0]["id"] == "capex" and project[0]["required"] is True                  # per un bando a progetto gli acquisti sono necessari
    assert matching._missing_for(plan, ["CAPITAL_ASSETS"], {"needs_project": False}, 2026, [])[0]["required"] is False


def test_newsletter_signup_needs_consent_and_never_duplicates():
    from app.core import newsletter
    assert client.post("/api/v2/newsletter/subscribe", json={"email": "studio@example.test", "consent": False}).status_code == 422
    assert client.post("/api/v2/newsletter/subscribe", json={"email": "non-una-mail", "consent": True}).status_code == 422
    first = client.post("/api/v2/newsletter/subscribe", json={"email": "Studio@Example.test", "consent": True})
    assert first.status_code == 200 and first.json() == {"ok": True, "already": False}
    again = client.post("/api/v2/newsletter/subscribe", json={"email": "studio@example.test", "consent": True}).json()
    assert again["already"] is True and newsletter.count() == 1
    assert client.get("/api/v2/newsletter/consent").json()["version"] == newsletter.CONSENT_VERSION
