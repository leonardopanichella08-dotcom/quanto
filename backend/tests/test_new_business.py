"""Nuova impresa, candidatura e richieste di campagna."""
import base64
import io
import json
import zipfile

from fastapi.testclient import TestClient
from pypdf import PdfReader

from app.core import application_writer as w, relevance
from app.core.db import connect
from main import app
from tests.conftest import manager_token
from tests.test_clients import H, mk

client = TestClient(app)
ANSWERS = {"company_type": "CAPITALI", "company_status": "DA_COSTITUIRE", "region": "Puglia", "ateco_code": "56.10", "founders_age": "U35", "hires": 2,
           "spend": {"attrezzature": 40000, "consulenze": 10000}}


def seed(bando_id, name, meta, summary=""):
    with connect() as conn:
        conn.execute("INSERT INTO bandi (bando_id, name, issuer, summary, catalog_meta, meta_at, extraction_status, deadline) VALUES (?,?,?,?,?,?,?,?)",
                     (bando_id, name, "Ministero", summary, json.dumps(meta), "2026-01-01", "NOT_STARTED", "2099-12-31"))


def test_chi_deve_aprire_ha_bisogno_di_una_frase_che_lo_ammetta():
    fit = relevance.new_company_fit
    assert fit("Bando X", [], ["Impresa da costituire"]) == "CASELLA"                         # la casella spuntata non è una frase: da sola non prova
    assert fit("Bando X", ["Possono fare domanda le persone fisiche che intendono costituire una società."]) == "SI"
    assert fit("Sostegno alle nuove imprese", []) == "FORSE"
    assert fit("Innovazione", ["Domande da ATS da costituire tra imprese."]) is None               # un raggruppamento non è una nuova impresa
    assert fit("Innovazione", ["Non sono ammesse le imprese da costituire."]) is None
    assert fit("Innovazione", ["Le imprese che intendono avviare un progetto di ricerca."]) is None


def test_resto_al_sud_vale_in_abruzzo_e_autoimpiego_centro_nord_no():
    south, north = "Resto al Sud 2.0", "Autoimpiego Centro-Nord"
    assert "Abruzzo" in relevance.regions_in(south) and "Lazio" not in relevance.regions_in(south)
    assert "Lazio" in relevance.regions_in(north) and "Abruzzo" not in relevance.regions_in(north)
    assert relevance.new_company_fit(south, ["Resto al Sud 2.0, l’incentivo per l’avvio di iniziative economiche nel Mezzogiorno"]) == "SI"
    for age, result in (("U35", "OK"), ("OVER40", "FAIL"), (None, "UNKNOWN")):                      # solo sotto i 35 anni
        checks = relevance.founding_checks([south], {"company_status": "DA_COSTITUIRE", "founders_age": age, "founders_unemployed": True})
        assert [c["result"] for c in checks if c["id"] == "team"] == [result] and all(c["result"] != "FAIL" for c in checks if c["id"] != "team")


def test_la_ricerca_mostra_a_chi_deve_aprire_solo_misure_che_lo_accettano():
    costs = {"costs": ["Impianti/Macchinari/Attrezzature"], "state": "APERTO"}
    seed("CAT-APRE", "Aprire bottega", {**costs, "applicant_type": ["Impresa da costituire"]})
    seed("CAT-GIA", "Macchinari per le imprese", {**costs, "applicant_type": ["Impresa"]})
    seed("CAT-LOMBARDIA", "Nuove imprese Lombardia", {**costs, "applicant_type": ["Impresa da costituire"], "regions": ["Lombardia"]})
    cid = mk("Bottega da aprire")
    r = client.post("/api/v2/new-business/search", json=ANSWERS, headers=H(cid))
    assert r.status_code == 200, r.text
    res = r.json()["result"]
    ids = [x["bando_id"] for x in res["items"]]
    assert "CAT-APRE" in ids and "CAT-GIA" not in ids and "CAT-LOMBARDIA" not in ids
    assert res["total_eur"] == 50000
    assert all(x["grant_eur"] is None for x in res["items"] if x["group"] != "ADATTO")              # nessuna cifra promessa su una misura da verificare
    assert client.get("/api/v2/new-business", headers=H(cid)).json()["saved"]["answers"]["region"] == "Puglia"
    old = client.post("/api/v2/new-business/search", json={**ANSWERS, "company_status": "COSTITUITA", "founded_year": 2026}, headers=H(cid)).json()["result"]
    assert "CAT-GIA" in [x["bando_id"] for x in old["items"]]
    blind = client.post("/api/v2/new-business/search", json={**ANSWERS, "spend": {}}, headers=H(cid)).json()["result"]          # senza spese si cerca lo stesso, senza cifre
    assert "CAT-APRE" in [x["bando_id"] for x in blind["items"]] and blind["total_eur"] == 0 and all(x["grant_eur"] is None for x in blind["items"])


def test_la_pagina_per_il_cliente_e_una_sola_con_il_logo_dello_studio():
    from PIL import Image
    for i in range(6):
        seed(f"CAT-L{i}", f"Nuove imprese {i} " + "con un titolo ufficiale davvero molto lungo " * 8, {"costs": ["Impianti/Macchinari/Attrezzature"], "state": "APERTO", "applicant_type": ["Impresa da costituire"]})
    auth = {"Authorization": f"Bearer {manager_token()}"}
    png = io.BytesIO()
    Image.new("RGB", (300, 200), "black").save(png, "PNG")
    logo = "data:image/png;base64," + base64.b64encode(png.getvalue()).decode()
    assert client.patch("/api/v2/auth/me", json={"studio_name": "Studio Rossi", "studio_logo": logo}, headers=auth).json()["studio_logo"] == logo
    assert client.patch("/api/v2/auth/me", json={"studio_logo": "data:image/png;base64,AAAA"}, headers=auth).status_code == 422
    cid = client.post("/api/v2/clients", json={"name": "Bar Centrale"}, headers=auth).json()["id"]
    h = {**auth, **H(cid)}
    assert client.post("/api/v2/new-business/search", json=ANSWERS, headers=h).status_code == 200
    r = client.post("/api/v2/new-business/pdf", json={}, headers=h)
    pdf = PdfReader(io.BytesIO(r.content))
    text = pdf.pages[0].extract_text()
    assert len(pdf.pages) == 1 and "Studio Rossi" in text and "Bar Centrale" in text and "Non è una promessa" in text
    assert len(pdf.pages[0].images) == 1


def test_i_criteri_si_leggono_solo_vicino_alla_griglia():
    text = ("Art. 2\nLa patente a punti prevede 20 punti per il conducente.\nArt. 8 Criteri di valutazione\nEsperienza del team proponente: max 30 punti\n"
            "Potenzialità del mercato di riferimento - fino a 25 punti\nTotale 100 punti\nIl punteggio minimo per l'ammissione è di 60 punti")
    c = w.criteria_in(text)
    assert [(x["points"], x["theme"]) for x in c["criteria"]] == [(30, "team"), (25, "market")]
    assert c["threshold"]["points"] == 60


def test_la_bozza_usa_solo_il_racconto_e_dice_cosa_manca():
    seed("CAT-CAND", "Bando di prova", {"state": "APERTO"})
    cid = mk("Forno Verdi")
    url = "/api/v2/applications/CAT-CAND"
    assert client.post(f"{url}/draft", headers=H(cid)).status_code == 422                            # senza racconto non si inventa niente
    story = {"idea": "apriamo il Forno Verdi, con consegna a casa", "team": "due fornai con 12 anni di esperienza, tel 333 1234567"}
    assert client.put(url, json={"story": story}, headers=H(cid)).status_code == 200
    d = client.post(f"{url}/draft", headers=H(cid)).json()
    by = {q["theme"]: q for q in d["questions"]}
    assert "Apriamo il Forno Verdi" in by["project"]["answer"] and by["market"]["missing"] == 1 and by["budget"]["missing"] == 1
    assert all(q["unknown_numbers"] == [] for q in d["questions"])
    assert "Forno Verdi" not in d["prompt"] and "1234567" not in d["prompt"] and "12 anni" in d["prompt"]


def test_i_numeri_aggiunti_fuori_da_quanto_si_segnalano_e_i_testi_corretti_restano():
    seed("CAT-CAND", "Bando di prova", {"state": "APERTO"})
    cid = mk("Forno Verdi")
    url = "/api/v2/applications/CAT-CAND"
    client.put(url, json={"story": {"idea": "un forno da 12.000 euro"}, "questions": ["Descrivere il progetto", "Descrivere il mercato"]}, headers=H(cid))
    r = client.post(f"{url}/import", json={"text": "### 1\nUn forno da 12000 euro per 350 clienti.\n### 2\nIl quartiere."}, headers=H(cid)).json()
    assert r["imported"] == 2 and r["questions"][0]["unknown_numbers"] == ["350"]
    d = client.post(f"{url}/draft", headers=H(cid)).json()
    assert d["questions"][0]["answer"].startswith("Un forno da 12000 euro")
    assert client.post(f"{url}/import", json={"text": "testo senza numeri di domanda"}, headers=H(cid)).status_code == 422
    doc = client.get(f"{url}/docx", headers=H(cid)).content
    assert "Descrivere il mercato" in zipfile.ZipFile(io.BytesIO(doc)).read("word/document.xml").decode()
    assert client.get("/api/v2/applications", headers=H(cid)).json()[0]["bando_id"] == "CAT-CAND"
    assert client.get("/api/v2/applications", headers=H(mk("Altro"))).json() == []


def test_la_richiesta_di_campagna_vuole_un_telefono_ed_e_una_sola():
    auth = {"Authorization": f"Bearer {manager_token()}"}
    body = {"audience": "ristoranti", "area": "Bari", "days": 30}
    assert client.post("/api/v2/campaigns", json=body, headers=auth).status_code == 422
    client.patch("/api/v2/auth/me", json={"phone": "080 1234567"}, headers=auth)
    r = client.post("/api/v2/campaigns", json=body, headers=auth)
    assert r.status_code == 201, r.text
    assert client.post("/api/v2/campaigns", json=body, headers=auth).status_code == 422
    assert client.patch(f"/api/v2/campaigns/{r.json()['id']}", json={"status": "CHIUSA"}, headers=auth).json()["status"] == "CHIUSA"
    assert client.post("/api/v2/campaigns", json=body, headers=auth).status_code == 201
    assert len(client.get("/api/v2/campaigns/all", headers=auth).json()) == 2


def test_altre_regioni_risposte_gia_note_e_bandi_divisi_dalle_agevolazioni():
    cid = mk("Apre dove conviene")
    seed("CAT-SUD", "Nuove imprese del Mezzogiorno", {"costs": ["Impianti/Macchinari/Attrezzature"], "regions": ["Campania", "Puglia", "Sicilia"], "applicant_type": ["Impresa da costituire"], "state": "APERTO"})
    seed("CAT-LAZIO", "Avvio impresa nel Lazio", {"costs": ["Impianti/Macchinari/Attrezzature"], "regions": ["Lazio"], "applicant_type": ["Impresa da costituire"], "state": "APERTO", "form": ["Garanzia"]})
    ask = {**ANSWERS, "region": "Lazio", "other_regions": True}
    res = client.post("/api/v2/new-business/search", json=ask, headers=H(cid)).json()["result"]
    here = {x["bando_id"]: x for x in res["items"]}
    assert "CAT-LAZIO" in here and "CAT-SUD" not in here
    far = {x["bando_id"]: x for x in res["elsewhere"]}
    assert "CAT-SUD" in far and "Puglia" in far["CAT-SUD"]["only_in"] and far["CAT-SUD"]["grant_eur"] is None
    assert all(x["section"] in ("BANDO", "AGEVOLAZIONE") and x["when"]["text"] for x in res["items"]) and set(res["sections"]) == {"BANDO", "AGEVOLAZIONE"}
    assert "Nuove imprese del Mezzogiorno" not in {x["name"] for x in res["excluded"]}          # proposta altrove: non conta anche tra le escluse
    assert res["searched"] == len(res["items"]) + len(res["elsewhere"]) + len(res["automatic"]) + res["excluded_count"]   # il conto in testa torna
    assert not client.post("/api/v2/new-business/search", json={**ask, "other_regions": False}, headers=H(cid)).json()["result"]["elsewhere"]
    old = mk("Officina già aperta")
    assert client.put("/api/v2/profile", json={"fields": {"company_type": "CAPITALI", "region": "Veneto", "founded_year": 2001, "women_majority": True}}, headers=H(old)).status_code == 200
    pre = client.get("/api/v2/new-business", headers=H(old)).json()["prefill"]
    assert pre["company_status"] == "COSTITUITA" and pre["region"] == "Veneto" and pre["women_majority"] is True                # la scheda del cliente non si riscrive


def test_per_un_officina_horizon_viene_dopo_le_misure_che_si_chiedono_subito():
    cid = mk("Officina meccanica")
    ask = {"company_type": "CAPITALI", "company_status": "COSTITUITA", "region": "Veneto", "ateco_code": "25.62", "founded_year": 2001,
           "spend": {"attrezzature": 150000, "consulenze": 20000}}
    got = client.post("/api/v2/new-business/search", json=ask, headers=H(cid)).json()
    assert "result" in got, got
    res = got["result"]
    names = [x["name"] for x in res["items"]]
    horizon = next(i for i, n in enumerate(names) if n.startswith("Horizon Europe"))
    sabatini = next(i for i, n in enumerate(names) if "Sabatini" in n)
    assert res["items"][horizon]["group"] != "ADATTO" and sabatini < horizon


def test_un_errore_interno_della_ricerca_non_si_traveste_da_non_trovato(monkeypatch):
    from app.core import new_business

    def rotta(*a, **kw):
        raise KeyError("reached")
    monkeypatch.setattr(new_business, "search", rotta)
    cid = mk("Ricerca che si rompe")
    r = client.post("/api/v2/new-business/search", json=ANSWERS, headers=H(cid))
    assert r.status_code == 500
    assert "errore interno" in r.json()["detail"] and "reached" in r.json()["detail"] and "Non trovato" not in r.json()["detail"]


def test_una_candidatura_o_una_richiesta_che_non_esiste_resta_non_trovato():
    cid = mk("Candidatura inesistente")
    r = client.get("/api/v2/applications/BANDO-CHE-NON-ESISTE", headers=H(cid))
    assert r.status_code == 404 and r.json()["detail"] == "Non trovato"


def test_la_ricerca_da_106000_euro_funziona_con_un_bando_che_mescola_percentuali_con_e_senza_fascia():
    """Il caso del 15/12: un testo ufficiale con «50% delle spese» e «40% delle spese fino a 200.000 euro» fermava tutta la ricerca (dato mancante: 'band')."""
    from app.core import events, valuation
    seed("CAT-MISTO", "Aprire impresa, testo misto", {"costs": ["Impianti/Macchinari/Attrezzature"], "state": "APERTO", "applicant_type": ["Impresa da costituire"]})
    text = ("Il contributo è concesso nella misura del 50% delle spese ammissibili.\n"
            "Il contributo è pari al 40% delle spese per programmi fino a 200.000 euro.")
    events.save_bando_source("CAT-MISTO", "bando.pdf", text, url="https://example.test/misto.pdf", tier="UFFICIALE")
    rows = valuation._from_texts("CAT-MISTO")["rows"]
    assert [bool(r.get("band")) for r in rows] == [False, True]                                     # la prima riga non ha la fascia: era questo a rompere
    with connect() as conn:
        conn.execute("INSERT INTO requirements (bando_id, seq, kind, topic, text, criteria, origin) VALUES ('CAT-MISTO', 1, 'INFO', 'Scopo', 'Sostiene chi apre.', '[]', 'INGESTION')")
    spend = {"attrezzature": 40000, "lavori": 20000, "software": 2000, "persone": 30000, "consulenze": 2000, "gestione": 12000}
    cid = mk("Il caso del telefono")
    for status, year in (("DA_COSTITUIRE", None), ("COSTITUITA", 2026)):
        r = client.post("/api/v2/new-business/search", json={**ANSWERS, "company_status": status, "founded_year": year, "spend": spend}, headers=H(cid))
        assert r.status_code == 200, r.text
        assert r.json()["result"]["total_eur"] == 106000


def test_un_contributo_di_zero_euro_non_si_mostra_come_cifra():
    from app.core import new_business
    r = {"bando_id": "B", "name": "B", "issuer": "E", "fit": "ADATTO", "checks": [], "notes": [], "when": {"closes": None}, "first_come": None, "checked_at": None, "reached": False, "section": "BANDO",
         "estimate": {"kind": "FONDO_PERDUTO", "summable": True, "covered_eur": 0.0, "rate_pct": 50.0}}
    x = new_business._studied(r, 1.0)
    assert x["grant_eur"] is None and x["own_eur"] is None and x["rate_pct"] is None


def test_i_numeri_scritti_a_parole_si_controllano_come_quelli_in_cifre():
    """Nella bozza della Candidatura «duecentomila euro» sfuggiva al confronto con il budget, e «200 mila» veniva letto 200."""
    from app.core import numeri
    from app.core.application_writer import unknown_numbers
    casi = {"duecentomila": 200_000, "ventunmila": 21_000, "centottantamila": 180_000, "centoottanta": 180, "trentatré": 33, "millecinquecento": 1_500, "un milione": 1_000_000, "1,2 milioni": 1_200_000,
            "200 mila": 200_000, "due milioni e mezzo": 2_500_000, "due milioni e trecentomila": 2_300_000, "un milione 250 mila": 1_250_000, "mezzo milione": 500_000, "tre miliardi": 3e9}
    for scritto, valore in casi.items():
        assert numeri.a_parole(f"Servono {scritto} euro in tutto.") == {float(valore): scritto}, scritto
    assert unknown_numbers("Il progetto costa duecentomila euro.", ["Totale 180.000,00 €"]) == ["duecentomila"]
    assert unknown_numbers("Il progetto costa centottantamila euro, cioè 180 mila.", ["Totale 180.000,00 €"]) == []
    assert unknown_numbers("Il progetto costa 180.000 €.", ["Spendiamo centottantamila euro"]) == []
    assert unknown_numbers("Assumiamo tre persone.", ["Siamo in cinque"]) == ["tre"]
    modi_di_dire = "Un progetto con tre obiettivi: al cento per cento italiano, mille idee e una sola squadra. Lei sei la nostra guida, primo fra tutti; i venti del cambiamento."
    assert unknown_numbers(modi_di_dire.replace("i venti del", "il vento del"), []) == [] and numeri.a_parole("") == {}


def test_la_ricerca_salvata_si_rilegge_con_la_data_di_oggi():
    """Il caso del 18/12: la stessa scadenza diceva «mancano 20 giorni» qui e «13» nei Bandi, perché il testo era quello del giorno della ricerca."""
    from datetime import date, timedelta

    from app.core import new_business
    tra5, ieri = (date.today() + timedelta(days=5)).isoformat(), (date.today() - timedelta(days=1)).isoformat()
    base = {"group": "DA_VERIFICARE", "section": "BANDO", "first_come": None}
    vecchio = {"closes": tra5, "opens": None, "days_left": 12, "urgent": True, "text": "Scade · mancano 12 giorni"}
    saved = {"answers": ANSWERS, "at": "2026-12-11T10:00:00Z", "result": {"logic": new_business.LOGIC, "total_eur": 0, "elsewhere": [], "automatic": [], "counts": {"DA_VERIFICARE": 3}, "sections": {"BANDO": 3}, "items": [
        {**base, "bando_id": "VIVO", "deadline": tra5, "when": vecchio},
        {**base, "bando_id": "SCADUTO", "deadline": ieri, "when": {**vecchio, "closes": ieri}},
        {**base, "bando_id": "FINESTRE", "deadline": None, "when": {"closes": None, "opens": None, "text": "Si apre a finestre"}}]}}
    new = new_business.as_of_today(saved)["result"]
    assert [x["bando_id"] for x in new["items"]] == ["VIVO", "FINESTRE"] and new["expired"] == 1 and new["sections"]["BANDO"] == 2
    assert new["items"][0]["when"]["text"].endswith("mancano 5 giorni") and new["items"][1]["when"]["text"] == "Si apre a finestre"
    assert saved["result"]["items"][0]["when"]["text"].endswith("12 giorni")                       # ciò che è salvato non si riscrive
    assert new_business.as_of_today(None) is None
    vecchia = {**saved, "result": {**saved["result"], "logic": None}}                              # fatta prima dell'esame d'ammissione: non si mostra più, si rifà
    assert new_business.as_of_today(vecchia)["result"] is None and new_business.as_of_today(vecchia)["answers"] == ANSWERS
