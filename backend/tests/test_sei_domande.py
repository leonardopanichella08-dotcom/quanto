"""Le sei domande in più (23/12/2026): comune, valore del progetto, de minimis già ricevuto, partner, brevetti e certificazioni, chi assumere.

La regola non cambia: una risposta che non torna esclude il bando; senza risposta resta «da confermare»; si chiede solo ciò che conta per almeno una misura in gara."""
from datetime import date

from fastapi.testclient import TestClient

from app.core import company_profile as cp, eligibility as el, matching, open_data
from main import app
from tests.test_ammissione import CINEMA, OFFICINA, misura, sincronizza

client = TestClient(app)
TUTTE = ["Microimpresa", "Piccola Impresa", "Media Impresa", "Grande Impresa"]
IMPRESE = "Possono beneficiare le imprese di qualsiasi dimensione."


def m(titolo, chi, **altro):
    return misura(1, titolo, chi, Dimensione_beneficiari=TUTTE, **altro)


def esame(rec, profilo):
    return {c["id"]: c for c in el.judge(open_data.record_meta(rec, date.today().isoformat()), profilo)}


def esito(rec, profilo, chiave):
    c = esame(rec, profilo).get(chiave)
    return (c or {}).get("result"), (c or {}).get("missing")


def test_il_comune_decide_i_bandi_di_un_comune():
    lodigiana = {**OFFICINA, "region": "Lombardia", "province": "LO"}
    for rec in (m("Comune di Lodi - sostegno al commercio", IMPRESE), m("Sostegno", "Imprese con sede nel Comune di Lodi.")):
        assert esito(rec, lodigiana, "town") == ("UNKNOWN", "town")
        assert esito(rec, {**lodigiana, "town": "Lodi"}, "town")[0] == "OK"
        assert esito(rec, {**lodigiana, "town": "Codogno"}, "town")[0] == "FAIL"
    assert esito(m("Comune di Lodi Vecchio - contributi", IMPRESE), {**lodigiana, "town": "Lodi"}, "town")[0] == "UNKNOWN"          # «Lodi» non prova «Lodi Vecchio»
    elenco = m("Bando dei borghi", IMPRESE, Comuni=["Penne;Atri;Loreto Aprutino"])
    assert esito(elenco, {**OFFICINA, "town": "atri"}, "town")[0] == "OK" and esito(elenco, {**OFFICINA, "town": "Padova"}, "town")[0] == "FAIL"


def test_i_nomi_dei_comuni_scritti_in_due_modi():
    emiliana = {**OFFICINA, "region": "Emilia-Romagna", "province": "RE"}
    assert esito(m("Bando", IMPRESE, Comuni=["Reggio nell'Emilia"]), {**emiliana, "town": "Reggio Emilia"}, "town")[0] == "OK"
    assert esito(m("Comune di Reggio nell'Emilia - contributi", IMPRESE), {**emiliana, "town": "Reggio Emilia"}, "town")[0] == "OK"


def test_il_collocamento_mirato_riguarda_i_lavoratori_con_disabilita():
    rec = m("Dote Impresa Collocamento Mirato", IMPRESE)
    assert esito(rec, OFFICINA, "hire_types") == ("UNKNOWN", "hire_types")
    assert esito(rec, {**OFFICINA, "hire_types": ["U35"]}, "hire_types")[0] == "UNKNOWN"
    assert esito(rec, {**OFFICINA, "hire_types": ["DISABILI"]}, "hire_types")[0] == "OK"


def test_assumere_un_impegno_non_e_assumere():
    nessuno = {**OFFICINA, "hire_types": ["NESSUNO"]}
    assert "hire_types" not in esame(m("Bando", "Gruppi di persone che assumono l'impegno a costituirsi come impresa."), nessuno)
    assert "hire_types" not in esame(m("Bando", "Imprese di nuovo insediamento o che assumeranno personale."), nessuno)


def test_il_valore_del_progetto_contro_la_spesa_minima():
    rec = m("Programmi", IMPRESE, Spesa_Ammessa_Min=500_000)
    assert esito(rec, OFFICINA, "min_spend") == ("UNKNOWN", "project_value_eur")
    assert esito(rec, {**OFFICINA, "plan_total_eur": 100_000}, "min_spend")[0] == "FAIL"
    assert esito(rec, {**OFFICINA, "plan_total_eur": 600_000}, "min_spend")[0] == "OK"


def test_il_de_minimis_gia_pieno_esclude():
    rec = m("Voucher", "Possono beneficiare le imprese di qualsiasi dimensione, nel rispetto del regime de minimis.")
    assert esito(rec, OFFICINA, "de_minimis") == ("UNKNOWN", "de_minimis_received_eur")
    assert esito(rec, {**OFFICINA, "de_minimis_received_eur": 300_000}, "de_minimis")[0] == "FAIL"
    assert esito(rec, {**OFFICINA, "de_minimis_received_eur": 0}, "de_minimis")[0] == "OK"
    assert esito(rec, {**OFFICINA, "ateco_code": "01.11", "de_minimis_received_eur": 60_000}, "de_minimis")[0] == "FAIL"                # agricoltura: tetto più basso
    assert "de_minimis" not in esame(m("Voucher", "Imprese. L'aiuto non è concesso in de minimis."), OFFICINA)


def test_chi_deve_partecipare_insieme_ad_altri():
    rec = m("Bando", "Possono presentare domanda esclusivamente le imprese in forma aggregata.")
    assert esito(rec, OFFICINA, "partners") == ("UNKNOWN", "with_partners")
    assert esito(rec, {**OFFICINA, "with_partners": False}, "partners")[0] == "FAIL"
    assert esito(rec, {**OFFICINA, "with_partners": True}, "partners")[0] == "OK"
    preciso = m("Bando", "Devono partecipare almeno tre imprese con un'università.")
    assert esito(preciso, {**OFFICINA, "with_partners": True}, "partners")[0] == "UNKNOWN"          # quanti e quali va controllato
    assert "partners" not in esame(m("Bando", "Imprese in forma singola o aggregata."), {**OFFICINA, "with_partners": False})
    assert esito(m("Reti di impresa 2026", IMPRESE), {**OFFICINA, "with_partners": False}, "partners")[0] == "FAIL"


def test_brevetti_e_certificazioni_quando_l_ente_li_chiede():
    rec = m("Brevetti+", "Possono beneficiare le imprese titolari o licenziatarie di un brevetto.")
    assert esito(rec, OFFICINA, "ip_assets") == ("UNKNOWN", "ip_assets")
    assert esito(rec, {**OFFICINA, "ip_assets": ["MARCHIO"]}, "ip_assets")[0] == "FAIL"
    assert esito(rec, {**OFFICINA, "ip_assets": ["BREVETTO"]}, "ip_assets")[0] == "OK"
    assert esito(m("Bio", "Possono beneficiare le aziende biologiche."), {**OFFICINA, "ip_assets": ["NESSUNO"]}, "ip_assets")[0] == "FAIL"
    assert "ip_assets" not in esame(m("Voucher brevetti", "Imprese che vogliono depositare un brevetto."), OFFICINA)       # paga per ottenerlo: non lo chiede prima


def test_un_incentivo_per_chi_assume_persone_precise():
    rec = m("Bonus", "Ai datori di lavoro privati che assumono giovani con contratto a tempo indeterminato.")
    assert esito(rec, OFFICINA, "hire_types") == ("UNKNOWN", "hire_types")
    assert esito(rec, {**OFFICINA, "hire_types": ["NESSUNO"]}, "hire_types")[0] == "FAIL"
    assert esito(rec, {**OFFICINA, "hire_types": ["OVER50"]}, "hire_types")[0] == "FAIL"
    assert esito(rec, {**OFFICINA, "hire_types": ["U35"]}, "hire_types")[0] == "OK"
    assert esito(rec, {**CINEMA, "hires": 0}, "hire_types")[0] == "FAIL"
    assert "hire_types" not in esame(m("Bando", "Imprese che fanno investimenti e nuove assunzioni."), {**OFFICINA, "hire_types": ["NESSUNO"]})   # assumere non è l'unica strada


def test_le_scelte_si_salvano_pulite():
    assert cp._clean("ip_assets", ["brevetto", "NESSUNO"]) == ["BREVETTO"] and cp._clean("ip_assets", "NESSUNO") == ["NESSUNO"]
    assert cp._clean("hire_types", []) is None


def test_si_chiede_solo_cio_che_conta_per_una_misura_in_gara():
    sincronizza(misura(601, "Comune di Lodi - contributi", IMPRESE, Dimensione_beneficiari=TUTTE, Regioni=["Lombardia"]),
                misura(602, "Voucher Veneto", "Possono beneficiare le imprese in regime de minimis.", Dimensione_beneficiari=TUTTE, Regioni=["Veneto"]))
    domande = matching.open_questions({**OFFICINA, "size": cp.size_class(40, 6e6)}, {"CAPITAL_ASSETS": 100_000.0})
    assert domande.get("de_minimis_received_eur") == 1
    assert "town" not in domande                                    # il bando di Lodi è in Lombardia: per una sede in Veneto è già escluso, non si chiede il comune
    assert "ip_assets" not in domande and "with_partners" not in domande


def test_dalle_rotte_le_risposte_cambiano_il_verdetto_e_non_si_cancellano():
    sincronizza(misura(603, "Comune di Lodi - contributi", IMPRESE, Dimensione_beneficiari=TUTTE, Regioni=["Lombardia"]))
    h = {"X-Client-Id": str(client.post("/api/v2/clients", json={"name": "Bottega"}).json()["id"])}
    base = {"company_type": "CAPITALI", "company_status": "COSTITUITA", "region": "Lombardia", "province": "LO", "ateco_code": "47.11", "founded_year": 2015, "employees": 3, "durc_regular": True}
    assert client.put("/api/v2/profile", json={"fields": base}, headers=h).status_code == 200
    assert client.get("/api/v2/profile/open-questions", headers=h).json()["needed"].get("town", 0) >= 1
    assert client.put("/api/v2/profile", json={"fields": {"town": "Codogno", "ip_assets": ["NESSUNO"]}}, headers=h).status_code == 200
    from app.core.db import connect
    with connect() as conn:
        bid = conn.execute("SELECT bando_id FROM bandi WHERE name='Comune di Lodi - contributi'").fetchone()["bando_id"]
    v = client.post("/api/v2/profile/admission", json={"bando_id": bid}, headers=h).json()
    assert v["verdict"] == "NON_ADATTO" and "comune" in v["message"].lower()
    r = client.post("/api/v2/new-business/search", json={"company_status": "COSTITUITA", "company_type": "CAPITALI", "region": "Lombardia", "founded_year": 2015}, headers=h)
    assert r.status_code == 200, r.text
    salvati = {f["key"]: f["value"] for f in client.get("/api/v2/profile", headers=h).json()["fields"]}
    assert salvati["town"] == "Codogno" and salvati["ip_assets"] == ["NESSUNO"]              # la ricerca senza quelle domande non cancella le risposte
    assert client.post("/api/v2/new-business/questions", json={"company_status": "COSTITUITA", "region": "Lombardia"}, headers=h).status_code == 200
    assert client.put("/api/v2/profile", json={"fields": {"ip_assets": ["PIPPO"]}}, headers=h).status_code == 422


def test_a_un_impresa_gia_aperta_i_dipendenti_di_oggi_danno_la_dimensione():
    """23/12: «Nuova impresa» chiedeva solo quanti assumerà; per un forno già aperto la dimensione restava ignota e nessuna misura per PMI era adatta."""
    sincronizza(misura(604, "Bando PMI", "Possono beneficiare le PMI.", Dimensione_beneficiari=["Microimpresa", "Piccola Impresa", "Media Impresa"]))
    h = {"X-Client-Id": str(client.post("/api/v2/clients", json={"name": "Forno"}).json()["id"])}
    base = {"company_status": "COSTITUITA", "company_type": "CAPITALI", "region": "Lombardia", "founded_year": 2018}
    senza = client.post("/api/v2/new-business/search", json=base, headers=h).json()["result"]
    assert next(x for x in senza["items"] if x["name"] == "Bando PMI")["group"] == "DA_VERIFICARE"
    con = client.post("/api/v2/new-business/search", json={**base, "employees": 3}, headers=h).json()["result"]
    assert next(x for x in con["items"] if x["name"] == "Bando PMI")["group"] == "DA_STUDIARE"
    dopo = client.post("/api/v2/new-business/search", json=base, headers=h).json()["result"]
    assert next(x for x in dopo["items"] if x["name"] == "Bando PMI")["group"] == "DA_STUDIARE"          # non rimandarlo non lo cancella


def test_le_assunzioni_previste_non_si_precompilano_con_zero():
    """Con «0» già scritto, gli incentivi per chi assume venivano esclusi senza che nessuno l'avesse detto."""
    h = {"X-Client-Id": str(client.post("/api/v2/clients", json={"name": "Studio Zero"}).json()["id"])}
    assert client.put("/api/v2/profile", json={"fields": {"employees": 5, "region": "Lazio", "company_type": "CAPITALI"}}, headers=h).status_code == 200
    pronto = client.get("/api/v2/new-business", headers=h).json()["prefill"]
    assert pronto["employees"] == 5 and "hires" not in pronto

