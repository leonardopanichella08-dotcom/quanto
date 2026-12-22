"""L'esame d'ammissione: una misura è adatta solo se l'ente scrive chi può chiederla e l'impresa ci rientra. Le spese ammesse non provano niente.

Il caso del 19/12/2026: il «Fondo Salvaguardia imprese» (per imprese in crisi con oltre 250 dipendenti) era tra gli «adatti» di chi voleva aprire un cinema, con 30.000 € inventati
dal «contributo proprio pari ad almeno il 25%», e molte misure avevano la scritta «oggi la pagina ufficiale non ha risposto» perché il portale nazionale aveva cambiato indirizzo."""
import json
from datetime import date, timedelta

import pytest

from app.core import benefit_extract, catalog_job, company_profile as cp, eligibility as el, events, final_check, ingestion, matching, new_business, open_check, open_data, relevance, rules_guard
from app.core.db import connect

TRA_UN_ANNO = (date.today() + timedelta(days=365)).isoformat()
CINEMA = {"company_status": "DA_COSTITUIRE", "company_type": "CAPITALI", "region": "Abruzzo", "ateco_code": "59.14", "founders_age": "U35", "women_majority": False, "size": cp.size_class(3, None)}
OFFICINA = {"company_status": "COSTITUITA", "company_type": "CAPITALI", "region": "Veneto", "ateco_code": "25.62", "founded_year": 2005, "employees": 40, "size": cp.size_class(40, 6e6), "revenue_eur": 6e6, "net_result_eur": 2e5}
TUTTE = ["Impresa", "Impresa da costituire - Altro", "Impresa da costituire - Giovanile", "Professionista"]


def misura(n, titolo, chi, cosa="Contributo a fondo perduto pari al 50% delle spese.", **altro):
    """Una misura come la scrive il file nazionale degli incentivi."""
    return {"idBando": str(n), "Titolo": titolo, "Descrizione": f"Cos'è Una misura di prova. A chi si rivolge {chi} Cosa prevede {cosa}", "Data_apertura": "2026-01-01", "Data_chiusura": TRA_UN_ANNO,
            "Tipologia_Soggetto": ["Impresa"], "Forma_agevolazione": ["Contributo/Fondo perduto"], "Obiettivo_Finalita": ["Sostegno investimenti"], "Costi_Ammessi": ["Impianti/Macchinari/Attrezzature"],
            "Dimensione_beneficiari": ["Microimpresa", "Piccola Impresa"], "Regioni": [], "Comuni": [], "Ambito_territoriale": [], "Codici_ATECO": "tutti i settori economici ammissibili a ricevere aiuti", **altro}


SALVAGUARDIA = misura(39361, "Fondo Salvaguardia imprese", "Imprese che hanno avviato un confronto presso la struttura per la crisi d’impresa del Ministero, imprese in difficoltà economico finanziaria; titolari di marchi storici "
                      "di interesse nazionale, società di capitali con numero di dipendenti superiore a 250.", "Acquisizione di partecipazioni di minoranza nel capitale di rischio. Le imprese devono garantire un contributo "
                      "proprio pari ad almeno il 25% dei costi ammissibili per le piccole imprese.", Tipologia_Soggetto=TUTTE, Forma_agevolazione=["Contributo/Fondo perduto", "Capitale di rischio"], Obiettivo_Finalita=["Crisi d'impresa"])


def esame(rec, profilo):
    return {c["id"]: c for c in el.judge(open_data.record_meta(rec, date.today().isoformat()), profilo)}


def sincronizza(*records):
    return open_data.sync(list(records), actor="test")


def cerca(**cambi):
    risposte = {"company_status": "DA_COSTITUIRE", "company_type": "CAPITALI", "region": "Abruzzo", "ateco_code": "59.14", "founders_age": "U35", "women_majority": False, "founders_unemployed": False,
                "innovative": False, "hires": 3, "spend": {"software": 60_000, "attrezzature": 60_000}, **cambi}
    return new_business.search("prova", risposte)["result"]


# ------------------------------------------------------------------------------------------------ chi può chiederla
def test_il_fondo_salvaguardia_non_e_per_chi_deve_aprire_un_cinema():
    esito = esame(SALVAGUARDIA, CINEMA)
    assert esito["distress"]["result"] == "FAIL" and "difficoltà" in esito["distress"]["detail"]
    assert esito["asset"]["result"] == "FAIL" and not el.proven(list(esito.values()))
    assert esame(SALVAGUARDIA, OFFICINA)["distress"]["result"] == "FAIL"                           # ha un bilancio in utile: non è in crisi
    sincronizza(SALVAGUARDIA)
    r = cerca()
    assert "Fondo Salvaguardia imprese" not in [x["name"] for x in r["items"]]
    assert next(x for x in r["excluded"] if x["name"] == "Fondo Salvaguardia imprese")["reason"].startswith("È per imprese già aperte e in difficoltà")


def test_escludere_le_imprese_in_difficolta_non_vuol_dire_essere_per_loro():
    for chi in ("Micro e piccole imprese che non si trovano in stato di difficoltà.", "Imprese con sede in Italia, escluse le imprese in difficoltà.", "Le PMI non in difficoltà."):
        assert "distress" not in esame(misura(1, "Bando macchinari", chi), OFFICINA), chi


@pytest.mark.parametrize("chi, controllo", [
    ("Imprese regolarmente costituite e iscritte al Registro delle imprese.", "existing"), ("Imprese attive da almeno 24 mesi.", "min_age"), ("Imprese con almeno 2 bilanci approvati.", "min_age"),
    ("Imprese con fatturato non inferiore a 500.000 euro.", "turnover"), ("Imprese con più di 50 dipendenti.", "min_staff"), ("Imprese danneggiate dagli eventi alluvionali del 2023.", "damage")])
def test_chi_deve_aprire_non_ha_un_passato(chi, controllo):
    assert esame(misura(1, "Misura", chi), CINEMA)[controllo]["result"] == "FAIL"


def test_i_numeri_si_confrontano_con_l_impresa_e_i_mesi_non_sono_dipendenti():
    assert esame(misura(1, "Misura", "Imprese con almeno 50 dipendenti."), OFFICINA)["min_staff"]["result"] == "FAIL"
    assert "min_staff" not in esame(misura(1, "Misura", "Imprese con almeno 10 dipendenti."), OFFICINA)
    assert "min_staff" not in esame(misura(1, "Misura", "Imprese e lavoratori autonomi con partita IVA da non oltre 24 mesi."), OFFICINA)
    assert esame(misura(1, "Misura", "Imprese con almeno 10 dipendenti."), {**OFFICINA, "employees": None})["min_staff"]["missing"] == "employees"          # manca il dato: si chiede


def test_senza_il_testo_su_chi_puo_chiederla_non_c_e_prova():
    esito = el.judge({"title": "Bando", "applicant_type": ["Impresa"], "costs": ["Costo del personale"]}, OFFICINA)
    assert [c["result"] for c in esito if c["id"] == "who"] == ["UNKNOWN"] and not el.proven(esito)
    ok = [{"id": "categories", "result": "OK", "decisive": True}, {"id": "availability", "result": "OK", "decisive": True}]
    assert final_check.fit_of(ok, True) == "DA_VERIFICARE"                                         # aperto e con spese ammesse: non basta
    assert final_check.fit_of([*ok, {"id": "who", "result": "OK", "decisive": True}], True) == "ADATTO"


def test_una_condizione_che_non_so_verificare_si_mostra_e_non_si_ignora():
    esito = esame(misura(1, "Misura", "Imprese che hanno sottoscritto l'accordo di partenariato dell'Hub."), OFFICINA)
    assert esito["already"]["result"] == "UNKNOWN" and "accordo di partenariato" in esito["already"]["detail"]
    assert esame(misura(1, "Misura", "Imprese in possesso dell'attestato Alfa."), OFFICINA)["condition"]["result"] == "UNKNOWN"


def test_per_chi_non_e_un_impresa_come_la_tua():
    assert esame(misura(1, "Contributo", "L'aiuto è rivolto alla Fondazione Musica per Roma."), OFFICINA)["who"]["result"] == "FAIL"
    assert esame(misura(1, "Contributo", "Distretti del cibo riconosciuti.", Tipologia_Soggetto=["Consorzio"]), OFFICINA)["applicant"]["result"] == "FAIL"
    assert esame(misura(1, "Fondo", "Imprese di autotrasporto merci."), CINEMA)["sector"]["result"] == "FAIL"
    assert "sector" not in esame(misura(1, "Fondo", "PMI e lavoratori autonomi."), OFFICINA)         # «lavoratori» non contiene «oratori»
    assert esame(misura(1, "Misura", "Imprese con sede nel Comune di Mogliano Veneto."), CINEMA)["place"]["result"] == "FAIL"


def test_un_bando_di_un_ente_locale_vale_solo_nel_suo_territorio():
    milano = {**OFFICINA, "region": "Lombardia", "province": "MI"}
    for titolo in ("Provincia di Sondrio - contributi", "CCIAA Brescia - voucher", "Comune di Lodi - sostegno al commercio"):
        assert esame(misura(1, titolo, "Micro e piccole imprese."), milano)["town"]["result"] == "UNKNOWN", titolo
    assert "town" not in esame(misura(1, "CCIAA Milano - voucher", "Micro e piccole imprese."), milano)
    corsi = misura(1, "Percorsi formativi per imprese bergamasche", "Micro e piccole imprese.")
    corsi["Descrizione"] = "Cos'è La Camera di commercio di Bergamo offre corsi. A chi si rivolge Micro e piccole imprese."
    assert esame(corsi, milano)["town"]["result"] == "UNKNOWN"


def test_la_sabatini_non_diventa_un_bando_per_la_pesca():
    chi = "Imprese regolarmente costituite e iscritte nel Registro delle imprese o nel Registro delle imprese di pesca."
    assert "sector" not in esame(misura(1, "Beni strumentali", chi), OFFICINA) and esame(misura(1, "Fondo", "Imprese di pesca."), OFFICINA)["sector"]["result"] == "FAIL"


def test_una_misura_da_verificare_dice_sempre_cosa_va_controllato():
    sincronizza(misura(1, "Misura con la frase", "Micro e piccole imprese. Possono fare domanda anche le persone fisiche che intendono costituire una nuova impresa.", Data_chiusura="2050-12-31"))
    r = cerca(innovative=True)
    assert r["items"] and all(isinstance(x["to_check"], list) for x in r["items"])                    # la pagina le legge per ogni misura
    assert all(x["to_check"] for x in r["items"] if x["group"] == "DA_VERIFICARE")
    assert next(x for x in r["items"] if x["name"] == "Misura con la frase")["when"]["text"].startswith("Sempre aperto")          # non «mancano 8.778 giorni»


def test_la_casella_da_costituire_da_sola_non_basta():
    sincronizza(misura(1, "Misura con la casella", "Micro e piccole imprese.", Tipologia_Soggetto=TUTTE),
                misura(2, "Misura con la frase", "Micro e piccole imprese. Possono fare domanda anche le persone fisiche che intendono costituire una nuova impresa."))
    trovate = {x["name"]: x for x in cerca()["items"]}
    assert any("prima di costituire" in t for t in trovate["Misura con la casella"]["to_check"])
    assert not any("prima di costituire" in t for t in trovate["Misura con la frase"]["to_check"]) and all(x["group"] != "ADATTO" for x in trovate.values())


# ------------------------------------------------------------------------------------------------ i soldi
def test_il_contributo_proprio_non_e_un_contributo():
    testo = "Le imprese devono garantire un contributo proprio pari ad almeno il 25% dei costi ammissibili. Contributo proprio pari al 25% dei costi."
    assert "contribution_rate_pct" not in ingestion.extract_deterministic(testo) and benefit_extract.intensity_rows(testo) == []
    assert ingestion.extract_deterministic(testo + " È concesso un contributo pari al 40% delle spese.")["contribution_rate_pct"] == "0.4"


def test_una_percentuale_gia_pubblicata_dal_contributo_proprio_torna_da_confermare():
    with connect() as conn:
        for bid, testo in (("CAT-FINTA", "Contributo proprio pari al 25% dei costi."), ("CAT-VERA", "Contributo pari al 25% delle spese.")):
            conn.execute("INSERT INTO bandi (bando_id, name, source_url) VALUES (?,?,?)", (bid, bid, "https://www.mimit.gov.it/" + bid))
            conn.execute("INSERT INTO bando_sources (bando_id, ts, name, sha256, text, url, tier) VALUES (?,?,?,?,?,?,?)", (bid, events.now_iso(), "pagina", bid, testo, "https://www.mimit.gov.it/" + bid, "UFFICIALE"))
            conn.execute("INSERT INTO rules (bando_id, rule_key, value, origin, status) VALUES (?,'contribution_rate_pct','0.25','STRUCTURED_PARSING','PUBLISHED')", (bid,))
    rules_guard.run()
    with connect() as conn:
        stato = {r["bando_id"]: (r["status"], r["passes"]) for r in conn.execute("SELECT bando_id, status, passes FROM rules WHERE bando_id LIKE 'CAT-%'").fetchall()}
    assert stato["CAT-FINTA"] == ("PENDING_REVIEW", '["0.25"]') and stato["CAT-VERA"][0] == "PUBLISHED"          # il valore di prima resta scritto


def test_chi_entra_nel_capitale_non_da_un_contributo():
    m = open_data.record_meta(SALVAGUARDIA, date.today().isoformat())
    assert el.is_equity(m["form"], [m["gives"]]) and not el.is_equity(["Contributo/Fondo perduto"], ["Partecipazioni nel capitale ammesse tra le spese."])


# ------------------------------------------------------------------------------------------------ il file nazionale
def test_il_file_nazionale_ritrova_le_voci_di_prima_senza_perdere_il_lavoro():
    with connect() as conn:
        for bid, nome, url, stato in (("CAT-VECCHIA", "bando macchinari imprese abruzzo", "https://www.incentivi.gov.it/it/catalogo/bando-macchinari-imprese-abruzzo", "NOT_STARTED"),
                                      ("CAT-STUDIATA", "Voucher digitale", "https://www.incentivi.gov.it/it/catalogo/voucher-digitale", "COMPLETED"),
                                      ("CAT-SPARITA", "Misura mai più vista", "https://www.incentivi.gov.it/it/catalogo/misura-sparita", "NOT_STARTED")):
            conn.execute("INSERT INTO bandi (bando_id, name, source_url, extraction_status) VALUES (?,?,?,?)", (bid, nome, url, stato))
    records = [misura(7, "Bando macchinari per le imprese in Abruzzo", "Piccole imprese.", Regioni=["Abruzzo"]), misura(8, "Voucher digitale", "Piccole imprese."),
               misura(9, "Misura finita", "Piccole imprese.", Data_chiusura="2025-01-31"), misura(10, "Misura nuova", "Piccole imprese.", Regioni=["Friuli-Venezia Giulia", "Valle d'Aosta/Vallée d'Aoste"])]
    esito = sincronizza(*records)
    assert (esito["updated"], esito["new"], esito["gone"]) == (2, 1, 1)
    with connect() as conn:
        r = {x["bando_id"]: dict(x) for x in conn.execute("SELECT * FROM bandi WHERE bando_id LIKE 'CAT-%'").fetchall()}
    assert r["CAT-VECCHIA"]["source_url"] == "https://www.incentivitalia.gov.it/incentivo/7" and r["CAT-VECCHIA"]["checked_at"] and r["CAT-STUDIATA"]["extraction_status"] == "COMPLETED"
    assert r["CAT-SPARITA"]["extraction_status"] == "REJECTED"                                      # non si cancella: non si propone
    nuova = next(x for x in r.values() if x["name"] == "Misura nuova")
    assert json.loads(nuova["catalog_meta"])["regions"] == ["Friuli Venezia Giulia", "Valle d'Aosta"]
    assert open_data.record_meta(misura(1, "Doppia", "Imprese.", Forma_agevolazione=["Prestito", "Prestito"]), TRA_UN_ANNO)["form"] == ["Prestito"]
    assert sincronizza(*records)["new"] == 0 and not open_data.due()                                  # la seconda volta non duplica nulla


def test_un_file_monco_non_tocca_il_catalogo(monkeypatch):
    sincronizza(misura(7, "Bando macchinari", "Piccole imprese."))
    monkeypatch.setenv("QUANTO_OPEN_DATA", "1")
    monkeypatch.setattr(open_data.research, "http_get", lambda *a, **k: (json.dumps([misura(1, "Sola", "Imprese.")]).encode(), "", "application/json"))
    assert "solo 1 misure" in open_data.try_sync(actor="test")["error"]
    with connect() as conn:
        assert conn.execute("SELECT extraction_status s FROM bandi WHERE name='Bando macchinari'").fetchone()["s"] == "NOT_STARTED"


def test_il_link_dell_ente_indicato_dal_catalogo_nazionale_e_una_fonte_ufficiale():
    from app.core import official_sources
    bando = {"source_url": "https://www.incentivitalia.gov.it/incentivo/7", "catalog_meta": json.dumps({"od": "7", "official_url": "https://www.galprova.it/bando"})}
    assert official_sources.is_official_for("https://www.galprova.it/allegato.pdf", bando) and not official_sources.is_official_for("https://www.altrosito.it/x", bando)
    assert not official_sources.is_official_for("https://www.galprova.it/x", {**bando, "catalog_meta": json.dumps({"official_url": "https://www.galprova.it/bando"})})          # senza il catalogo nazionale non vale


# ------------------------------------------------------------------------------------------------ pagine non lette
def test_una_pagina_che_non_si_legge_non_si_propone(monkeypatch):
    sincronizza(misura(7, "Bando letto", "Piccole imprese. Anche le persone fisiche che intendono costituire una nuova impresa."))
    with connect() as conn:
        conn.execute("INSERT INTO bandi (bando_id, name, issuer, source_url, catalog_status, extraction_status, deadline, summary, catalog_meta, meta_at) VALUES ('CAT-MUTA','Bando muto','Ente','https://www.regione.abruzzo.it/muto',"
                     "'CATALOGED','NOT_STARTED',?,'s',?,?)", (TRA_UN_ANNO, json.dumps({"who": "Piccole imprese. Anche le persone fisiche che intendono costituire una nuova impresa.", "state": "APERTO"}), events.now_iso()))
    monkeypatch.setenv("QUANTO_LIVE_CHECK", "1")
    chiamate = []
    monkeypatch.setattr(open_check.research, "http_get", lambda url, **k: chiamate.append(url) or (_ for _ in ()).throw(open_check.research.ResearchError("non risponde")))
    r = cerca()
    assert "Bando letto" in [x["name"] for x in r["items"]] and "Bando muto" not in [x["name"] for x in r["items"]]
    assert next(x for x in r["excluded"] if x["name"] == "Bando muto")["reason"].startswith("Non sono riuscito a leggere") and r["checked"]["unread"] >= 1
    assert all(x["group"] != "ADATTO" for x in r["items"]) and chiamate.count("https://www.regione.abruzzo.it/muto") == 2          # un secondo tentativo, poi si rinuncia


def test_una_pagina_letta_ieri_vale_anche_se_oggi_non_risponde(monkeypatch):
    ieri = open_check._iso(open_check._now() - timedelta(hours=30))
    with connect() as conn:
        conn.execute("INSERT INTO bandi (bando_id, name, source_url, checked_at, open_facts) VALUES ('CAT-IERI','Bando','https://www.regione.abruzzo.it/x',?,'{}')", (ieri,))
    f = open_check.verify_now(["CAT-IERI"])["CAT-IERI"]
    monkeypatch.setenv("QUANTO_LIVE_CHECK", "1")
    assert f["recent"] and not f["reached"] and not final_check._unread(f, "https://x", True) and final_check._unread({**f, "recent": False}, "https://x", True)


def test_i_bandi_curati_dicono_chi_puo_chiederli_e_una_meccanica_resta_adatta_alla_sabatini():
    from app.data.bandi_catalog import BANDI
    assert [b["bando_id"] for b in BANDI if not b.get("who")] in ([], ["QUANTO-SANDBOX-60"])          # quello di prova dei test non è un bando vero
    r = matching.evaluate("NUOVA-SABATINI", OFFICINA, {"CAPITAL_ASSETS": 80_000.0}, date.today().year)
    assert r["fit"] == "ADATTO" and any(c["id"] == "who" and c["result"] == "OK" for c in r["checks"])
    assert matching.evaluate("NUOVA-SABATINI", CINEMA, {"CAPITAL_ASSETS": 80_000.0}, date.today().year)["fit"] == "NON_ADATTO"


def test_un_bando_comunale_che_spunta_tutte_le_regioni_non_prova_di_essere_qui():
    assert relevance.locality_fails("Comune di Monfumo - contributi", "", {"regions": cp.REGIONS}, {"region": "Abruzzo"})
    assert not relevance.locality_fails("Comune di Monfumo - contributi", "", {"regions": ["Abruzzo"]}, {"region": "Abruzzo"})


def test_il_lavoro_notturno_legge_prima_il_catalogo_nazionale(monkeypatch):
    letti = []
    monkeypatch.setattr(catalog_job.open_data, "try_sync", lambda **k: letti.append(1) or {"new": 5})
    monkeypatch.setattr(catalog_job.discovery, "load_catalog", lambda cat, force=False: [])
    assert catalog_job.refresh(enrich=0, actor="test")["inserted"] == 5 and letti == [1]
