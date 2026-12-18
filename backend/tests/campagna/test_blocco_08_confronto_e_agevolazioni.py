"""Blocco 8 (prove 701-800): il confronto tra budget (chi somiglia a chi, pesi, riservatezza), la banca dei pattern, le agevolazioni sul lavoro persona per persona e le risposte scritte."""
import json
import shutil
import subprocess
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pytest
from fastapi.testclient import TestClient

from app.core import clients, measures, pattern_bank, template_examples, template_learning as tl
from app.core.db import connect
from app.core.ingestion import Ingestion
from main import app
from tests.campagna.profili import esegui, prove
from tests.campagna.test_blocco_01_accesso_e_lavori import lavoro, sessione

client = TestClient(app)
PESI = {"AMMESSO": 3.0, "PRESENTATO": 1.5, "BOZZA": 1.0, "NON_AMMESSO": 0.25}
SUD = {"Abruzzo", "Basilicata", "Calabria", "Campania", "Molise", "Puglia", "Sardegna", "Sicilia"}
ZES = SUD | {"Marche", "Umbria"}
FRONTEND = Path(__file__).resolve().parents[3] / "frontend"


def quote(r, centro=None, largo=0.03):
    """Una ripartizione che somma 100%, a caso o attorno a una data."""
    v = [max(0.001, (centro[i] if centro else 0) + r.uniform(-largo, largo)) if centro else r.random() for i in range(len(tl.SHARES))]
    return dict(zip(tl.SHARES, (x / sum(v) for x in v)))


def bando(codice):
    Ingestion.catalog(codice, f"Bando {codice}", "Ente di prova", None, None)
    return codice


def salva(u, codice, sh, esito="BOZZA", cliente=None, ateco=None, **altro):
    """Salva un budget come farebbe lo studio ``u`` per uno dei suoi clienti."""
    if cliente is not None:
        with connect() as conn:
            riga = conn.execute("SELECT id FROM clients WHERE owner=? AND name=?", (u.owner, cliente)).fetchone()
        cliente = riga["id"] if riga else clients.create_client(u.owner, cliente)["id"]
    return tl.save_template(u.owner, {"ateco_code": ateco or u.ateco, "bando_id": codice, "shares": sh, "outcome": esito, **altro}, u.owner, cliente)


def giuste(sel):
    """La media pesata rifatta a mano dalle quote salvate."""
    w = np.array([PESI[t["outcome"]] for t in sel])
    x = np.array([[t["shares"][k] for k in tl.SHARES] for t in sel])
    return (x * w[:, None]).sum(axis=0) / w.sum()


# ------------------------------------------------------------------------------------------------ scenari
def consiglio_pesato(utenti, v):
    """Il consiglio è la media pesata dei budget del primo livello che ne ha almeno tre; gli ammessi contano tre volte una bozza; il confronto con la bozza torna a mano."""
    a, b, c = utenti
    r = a.caso(v)
    codice = bando(f"CAT-G{v}")
    salvati = [salva(u, codice, quote(r), r.choice(tl.OUTCOMES), cliente=f"Cliente {i}") for i, u in enumerate((a, b, c) * 3)]
    mia = quote(r)
    rec = tl.recommend(a.owner, a.ateco, codice, mia)
    stessa = [t for t in salvati if t["ateco_division"] == a.ateco[:2]]
    settore = [t for t in salvati if t["ateco_section"] == tl.section_of(a.ateco[:2])]
    atteso = ("NICCHIA_E_BANDO", stessa) if len(stessa) >= 3 else ("SETTORE_E_BANDO", settore) if len(settore) >= 3 else ("BANDO", salvati)
    assert rec["basis"] == atteso[0] and rec["templates_used"] == len(atteso[1]) and rec["example_templates"] == 0
    media = giuste(atteso[1])
    assert all(abs(rec["recommended"][k] - media[i]) < 1e-4 for i, k in enumerate(tl.SHARES))
    assert abs(sum(rec["recommended"].values()) - 1) < 1e-3 and all(0 <= x["low"] <= rec["recommended"][k] + 1e-4 <= x["high"] + 2e-4 for k, x in rec["range"].items())
    assert rec["wins"] == sum(1 for t in atteso[1] if t["outcome"] == "AMMESSO")
    assert rec["confidence"] == ("ALTA" if atteso[0] == "NICCHIA_E_BANDO" and len(atteso[1]) >= 8 else "MEDIA")
    dist = sum(abs(mia[k] - media[i]) for i, k in enumerate(tl.SHARES)) / 2
    assert abs(rec["comparison"]["distance"] - dist) < 2e-4 and "non una p" in rec["comparison"]["message"]
    assert tl.recommend(a.owner, a.ateco, codice, mia) == rec


def altri_clienti_riservati(utenti, v):
    """Un concorrente non può ricostruire il budget di un'impresa altrui: servono tre imprese diverse, non tre bozze. Lo studio che le ha scritte le vede sempre."""
    a, b, c = utenti
    r = a.caso(v)
    codice = bando(f"CAT-P{v}")
    segreto = quote(r)
    for k in range(r.randint(3, 6)):
        salva(a, codice, segreto, "AMMESSO" if k == 0 else "BOZZA", cliente="Cliente segreto", ateco="62.01", total_eur=111_111, score=88)
    salva(a, codice, quote(r), cliente="Secondo", ateco="62.01")
    for motore in ("COLLETTIVO", "INTERNO"):
        rec = tl.recommend(c.owner, "62.01", codice, engine=motore)
        assert rec["status"] == "NO_DATA" or codice not in json.dumps(rec) and rec["basis"] not in ("NICCHIA_E_BANDO", "SETTORE_E_BANDO", "BANDO")
    assert not [x for n in tl.niche_map(c.owner) for x in n["bandi"] if x["bando_id"] == codice]
    assert tl.win_rate(c.owner, codice, "62.01") is None
    assert tl.recommend(a.owner, "62.01", codice, engine="INTERNO")["status"] == "OK"
    salva(b, codice, quote(r), cliente="Terzo", ateco="62.01")
    rec = tl.recommend(c.owner, "62.01", codice)
    assert rec["basis"] == "NICCHIA_E_BANDO" and rec["average_total_eur"] is None and rec["score_range"] is None           # l'importo e il punteggio li ha scritti un'impresa sola
    testo = json.dumps(rec)
    assert "111111" not in testo and a.email not in testo and "segreto" not in testo
    assert all(abs(x - segreto[k]) > 1e-4 for k, x in rec["recommended"].items() if segreto[k] > 0.05) or len(rec["styles"]) == 0
    nascosto = salva(b, codice, quote(r), cliente="Privato", ateco="62.01", shared=False)
    assert tl.recommend(c.owner, "62.01", codice)["templates_used"] == rec["templates_used"] and nascosto["shared"] is False


def stili_e_seme(utenti, v):
    """Due modi ben diversi di comporre il budget diventano due stili, sempre gli stessi a ogni ricalcolo. Se i budget sono tutti uguali non si inventano gruppi."""
    a, b, _ = utenti
    r = a.caso(v)
    codice = bando(f"CAT-S{v}")
    alto, basso = [0.7, 0.05, 0.05, 0.05, 0.05, 0.05, 0.03, 0.02], [0.05, 0.75, 0.05, 0.05, 0.02, 0.03, 0.03, 0.02]
    n = r.randint(3, 6)
    for k in range(n):
        salva(a, codice, quote(r, alto, 0.01), "AMMESSO", cliente=f"A{k}", ateco="62.01")
        salva(a, codice, quote(r, basso, 0.01), "NON_AMMESSO", cliente=f"B{k}", ateco="62.01")
    s = tl.recommend(a.owner, "62.01", codice, engine="INTERNO")["styles"]
    assert [(x["templates"], x["wins"]) for x in s] == [(n, n), (n, 0)] and "personale" in s[0]["name"] and "beni strumentali" in s[1]["name"]
    assert tl.recommend(a.owner, "62.01", codice, engine="INTERNO")["styles"] == s == tl.recommend(b.owner, "62.01", codice)["styles"]
    uguali = bando(f"CAT-U{v}")
    q = quote(r)
    for k in range(7):
        salva(b, uguali, q, cliente=f"C{k}", ateco="62.01")
    assert tl.recommend(b.owner, "62.01", uguali, engine="INTERNO")["styles"] == []


def apprendimento(utenti, v):
    """Il tasso di ammissione conta solo gli esiti decisi, non gli esempi né le bozze; cambiando un esito cambia subito; correggendo le quote si aggiorna la distanza dal consiglio."""
    a, b, c = utenti
    r = a.caso(v)
    codice = bando(f"CAT-L{v}")
    decisi = [r.choice(("AMMESSO", "NON_AMMESSO")) for _ in range(5)]
    ids = [salva(u, codice, quote(r), e, cliente=f"D{i}", ateco="62.01")["id"] for i, (u, e) in enumerate(zip((a, b, c, a, b), decisi))]
    salva(a, codice, quote(r), "BOZZA", cliente="Eta", ateco="62.01")
    vinti = decisi.count("AMMESSO")
    w = tl.win_rate(a.owner, codice, "62.01")
    assert (w["wins"], w["decided"], w["rate_pct"]) == (vinti, 5, round(100 * vinti / 5))
    altro = "NON_AMMESSO" if decisi[0] == "AMMESSO" else "AMMESSO"
    tl.update_template(a.owner, ids[0], {"outcome": altro})
    assert tl.win_rate(a.owner, codice)["wins"] == vinti + (1 if altro == "AMMESSO" else -1)
    with pytest.raises(KeyError):
        tl.update_template(b.owner, ids[0], {"outcome": "AMMESSO"})
    nuovo = salva(c, codice, quote(r), cliente="Zeta", ateco="62.01")
    q = quote(r)
    dopo = tl.update_template(c.owner, nuovo["id"], {"shares": q})
    assert dopo["distance"] == pytest.approx(sum(abs(q[k] - nuovo["recommended"][k]) for k in tl.SHARES) / 2, abs=2e-4)
    assert not tl.delete_template(a.owner, nuovo["id"]) and tl.delete_template(c.owner, nuovo["id"])


def quote_sbagliate(utenti, v):
    """Quote in percentuale o in frazione, con la virgola o col punto, danno lo stesso budget; quelle impossibili si rifiutano con una frase."""
    codice = bando(f"CAT-Q{v}")
    for u in utenti:
        h = lavoro(sessione(u), u.impresa)
        corpo = {"ateco_code": u.ateco, "bando_id": codice}
        giusti = [{"personnel_pct": 60, "assets_pct": 40}, {"personnel_pct": 0.6, "assets_pct": 0.4}, {"personnel_pct": "60", "assets_pct": "40"}, {"personnel_pct": "0,6", "assets_pct": "0,4"}]
        for q in giusti:
            x = client.post("/api/v2/templates", json={**corpo, "shares": q}, headers=h)
            assert x.status_code == 201 and x.json()["shares"]["personnel_pct"] == 0.6, x.text
        for q in ({}, {"personnel_pct": 60}, {"personnel_pct": 160, "assets_pct": -60}, {"personnel_pct": "nan", "assets_pct": 1}, {"inventata": 100}, {"personnel_pct": "molto"}, {"personnel_pct": 0.6, "assets_pct": 0.5}):
            x = client.post("/api/v2/templates", json={**corpo, "shares": q}, headers=h)
            assert x.status_code == 422 and not any(p in x.text for p in ("Traceback", "float", "Input should")), x.text
        for campo in ({"ateco_code": "banana"}, {"ateco_code": "00.11"}, {"bando_id": "CAT-NON-C-E"}, {"outcome": "VINTO"}, {"total_eur": -5}, {"score": 5000}):
            assert client.post("/api/v2/templates", json={**corpo, "shares": giusti[0], **campo}, headers=h).status_code == 422, campo
        mie = client.get("/api/v2/templates", headers=h).json()
        assert len(mie) == 4 and all("owner" not in t for t in mie)


def esempi_dichiarati(utenti, v):
    """I 48 esempi rispettano davvero le regole che dicono di rispettare, non passano per budget veri e non contano mai come ammessi."""
    a, b, c = utenti
    regole = template_examples._rules_by_bando()
    esempi = template_examples.build_examples(regole)
    assert esempi == template_examples.build_examples(regole) and len(esempi) == 48
    for e in esempi[v::4]:
        R, q = regole[e["bando_id"]]["rules"], e["shares"]
        assert abs(sum(q.values()) - 1) < 1e-4
        per = {}
        for k, x in q.items():
            per[template_examples.CATEGORY_OF[k]] = per.get(template_examples.CATEGORY_OF[k], 0) + x
        fuori = [k for k, x in per.items() if x > 0.0005 and R["eligible_categories"] and k not in R["eligible_categories"] and not (k == "OVERHEAD" and R["overhead_flat_rate_pct"])]
        tetto = R["max_consulting_percentage"] is not None and per.get("CONSULTING", 0) > R["max_consulting_percentage"] + 0.0005
        assert (e["outcome"] == "NON_AMMESSO") == bool(fuori) and (not tetto or e["outcome"] != "AMMESSO")
    with connect() as conn:
        conn.execute("DELETE FROM budget_templates WHERE origin='ESEMPIO'")
    template_examples.seed()
    codice = "SMART-START-ITALIA"
    u = utenti[v % 3]
    rec = tl.recommend(u.owner, "62.01", codice)
    assert rec["confidence"] == "BASSA" and rec["wins"] == 0 and rec["example_templates"] > 0 and "non budget reali" in " ".join(rec["explanation"])
    assert all(s["wins"] == 0 for s in rec["styles"]) and tl.win_rate(u.owner, codice) is None
    assert not [t for t in tl.list_templates(a.owner) + tl.list_templates(b.owner) + tl.list_templates(c.owner) if t["origin"] == "ESEMPIO"]
    testi = json.dumps([e["verification"] for e in esempi], ensure_ascii=False)
    assert "personnel " not in testi and "consulting " not in testi


def banca_dei_pattern(utenti, v):
    """I budget storici si leggono all'italiana o non si leggono; il gruppo più vicino è davvero il più vicino; il testo parla italiano."""
    for u in utenti:
        r = u.caso(v)
        cat = f"PROVA{u.numero}"
        righe = ["categoria;fonte;anno;totale;punteggio;personnel_pct;assets_pct;consulting_pct;overhead_pct"]
        vere = []
        for k in range(r.randint(6, 14)):
            p = r.choice((70, 10)) + r.randint(-3, 3)
            vere.append((p, 90 - p))
            righe.append(f"{cat};Graduatoria {k};2024;85.000,50;{60 + k};{p};{90 - p};6;4")
        righe_lette = pattern_bank.parse_budgets("storici.csv", "\n".join(righe).encode())
        assert all(x["total_eur"] == 85_000.5 and abs(sum(x[s] for s in pattern_bank.SHARES) - 1) < 1e-9 for x in righe_lette)
        pattern_bank.import_budgets(righe_lette, u.owner)
        gruppi = pattern_bank.refresh_archetypes(cat)
        bozza = {"personnel_pct": 0.66, "assets_pct": 0.24, "consulting_pct": 0.06, "overhead_pct": 0.04}
        m = pattern_bank.match(cat, bozza)
        assert m["data_points"] == len(vere) and m == pattern_bank.match(cat, bozza) and gruppi["archetypes"] >= 1
        y = np.array([bozza.get(s, 0) for s in pattern_bank.SHARES])
        cos = [float(y @ x / np.linalg.norm(y) / np.linalg.norm(x)) for x in (np.array([x[s] for s in pattern_bank.SHARES]) for x in righe_lette)]
        assert m["nearest_budgets"][0]["similarity"] == round(max(cos), 3)
        assert "personnel_pct" not in m["recommendation"] and "TRAZIONE" not in m["recommendation"] and "non una previsione di esito" in m["recommendation"]
        for brutta in (f"{cat};;2024;1;1;50;50;0;0", f"{cat};F;2024;1;1;50;20;0;0", f";F;2024;1;1;50;50;0;0", f"{cat};F;2024;1;1;nan;50;0;0", f"{cat};F;2024;1;1;-10;110;0;0"):
            with pytest.raises(pattern_bank.PatternError) as e:
                pattern_bank.parse_budgets("storici.csv", (righe[0] + "\n" + righe[1] + "\n" + brutta).encode())
            assert e.value.errors[0]["line"] == 3
        with pytest.raises(pattern_bank.PatternError):
            pattern_bank.match(f"NIENTE{u.numero}", bozza)


def mio_esonero(profilo, p, oggi):
    """Le regole degli esoneri 2026, riscritte a mano dalle schede: quanto vale al massimo quella persona (0 = niente di certo)."""
    if oggi > date(2026, 12, 31) or profilo["durc_regular"] is not True or profilo.get("company_status") == "DA_COSTITUIRE" or p["year"] != "2026":
        return 0
    zes = profilo["region"] in ZES
    mesi = {"LT6": 0, "6_12": 12, "12_24": 12, "GE24": 24}.get(p["unemployed"])
    v = [0]
    if mesi:
        if p["age"] == "UNDER35":
            v.append((650 if zes else 500) * mesi)
        if p["gender"] == "F":
            v.append((800 if p["home_zes"] == "SI" else 650) * mesi)
        if p["age"] == "OVER35" and mesi == 24 and zes and profilo["employees"] is not None and profilo["employees"] <= 10:
            v.append(650 * 24)
    return max(v)


def una_misura_a_persona(utenti, v):
    """Ogni persona da assumere prende una sola agevolazione, la più ricca tra quelle certe. Chi non ha tutti i dati resta fuori dal totale e si dice quale dato manca."""
    oggi = date(2026, 1, 1) + timedelta(days=40 * (v % 9))
    for u in utenti:
        r = u.caso(v)
        profilo = {"region": u.regione, "employees": r.choice((u.dipendenti, None)), "durc_regular": r.choice((True, True, True, False, None)), "company_type": u.tipo, "company_status": "DA_COSTITUIRE" if u.stato == "DA_COSTITUIRE" else "COSTITUITA"}
        persone = [{"gender": r.choice(("F", "M", None)), "age": r.choice(("UNDER35", "OVER35", None)), "unemployed": r.choice(("LT6", "6_12", "12_24", "GE24", None)), "year": r.choice(("2026", "2026", "2027", None)), "home_zes": r.choice(("SI", "NO", None))} for _ in range(12)]
        out = measures.assign(profilo, persone, oggi)
        tot = 0
        for p, x in zip(persone, out["positions"]):
            atteso = mio_esonero(profilo, p, oggi)
            certo = x["best"]["value_eur"] if x["best"] and x["best"]["sure"] and x["best"]["exact"] else 0
            assert certo == atteso, (profilo, p, x["best"], atteso)
            tot += atteso
            if x["best"] and not certo:
                assert x["best"]["to_check"]                                                       # si dice quale dato manca
            if p["year"] == "2027" and profilo["durc_regular"] and profilo["company_status"] != "DA_COSTITUIRE" and x["best"] is None:
                assert "31/12/2026" in x["message"] or "Nessuna" in x["message"]
        assert out["total_eur"] == tot and out["counted"] == sum(1 for p in persone if mio_esonero(profilo, p, oggi))
        piano = measures.selection(profilo, out["items"], oggi)
        assert piano["total_max_eur"] == piano["total_min_eur"] == tot                                # la pagina Agevolazioni e l'Allocazione dicono lo stesso numero


def misure_per_impresa(utenti, v):
    """Nessuna agevolazione del Mezzogiorno al Nord, nessuno sgravio senza DURC, nessun importo dove la fonte non è stata letta; finito l'anno gli esoneri 2026 scadono."""
    for u in utenti:
        base = {"region": u.regione, "employees": u.dipendenti, "durc_regular": u.durc, "company_type": u.tipo, "company_status": "COSTITUITA"}
        voci = {i["id"]: i for f in measures.for_company(base, date(2026, 6, 1))["families"] for i in f["items"]}
        for codice, zona in (("DECONTRIBUZIONE_SUD", ZES), ("BONUS_ZES_2026", ZES)):
            if u.regione not in zona:
                assert voci[codice]["status"] == "NON_APPLICABILE" and u.regione in " ".join(voci[codice]["why_not"])
        if u.durc and u.regione in SUD:
            assert voci["DECONTRIBUZIONE_SUD"]["status"] == "DA_VERIFICARE"
        if not u.durc:
            assert all(i["status"] == "NON_APPLICABILE" for k, i in voci.items() if k.startswith(("BONUS_G", "BONUS_D", "BONUS_Z", "BONUS_S", "BONUS_M", "DECON")))
        assert all(i["value"] is None or i["verified"] in ("CIRCOLARE", "SECONDARIA") or i["note"] for i in voci.values()) and all(i["source"]["label"] for i in voci.values())
        senza = {i["id"]: i for f in measures.for_company({**base, "region": None}, date(2026, 6, 1))["families"] for i in f["items"]}
        assert not u.durc or any(c["key"] == "region" for c in senza["DECONTRIBUZIONE_SUD"]["to_check"])
        dopo = [i for f in measures.for_company(base, date(2027, 1, 1))["families"] for i in f["items"]]
        assert all(i["status"] == "SCADUTA" and i["timer"] is None for i in dopo if i["valid_to"])
        assert voci["BONUS_GIOVANI_2026"]["timer"].endswith("mancano 213 giorni")
        due = measures.selection({**base, "durc_regular": True}, [{"id": "BONUS_GIOVANI_2026", "hires": 1}, {"id": "BONUS_DONNE_2026", "hires": 1}, {"id": "NON_ESISTE"}], date(2026, 6, 1))
        assert due["counted"] == 1 and due["total_max_eur"] == 650 * 24 and any("Non cumulabile" in (x["reason"] or "") for x in due["items"])


def agevolazioni_dalla_pagina(utenti, v):
    """La pagina Agevolazioni risponde a ogni profilo, anche vuoto, e rifiuta le richieste fuori misura senza cadere."""
    for u in utenti:
        h = lavoro(sessione(u), u.impresa)
        vuoto = client.get("/api/v2/profile/measures", headers=h)
        assert vuoto.status_code == 200 and all(i["linked"] == [] and "regione" in i["linked_note"].lower() for f in vuoto.json()["families"] for i in f["items"] if i.get("regional"))
        client.put("/api/v2/profile", json={"fields": {**u.profilo(), "durc_regular": True}}, headers=h)
        r = client.get("/api/v2/profile/measures", headers=h).json()
        assert r["company"]["region"] == u.regione and "circolari INPS" in r["warning"]
        posti = [{"gender": "F", "age": "UNDER35", "unemployed": "GE24", "year": "2026", "home_zes": "SI"}] * 3
        a = client.post("/api/v2/profile/measures/assign", json={"positions": posti}, headers=h).json()
        assert a["total_eur"] == 3 * 24 * 800
        strano = client.post("/api/v2/profile/measures/assign", json={"positions": [{"gender": "X", "age": "boh", "unemployed": "mai", "year": "19"}]}, headers=h).json()
        assert strano["total_eur"] == 0 and all(x is None for x in strano["positions"][0]["position"].values())
        for corpo in ({"positions": posti * 17}, {"positions": [{"year": "20266"}]}, {"positions": "x"}):
            assert client.post("/api/v2/profile/measures/assign", json=corpo, headers=h).status_code == 422
        for corpo in ({"items": [{"id": "BONUS_GIOVANI_2026", "hires": 0}]}, {"items": [{"id": "BONUS_GIOVANI_2026", "hires": 51}]}):
            assert client.post("/api/v2/profile/measures/selection", json=corpo, headers=h).status_code == 422


DOMANDE = (("quanto costa quanto?", "209"), ("i miei dati sono al sicuro?", None), ("cosa sono i de minimis", "de minimis"), ("posso usarlo per una ditta individuale?", None), ("che cos'è l'allocazione", None),
           ("QUANTO garantisce il finanziamento?", None), ("ricetta della carbonara", "NIENTE"), ("xyz qwerty", "NIENTE"), ("???", "NIENTE"))


def risposte_scritte(utenti, v):
    """«Chiedi a QUANTO» risponde solo con testi già scritti, sempre gli stessi; a una domanda estranea dice che non sa. Nessuna risposta promette finanziamenti o dice «gratis»."""
    if shutil.which("node") is None:
        pytest.skip("serve Node.js")
    domanda, atteso = DOMANDE[v % len(DOMANDE)]
    varianti = [domanda, domanda.upper(), "  " + domanda.replace("?", " ?? ")]
    codice = ("import { answer } from './src/lib/faqSearch.js'; import { FAQ } from './src/data/faq.js';"
              f"const t = FAQ.flatMap((g) => g.items); console.log(JSON.stringify({{ r: {json.dumps(varianti)}.map((d) => answer(d)), t }}))")
    out = subprocess.run(["node", "--input-type=module", "-e", codice], cwd=FRONTEND, capture_output=True, timeout=60)
    assert out.returncode == 0, out.stderr.decode(errors="replace")
    dati = json.loads(out.stdout.decode("utf-8"))
    migliori = [r["best"] for r in dati["r"]]
    assert migliori[0] == migliori[1] == migliori[2]
    if atteso == "NIENTE":
        assert migliori[0] is None
    else:
        assert migliori[0] in dati["t"] and (atteso is None or atteso.lower() in " ".join(migliori[0]).lower()), migliori[0]
    assert len(dati["t"]) >= 200 and len({d[0] for d in dati["t"]}) == len(dati["t"])
    assert len(utenti) == 3


@prove(8, (consiglio_pesato, 16), (altri_clienti_riservati, 12), (stili_e_seme, 6), (apprendimento, 8), (quote_sbagliate, 4), (esempi_dichiarati, 4), (banca_dei_pattern, 8), (una_misura_a_persona, 18),
       (misure_per_impresa, 9), (agevolazioni_dalla_pagina, 6), (risposte_scritte, 9))
def test_blocco_08(prova):
    esegui(prova)
