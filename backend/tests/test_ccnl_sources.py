"""Le tabelle CCNL che mancano in Fonte B si caricano da sole dalle fonti ufficiali, e una voce di personale non resta più respinta."""
from datetime import date

from app.core import ccnl_sources as cs, company_facts, fonte_b
from app.core.db import connect


def test_il_contratto_del_commercio_si_riconosce_dal_nome_scritto_in_busta_paga():
    assert cs.recognize("Commercio, Terziario Distribuzione e Servizi - Confcommercio") == "COMMERCIO"
    assert cs.recognize("CCNL Industria metalmeccanica privata e installazione di impianti") == "METALMECCANICA"
    assert cs.recognize("CCNL Turismo") is None                                   # non lo conosce: non lo indovina
    assert cs.recognize(None) is None


def test_se_manca_la_tabella_la_carica_dalla_fonte_ufficiale_e_la_pubblica(monkeypatch):
    monkeypatch.setenv("QUANTO_AUTO_FONTE_B", "1")
    with connect() as conn:                                                       # Fonte B senza il commercio, come in produzione
        conn.execute("DELETE FROM fonte_b_ccnl WHERE dataset_id IN (SELECT id FROM fonte_b_datasets WHERE code='COMMERCIO')")
        conn.execute("DELETE FROM fonte_b_datasets WHERE code='COMMERCIO'")
    assert "COMMERCIO" not in fonte_b.load().ccnl_codes()
    code = company_facts.ccnl_code("Commercio, Terziario Distribuzione e Servizi", list(fonte_b.load().ccnl_codes()))
    assert code == "COMMERCIO"
    p = fonte_b.load().ccnl("COMMERCIO", "1", date(2026, 12, 1))
    assert p is not None and p.standard_hours == 1720 and float(p.social_charges_pct) == 0.2898 and float(p.tfr_pct) == 0.0691
    assert fonte_b.load().ccnl("COMMERCIO", "Quadro", date(2026, 12, 1)) is not None
    with connect() as conn:
        d = conn.execute("SELECT * FROM fonte_b_datasets WHERE code='COMMERCIO'").fetchone()
    assert d["official"] and d["status"] == "PUBLISHED" and "2021/1060" in d["source_name"] and "inps.it" in d["source_url"]
    assert cs.ensure("COMMERCIO") is None                                         # una volta sola
    with connect() as conn:
        assert conn.execute("SELECT COUNT(*) c FROM events WHERE op='fonte_b.auto_load'").fetchone()["c"] == 1


def test_le_tabelle_metalmeccaniche_sono_quelle_del_decreto_94_del_2026(monkeypatch):
    monkeypatch.setenv("QUANTO_AUTO_FONTE_B", "1")
    with connect() as conn:
        conn.execute("DELETE FROM fonte_b_ccnl WHERE dataset_id IN (SELECT id FROM fonte_b_datasets WHERE code LIKE 'METALMECCANICA%')")
        conn.execute("DELETE FROM fonte_b_datasets WHERE code LIKE 'METALMECCANICA%'")
    assert set(cs.ensure_all()) >= {"METALMECCANICA", "METALMECCANICA_OPERAI"}
    imp = fonte_b.load().ccnl("METALMECCANICA", "C3", date(2026, 12, 1))
    assert imp.standard_hours == 1592 and float(imp.social_charges_pct) == 0.3377 and float(imp.tfr_pct) == 0.0729
    assert fonte_b.load().ccnl("METALMECCANICA", "C3", date(2026, 1, 1)) is None    # vale da giugno 2026: prima no
    assert cs.ensure_all() == []


def test_spento_non_carica_nulla(monkeypatch):
    monkeypatch.setenv("QUANTO_AUTO_FONTE_B", "0")
    with connect() as conn:
        conn.execute("DELETE FROM fonte_b_ccnl WHERE dataset_id IN (SELECT id FROM fonte_b_datasets WHERE code='COMMERCIO')")
        conn.execute("DELETE FROM fonte_b_datasets WHERE code='COMMERCIO'")
    assert cs.ensure("COMMERCIO") is None and "COMMERCIO" not in fonte_b.load().ccnl_codes()


# ---------------------------------------------------------------------------- 25/12: ogni contratto e ogni tipo di assunzione si può inserire
def _persona(tipo="PERMANENT", ccnl="PUBBLICI_ESERCIZI", livello="4", **altro):
    from app.models.schemas import CostItemInput
    base = {"item_id": "P1", "description": "Cameriere", "category": "PERSONNEL", "source_c_ref": "PREVISTO-DAL-CLIENTE", "contract_type": tipo,
            "ral_eur": 20000, "fte_allocation": 1.0, "duration_months": 12}
    if ccnl:
        base.update(ccnl_code=ccnl, employee_level=livello)
    return CostItemInput(**{**base, **altro})


def _costi(monkeypatch, *persone):
    from app.core import bandi, budget_service
    from app.models.schemas import BudgetValidationRequest
    monkeypatch.setenv("QUANTO_AUTO_FONTE_B", "1")
    cs.ensure_all()
    rules = {**bandi.get_bando_detail("NUOVA-SABATINI")["grant_rules"], "eligible_categories": None, "max_hourly_rate_personnel": None, "allowed_ateco_prefixes": []}
    out = []
    for p in persone:
        out.append(budget_service.validate_budget(BudgetValidationRequest(project_id="P", grant_rules=rules, cost_items=[p])).items[0])
    return out


def test_tutti_i_contratti_si_scelgono_divisi_per_settore(monkeypatch):
    monkeypatch.setenv("QUANTO_AUTO_FONTE_B", "1")
    cs.ensure_all()
    elenco = cs.contracts(fonte_b.load().ccnl_codes())
    per_codice = {c["code"]: c for c in elenco}
    assert {"COMMERCIO", "PUBBLICI_ESERCIZI", "ALBERGHI", "EDILIZIA", "METALMECCANICA_ARTIGIANA", "COOPERATIVE_SOCIALI", "AGRICOLTURA", "ALTRO"} <= set(per_codice)
    assert cs.COLLABORATION not in per_codice                                    # la sceglie il tipo di assunzione
    assert per_codice["PUBBLICI_ESERCIZI"]["levels"] == [] and "Bar" in per_codice["PUBBLICI_ESERCIZI"]["label"]
    assert set(per_codice["COMMERCIO"]["levels"]) >= {"Quadro", "1", "7"}
    assert [c["group"] for c in elenco] == sorted([c["group"] for c in elenco], key=[cs.SERVICES, cs.INDUSTRY, cs.CRAFTS, cs.OTHER_SERVICES, cs.OTHER, "Altre tabelle caricate"].index)
    data = fonte_b.load()
    assert data.ccnl("PUBBLICI_ESERCIZI", "6 Super") is not None                 # il livello scritto a mano vale: il calcolo è uguale per tutti
    assert float(data.ccnl("AGRICOLTURA", "1").social_charges_pct) == 0.2166 and float(data.ccnl("EDILIZIA", "2").social_charges_pct) == 0.2562
    assert float(data.param("fixed_term_surcharge_pct").value) == 0.014
    assert cs.ensure_all() == []                                                 # la seconda volta non ricarica nulla
    assert cs.recognize("CCNL Pubblici Esercizi e Ristorazione") == "PUBBLICI_ESERCIZI"
    assert cs.recognize("CCNL Metalmeccanica artigiana") == "METALMECCANICA_ARTIGIANA"


def test_ogni_tipo_di_assunzione_costa_quello_che_dice_la_norma(monkeypatch):
    fisso, termine, stagione, apprendista, cococo, occasionale, tirocinio = _costi(
        monkeypatch, _persona(), _persona("FIXED_TERM"), _persona("SEASONAL"), _persona("APPRENTICE", social_charges_actual_pct=0.0311),
        _persona("COORDINATED", ccnl=None), _persona("OCCASIONAL", ccnl=None, ral_eur=4000), _persona("INTERNSHIP", ccnl=None, ral_eur=6000))
    assert float(fisso.computed_cost_eur) == 27178.0                              # 20.000 + 28,98% + 6,91%
    assert float(termine.computed_cost_eur) == 27458.0                            # + 1,4%
    assert float(stagione.computed_cost_eur) == 27178.0                           # lo stagionale non paga l'addizionale
    assert float(apprendista.computed_cost_eur) == 22004.0                        # 3,11% + 6,91%
    assert float(cococo.computed_cost_eur) == 24670.0                             # 23,35%, niente TFR
    assert float(occasionale.computed_cost_eur) == 4000.0 and float(tirocinio.computed_cost_eur) == 6000.0


def test_una_cococo_non_usa_la_tabella_dei_dipendenti_e_l_apprendista_senza_aliquota_resta_sospeso(monkeypatch):
    cococo, apprendista = _costi(monkeypatch, _persona("COORDINATED", ccnl="COMMERCIO", livello="1"), _persona("APPRENTICE"))
    assert float(cococo.computed_cost_eur) == 24670.0
    assert apprendista.status.value == "MISSING_DOCUMENTS"
