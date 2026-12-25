"""Dal bando al budget senza richiedere due volte le stesse cose (24/12/2026).

Il caso: una startup che aprirà l'anno prossimo ha già risposto a regione, ATECO, età, persone da assumere e spese previste. La pagina Budget le deve leggere,
non deve chiederle un bilancio che non può avere e non deve proporre cifre sue."""
from fastapi.testclient import TestClient

from app.core import admission, company_profile as cp, new_business
from main import app
from tests.test_clients import H, mk
from tests.test_new_business import ANSWERS, seed

client = TestClient(app)


def _cerca(cid, **cambia):
    r = client.post("/api/v2/new-business/search", json={**ANSWERS, **cambia}, headers=H(cid))
    assert r.status_code == 200, r.text
    return r.json().get("result") or {}


def _modello(cid, bando_id):
    r = client.get("/api/v2/budget/form", params={"bando_id": bando_id}, headers=H(cid))
    assert r.status_code == 200, r.text
    return r.json()


def test_il_modello_porta_i_dati_gia_dati_e_non_chiede_bilanci():
    seed("CAT-APRE", "Aprire bottega", {"costs": ["Impianti/Macchinari/Attrezzature"], "state": "APERTO", "applicant_type": ["Impresa da costituire"]})
    cid = mk("Bottega da aprire")
    _cerca(cid)
    m = _modello(cid, "CAT-APRE")
    assert m["mode"] == "PLAN" and m["to_found"] and m["answered"]
    facts = {f["label"]: f["value"] for f in m["facts"]}
    assert facts["Regione"] == "Puglia" and facts["ATECO"] == "56.10" and facts["Da assumere"] == "2" and facts["Età dei soci"] == "meno di 35 anni"
    assert "Dipendenti oggi" not in facts                                  # chi deve aprire non ne ha: il dato non si mostra
    planned = {g["key"]: g["planned_eur"] for g in m["groups"]}
    assert planned["attrezzature"] == 40000 and planned["consulenze"] == 10000 and planned["lavori"] is None      # solo ciò che ha detto il cliente
    assert m["planned_total_eur"] == 50000 and m["hires"] == 2


def test_il_modello_non_propone_cifre_a_chi_non_ha_risposto():
    seed("CAT-APRE", "Aprire bottega", {"costs": ["Impianti/Macchinari/Attrezzature"], "state": "APERTO", "applicant_type": ["Impresa da costituire"]})
    cid = mk("Senza risposte")
    assert client.put("/api/v2/profile", json={"fields": {"company_status": "DA_COSTITUIRE"}}, headers=H(cid)).status_code == 200
    m = _modello(cid, "CAT-APRE")
    assert m["mode"] == "PLAN" and not m["answered"] and m["planned_total_eur"] is None and m["hires"] == 0
    assert all(g["planned_eur"] is None for g in m["groups"])


def test_chi_deve_aprire_non_riceve_la_richiesta_di_un_bilancio():
    seed("CAT-APRE", "Aprire bottega", {"costs": ["Impianti/Macchinari/Attrezzature"], "state": "APERTO", "applicant_type": ["Impresa da costituire"]})
    cid = mk("Bottega da aprire")
    _cerca(cid)
    r = client.post("/api/v2/profile/budget-template", json={"bando_id": "CAT-APRE", "year": 2027}, headers=H(cid))
    testo = r.text.lower()
    assert "bilancio dell" not in testo and "carica il bilancio" not in testo


def test_la_verifica_prima_del_budget_legge_le_stesse_risposte_della_ricerca():
    """La ricerca usava spese e assunzioni dette dal cliente, la verifica no: lo stesso requisito risultava provato in una pagina e da confermare nell'altra."""
    cid = mk("Stesse risposte")
    _cerca(cid)
    with_answers = cp.profile_values(_scope(cid))
    assert with_answers["hires"] == 2 and with_answers["plan_total_eur"] == 50000 and with_answers["size"] == cp.size_class(2, None)
    assert admission._spend(_scope(cid), 2027) == {"CAPITAL_ASSETS": 40000.0, "CONSULTING": 10000.0}
    searched = new_business._search_profile(_scope(cid), new_business.saved_answers(_scope(cid)))
    assert {k: searched.get(k) for k in ("hires", "plan_total_eur", "spend_is_plan", "size")} == {k: with_answers.get(k) for k in ("hires", "plan_total_eur", "spend_is_plan", "size")}


def test_un_bando_che_non_esiste_non_ha_un_modello():
    cid = mk("Qualcuno")
    assert client.get("/api/v2/budget/form", params={"bando_id": "NON-ESISTE"}, headers=H(cid)).status_code == 404


def _scope(cid):
    """Lo spazio di lavoro del cliente: quello in cui stanno le sue risposte."""
    from app.core.db import connect
    with connect() as conn:
        rows = conn.execute("SELECT scope FROM client_state WHERE key=?", (new_business.STATE,)).fetchall()
    return next(r["scope"] for r in rows if r["scope"].endswith(f"#{cid}"))


def test_ricerca_e_verifica_dicono_la_stessa_cosa_sull_apertura():
    """La pagina ufficiale scrive la scadenza: il bando è aperto per tutte e due, non «da confermare» solo prima del budget."""
    from app.core import final_check
    for facts, result in (({"reached": True, "closes": "2099-03-31"}, "OK"), ({"recent": True, "first_come": "a sportello"}, "OK"), ({"reached": True, "opens": "2099-01-15"}, "OK"),
                          ({"reached": True}, "UNKNOWN"), ({"closes": "2099-03-31"}, "UNKNOWN"), ({"reached": True, "closes": "2099-03-31", "closed_on": "2026-01-01"}, "UNKNOWN")):
        checks = [{"id": "availability", "label": "Apertura", "result": "UNKNOWN", "detail": "Non risulta una scadenza"}]
        final_check.proven_open(checks, facts)
        assert checks[0]["result"] == result, facts


def test_se_nel_budget_controllato_non_passa_niente_la_candidatura_non_mostra_le_spese_previste():
    from app.core import application_writer as w, clients
    cid = mk("Niente passa")
    _cerca(cid)
    scope = _scope(cid)
    assert w.budget_facts(scope, "X")["origin"] == "Spese previste dal cliente"                        # finché non c'è un budget, le spese dette dal cliente
    clients.put_state(scope, "budget", {"bandoId": "X", "validation": {"items": [{"description": "Portatile", "computed_cost_eur": 0}]}})
    facts = w.budget_facts(scope, "X")
    assert facts["total"] == 0 and facts["rows"] == []
    assert "[dato da inserire: il piano dei costi]" in w.write("budget", {}, facts)


def test_una_spesa_prevista_non_si_scarta_perche_manca_il_cup_che_arriva_dopo_la_domanda():
    """Il caso: sulla Nuova Sabatini ogni spesa prevista valeva zero, «CUP obbligatorio mancante»."""
    from app.core import bandi, budget_service
    from app.models.schemas import BudgetValidationRequest
    rules = bandi.get_bando_detail("NUOVA-SABATINI")["grant_rules"]
    def voce(**kw):
        item = {"item_id": "MOD-ATTREZZATURE", "description": "Macchinari", "category": "CAPITAL_ASSETS", "amount_eur": 24000, "source_c_ref": "PREVISTO-DAL-CLIENTE", **kw}
        return budget_service.validate_budget(BudgetValidationRequest(project_id="P", grant_rules=rules, cost_items=[item])).items[0]
    prevista = voce()
    assert prevista.computed_cost_eur == 24000 and prevista.rejection_reason is None
    assert "Il codice CUP va scritto sulle fatture" in prevista.later and 50 in prevista.criteria_not_evaluated
    assert voce(source_c_ref="DOC-FC-3", planned=True).computed_cost_eur == 24000            # la previsione dal bilancio vale uguale
    assert voce(source_c_ref="FATTURA-12").computed_cost_eur == 0                             # una spesa fatta senza CUP resta sospesa
    assert voce(payment_method="BANK_TRANSFER").computed_cost_eur == 0                        # se è già pagata non è più una previsione
    assert voce(cup_code="ABC").computed_cost_eur == 0                                        # un CUP scritto male si segnala sempre


def test_il_modello_chiede_l_ammortamento_solo_dove_serve():
    cid = mk("Ammortamento")
    _cerca(cid)
    gruppi = lambda b: client.get(f"/api/v2/budget/form?bando_id={b}", headers=H(cid)).json()["groups"]
    assert any(g["needs_rate"] for g in gruppi("HORIZON-EUROPE-MGA")) and not any(g["needs_rate"] for g in gruppi("NUOVA-SABATINI"))


def test_chi_ha_i_bilanci_viene_verificato_sul_progetto_che_ha_descritto():
    """La Sabatini parte da 20.000 €. Nei bilanci c'è di più, ma il progetto descritto è di 6.300 €: ricerca, verifica e modello devono dire tutti no."""
    cid = mk("Conti e progetto")
    assert client.put("/api/v2/profile/financials/2025", headers=H(cid), json={"values": {"revenue_eur": 300000, "personnel_eur": 90000, "capital_assets_eur": 60000}}).status_code == 200
    found = _cerca(cid, company_status="COSTITUITA", founded_year=2012, spend={"attrezzature": 6300})
    assert any("Sabatini" in x["name"] for x in found["excluded"])
    v = client.post("/api/v2/profile/admission", headers=H(cid), json={"bando_id": "NUOVA-SABATINI"}).json()
    assert v["verdict"] == "NON_ADATTO" and any(r["id"] == "min_spend" and r["result"] == "FAIL" for r in v["requirements"])
    assert client.get("/api/v2/budget/form?bando_id=NUOVA-SABATINI", headers=H(cid)).json()["blocked"]


def test_il_friuli_scritto_con_il_trattino_e_la_stessa_regione():
    cid = mk("Trattino")
    assert client.put("/api/v2/profile", headers=H(cid), json={"fields": {"region": "Friuli-Venezia Giulia"}}).status_code == 200
    _cerca(cid, region="Friuli-Venezia Giulia")                             # anche la ricerca lo accetta così
    assert client.get("/api/v2/new-business", headers=H(cid)).json()["saved"]["answers"]["region"] == "Friuli Venezia Giulia"
