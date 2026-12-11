"""Pre-beta: i casi trovati simulando centinaia di imprese tipo. Ogni test racconta la domanda del commercialista: «perché mi ha dato questo?»."""
from app.core import matching

BAKERY = {"company_status": "COSTITUITA", "company_type": "DITTA", "region": "Puglia", "ateco_code": "10.71", "founded_year": 2015, "employees": 3, "is_innovative_startup": False}


def fit_of(profile, bando_id, by_cat=None):
    res = matching.match_all(dict(profile), by_cat or {"CAPITAL_ASSETS": 40_000.0, "PERSONNEL": 30_000.0}, 2026, live=False)
    return next(r for r in res["results"] if r["bando_id"] == bando_id)


def test_horizon_europe_non_e_adatto_a_un_forno_serve_una_call_e_un_progetto_di_ricerca():
    r = fit_of(BAKERY, "HORIZON-EUROPE-MGA")
    assert r["fit"] != "ADATTO"
    call = next(c for c in r["checks"] if c["id"] == "call")
    assert call["result"] == "UNKNOWN" and "call" in call["detail"]


def test_la_percentuale_segue_la_fascia_di_spesa_scritta_nel_testo():
    from app.core import benefit_extract
    page = ("Agevolazioni\nvoucher a fondo perduto fino a un importo di 40.000 euro (elevabile a 50.000 euro)\n"
            "contributo del 75% a fondo perduto per programmi di investimento che hanno un importo massimo di 120.000 euro\n"
            "contributo del 70% a fondo perduto per programmi di investimento che hanno un importo compreso tra 120.000 euro e 200.000 euro\nPRESENTA LA DOMANDA")
    rows = benefit_extract.intensity_rows(page, "https://www.invitalia.it/x")
    assert [(r["base"], r.get("band")) for r in rows] == [(0.75, {"from": 0.0, "to": 120000.0}), (0.70, {"from": 120000.0, "to": 200000.0})]
    assert benefit_extract.range_for(rows, None, 40_000)["low"] == 0.75           # un bar che spende 40.000 €: 75%, non il 70%
    mid = benefit_extract.range_for(rows, None, 150_000)
    assert (mid["low"], mid["high"], mid["over"]) == (0.70, 0.70, None)
    assert benefit_extract.range_for(rows, None, 400_000)["over"] == 200000.0      # oltre i 200.000 € la parte in più non riceve nulla
    assert "PRESENTA" not in rows[1]["text"] and rows[1]["text"].endswith("200.000 euro")


def test_istruzioni_del_modulo_online_non_sono_requisiti_di_chi_puo_fare_domanda():
    detail = {"requirements": [
        {"kind": "OBBLIGO", "topic": "Chi può presentare domanda", "text": "Per Società, nel box «DSAN Possesso requisiti», occorre inserire entrambe le DSAN.", "source_ref": "Manuale utente PIA"},
        {"kind": "OBBLIGO", "topic": "Chi può presentare domanda", "text": "VOUCHER piano d'impresa, redatto secondo lo schema messo a disposizione da Invitalia", "source_ref": "pagina"},
        {"kind": "OBBLIGO", "topic": "Chi può presentare domanda", "text": "Possono presentare domanda le persone tra 18 e 35 anni non compiuti, disoccupate.", "source_ref": "pagina"},
    ]}
    assert matching._applicant_hints(detail) == ["Possono presentare domanda le persone tra 18 e 35 anni non compiuti, disoccupate."]


def test_un_finanziamento_con_quota_a_fondo_perduto_non_si_chiama_contributo_e_le_date_sono_italiane():
    srl = {"company_status": "COSTITUITA", "company_type": "CAPITALI", "region": "Veneto", "ateco_code": "25.62", "founded_year": 2001, "employees": 20,
           "exports_10pct": True, "women_majority": True, "is_innovative_startup": False}
    r = fit_of(srl, "SIMEST-FONDO-394-PNRR", {"CAPITAL_ASSETS": 200_000.0, "CONSULTING": 50_000.0})
    if r.get("estimate"):
        assert r["estimate"]["kind_label"] == "Finanziamento agevolato con quota a fondo perduto"
    g = fit_of(srl, "FONDO-GARANZIA-PMI")
    opening = next(c for c in g["checks"] if c["label"] == "Apertura")
    assert "-" not in opening["detail"].split("scade il")[-1]

