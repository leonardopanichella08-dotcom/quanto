"""Il bando è ancora aperto? Lettura delle pagine ufficiali, controllo di ogni notte, verifica nel momento in cui si propone."""
import json
from datetime import date

import pytest

from app.core import catalog_job, matching, open_check as oc, relevance
from app.core.db import connect
from app.core.ingestion import Ingestion

TODAY = "2026-12-11"
URL = "https://www.invitalia.it/incentivi-e-strumenti/"
ON = """ON - Oltre Nuove imprese a tasso zero
AVVISO
Dal 1° dicembre 2026 non sarà più possibile presentare la domanda
A seguito dell’imminente esaurimento delle risorse, dalle ore 12.00 del 1° dicembre 2026 non sarà più possibile inviare le domande di agevolazione.
COS’È
È l’incentivo per la creazione e lo sviluppo di imprese a prevalente partecipazione giovanile o femminile.
A CHI SI RIVOLGE
Imprese costituite da non più di 60 mesi o persone fisiche che vogliono costituire una nuova impresa.
Stato incentivo o strumento
Chiuso
Data apertura
19/5/2021
Data chiusura
1/12/2026
Naviga la sezione
In apertura altre misure"""
RESTO = """Resto al Sud 2.0
COS’È
Promuove la nascita di nuove iniziative imprenditoriali nel Mezzogiorno: è possibile avviare nuove iniziative di autoimpiego in tutti i settori.
PRESENTA LA DOMANDA
La domanda verrà esaminata, entro 90 giorni, in base all’ordine cronologico di presentazione, nei limiti delle risorse finanziarie disponibili.
Stato incentivo o strumento
Attivo
Data apertura
15/10/2025
Servizi a supporto
ON - Oltre Nuove imprese a tasso zero: lo sportello è chiuso"""


def facts(text, url=None):
    return oc.read_facts(text, url, today=TODAY)


def test_on_e_chiuso_dal_primo_dicembre_2026():
    f = facts(ON, URL + "ON-nuove-imprese-tasso-zero")
    assert f["closed_on"] == "2026-12-01" and f["closes"] is None
    solo_avviso = facts(ON.split("Stato incentivo")[0])                                    # basta l'avviso, anche senza lo stato e le date della scheda
    assert solo_avviso["closed_on"] == "2026-12-01" and "non sarà più possibile" in solo_avviso["closed_why"]
    prima = oc.read_facts(ON.split("Stato incentivo")[0], today="2026-11-25")               # una settimana prima: aperto, con la scadenza
    assert prima["closed_on"] is None and prima["closes"] == "2026-12-01"


def test_chi_arriva_prima_si_legge_e_le_notizie_di_altre_misure_non_contano():
    f = facts(RESTO, URL + "resto-al-sud-20")
    assert f["closed_on"] is None and "ordine cronologico" in f["first_come"] and f["new_company"] == "SI"


@pytest.mark.parametrize("text, closed", [
    ("Con decreto 3 dicembre 2026 è stata disposta, per esaurimento delle risorse, la chiusura dello sportello per la presentazione delle domande a partire dal 4 dicembre 2026.", "2026-12-04"),
    ("I termini per la presentazione delle domande si sono chiusi il 7 ottobre 2026.", "2026-10-07"),
    ("Le domande possono essere presentate entro il 30 settembre 2026.", "2026-09-30"),
    ("Stato: chiuso", TODAY),
    ("Le domande possono essere presentate entro il 30 settembre 2027.", None),
    ("Successivamente alla chiusura dello sportello, il Ministero procede all’istruttoria delle domande secondo il decreto 18 luglio 2025.", None),
    ("È possibile presentare le domande fino all’esaurimento delle risorse disponibili e alla conseguente chiusura dello sportello.", None),
    ("La domanda di erogazione del saldo va presentata entro il 30 settembre 2026.", None),
    ("Il precedente sportello si è chiuso il 7 ottobre 2026. Lo sportello riapre il 1 febbraio 2027.", None),
])
def test_chiusura_solo_quando_la_pagina_la_dichiara(text, closed):
    assert facts("Titolo della misura\n" + text)["closed_on"] == closed


def test_scadenza_e_giorni_che_mancano():
    f = facts("Le domande si presentano dal 20 dicembre 2026 al 31 gennaio 2027.")
    assert (f["opens"], f["closes"]) == ("2026-12-20", "2027-01-31")
    day = date(2026, 12, 11)
    assert oc.when({"closes": "2026-12-31"}, day)["text"] == "Scade il 31/12/2026 · mancano 20 giorni"
    assert oc.when({"closes": "2026-12-11"}, day)["text"].endswith("ultimo giorno")
    assert oc.when(f, day)["text"] == "Apre il 20/12/2026, tra 9 giorni · scade il 31/01/2027"
    assert "finiscono i fondi" in oc.when({"first_come": "x"}, day)["text"] and "non scrive una data" in oc.when({}, day)["text"]


def test_la_stessa_misura_su_un_altro_sito():
    assert oc.same_measure("ON - Oltre Nuove imprese a tasso zero", "Nuove imprese a tasso zero (NITO-ON)")
    assert not oc.same_measure("Resto al Sud", "Resto al Sud 2.0")
    assert not oc.same_measure("Investimenti sostenibili 4.0", "Investimenti sostenibili 4.0 2026")
    assert not oc.same_measure("Nuove imprese a tasso zero", "Nuove imprese a tasso zero Lombardia")


def put(bid, name, url, **cols):
    Ingestion.catalog(bid, name, "Ente", None, url)
    with connect() as conn:
        for k, v in {"meta_at": "2026-01-01", "catalog_meta": '{"state": "APERTO"}', **cols}.items():
            conn.execute(f"UPDATE bandi SET {k}=? WHERE bando_id=?", (v, bid))


def web(monkeypatch, pages):
    from app.core import research

    def get(url, **_k):
        if url not in pages:
            raise research.ResearchError("Il sito ha risposto 503")
        return ("<html><body>" + "".join(f"<p>{ln}</p>" for ln in (pages[url] + "\n" + "La scheda riporta le informazioni generali sulla misura e i riferimenti dell'ente che la gestisce. " * 4).split("\n")) + "</body></html>").encode(), url, "text/html"
    monkeypatch.setenv("QUANTO_LIVE_CHECK", "1")
    monkeypatch.setattr(research, "http_get", get)


def test_ogni_notte_i_chiusi_escono_dal_catalogo_e_non_rientrano(monkeypatch):
    put("CAT-ON", "ON - Oltre Nuove imprese a tasso zero", URL + "on")
    put("CAT-ON-PORTALE", "Nuove imprese a tasso zero", "https://portale.test/on")                     # il portale non è aggiornato: lo dice Invitalia
    put("CAT-RESTO", "Resto al Sud 2.0", URL + "resto")
    put("CAT-CHIESTO", "Bando chiesto da un cliente", "https://ente.test/chiesto", requested_by_clients=1)
    put("CAT-MUTO", "Bando di un sito che non risponde", "https://ente.test/muto")
    web(monkeypatch, {URL + "on": ON, "https://portale.test/on": "Nuove imprese a tasso zero, scheda del portale nazionale.", URL + "resto": RESTO, "https://ente.test/chiesto": "Stato: chiuso"})
    out = catalog_job.night_check(budget_s=20, actor="test")
    with connect() as conn:
        rows = {r["bando_id"]: r for r in conn.execute("SELECT * FROM bandi WHERE bando_id LIKE 'CAT-%'").fetchall()}
        gone = {r["bando_id"]: r["closed_why"] for r in conn.execute("SELECT * FROM closed_bandi").fetchall()}
    assert "CAT-ON" not in rows and "CAT-ON-PORTALE" not in rows and out["deleted"] == 2 and "Invitalia" in gone["CAT-ON-PORTALE"]
    assert rows["CAT-CHIESTO"]["closed_on"] and rows["CAT-RESTO"]["closed_on"] is None and rows["CAT-RESTO"]["checked_at"]
    assert rows["CAT-MUTO"]["closed_on"] is None and "error" in rows["CAT-MUTO"]["open_facts"]                          # chi non risponde non si chiude
    from app.core import bandi
    assert {x["bando_id"] for x in bandi.browse_catalog("", page_size=100)["items"] if x["bando_id"].startswith("CAT-")} == {"CAT-RESTO", "CAT-MUTO"}
    monkeypatch.setattr(catalog_job.discovery, "CATALOGS", [{"name": "Invitalia"}])
    monkeypatch.setattr(catalog_job.discovery, "load_catalog", lambda cat, force=False: [(URL + "on", "ON nuove imprese tasso zero")])
    monkeypatch.setattr(catalog_job.lifecycle, "scan_catalog", lambda **k: {})
    monkeypatch.setattr(catalog_job.catalog_meta, "describe_batch", lambda **k: {})
    assert catalog_job.refresh(enrich=0, actor="test")["inserted"] == 0


BY_CAT = {"CAPITAL_ASSETS": 50000.0}
NEW = {"company_status": "DA_COSTITUIRE", "region": "Puglia", "founders_age": "U35", "founders_unemployed": True, "women_majority": False, "company_type": "DITTA", "is_innovative_startup": False, "spend_is_plan": True}
OLD = {"company_status": "COSTITUITA", "founded_year": 2010, "region": "Puglia", "founders_age": "OVER40", "women_majority": False, "company_type": "CAPITALI"}


def ids(profile, live=True):
    res = matching.match_all(profile, BY_CAT, 2026, live=live)
    return {x["bando_id"]: x for x in res["catalog"]["items"]}, res


def test_un_bando_chiuso_ieri_non_si_propone_anche_se_la_scheda_lo_dava_aperto(monkeypatch):
    put("CAT-ON", "ON - Oltre Nuove imprese a tasso zero", URL + "on", catalog_meta=json.dumps({"state": "APERTO", "inv_v": 1, "who": "persone fisiche che vogliono costituire una nuova impresa"}))
    put("CAT-RESTO", "Resto al Sud 2.0", URL + "resto", summary="L'incentivo per l'avvio di nuove iniziative imprenditoriali", catalog_meta=json.dumps({"state": "APERTO", "inv_v": 1}))
    assert "CAT-ON" in ids(NEW, live=False)[0]
    web(monkeypatch, {URL + "on": ON, URL + "resto": RESTO})
    items, res = ids(NEW)
    assert "CAT-ON" not in items and any("1° dicembre" in d["reason"] or "Chiuso" in d["reason"] for d in res["catalog"]["dropped"])
    assert items["CAT-RESTO"]["first_come"] and items["CAT-RESTO"]["reached"] and "finiscono i fondi" in items["CAT-RESTO"]["when"]["text"]
    assert items["CAT-RESTO"]["audience"] == "Anche chi deve ancora aprire" and items["CAT-RESTO"]["section"] == "BANDO"


def test_da_costituire_giovane_o_avviata_ognuna_vede_le_sue(monkeypatch):
    cost = {"state": "APERTO", "costs": ["Macchinari"]}
    put("CAT-NASCE", "Nuove imprese di quartiere", "https://e.test/nasce", catalog_meta=json.dumps(cost))                     # il nome parla di nuove imprese, la scheda non dice se prima di aprire
    put("CAT-NASCE-SI", "Nuove imprese del borgo", "https://e.test/nasce-si", catalog_meta=json.dumps(cost))
    put("CAT-AVVIATE", "Macchinari per le imprese", "https://e.test/avviate", catalog_meta=json.dumps({**cost, "applicant_type": ["Impresa"]}))
    put("CAT-START", "Voucher start-up", "https://e.test/start", catalog_meta=json.dumps(cost))
    web(monkeypatch, {"https://e.test/nasce": "Possono fare domanda le imprese già costituite e iscritte al registro delle imprese.", "https://e.test/nasce-si": "Possono fare domanda le persone fisiche che intendono costituire una nuova impresa.",
                      "https://e.test/avviate": "Contributi per macchinari.", "https://e.test/start": "Contributi alle start-up."})
    assert set(ids(NEW)[0]) == {"CAT-NASCE-SI"}
    assert set(ids(OLD)[0]) == {"CAT-AVVIATE"}
    young = set(ids({**OLD, "founded_year": date.today().year})[0])
    assert {"CAT-NASCE", "CAT-AVVIATE", "CAT-START"} <= young


def test_la_compagine_pesa_piu_delle_spese():
    cost = {"state": "APERTO", "costs": ["Macchinari"]}
    put("CAT-DONNE", "Imprenditoria femminile", "https://e.test/donne", catalog_meta=json.dumps(cost))
    put("CAT-SPESE", "Macchinari per tutti", "https://e.test/spese", catalog_meta=json.dumps(cost))
    both = ids({**OLD, "women_majority": True}, live=False)[0]
    assert both["CAT-DONNE"]["rank"] == 1 and both["CAT-DONNE"]["score"] > both["CAT-SPESE"]["score"] and both["CAT-DONNE"]["affinity"] == "ALTA"
    assert "CAT-DONNE" not in ids({**OLD, "women_majority": False}, live=False)[0]                                              # e a chi non ha quei soci non si propone
    assert relevance._team_in_name("Assunzione di giovani e donne", OLD) is None                                              # qui le donne sono le persone da assumere


def test_la_finestra_di_una_parte_della_misura_non_dice_quando_apre_la_misura():
    page = ("Sostegno alle startup innovative (Smart & Start Italia)\nPartenariati italo-tedeschi\nCon la Circolare 86781 del 25 novembre 2026 sono definiti i termini di presentazione "
            "delle domande di agevolazione nell'ambito della misura Smart & Start Italia, per i progetti di start-up innovative svolti in partenariato con imprese tedesche.\n"
            "Le domande possono essere presentate esclusivamente attraverso la procedura informatica resa disponibile sul sito del Soggetto gestore Invitalia, a partire dal giorno 15 dicembre 2026.")
    assert facts(page)["opens"] is None
    whole = "Bando per le imprese del territorio\nLe domande possono essere presentate a partire dal giorno 15 dicembre 2026 sul portale della Regione."
    assert facts(whole)["opens"] == "2026-12-15"
