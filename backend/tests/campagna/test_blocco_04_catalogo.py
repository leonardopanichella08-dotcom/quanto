"""Blocco 4 (prove 301-400): quali bandi si possono proporre. Territorio, settore, soggetti, date, percentuali: l'esito atteso è scritto qui, non preso dal codice."""
import json
from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient

from app.core import benefit_extract as be, catalog_meta, company_profile as cp, lifecycle, matching, open_check, relevance
from app.core.db import connect
from main import app
from tests.campagna.carte import euro
from tests.campagna.profili import LUOGHI, SETTORI, esegui, prove
from tests.campagna.test_blocco_01_accesso_e_lavori import lavoro, sessione

client = TestClient(app)
OGGI = date.today()

# tutti i capoluoghi di provincia, scritti a mano per questa prova
CAPOLUOGHI = {
    "Abruzzo": "Chieti, L'Aquila, Pescara, Teramo", "Basilicata": "Matera, Potenza", "Calabria": "Catanzaro, Cosenza, Crotone, Reggio Calabria, Vibo Valentia",
    "Campania": "Avellino, Benevento, Caserta, Napoli, Salerno", "Emilia-Romagna": "Bologna, Ferrara, Forlì, Cesena, Modena, Parma, Piacenza, Ravenna, Reggio Emilia, Reggio nell'Emilia, Rimini",
    "Friuli Venezia Giulia": "Gorizia, Pordenone, Trieste, Udine", "Lazio": "Frosinone, Latina, Rieti, Roma, Viterbo", "Liguria": "Genova, Imperia, La Spezia, Savona",
    "Lombardia": "Bergamo, Brescia, Como, Cremona, Lecco, Lodi, Mantova, Milano, Monza, Pavia, Sondrio, Varese", "Marche": "Ancona, Ascoli Piceno, Fermo, Macerata, Pesaro, Urbino",
    "Molise": "Campobasso, Isernia", "Piemonte": "Alessandria, Asti, Biella, Cuneo, Novara, Torino, Verbania, Vercelli", "Puglia": "Andria, Bari, Barletta, Brindisi, Foggia, Lecce, Taranto, Trani",
    "Sardegna": "Cagliari, Nuoro, Oristano, Sassari", "Sicilia": "Agrigento, Caltanissetta, Catania, Enna, Messina, Palermo, Ragusa, Siracusa, Trapani",
    "Toscana": "Arezzo, Carrara, Firenze, Grosseto, Livorno, Lucca, Massa, Pisa, Pistoia, Prato, Siena", "Trentino-Alto Adige": "Bolzano, Trento", "Umbria": "Perugia, Terni",
    "Valle d'Aosta": "Aosta", "Veneto": "Belluno, Padova, Rovigo, Treviso, Venezia, Verona, Vicenza"}
SUD = {"Abruzzo", "Basilicata", "Calabria", "Campania", "Molise", "Puglia", "Sardegna", "Sicilia"}


def semina(bid, nome, meta=None, ente="Ente di prova", summary="", deadline="2099-12-31", chiuso=None):
    with connect() as conn:
        conn.execute("INSERT INTO bandi (bando_id, name, issuer, summary, catalog_meta, meta_at, extraction_status, deadline, closed_on) VALUES (?,?,?,?,?,?,?,?,?)",
                     (bid, nome, ente, summary, json.dumps({"costs": ["Impianti/Macchinari/Attrezzature"], "state": "APERTO", "applicant_type": ["Impresa"], **(meta or {})}), "2026-01-01", "NOT_STARTED", deadline, chiuso))


def profilo(u, **altro):
    return {"region": u.regione, "ateco_code": u.ateco, "company_type": u.tipo, "employees": u.dipendenti, "founded_year": u.fondata, "size": cp.size_class(u.dipendenti, u.ricavi), "is_innovative_startup": False, **altro}


# ------------------------------------------------------------------------------------------------ scenari
def territorio(utenti, v):
    """Ogni capoluogo porta alla sua regione e solo a quella; le parole che sembrano un luogo non spostano niente."""
    regione = list(CAPOLUOGHI)[v]
    for citta in CAPOLUOGHI[regione].split(", "):
        for nome in (f"Comune di {citta} - contributi alle imprese", f"Camera di commercio di {citta}: voucher digitali", f"Provincia di {citta.upper()} bando 2026", f"CCIAA {citta}"):
            assert relevance.regions_in(nome) == {regione}, nome
    for nome in (f"Regione {regione} - bando macchinari", regione.upper(), f"PR FESR {regione} 2021-2027"):
        assert relevance.regions_in(nome) == {regione}, nome
    for nome in ("Macchinari con potenza installata oltre 200 kW", "Fermo restando il limite, contributi", "Voucher export America Latina", "Marche collettive e certificazione", "Fondo di garanzia - Banca del Mezzogiorno",
                 "Bando imprese: marche da bollo digitali", "Biomassa e massa legnosa"):
        assert relevance.regions_in(nome) == set(), nome
    assert relevance.regions_in("Friuli – Venezia Giulia") == {"Friuli Venezia Giulia"} == relevance.regions_in("Venezia Giulia: bando")
    assert relevance.regions_in("Camera di commercio di Ancona, Fermo e Lodi") == {"Marche", "Lombardia"}
    assert relevance.regions_in("Credito d'imposta investimenti Mezzogiorno") == SUD == relevance.regions_in("Decontribuzione Sud")
    assert relevance.regions_in("Credito d'imposta ZES unica") == SUD | {"Marche", "Umbria"}
    for u in utenti:
        esclusi = [f for f in relevance.text_fails(f"Regione {regione} - macchinari", "", "", profilo(u)) if f["id"] == "territory"]
        assert bool(esclusi) == (u.regione != regione)
        ente = relevance.text_fails("Comune di Corleto Perticara - contributi", "", "", profilo(u))
        assert ente and ente[0]["id"] == "territory"                                              # un piccolo Comune che non si sa dov'è non si propone a nessuno


def settori_e_soggetti(utenti, v):
    """Codice ATECO ammesso, escluso o troppo corto per dirlo; dimensione certa o incerta; chi non è un'impresa."""
    for k, u in enumerate(utenti):
        altro = next(a for a, _n in SETTORI[(v + k) % len(SETTORI):] + SETTORI if a[:2] != u.ateco[:2])
        assert relevance.ateco_allowed(u.ateco, [altro, u.ateco[:2]]) is True
        assert relevance.ateco_allowed(u.ateco, [altro]) is False and relevance.ateco_allowed(None, [altro]) is None
        assert relevance.ateco_allowed(u.ateco[:2], [u.ateco]) is None                           # «62» e il bando ammette «62.01»: si chiede
        p = profilo(u)
        ids = lambda meta, prof=p: {f["id"] for f in relevance.meta_fails(meta, prof)}           # noqa: E731
        assert "ateco" in ids({"ateco_codes": [altro]}) and "ateco" not in ids({"ateco_codes": [u.ateco]}) and "ateco" not in ids({"ateco_codes": [u.ateco]}, {**p, "ateco_code": u.ateco[:2]})
        assert "applicant" in ids({"applicant_type": ["Ente del Terzo settore", "Persona fisica"]}) and "applicant" not in ids({"applicant_type": ["Impresa", "Persona fisica"]})
        for addetti, ricavi, pmi, grandi in ((5, 1e6, True, False), (30, 5e6, True, False), (200, 40e6, True, False), (400, 1e6, False, True), (100, 90e6, None, None)):
            q = {**p, "size": cp.size_class(addetti, ricavi)}
            assert ("size" in ids({"sizes": ["PMI"]}, q)) == (pmi is False) and ("size" in ids({"sizes": ["Grande impresa"]}, q)) == (grandi is False), (addetti, ricavi)
            assert ("size" in ids({"sizes": ["Microimpresa", "Piccola impresa", "Media impresa"]}, q)) == (pmi is False)
        assert relevance.applicant_fails("Possono presentare domanda i Comuni e le scuole") and not relevance.applicant_fails("Possono presentare domanda imprese e associazioni")
        assert not relevance.sector_fails("Credito d'imposta ricerca e sviluppo", "43.22")        # il credito ricerca e sviluppo spetta a ogni settore
        assert relevance.sector_fails("Contributi alle strutture ricettive", "25.62") and not relevance.sector_fails("Contributi alle strutture ricettive", "55.10")
        assert not relevance.sector_fails("Contributi alle strutture ricettive", None)


def it(d):
    return d.strftime("%d/%m/%Y")


def date_e_chiusure(utenti, v):
    """Aperto, in arrivo, chiuso, senza data: l'ultimo giorno è ancora aperto, il giorno dopo no. Una data impossibile non è una data."""
    r = utenti[0].caso(v)
    da, a = r.randint(1, 200), r.randint(1, 200)
    ieri, domani = OGGI - timedelta(days=1), OGGI + timedelta(days=1)
    casi = ((OGGI - timedelta(days=da), OGGI + timedelta(days=a), "APERTO"), (OGGI - timedelta(days=da + a), OGGI - timedelta(days=a), "CHIUSO"), (OGGI + timedelta(days=da), OGGI + timedelta(days=da + a), "IN_ARRIVO"),
            (OGGI, OGGI, "APERTO"), (None, ieri, "CHIUSO"), (domani, None, "IN_ARRIVO"), (None, OGGI, "APERTO"), (None, None, "SCONOSCIUTO"))
    for apre, chiude, atteso in casi:
        testo = (f"Data apertura {it(apre)}\n" if apre else "") + (f"Data chiusura {it(chiude)}\n" if chiude else "") + "Testo della scheda."
        letta = lifecycle.parse_dates(testo)
        assert letta == (apre and apre.isoformat(), chiude and chiude.isoformat()) and lifecycle.classify(*letta) == atteso, (testo, atteso)
        w = open_check.when({"opens": letta[0], "closes": letta[1]})
        if chiude and chiude >= OGGI:
            assert w["days_left"] == (chiude - OGGI).days and it(chiude) in w["text"]
        if atteso == "SCONOSCIUTO":
            assert w["closes"] is None and "non scrive una data" in w["text"]
        av = matching.availability({"status": "", "period": {}}, {}, letta[1], OGGI)["result"]
        assert av == {"CHIUSO": "FAIL", "SCONOSCIUTO": "UNKNOWN"}.get(atteso, "OK" if chiude else "UNKNOWN"), (atteso, av)
    assert lifecycle.parse_dates("Data apertura 31/02/2026 Data chiusura 99/99/2026") == (None, None)
    chiusa = open_check.read_facts(f"Agevolazioni per le imprese.\nLo sportello è chiuso dal {it(ieri)} per esaurimento delle risorse disponibili.")
    assert chiusa["closed_on"] and chiusa["closed_why"]
    aperta = open_check.read_facts(f"Agevolazioni per le imprese.\nLe domande si possono presentare fino al {it(OGGI + timedelta(days=a))}, fino a esaurimento dei fondi, secondo l'ordine di presentazione.")
    assert aperta["closed_on"] is None and aperta["closes"] == (OGGI + timedelta(days=a)).isoformat() and aperta["first_come"]


def percentuali_e_fasce(utenti, v):
    """Le intensità per dimensione e per fascia di spesa: non si prende mai la percentuale di un'altra dimensione o di un'altra fascia."""
    r = utenti[0].caso(v)
    micro, media, grande = sorted(r.sample(range(10, 80, 5), 3), reverse=True)
    extra = r.choice((5, 10, 15))
    tabella = f"Intensità di aiuto del contributo a fondo perduto\nPiccola impresa {micro}% {micro + extra}%\nMedia impresa {media}% {media + extra}%\nGrande impresa {grande}% {grande}%\nAnticipazione 40% con fideiussione"
    righe = be.intensity_rows(tabella)
    for codice, basso, alto in (("MICRO", micro, micro + extra), ("SMALL", micro, micro + extra), ("MEDIUM", media, media + extra), ("LARGE", grande, grande)):
        f = be.range_for(righe, codice)
        assert (round(f["low"] * 100), round(f["high"] * 100)) == (basso, alto), (codice, f)
    assert be.range_for(righe, None) is None                                                      # senza dimensione non si promette la più alta
    soglia, tetto = r.randint(5, 20) * 10_000, r.randint(21, 60) * 10_000
    fasce = be.intensity_rows(f"Il contributo è pari al 75% delle spese per programmi di importo massimo di {euro(soglia, 0)} euro. Il contributo è pari al 60% delle spese per progetti compresi tra {euro(soglia, 0)} euro e {euro(tetto, 0)} euro.")
    assert [round(x["base"], 2) for x in fasce if x.get("band")] == [0.75, 0.6], fasce
    assert be.range_for(fasce, "SMALL", soglia)["high"] == 0.75 and be.range_for(fasce, "SMALL", soglia + 1)["high"] == 0.6 and be.range_for(fasce, "SMALL", tetto + 1)["over"] == tetto
    assert not be.intensity_rows("L'anticipazione è pari al 40% delle spese con fideiussione. IVA al 22%. Il punteggio minimo è il 60%.")
    for testo, atteso in ((f"Importo massimo del contributo\n{euro(soglia, 0)}", [soglia]), (f"Contributo massimo: {euro(soglia, 0)} euro", [soglia]), (f"massimale per impresa pari a {euro(soglia, 0)} €", [soglia]), ("Nessun tetto", [])):
        assert be.caps(testo) == atteso, testo
    dm = be.de_minimis_mentions("L'aiuto è concesso ai sensi del regolamento de minimis (UE) 2023/2831.")
    assert dm and not dm[0]["negated"] and be.de_minimis_mentions("La misura non rientra nel regime de minimis.")[0]["negated"]


def stessa_misura(utenti, v):
    """La stessa misura su due siti si riconosce; due edizioni o due regioni diverse no."""
    (a, _p, _c), (b, _p2, _c2) = LUOGHI[v], LUOGHI[(v + 7) % 20]
    n = 10 + v
    assert open_check.same_measure("ON - Oltre Nuove imprese a tasso zero", "Nuove imprese a tasso zero")
    assert open_check.same_measure(f"Voucher digitalizzazione macchinari innovativi {n}", f"Bando voucher digitalizzazione macchinari innovativi {n}")
    assert not open_check.same_measure(f"Voucher digitalizzazione macchinari innovativi {n}", f"Voucher digitalizzazione macchinari innovativi {n + 1}")
    assert not open_check.same_measure(f"Voucher digitalizzazione macchinari innovativi {a}", f"Voucher digitalizzazione macchinari innovativi {b}")
    assert not open_check.same_measure("Nuove imprese", "Nuove imprese turismo lago montagna")


def requisiti_dell_impresa(utenti, v):
    """Età dell'impresa, soci giovani o donne, start-up innovativa: il dato che smentisce esclude, il dato che manca si chiede."""
    for u in utenti:
        mesi = (12, 24, 36, 60)[v % 4]
        testo = ["Bando macchinari", f"Possono presentare domanda le imprese costituite da non più di {mesi} mesi."]
        eta = lambda anno: {c["result"] for c in relevance.founding_checks(testo, profilo(u, founded_year=anno))}       # noqa: E731
        assert "FAIL" in eta(OGGI.year - mesi // 12 - 2) and "FAIL" not in eta(OGGI.year) and "UNKNOWN" in eta(None)
        donne = ["Bando macchinari", "Sono ammesse esclusivamente le imprese la cui compagine è composta in maggioranza da donne."]
        per = lambda x: {c["result"] for c in relevance.founding_checks(donne, profilo(u, women_majority=x))}           # noqa: E731
        assert "FAIL" in per(False) and "FAIL" not in per(True) and "UNKNOWN" in per(None), (per(False), per(True), per(None))
        assert relevance.new_company_fit("Macchinari per le imprese", ["Le imprese devono essere iscritte al registro."]) is None
        premio = ["Bando macchinari", "È prevista una maggiorazione del punteggio per le imprese con compagine in maggioranza femminile."]
        assert "FAIL" not in {c["result"] for c in relevance.founding_checks(premio, profilo(u, women_majority=False))}  # una premialità non è un requisito


def ricerca_completa(utenti, v):
    """Dalla pagina alle somme: un bando chiuso, scaduto, di un'altra regione, di un altro settore o non per imprese non appare mai; contano solo gli adatti."""
    u = utenti[0]
    h = lavoro(sessione(u), u.impresa)
    t = f"P{v}"
    altra = next(r for r, _p, _c in LUOGHI if r != u.regione)
    altro_ateco = next(a for a, _n in SETTORI if a[:2] != u.ateco[:2])
    buoni = {f"CAT-{t}-OK": ("Macchinari per le imprese " + t, {"regions": [u.regione]}), f"CAT-{t}-NAZ": ("Beni strumentali nazionali " + t, {})}
    cattivi = {f"CAT-{t}-ALTRA": ("Macchinari " + t, {"regions": [altra]}), f"CAT-{t}-NOME": (f"Regione {altra} macchinari " + t, {}), f"CAT-{t}-STATO": ("Chiuso " + t, {"state": "CHIUSO"}),
               f"CAT-{t}-ATECO": ("Per altri settori " + t, {"ateco_codes": [altro_ateco]}), f"CAT-{t}-ENTI": ("Per gli enti " + t, {"applicant_type": ["Pubblica amministrazione"]}),
               f"CAT-{t}-COMUNE": (f"Comune di Corleto Perticara contributi {t}", {})}
    for bid, (nome, meta) in {**buoni, **cattivi}.items():
        semina(bid, nome, meta)
    semina(f"CAT-{t}-SCADUTO", "Scaduto ieri " + t, deadline=(OGGI - timedelta(days=1)).isoformat())
    semina(f"CAT-{t}-CHIUSO", "Chiuso dalla pagina " + t, chiuso="2026-01-01")
    semina(f"CAT-{t}-OGGI", "Scade oggi " + t, deadline=OGGI.isoformat())
    cattivi = {**cattivi, f"CAT-{t}-SCADUTO": 0, f"CAT-{t}-CHIUSO": 0}
    assert client.put("/api/v2/profile", json={"fields": u.profilo()}, headers=h).status_code == 200
    anno = OGGI.year
    bil = {k: x for k, x in u.bilancio().items() if x > 0 and k != "net_result_eur"}
    bil["capital_assets_eur"] = bil.get("capital_assets_eur") or 25_000.0
    assert client.put(f"/api/v2/profile/financials/{anno - 1}", json={"values": bil}, headers=h).status_code == 200
    m = client.post("/api/v2/profile/match", json={"year": anno, "growth": {}}, headers=h)
    assert m.status_code == 200, m.text
    m = m.json()["matching"]
    visti = {x["bando_id"] for x in m["catalog"]["items"]}
    assert set(buoni) | {f"CAT-{t}-OGGI"} <= visti and not (set(cattivi) & visti), (set(buoni) - visti, set(cattivi) & visti)
    for x in m["results"]:
        esiti = {c["result"] for c in x["checks"]}
        assert (x["fit"] == "NON_ADATTO") == ("FAIL" in esiti)
        if x["fit"] == "ADATTO":
            assert not [c for c in x["checks"] if c["result"] == "UNKNOWN" and c["decisive"]] and (x["estimate"] or x["guarantee"])
            assert u.dipendenti < 250 or x["bando_id"] not in ("NUOVA-SABATINI", "FONDO-GARANZIA-PMI", "SMART-START-ITALIA")
        if x["estimate"]:
            e = x["estimate"]
            assert e["covered_eur"] <= e["eligible_base_eur"] + 0.01 and e["covered_eur"] == pytest.approx(sum(r["covered_eur"] for r in e["by_category"]), abs=0.05)
    grande = matching.evaluate("NUOVA-SABATINI", profilo(u, size=cp.size_class(400, 9e7)), {"CAPITAL_ASSETS": 200_000.0}, anno)
    assert grande["fit"] == "NON_ADATTO" and matching.evaluate("NUOVA-SABATINI", profilo(u, size=cp.size_class(100, 9e7)), {"CAPITAL_ASSETS": 200_000.0}, anno)["fit"] == "DA_VERIFICARE"


def tetti_in_percentuale(utenti, v):
    """Consulenze e spese generali entro il loro massimo sul totale che resta, anche quando sono troppo alte tutte e due: prima il contributo si stimava su una base più grande del dovuto."""
    for u in utenti:
        r = u.caso(v)
        voci = {"PERSONNEL": r.randint(20, 200) * 1000.0, "CONSULTING": r.randint(5, 300) * 1000.0, "OVERHEAD": r.randint(5, 300) * 1000.0}
        pc, po = r.choice((0.1, 0.2, 0.3)), r.choice((0.05, 0.15, 0.25))
        aliquota = r.choice((0.4, 0.5, 0.75))
        e = matching._estimate({"max_consulting_percentage": pc, "max_overhead_percentage": po}, voci, aliquota)
        righe = {x["category"]: x["eligible_eur"] for x in e["by_category"]}
        totale = sum(righe.values())
        assert righe["PERSONNEL"] == voci["PERSONNEL"] and totale == pytest.approx(e["eligible_base_eur"], abs=0.02)
        for c, p in (("CONSULTING", pc), ("OVERHEAD", po)):
            assert righe[c] <= voci[c] and righe[c] <= p * totale + 0.02, (voci, righe)
            assert righe[c] == pytest.approx(min(voci[c], p * totale), abs=0.05)                  # né un euro di più, né uno di meno
        assert e["covered_eur"] == pytest.approx(totale * aliquota, abs=0.05)
        con_tetto = matching._estimate({"max_consulting_percentage": pc}, voci, aliquota, cap_eur=10_000.0)
        assert con_tetto["covered_eur"] == 10_000 and con_tetto["capped"]


@prove(4, (territorio, 20), (settori_e_soggetti, 12), (date_e_chiusure, 14), (percentuali_e_fasce, 14), (stessa_misura, 4), (requisiti_dell_impresa, 8), (ricerca_completa, 16), (tetti_in_percentuale, 12))
def test_blocco_04(prova):
    esegui(prova)
