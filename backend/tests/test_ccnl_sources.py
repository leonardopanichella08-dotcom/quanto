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
