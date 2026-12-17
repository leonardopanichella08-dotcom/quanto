"""Blocco 7 (prove 601-700): dal piano ai budget dei singoli bandi, la bozza dai dati dell'impresa, i pacchetti di lavoro, la candidatura senza modelli e i file che escono da QUANTO."""
import io
import re
import zipfile
from datetime import date
from decimal import Decimal as D
from itertools import product
from unittest.mock import patch
from xml.etree import ElementTree

import pytest
from fastapi.testclient import TestClient
from openpyxl import Workbook, load_workbook
from pydantic import ValidationError
from pypdf import PdfReader

from app.core import allocation_budgets, application_writer as penna, budget_io, company_facts, export, wp_allocation
from app.core.budget_service import validate_budget
from app.core.ingestion import Ingestion
from app.core.numeric_validator import validate_text_against_payload
from app.models.schemas import BudgetValidationRequest
from app.models.wp import WPRequest
from main import app
from tests.campagna.profili import esegui, prove
from tests.campagna.test_blocco_01_accesso_e_lavori import lavoro, sessione
from tests.campagna.test_blocco_05_sessanta_criteri import budget_a_caso, regole_a_caso
from tests.campagna.test_blocco_06_allocazione import fondi_a_caso, piano, spese_a_caso

client = TestClient(app)
ANNO = date.today().year
TESTO_BANDO = "Avviso pubblico.\nIl contributo è pari al {p}% delle spese ammissibili.\nLe consulenze non possono superare il 20% del totale.\nLe spese generali non possono superare il 10% del totale."


def d(x):
    return D(str(x))


def bando(codice, p=50):
    Ingestion.catalog(codice, f"Bando {codice}", "Ente di prova", None, None)
    Ingestion.extract(codice, source_text=TESTO_BANDO.format(p=p))
    return codice


# ------------------------------------------------------------------------------------------------ scenari
def budget_dal_piano(utenti, v):
    """Ogni budget chiede al suo bando esattamente ciò che il piano ha assegnato; una spesa divisa tra due fondi dichiara l'altro; nessuna persona oltre il 100% del tempo."""
    for u in utenti:
        r = u.caso(v)
        spese, fondi = spese_a_caso(r, r.randint(2, 7)), fondi_a_caso(r, r.randint(2, 4))
        p = piano(spese, fondi, 80_000).model_dump(mode="json")
        persone = [{"token": f"tok{i}{u.numero}", "ref": f"#{i}", "role": "Addetto", "ral_eur": 28_000.0, "level": "3", "ccnl_code": "TERZO_SETTORE", "payslip_ral_eur": None, "sources": [{"id": i}]} for i in range(1, 4)]
        with patch.object(company_facts, "staff", lambda _o: {"people": persone, "hiring_plan": []}):
            out = allocation_budgets.build(u.owner, p, 2027, True, fondi)
        F = {f["fund_id"]: f for f in fondi}
        coperto = {}
        for ln in p["allocation_plan"]:
            for c in ln["coverage"]:
                coperto[c["fund_id"]] = coperto.get(c["fund_id"], D(0)) + d(c["covered_amount_eur"])
        assert {b["fund_id"]: d(b["contribution_planned_eur"]) for b in out["budgets"]} == coperto
        esiti = {c["key"]: c for c in out["cross_checks"]}
        assert all(esiti[k]["status"] == "PASS" for k in ("coverage", "fte", "exclusions", "cumulation", "de_minimis")), esiti
        tempo = {}
        lordi = {s["item_id"]: s["amount_eur"] for s in spese}
        for b in out["budgets"]:
            assert len({i["item_id"] for i in b["cost_items"]}) == len(b["cost_items"])
            for i in b["cost_items"]:
                if i["category"] == "PERSONNEL":
                    tempo[i["employee_token"]] = tempo.get(i["employee_token"], D(0)) + d(i["fte_allocation"])
                elif i["funding_ids"]:
                    assert i["amount_eur"] in lordi.values() and i["other_aid_eur"] < i["amount_eur"] and b["fund_id"] not in i["funding_ids"]       # la spesa c'è per intero e l'altro aiuto non la supera
                else:
                    assert i["amount_eur"] <= max(lordi.values()) + 0.01
        assert all(t <= 1 for t in tempo.values()), tempo
        assert F and out["summary"]["funds"] == len(out["budgets"])


def budget_controllato(utenti, v):
    """Due bandi veri sulla stessa spesa: i controlli 47-48 ragionano sulla richiesta reale, e il contributo atteso torna con il piano al centesimo (o quasi)."""
    u = utenti[0]
    r = u.caso(v)
    a, b = bando(f"CAT-A{v}-{u.numero}", 50), bando(f"CAT-B{v}-{u.numero}", 40)
    importo = float(r.randint(10, 90) * 1000)
    tetto = r.choice((0.6, 0.75, 0.9))
    spese = [{"item_id": "S1", "category": "CAPITAL_ASSETS", "amount_eur": importo, "month": None, "expense_type": None}, {"item_id": "S2", "category": "TRAINING", "amount_eur": 10_000.0, "month": None, "expense_type": None}]
    fondi = [{"fund_id": "FA", "name": "A", "bando_id": a, "allowed_categories": ["CAPITAL_ASSETS", "TRAINING"], "coverage_pct": 0.5, "de_minimis": False, "excludes": [], "max_cumulated_pct": tetto, "excluded_expense_types": []},
             {"fund_id": "FB", "name": "B", "bando_id": b, "allowed_categories": ["CAPITAL_ASSETS"], "coverage_pct": 0.4, "de_minimis": False, "excludes": [], "max_cumulated_pct": None, "excluded_expense_types": []}]
    p = piano(spese, fondi).model_dump(mode="json")
    coperto = {x["item_id"]: x["covered_amount_eur"] for x in p["allocation_plan"]}
    assert abs(coperto["S1"] - importo * min(tetto, 0.9)) < 0.05
    out = allocation_budgets.build(u.owner, p, 2027, True, fondi)
    for x in out["budgets"]:
        assert abs(x["validation"]["expected_contribution_eur"] - x["contribution_planned_eur"]) <= 0.05, x["validation"]
        assert not [c for c in x["validation"]["budget_checks"] if c["status"] == "FAIL"]
    assert next(c for c in out["cross_checks"] if c["key"] == "criteria")["status"] == "PASS", out["cross_checks"]


def bozza_dal_profilo(utenti, v):
    """La bozza TPL-* parte dai dati dell'impresa: rispetta i tetti del bando, non inventa persone, dice cosa manca e dove sta il documento."""
    codice = bando(f"CAT-T{v}", 50)
    for u in utenti:
        h = lavoro(sessione(u), u.impresa)
        client.put("/api/v2/profile", json={"fields": u.profilo()}, headers=h)
        corpo = {"bando_id": codice, "scale_pct": 50, "year": ANNO + 1}
        vuoto = client.post("/api/v2/profile/template", json=corpo, headers=h)
        assert vuoto.status_code == 422 and ("bilancio" in vuoto.text) == (u.tipo == "CAPITALI"), vuoto.text
        client.put(f"/api/v2/profile/financials/{ANNO - 1}", json={"values": u.bilancio()}, headers=h)
        quota = (10, 33, 50, 100)[v % 4]
        t = client.post("/api/v2/profile/template", json={**corpo, "scale_pct": quota}, headers=h).json()
        tot = sum(d(i.get("amount_eur") or 0) for i in t["cost_items"])
        assert tot == d(t["total_eur"]) and all(i["item_id"].startswith("TPL-") and i["source_c_ref"] for i in t["cost_items"])
        assert not [i for i in t["cost_items"] if i["category"] == "PERSONNEL"]                                   # nessun documento con le persone: non si inventano
        if u.personale > 0:
            assert t["needs_personnel"]["amount_eur"] == pytest.approx(u.personale * quota / 100, abs=0.02) and t["missing"][0]["id"] == "personale"
        base = tot + d(t["personnel_base_eur"])
        per = lambda c: sum(d(i["amount_eur"]) for i in t["cost_items"] if i["category"] == c)                    # noqa: E731
        assert per("CONSULTING") <= D("0.2") * base + D("0.02") and per("OVERHEAD") <= D("0.1") * base + D("0.02")
        if t["cost_items"]:
            rules = client.get(f"/api/v2/bandi/{codice}", headers=h).json()["grant_rules"]
            esito = client.post("/api/v2/budget/validate", json={"project_id": f"PRJ-{u.numero}", "grant_rules": rules, "cost_items": t["cost_items"]}, headers=h)
            assert esito.status_code == 200, esito.text
        for sbagliata in (0, -5, 101):
            assert client.post("/api/v2/profile/template", json={**corpo, "scale_pct": sbagliata}, headers=h).status_code == 422
        assert client.post("/api/v2/profile/template", json={**corpo, "bando_id": "CAT-NIENTE"}, headers=h).status_code == 404


def pacchetti_di_lavoro(utenti, v):
    """Voci nei pacchetti di lavoro: tutto l'ammesso trova posto, i vincoli si ricontrollano in centesimi, e sui casi piccoli si confronta con tutte le combinazioni possibili."""
    for u in utenti:
        r = u.caso(v)
        n, m = r.randint(2, 6), r.randint(2, 3)
        voci = [{"item_id": f"V{i}", "category": r.choice(("PERSONNEL", "CONSULTING", "OVERHEAD")), "amount_eur": round(r.uniform(100, 30_000), 2)} for i in range(n)]
        cent = [int(d(x["amount_eur"]) * 100) for x in voci]
        tot = sum(cent)
        dividi = v % 3 == 2
        wps = []
        for w in range(m):
            lo, hi = r.choice((None, 0.05, 0.2)), r.choice((None, 0.5, 0.8))
            wp = {"wp_id": f"WP{w + 1}", "min_share_pct": lo, "max_share_pct": hi, "target_share_pct": r.choice((None, 0.3, 0.45)), "allowed_categories": r.choice((None, None, ["PERSONNEL", "CONSULTING"]))}
            if r.random() < 0.3:
                wp["category_max_share"] = {"CONSULTING": 0.5}
            wps.append(wp)
        if r.random() < 0.3:
            voci[0]["pinned_wp"] = "WP1"

        def valido(scelta):
            somme = [0] * m
            cons = [0] * m
            for i, w in enumerate(scelta):
                wp = wps[w]
                if (wp["allowed_categories"] and voci[i]["category"] not in wp["allowed_categories"]) or (voci[i].get("pinned_wp") and w != 0):
                    return None
                somme[w] += cent[i]
                cons[w] += cent[i] if voci[i]["category"] == "CONSULTING" else 0
            for w, wp in enumerate(wps):
                if (wp["min_share_pct"] and somme[w] < d(wp["min_share_pct"]) * tot) or (wp["max_share_pct"] is not None and somme[w] > d(wp["max_share_pct"]) * tot):
                    return None
                if wp.get("category_max_share") and cons[w] > D("0.5") * somme[w]:
                    return None
            return sum(abs(d(somme[w]) / tot - d(wp["target_share_pct"])) for w, wp in enumerate(wps) if wp["target_share_pct"] is not None) if any(wp["target_share_pct"] for wp in wps) else D(0)

        out = wp_allocation.allocate(WPRequest(items=voci, work_packages=wps, allow_split=dividi))
        scarti = [s for s in (valido(c) for c in product(range(m), repeat=n)) if s is not None]
        if out["status"] == "INFEASIBLE":
            assert not scarti and out["reasons"], (voci, wps)
            continue
        assert out["status"] == "OPTIMAL" and out["all_checks_ok"], out["checks"]
        parti = {a["item_id"]: {q["wp_id"]: int(d(q["amount_eur"]) * 100) for q in a["parts"]} for a in out["assignments"]}
        assert [sum(parti[x["item_id"]].values()) for x in voci] == cent
        if not dividi:
            assert all(len(q) == 1 for q in parti.values())
            mio = valido([int(next(iter(parti[x["item_id"]]))[2:]) - 1 for x in voci])
            assert mio is not None and mio <= min(scarti) + D("0.0001")                                        # nessuna ripartizione possibile è più vicina alle quote desiderate
        assert wp_allocation.allocate(WPRequest(items=voci, work_packages=wps, allow_split=dividi))["assignments"] == out["assignments"]


def pacchetti_impossibili(utenti, v):
    """Quando non c'è posto per tutto si dice perché, senza forzare. I dati contraddittori si rifiutano con una frase chiara."""
    for u in utenti:
        r = u.caso(v)
        voci = [{"item_id": "A", "category": "CONSULTING", "amount_eur": r.randint(1_000, 9_000), "description": "Perizia"}, {"item_id": "B", "category": "PERSONNEL", "amount_eur": 1_000}]
        stretti = wp_allocation.allocate(WPRequest(items=voci, work_packages=[{"wp_id": "1", "max_share_pct": 0.3}, {"wp_id": "2", "max_share_pct": "0,4"}]))
        assert stretti["status"] == "INFEASIBLE" and "70.0%" in stretti["reasons"][0].replace(",", ".")
        fuori = wp_allocation.allocate(WPRequest(items=voci, work_packages=[{"wp_id": "1", "allowed_categories": ["PERSONNEL"]}]))
        assert fuori["status"] == "INFEASIBLE" and "Perizia" in fuori["reasons"][0] and "consulenze" in fuori["reasons"][0]
        for wps, parola in (([{"wp_id": "1"}, {"wp_id": "1"}], "stesso codice"), ([{"wp_id": "1", "min_share_pct": 0.5, "max_share_pct": 0.2}], "minima"), ([{"wp_id": "1", "min_share_pct": 0.5, "target_share_pct": 0.2}], "desiderata")):
            with pytest.raises(ValidationError) as e:
                WPRequest(items=voci, work_packages=wps)
            assert parola in str(e.value)
        for brutto in (0, -1, 0.001, "nan", 1e300):
            with pytest.raises(ValidationError):
                WPRequest(items=[{**voci[0], "amount_eur": brutto}], work_packages=[{"wp_id": "1"}])
        with pytest.raises(ValidationError):
            WPRequest(items=[{**voci[0], "pinned_wp": "9"}], work_packages=[{"wp_id": "1"}])


def candidatura_senza_invenzioni(utenti, v):
    """Orbita scrive solo ciò che il cliente ha raccontato: nessun numero in più, un buco dichiarato dove manca un dato, i numeri estranei segnalati, i dati personali tolti dalla richiesta per l'AI."""
    codice = bando(f"CAT-O{v}")
    for u in utenti:
        r = u.caso(v)
        h = lavoro(sessione(u), u.impresa)
        url = f"/api/v2/applications/{codice}"
        client.put("/api/v2/profile", json={"fields": u.profilo()}, headers=h)
        assert client.post(f"{url}/draft", headers=h).status_code in (400, 409, 422)                          # senza racconto non c'è bozza
        posti, anni = r.randint(2, 40), r.randint(2, 30)
        racconto = {"idea": f"apriamo una officina digitale con {posti} postazioni", "team": f"due tecnici con {anni} anni di esperienza", "customers": f"le officine di {u.comune}, scrivere a mario.rossi@example.com o 347 1234567",
                    "steps": "acquisto, installazione, formazione", "need": f"la P.IVA {u.piva} lavora solo a mano"}
        assert client.put(url, json={"story": racconto}, headers=h).status_code == 200
        assert client.put(url, json={"story": {"inventato": "x"}}, headers=h).status_code in (400, 409, 422)
        assert client.post(f"{url}/draft", headers=h).status_code == 200
        pagina = client.get(url, headers=h).json()
        assert pagina["questions"] and all(not q["unknown_numbers"] for q in pagina["questions"] if q["answer"]), [q["unknown_numbers"] for q in pagina["questions"]]
        testi = " ".join(q["answer"] for q in pagina["questions"])
        noti = set(re.findall(r"\d+", " ".join(racconto.values()) + " ".join(q["text"] for q in pagina["questions"])))
        assert set(re.findall(r"\d+", testi)) <= noti and str(posti) in testi
        assert "[dato da inserire" in testi and "differenza rispetto ai concorrenti" in testi                  # «Cosa lo rende diverso» non è stato raccontato
        assert not re.search(r"mario\.rossi|1234567|" + u.piva, pagina["prompt"]) and u.impresa not in pagina["prompt"]
        prima = pagina["questions"][0]["text"]
        finto = r.randint(500_000, 900_000)
        assert client.put(url, json={"answers": {prima: f"Nel {posti} prevediamo ricavi per {finto} euro."}}, headers=h).status_code == 200
        q = client.get(url, headers=h).json()["questions"][0]
        assert q["unknown_numbers"] == [str(finto)] and q["edited"]
        client.post(f"{url}/draft", headers=h)
        assert str(finto) in client.get(url, headers=h).json()["questions"][0]["answer"]                       # un testo corretto a mano non si riscrive
        altri = lavoro(h, "Altro cliente")
        assert not client.get(url, headers=altri).json()["story"]


def importi_nel_testo(utenti, v):
    """Lo stesso numero scritto in modi diversi è lo stesso numero; uno diverso si segnala. Vale per la candidatura e per il testo del riepilogo."""
    for u in utenti:
        r = u.caso(v)
        n = r.randint(1_000, 900_000)
        it = f"{n:,}".replace(",", ".")
        for scritto in (str(n), it, f"{it},00", f"€ {it}", f"{it} euro"):
            assert penna.unknown_numbers(f"Spendiamo {scritto} in tutto.", [f"Totale {it} €"]) == []
            assert validate_text_against_payload(f"Spendiamo {scritto} in tutto.", {"totale": n}).ok
        for scritto in (str(n + 1), f"{it},50", f"{n * 10}"):
            assert penna.unknown_numbers(f"Spendiamo {scritto} in tutto.", [f"Totale {it} €"])
            assert not validate_text_against_payload(f"Spendiamo {scritto} in tutto.", {"totale": n}).ok
        assert validate_text_against_payload("Voce LINE-999", {"id": "LINE-001"}).ok is False
        trovati = penna.criteria_in("Criteri di valutazione\nQualità del progetto: max 30 punti\nEsperienza del team proponente fino a 25 punti\nPunteggio minimo 60 punti\nTotale 100 punti\n")
        assert [c["points"] for c in trovati["criteria"]] == [30, 25] and trovati["threshold"]["points"] == 60
        assert penna.criteria_in("Il contributo massimo è di 30 punti percentuali e la spesa 200.000 euro")["criteria"] == []


def file_esportati(utenti, v):
    """Excel e PDF riportano gli stessi totali del calcolo. Una descrizione strana non rompe il file e non diventa una formula nel computer di chi lo apre."""
    strane = ('=HYPERLINK("http://x","clicca")', "Costi <b>grassi & magri", "+39 080", "@SOMMA(A1)", "Voce\x07 con \x00 segnali", "Caffè – «prova» €", "</para><para>", "-2+3", "a" * 200)
    for u in utenti:
        r = u.caso(v)
        voci = budget_a_caso(r, 6)
        for x, testo in zip(voci, r.sample(strane, 6)):
            x.description = testo
        q = BudgetValidationRequest(project_id=f"PRJ-{u.numero} <A&B>", grant_rules=regole_a_caso(r), cost_items=voci)
        esito = validate_budget(q)
        ws = load_workbook(io.BytesIO(export.build_xlsx(esito))).active
        righe = {ws.cell(row=i, column=1).value: [ws.cell(row=i, column=c) for c in range(1, 10)] for i in range(9, 15)}
        for i in esito.items:
            c = righe[i.item_id]
            assert c[4].value == i.original_cost_eur and c[5].value == i.computed_cost_eur and c[1].data_type == "s" and c[8].value == i.item_hash_sha256
            assert c[3].value in ("Ammessa", "Ridotta", "Respinta", "In attesa")
        assert ws.cell(row=15, column=6).value == esito.total_approved_eur == float(sum(d(i.computed_cost_eur) for i in esito.items))
        testo = "\n".join(p.extract_text() for p in PdfReader(io.BytesIO(export.build_pdf(esito))).pages)
        totale = f"{esito.total_approved_eur:,.2f}".replace(",", "_").replace(".", ",").replace("_", ".")
        assert totale in testo and esito.cep_id in testo and not re.search(r"CAPITAL_ASSETS|REJECTED|\[PASS\]|\[FAIL\]|MISSING_DOC", testo)


def file_importati(utenti, v):
    """Il modello Excel compilato in italiano si rilegge uguale. Righe sbagliate, codici ripetuti e file troppo lunghi si dicono riga per riga, senza perdere nulla in silenzio."""
    for u in utenti:
        r = u.caso(v)
        intest = [c.value for c in load_workbook(io.BytesIO(budget_io.template_xlsx()))["Voci"][1]]
        importo = r.randint(1_000, 99_000)
        it = f"{importo:,}".replace(",", ".") + ",50"
        righe = [{"item_id": "A", "description": "Consulenza", "category": "CONSULTING", "source_c_ref": "D1", "amount_eur": it, "vat_recoverable": "sì"},
                 {"item_id": "A", "description": "Doppia", "category": "CONSULTING", "source_c_ref": "D1", "amount_eur": 10}, {"item_id": "B", "description": "Senza importo", "category": "OVERHEAD", "source_c_ref": "D2"},
                 {"item_id": "C", "description": "Parola", "category": "OVERHEAD", "source_c_ref": "D3", "amount_eur": "circa mille"}, {"item_id": "D", "description": "Persona", "category": "PERSONNEL", "source_c_ref": "D4", "ral_eur": "28.000"}]
        wb = Workbook()
        wb.active.title = "Voci"
        wb.active.append(intest)
        for x in righe:
            wb.active.append([x.get(k) for k in intest])
        b = io.BytesIO()
        wb.save(b)
        out = budget_io.parse_import("voci.xlsx", b.getvalue())
        assert {i["item_id"]: i.get("amount_eur") or i.get("ral_eur") for i in out["items"]} == {"A": importo + 0.5, "D": 28_000}
        errori = {e["row"]: e["message"] for e in out["errors"]}
        assert set(errori) == {3, 4, 5} and "riga 2" in errori[3] and "importo" in errori[4] and "circa mille" in errori[5]
        csv = "item_id;description;category;source_c_ref;amount_eur\n" + "".join(f"R{i};Voce;OVERHEAD;D;1.000,00\n" for i in range(2_003))
        lungo = budget_io.parse_import("voci.csv", csv.encode())
        assert len(lungo["items"]) == 2_000 and "2003 righe" in lungo["errors"][0]["message"]
        for nome, dati in (("voci.doc", b"x"), ("vuoto.csv", b""), ("voci.csv", b"a;b\n1;2\n")):
            with pytest.raises(ValueError):
                budget_io.parse_import(nome, dati)


def word_della_candidatura(utenti, v):
    """Il file Word si apre sempre, anche con simboli e caratteri strani nei testi, e dove manca una risposta c'è scritto che è da scrivere."""
    for u in utenti:
        codice = bando(f"CAT-W{v}-{u.numero}")
        racconto = {"idea": "Laboratorio <nuovo> & pulito\x07", "results": "meno sprechi"}
        with patch.object(penna, "_load", lambda _s: {"story": racconto, "bandi": {codice: {"answers": {"Descrizione del progetto": {"text": "Riga uno\nRiga <due> & tre", "edited": True}}}}}):
            dati = penna.docx(u.owner, codice, f"{u.impresa} & Figli <srl>")
        z = zipfile.ZipFile(io.BytesIO(dati))
        assert z.testzip() is None
        testo = "".join(t.text or "" for t in ElementTree.fromstring(z.read("word/document.xml")).iter("{http://schemas.openxmlformats.org/wordprocessingml/2006/main}t"))
        assert "Riga <due> & tre" in testo and "[risposta da scrivere]" in testo and f"{u.impresa} & Figli <srl>" in testo


@prove(7, (budget_dal_piano, 22), (budget_controllato, 6), (bozza_dal_profilo, 8), (pacchetti_di_lavoro, 30), (pacchetti_impossibili, 4), (candidatura_senza_invenzioni, 10), (importi_nel_testo, 4),
       (file_esportati, 9), (file_importati, 4), (word_della_candidatura, 3))
def test_blocco_07(prova):
    esegui(prova)
