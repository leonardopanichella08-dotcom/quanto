"""Blocco 3 (prove 201-300): tipo di impresa, stima dell'anno, bisogni di crescita, idee di progetto, impresa ancora da aprire. I numeri attesi si ricalcolano qui, con formule scritte a parte."""
import json
import re
from datetime import date

import pytest
from fastapi.testclient import TestClient

from app.core import company_profile as cp, growth_needs, project_ideas
from app.core.db import connect
from app.core.fonte_c import service as fonte_c
from main import app
from tests.campagna.carte import euro
from tests.campagna.profili import esegui, prove
from tests.campagna.test_blocco_01_accesso_e_lavori import lavoro, sessione

client = TestClient(app)
ANNO = date.today().year - 1                      # l'ultimo esercizio chiuso
VOCI = ("PERSONNEL", "CONSULTING", "OVERHEAD", "CAPITAL_ASSETS")
CAMPO = {"PERSONNEL": "personnel_eur", "CONSULTING": "consulting_eur", "OVERHEAD": "overhead_eur", "CAPITAL_ASSETS": "capital_assets_eur", "REVENUE": "revenue_eur"}


def profilo(u, **altro):
    cp.update_profile(u.owner, {**u.profilo(), **altro})


def frasi_di(o):
    if isinstance(o, dict):
        return [x for v in o.values() for x in frasi_di(v)]
    if isinstance(o, list):
        return [x for v in o for x in frasi_di(v)]
    return [o] if isinstance(o, str) else []


# ------------------------------------------------------------------------------------------------ scenari
def tipo_e_dimensione(utenti, v):
    """Il tipo si ricava dalla forma giuridica; la dimensione segue le soglie UE (dipendenti e fatturato) e dichiara quando non basta per essere sicuri."""
    for u in utenti:
        assert cp.infer_company_type(u.forma) == u.tipo, u.forma
        r = u.caso(v)
        for addetti, ricavi in ((u.dipendenti, u.ricavi), (9, 2_000_000), (9, 2_000_000.01), (10, 1.0), (49, 10_000_000), (49, 10_000_001), (50, 1.0), (249, 50_000_000), (249, 50_000_001), (250, 1.0),
                                (r.randint(0, 400), float(r.randint(0, 80_000_000)))):
            if addetti < 10 and ricavi <= 2e6:
                atteso = "MICRO"
            elif addetti < 50 and ricavi <= 10e6:
                atteso = "SMALL"
            elif addetti < 250 and ricavi <= 50e6:
                atteso = "MEDIUM"
            else:
                atteso = "LARGE"
            d = cp.size_class(addetti, ricavi)
            assert d["code"] == atteso and d["is_sme"] == (atteso != "LARGE"), (addetti, ricavi, d)
            if atteso == "LARGE" and addetti < 250:
                assert d["provisional"] and "43 milioni" in d["note"]                             # con meno di 250 addetti decide anche il totale dell'attivo
        assert cp.size_class(None, u.ricavi) is None and cp.size_class(u.dipendenti, None)["provisional"]
        profilo(u)
        o = cp.overview(u.owner)
        assert o["document"]["kind"] == ("BILANCIO" if u.tipo == "CAPITALI" else "DICHIARAZIONE_REDDITI")


def parole_giuste(utenti, v):
    """Ditte e società di persone non leggono mai «bilancio»: né nelle pagine, né negli errori. Le società di capitali sì."""
    u = utenti[v % 3]
    tipo = ("DITTA", "PERSONE")[v % 2]
    h = lavoro(sessione(u), u.impresa)
    risposte = [client.put("/api/v2/profile", json={"fields": {**u.profilo(), "company_type": tipo, "legal_form": "Impresa individuale" if tipo == "DITTA" else "S.n.c."}}, headers=h)]
    assert risposte[0].status_code == 200, risposte[0].text
    anno = ANNO + 1
    corpo = {"year": anno, "growth": {}}
    senza_dati = [client.post("/api/v2/profile/forecast", json=corpo, headers=h), client.get("/api/v2/profile/needs", headers=h), client.get("/api/v2/profile/project-ideas", headers=h),
                  client.get("/api/v2/profile/expenses", headers=h), client.post("/api/v2/allocation/optimize", json={"year": anno}, headers=h)]
    assert all(r.status_code < 500 for r in senza_dati), [r.status_code for r in senza_dati]
    risposte += senza_dati
    for a, k in ((ANNO - 1, 0.9), (ANNO, 1.0)):
        risposte.append(client.put(f"/api/v2/profile/financials/{a}", json={"fields": {k2: round(x * k, 2) for k2, x in u.bilancio().items() if k2 in ("revenue_eur", "personnel_eur", "overhead_eur")}}, headers=h))
    risposte += [client.get("/api/v2/profile", headers=h), client.post("/api/v2/profile/forecast", json=corpo, headers=h), client.get("/api/v2/profile/needs", headers=h),
                 client.get("/api/v2/profile/project-ideas", headers=h), client.get("/api/v2/profile/consistency", headers=h), client.get("/api/v2/profile/expenses", headers=h),
                 client.post("/api/v2/profile/match", json=corpo, headers=h), client.post("/api/v2/allocation/optimize", json={"year": anno}, headers=h), client.get("/api/v2/profile/measures", headers=h)]
    for r in risposte:
        assert r.status_code < 500
        colpevoli = [t for t in frasi_di(r.json()) if re.search(r"bilanci", t, re.I) and "http" not in t]
        assert not colpevoli, (r.request.url.path, colpevoli[:3])


def stima_dell_anno(utenti, v):
    """Stima = ultimo esercizio × (1 + variazione)^anni, con la variazione di questa chiamata, poi del modello, poi dei due ultimi esercizi. Il totale è la somma delle righe."""
    for k, u in enumerate(utenti):
        r = u.caso(v)
        buco = 1 + (v + k) % 3                                                                    # anni tra i due esercizi
        prima = {x: round(r.uniform(5_000, 500_000), 2) for x in (*VOCI, "REVENUE")}
        ora = {x: round(prima[x] * r.uniform(0.5, 2.2), 2) for x in prima}
        profilo(u)
        cp.update_financials(u.owner, ANNO - buco, {CAMPO[x]: y for x, y in prima.items()})
        cp.update_financials(u.owner, ANNO, {CAMPO[x]: y for x, y in ora.items()})
        modello = {"OVERHEAD": round(r.uniform(-0.3, 0.4), 3)}
        cp.save_forecast_template(u.owner, modello, "Cliente")
        scelta = {"CONSULTING": round(r.uniform(-0.5, 0.9), 3)}
        anni = 1 + (v + k) % 4
        f = cp.forecast(u.owner, ANNO + anni, scelta)
        righe = {x["category"]: x for x in (*f["categories"], f["revenue"])}
        assert set(righe) == set(ora)
        for x, riga in righe.items():
            storica = round((ora[x] / prima[x]) ** (1 / buco) - 1, 3)
            g, origine = (scelta[x], "USER_INPUT") if x in scelta else ((modello[x], "TEMPLATE") if x in modello else (storica, "DERIVED"))
            assert riga["growth_origin"] == origine and riga["growth_applied"] == pytest.approx(g)
            assert riga["forecast_eur"] == pytest.approx(ora[x] * (1 + g) ** anni, abs=0.02)
            assert riga["suggested_growth"] == storica and riga["growth_is_assumption"] == (origine == "DERIVED")
            assert euro(ora[x], 2) in " ".join(riga["explanation"]) or euro(ora[x], 0) in " ".join(riga["explanation"])
        assert f["total_forecast_eur"] == pytest.approx(sum(righe[x]["forecast_eur"] for x in VOCI), abs=0.02) and f["fiscal_year"] == ANNO + anni
        assert {m["category"] for m in f["missing"]} == set(cp.CATEGORIES) - set(VOCI)            # una voce senza dato non diventa zero
        assert (anni > 1) == any("proietta" in w for w in f["warnings"])


def salti_non_plausibili(utenti, v):
    """Sotto −95% e sopra +500% non si accetta e non si ricava; anni troppo lontani e valori che non sono numeri si rifiutano con una frase."""
    for u in utenti:
        profilo(u)
        base = float(u.caso(v).randint(2, 9) * 1000)
        for voce, ora in (("CONSULTING", base * 90), ("OVERHEAD", base * 0.02), ("CAPITAL_ASSETS", base * 6.0), ("PERSONNEL", base * 0.06)):
            cp.update_financials(u.owner, ANNO - 1, {CAMPO[voce]: base})
            cp.update_financials(u.owner, ANNO, {CAMPO[voce]: ora})
        f = {x["category"]: x for x in cp.forecast(u.owner, ANNO + 1)["categories"]}
        assert f["CONSULTING"]["forecast_eur"] == base * 90 and f["CONSULTING"]["growth_origin"] == "NONE"              # da 2.000 a 180.000: un salto, non una tendenza
        assert f["OVERHEAD"]["forecast_eur"] == round(base * 0.02, 2) and f["OVERHEAD"]["growth_origin"] == "NONE"
        assert f["CAPITAL_ASSETS"]["growth_applied"] == 5.0 and f["PERSONNEL"]["growth_applied"] == pytest.approx(-0.94)
        assert sum("salto troppo grande" in w for w in cp.forecast(u.owner, ANNO + 1)["warnings"]) == 2
        for g in (-0.951, 5.001, -1, 99, float("nan"), float("inf")):
            with pytest.raises(cp.ProfileError):
                cp.forecast(u.owner, ANNO + 1, {"PERSONNEL": g})
            with pytest.raises(cp.ProfileError):
                cp.save_forecast_template(u.owner, {"PERSONNEL": g})
        with pytest.raises(cp.ProfileError):
            cp.forecast(u.owner, ANNO + 1, {"INVENTATA": 0.1})
        with pytest.raises(cp.ProfileError):
            cp.forecast(u.owner, ANNO + 60, {"PERSONNEL": 5.0})
        with pytest.raises(cp.ProfileError):
            growth_needs.growth_needs(u.owner, 99_999)
        with pytest.raises(cp.ProfileError):
            project_ideas.generate(u.owner, 99_999)


def bisogni_di_crescita(utenti, v):
    """Persone = organico × crescita dei ricavi, strumenti = beni × crescita. Un calo si chiama calo. Il riassunto sta in 40 parole. Il costo annuo e la spesa una tantum restano distinti."""
    for k, u in enumerate(utenti):
        r = u.caso(v)
        addetti, ricavi, costo = r.randint(2, 120), float(r.randint(200, 9000) * 1000), float(r.randint(60, 4000) * 1000)
        g = (-0.3, 0.0, 0.08, 0.25, 0.6)[(v + k) % 5]
        beni = float(r.randint(50, 2000) * 1000)
        profilo(u, employees=addetti)
        cp.update_financials(u.owner, ANNO, {"revenue_eur": ricavi, "personnel_eur": costo, "employees_avg": addetti})
        cp.save_forecast_template(u.owner, {"REVENUE": g})
        ruoli = [("Operaio", 3), ("Addetto marketing", 1)]
        fonte_c.upload("OTHER", "Libro cespiti.csv", f"CODICE BENE;CLASSE;DESCRIZIONE;COSTO STORICO;FONDO\nB1;Macchinari;Tornio;{euro(beni)};0\n".encode(), u.owner)
        libro = "MATRICOLA;LIVELLO;RAL;RUOLO\n" + "".join(f"{i};3;25.000,00;{ruolo}\n" for i, ruolo in enumerate(x for x, n in ruoli for _ in range(n)))
        fonte_c.upload("OTHER", "Registro personale.csv", libro.encode(), u.owner)
        n = growth_needs.growth_needs(u.owner, ANNO + 1)
        persone = addetti * g
        attese = max(1, round(persone)) if persone >= 0.5 else 0
        assert (n["people"] or {"total": 0})["total"] == attese, (addetti, g, n["people"])
        strumenti = beni * g
        s = next((x for x in n["needs"] if x["kind"] == "STRUMENTI"), None)
        assert (s["amount_eur"] if s else 0) == pytest.approx(strumenti if strumenti >= 5000 else 0, abs=0.02)
        assert n["total_eur"] == pytest.approx(attese * costo / addetti + (strumenti if strumenti >= 5000 else 0), abs=1)
        if attese:
            assert sum(d["count"] for d in n["people"]["departments"]) == attese                  # ogni persona in un reparto, nessuna persa negli arrotondamenti
        frasi = " ".join(frasi_di(n))
        assert "+-" not in frasi and len(n["summary"].split()) <= growth_needs.SUMMARY_MAX_WORDS
        if g < 0:
            assert "in calo del 30%" in n["summary"] and "stabili" not in n["summary"]
        if s:
            assert "una volta sola" in n["message"]
        scelti = growth_needs.growth_needs(u.owner, ANNO + 1, growth_needs.parse_split("commerciale:2, TECNICO:1, INVENTATO:5, IT:-3, MAGAZZINO:x, PRODUZIONE:nan"))
        assert scelti["people"]["total"] == 3 and {d["id"] for d in scelti["people"]["departments"]} == {"COMMERCIALE", "TECNICO"}
        assert "+-" not in " ".join(frasi_di(scelti)) and not (g <= 0 and "sostenere la crescita" in scelti["summary"])


def idee_di_progetto(utenti, v):
    """Le spese ordinarie non diventano mai nuove; ciò che non ha un importo resta «da quantificare»; i totali di ogni idea sono la somma delle sue righe."""
    for u in utenti:
        r = u.caso(v)
        profilo(u)
        capex = {"Acquisto tornio a controllo numerico": r.randint(5, 90) * 1000, "Licenze software gestionale": r.randint(1, 30) * 1000}
        cp.update_financials(u.owner, ANNO, {"revenue_eur": u.ricavi, "personnel_eur": u.personale or 1000, "training_eur": 3000, "consulting_eur": u.consulenze, "overhead_eur": u.generali})
        righe = "INVESTIMENTO;" + ";".join(f"{m} {ANNO + 1}" for m in ("GEN", "FEB")) + "\n" + "".join(f"{d};{euro(x / 2)};{euro(x / 2)}\n" for d, x in capex.items()) + f"TOTALE;{euro(sum(capex.values()) / 2)};{euro(sum(capex.values()) / 2)}\n"
        fonte_c.upload("OTHER", "Piano investimenti.csv", righe.encode(), u.owner)
        esito = project_ideas.generate(u.owner, ANNO + 1)
        nuove = [ln for i in esito["ideas"] if i["id"].startswith("piano-") for ln in i["lines"]]
        assert sum(ln["amount_eur"] for ln in nuove) == sum(capex.values()), [ln["label"] for ln in nuove]
        codici = [ln["item_id"] for i in esito["ideas"] for ln in i["lines"]]
        assert len(codici) == len(set(codici))
        for i in esito["ideas"]:
            assert i["new_eur"] == pytest.approx(sum(ln["amount_eur"] or 0 for ln in i["lines"] if ln["nature"] == "NUOVA")) and i["missing"]
            assert i["ordinary_eur"] == pytest.approx(sum(ln["amount_eur"] or 0 for ln in i["lines"] if ln["nature"] == "ORDINARIA"))
            assert all((ln["amount_eur"] is None) == (ln["nature"] == "DA_QUANTIFICARE") for ln in i["lines"])
        for voce in ("formazione", "promozione"):
            assert all(ln["nature"] == "ORDINARIA" for i in esito["ideas"] if i["id"] == voce for ln in i["lines"])


def chi_deve_ancora_aprire(utenti, v):
    """Nuova impresa: solo misure che accettano chi non è ancora costituito e della sua regione; il totale è la somma delle spese; nessuna cifra promessa su ciò che va verificato."""
    with connect() as conn:
        if not conn.execute("SELECT 1 FROM bandi WHERE bando_id='CAT-CMP-APRE'").fetchone():
            base = {"costs": ["Impianti/Macchinari/Attrezzature"], "state": "APERTO"}
            for bid, nome, meta in (("CAT-CMP-APRE", "Aprire bottega", {**base, "applicant_type": ["Impresa da costituire"]}), ("CAT-CMP-GIA", "Macchinari per le imprese", {**base, "applicant_type": ["Impresa"]}),
                                    ("CAT-CMP-LOMB", "Nuove imprese Lombardia", {**base, "applicant_type": ["Impresa da costituire"], "regions": ["Lombardia"]})):
                conn.execute("INSERT INTO bandi (bando_id, name, issuer, summary, catalog_meta, meta_at, extraction_status, deadline) VALUES (?,?,?,?,?,?,?,?)",
                             (bid, nome, "Ministero", "", json.dumps(meta), "2026-01-01", "NOT_STARTED", "2099-12-31"))
    for k, u in enumerate(utenti[:1]):
        r = u.caso(v)
        h = lavoro(sessione(u), u.impresa)
        spese = {x: r.randint(1, 60) * 1000 for x in ["attrezzature", *r.sample(["lavori", "software", "persone", "consulenze", "gestione", "formazione"], 2)]}
        risposte = {"company_type": u.tipo, "company_status": "DA_COSTITUIRE", "region": u.regione, "ateco_code": u.ateco, "founders_age": ("U35", "35_39", "OVER40")[v % 3] if v % 4 else None, "hires": r.randint(0, 5),
                    "spend": {x: euro(y, 0) if v % 2 else y for x, y in spese.items()}}
        if risposte["founders_age"] not in (None, *cp.FOUNDERS_AGES):
            risposte["founders_age"] = None
        q = client.post("/api/v2/new-business/search", json=risposte, headers=h)
        assert q.status_code == 200, q.text
        esito = q.json()["result"]
        ids = {x["bando_id"] for x in esito["items"]}
        assert "CAT-CMP-APRE" in ids, ([x for x in esito["excluded"] if "CMP" in str(x) or "bottega" in str(x)], esito["counts"], esito["excluded_count"], esito["unread"], spese)
        assert "CAT-CMP-GIA" not in ids and ("CAT-CMP-LOMB" in ids) == (u.regione == "Lombardia")
        assert esito["total_eur"] == sum(spese.values())
        assert all(x["grant_eur"] is None for x in esito["items"] if x["group"] != "ADATTO")
        assert all(0 < x["grant_eur"] <= esito["total_eur"] and x["own_eur"] == pytest.approx(esito["total_eur"] - x["grant_eur"]) for x in esito["items"] if x["grant_eur"])
        assert esito["searched"] == len(esito["items"]) + len(esito["elsewhere"]) + len(esito["automatic"]) + esito["excluded_count"]
        voci = client.get("/api/v2/new-business/cost-items", headers=h)
        if voci.status_code == 200:
            assert sum(x["amount_eur"] for x in voci.json()["cost_items"]) == sum(y for x, y in spese.items() if x != "persone")
        for brutto in ({"spend": {"attrezzature": -5}}, {"spend": {"attrezzature": "nan"}}, {"spend": {"inventata": 5}}, {"region": "Atlantide"}, {"region": None}, {"spend": {"lavori": 10 ** 12}}):
            assert client.post("/api/v2/new-business/search", json={**risposte, **brutto}, headers=h).status_code == 422, brutto


def campi_sporchi(utenti, v):
    """Dati scritti male: o si capiscono, o si rifiutano con una frase. Un rifiuto non cambia niente di quello che c'era."""
    for u in utenti:
        profilo(u)
        prima = cp.profile_values(u.owner)
        for chiave, brutto in (("vat_number", "123"), ("vat_number", "IT 12A45678901"), ("ateco_code", "62/01"), ("region", "Padania"), ("province", "ZZ"), ("founded_year", date.today().year + 1), ("founded_year", "mille"),
                               ("employees", -1), ("employees", "dieci"), ("employees", "nan"), ("company_type", "ENTE"), ("women_majority", "forse"), ("campo_inventato", 1)):
            with pytest.raises(cp.ProfileError) as e:
                cp.update_profile(u.owner, {chiave: brutto})
            assert re.search(r"[a-z]{3}", str(e.value))
        assert cp.profile_values(u.owner) == prima
        cp.update_profile(u.owner, {"vat_number": f"IT {u.piva[:5]} {u.piva[5:]}", "ateco_code": u.ateco.replace(".", ","), "region": u.regione.upper(), "province": u.provincia.lower(), "employees": "1.200"})
        ora = cp.profile_values(u.owner)
        assert (ora["vat_number"], ora["ateco_code"], ora["region"], ora["province"], ora["employees"]) == (u.piva, u.ateco, u.regione, u.provincia, 1200)
        for anno in (1989, date.today().year + 2):
            with pytest.raises(cp.ProfileError):
                cp.update_financials(u.owner, anno, {"revenue_eur": 1})
        with pytest.raises(cp.ProfileError):
            cp.update_financials(u.owner, ANNO, {"revenue_eur": "tanti"})


@prove(3, (tipo_e_dimensione, 12), (parole_giuste, 12), (stima_dell_anno, 18), (salti_non_plausibili, 10), (bisogni_di_crescita, 16), (idee_di_progetto, 10), (chi_deve_ancora_aprire, 14), (campi_sporchi, 8))
def test_blocco_03(prova):
    esegui(prova)
