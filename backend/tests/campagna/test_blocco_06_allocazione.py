"""Blocco 6 (prove 501-600): il piano che dice quale agevolazione paga quale spesa, il de minimis, il valore atteso e la cassa mese per mese.
I vincoli si ricontrollano qui in centesimi esatti e, sui casi piccoli, l'ottimo si ricalcola provando tutte le combinazioni di fondi."""
import base64
from datetime import date, timedelta
from decimal import Decimal as D
from itertools import product

import numpy as np
from fastapi.testclient import TestClient
from scipy.optimize import linprog

from app.core import aids_register as aiuti, allocation_reality as realta, company_profile as cp, de_minimis
from app.core.allocation_engine import AllocationOptimizerEngine as Motore
from app.core.fonte_c import service as fonte_c
from app.models.allocation import AllocationOptimizationRequest as Richiesta
from main import app
from tests.campagna.carte import euro, pdf
from tests.campagna.profili import esegui, partita_iva, prove
from tests.campagna.test_blocco_01_accesso_e_lavori import lavoro, sessione

client = TestClient(app)
CATEGORIE = ("PERSONNEL", "CAPITAL_ASSETS", "CONSULTING", "OVERHEAD", "TRAINING")
OGGI = date.today()


def d(x):
    return D(str(x))


def spese_a_caso(r, n, mesi=False):
    return [{"item_id": f"S{i}", "category": r.choice(CATEGORIE), "amount_eur": round(r.uniform(50, 60_000), 2), "month": r.choice((None, r.randint(1, 12))) if mesi else None,
             "expense_type": r.choice((None, "IT_CLOUD", "VIAGGI"))} for i in range(n)]


def fondi_a_caso(r, n, finestre=False, quote=True):
    out = []
    for j in range(n):
        da = r.choice((1, 1, r.randint(1, 8))) if finestre else 1
        f = {"fund_id": f"F{j}", "allowed_categories": r.sample(CATEGORIE, r.randint(1, 5)), "coverage_pct": r.choice((0.2, 0.35, 0.5, 0.8, 1.0)), "max_total_eur": r.choice((None, round(r.uniform(500, 60_000), 2))),
             "de_minimis": r.random() < 0.4, "excludes": [f"F{k}" for k in range(n) if k != j and r.random() < 0.2], "max_cumulated_pct": r.choice((None, None, 0.6, 0.9)),
             "active_from_month": da, "active_to_month": r.randint(da, 12) if finestre else 12, "excluded_expense_types": r.choice(([], [], ["VIAGGI"]))}
        if f["max_cumulated_pct"] is not None:
            f["max_cumulated_pct"] = max(f["max_cumulated_pct"], f["coverage_pct"])
        if quote and r.random() < 0.3:
            f["category_max_share"] = {r.choice(("CONSULTING", "OVERHEAD")): r.choice((0.1, 0.2, 0.3))}
        out.append(f)
    return out


def piano(spese, fondi, plafond=None, obiettivo="MINIMIZE_NET_COST", **kw):
    if plafond is None and any(f["de_minimis"] for f in fondi):
        plafond = 100_000
    q = Richiesta(fiscal_year=2027, historical_expenses=spese, available_funding_lines=fondi, de_minimis_residual_eur=plafond, optimization_target=obiettivo, **kw)
    return Motore.optimize_annual_allocation(q)


def controlla(p, spese, fondi, plafond):
    """Ogni regola, ricontrollata in modo indipendente sul piano consegnato."""
    F, S = {f["fund_id"]: f for f in fondi}, {s["item_id"]: s for s in spese}
    per_fondo, minimis, totale = {}, D(0), D(0)
    for r in p.allocation_plan:
        s = S[r.item_id]
        assert d(r.gross_amount_eur) == d(s["amount_eur"]) and d(r.covered_amount_eur) + d(r.net_cost_to_entity_eur) == d(r.gross_amount_eur)
        assert sum(d(c.covered_amount_eur) for c in r.coverage) == d(r.covered_amount_eur) <= d(r.gross_amount_eur)
        usati = [c.fund_id for c in r.coverage]
        for c in r.coverage:
            f, importo = F[c.fund_id], d(c.covered_amount_eur)
            assert importo > 0 and s["category"] in f["allowed_categories"] and not (s["expense_type"] and s["expense_type"] in f["excluded_expense_types"])
            assert importo <= d(f["coverage_pct"]) * d(s["amount_eur"])
            if s["month"] is not None:
                assert f["active_from_month"] <= s["month"] <= f["active_to_month"]
                assert not (set(f["excludes"]) & set(usati))                                              # i fondi non cumulabili non si incontrano sulla stessa spesa
            if f["max_cumulated_pct"] is not None and (s["month"] is not None or f["active_to_month"] - f["active_from_month"] == 11):
                assert d(r.covered_amount_eur) <= d(f["max_cumulated_pct"]) * d(s["amount_eur"]) or any(F[k]["active_to_month"] - F[k]["active_from_month"] < 11 for k in usati)
            per_fondo.setdefault(c.fund_id, {}).setdefault(s["category"], D(0))
            per_fondo[c.fund_id][s["category"]] += importo
            minimis += importo if f["de_minimis"] else 0
            totale += importo
    for k, cat in per_fondo.items():
        f, usato = F[k], sum(cat.values())
        assert f["max_total_eur"] is None or usato <= d(f["max_total_eur"])
        for c, quota in (f.get("category_max_share") or {}).items():
            assert cat.get(c, D(0)) <= d(quota) * usato
        assert d(next(u.used_eur for u in p.fund_usage if u.fund_id == k)) == usato
    assert plafond is None or minimis <= d(plafond)
    assert d(p.de_minimis_used_eur) == minimis and d(p.covered_by_public_funds_eur) == totale
    assert d(p.net_cost_to_entity_eur) + totale == d(p.total_gross_expense_eur) == sum(d(s["amount_eur"]) for s in spese)
    assert sum(d(m.gross_eur) for m in p.monthly_plan) == d(p.total_gross_expense_eur) and sum(d(m.covered_eur) for m in p.monthly_plan) == totale
    for m in p.monthly_plan:
        for k in m.by_fund:
            assert F[k]["active_from_month"] <= m.month <= F[k]["active_to_month"]


# ------------------------------------------------------------------------------------------------ scenari
def ogni_regola_rispettata(utenti, v):
    """Su spese e fondi a caso il piano non supera mai la spesa, la percentuale, il tetto del fondo, il cumulo, la finestra dei mesi e il de minimis, al centesimo."""
    for u in utenti:
        r = u.caso(v)
        spese, fondi = spese_a_caso(r, r.randint(1, 9), mesi=v % 2 == 1), fondi_a_caso(r, r.randint(1, 4), finestre=v % 2 == 1)
        plafond = r.choice((0, 12_345.67, 100_000))
        controlla(piano(spese, fondi, plafond), spese, fondi, plafond)


def ottimo_vero(utenti, v):
    """Su casi piccoli si provano tutte le combinazioni di fondi per ogni spesa: il piano di QUANTO non può valere meno della migliore (né di più)."""
    for u in utenti:
        r = u.caso(v)
        spese, fondi = spese_a_caso(r, r.randint(1, 3)), fondi_a_caso(r, 2)
        plafond = r.choice((5_000, 40_000))
        a = [s["amount_eur"] for s in spese]
        migliore = 0.0
        coppie = [(i, j) for i, s in enumerate(spese) for j, f in enumerate(fondi) if s["category"] in f["allowed_categories"] and s["expense_type"] not in f["excluded_expense_types"]]
        for accese in product((0, 1), repeat=len(coppie)):
            usa = [c for c, on in zip(coppie, accese) if on]
            vietato = any(i == k and j != q and (fondi[q]["fund_id"] in fondi[j]["excludes"]) for i, j in usa for k, q in usa)
            if not usa or vietato:
                continue
            A, b = [], []
            for i in range(len(spese)):
                tetti = [1.0] + [fondi[j]["max_cumulated_pct"] or 1.0 for k, j in usa if k == i]
                A.append([1.0 if k == i else 0.0 for k, _ in usa]); b.append(min(tetti) * a[i])
            for j, f in enumerate(fondi):
                if f["max_total_eur"]:
                    A.append([1.0 if q == j else 0.0 for _, q in usa]); b.append(f["max_total_eur"])
                for cat, quota in (f.get("category_max_share") or {}).items():
                    A.append([((spese[k]["category"] == cat) - quota) if q == j else 0.0 for k, q in usa]); b.append(0.0)
            A.append([1.0 if fondi[q]["de_minimis"] else 0.0 for _, q in usa]); b.append(plafond)
            esito = linprog(-np.ones(len(usa)), A_ub=A, b_ub=b, bounds=[(0, fondi[j]["coverage_pct"] * a[i]) for i, j in usa], method="highs")
            migliore = max(migliore, -esito.fun if esito.status == 0 else 0.0)
        p = piano(spese, fondi, plafond)
        assert p.status == "OPTIMIZED" and abs(p.covered_by_public_funds_eur - migliore) <= 0.10, (p.covered_by_public_funds_eur, migliore, spese, fondi, plafond)


def stesso_piano(utenti, v):
    """Gli stessi dati in un altro ordine danno lo stesso piano, riga per riga. Togliere un fondo non aumenta mai il coperto, avere più plafond non lo riduce."""
    for u in utenti:
        r = u.caso(v)
        spese, fondi = spese_a_caso(r, 6), fondi_a_caso(r, 4)
        uno = piano(spese, fondi, 30_000)
        s2, f2 = list(spese), list(fondi)
        r.shuffle(s2)
        r.shuffle(f2)
        due = piano(s2, f2, 30_000)
        assert due.covered_by_public_funds_eur == uno.covered_by_public_funds_eur
        righe = lambda p: {x.item_id: [(c.fund_id, c.covered_amount_eur) for c in x.coverage] for x in p.allocation_plan}          # noqa: E731
        assert righe(piano(spese, f2, 30_000)) == righe(uno)
        senza = piano(spese, fondi, 30_000, excluded_funds=["F0"])
        assert senza.covered_by_public_funds_eur <= uno.covered_by_public_funds_eur + 0.05 and all(c.fund_id != "F0" for x in senza.allocation_plan for c in x.coverage)
        assert piano(spese, fondi, 60_000).covered_by_public_funds_eur >= uno.covered_by_public_funds_eur - 0.05 >= piano(spese, fondi, 0).covered_by_public_funds_eur - 0.10


def tre_obiettivi(utenti, v):
    """Risparmiare di più, coprire più voci o usare meno bandi: ogni obiettivo vince sul proprio terreno, e i tre piani rispettano le stesse regole."""
    for u in utenti:
        r = u.caso(v)
        spese, fondi = spese_a_caso(r, 6), fondi_a_caso(r, 4)
        risparmio, voci, pochi = (piano(spese, fondi, 50_000, o) for o in ("MINIMIZE_NET_COST", "MAXIMIZE_COVERED_ITEMS", "MINIMIZE_FUNDS_INVOLVED"))
        for p in (risparmio, voci, pochi):
            controlla(p, spese, fondi, 50_000)
        assert risparmio.covered_by_public_funds_eur >= max(voci.covered_by_public_funds_eur, pochi.covered_by_public_funds_eur) - 0.05
        assert voci.items_covered >= max(risparmio.items_covered, pochi.items_covered) or any(0 < x.coverage_percentage < 1 for p in (risparmio, pochi) for x in p.allocation_plan)
        assert pochi.funds_involved <= risparmio.funds_involved and pochi.covered_by_public_funds_eur >= 0.9 * risparmio.covered_by_public_funds_eur - 0.05


def tetto_de_minimis(utenti, v):
    """Triennio mobile giorno per giorno, impresa unica, tetto del settore, margine del 10% finché la verifica non è completa."""
    for u in utenti:
        r = u.caso(v)
        ateco, tetto = r.choice((("62.01", 300_000), ("01.21", 50_000), ("01.46", 50_000), ("01.61", 300_000), ("03.11", 30_000), ("02.10", 300_000), ("56.10", 300_000)))
        o = f"{u.owner}|{v}"
        cp.update_profile(o, {**u.profilo(), "ateco_code": ateco})
        limite = OGGI.replace(year=OGGI.year - 3)
        righe = [{"granted": (limite + timedelta(days=g)).isoformat(), "amount_eur": imp, "measure": f"Voucher {n}", "cor": f"COR-{n}", "regime": reg}
                 for n, (g, imp, reg) in enumerate(((0, 9_000, "de minimis"), (1, 4_000.5, "de minimis"), (500, 3_000, "de minimis"), (600, 99_000, "altro"), (900, 2_500, "de minimis")), 1)]
        prima = aiuti.status(o)
        assert prima["status"] == "NON_VERIFICATO" and prima["plafond_eur"] == tetto and prima["usable_residual_eur"] == tetto * 0.9
        st = aiuti.save_entries(o, "SELF", "RNA", righe, OGGI.isoformat(), "prova")
        assert st["received_eur"] == 9_500.5 and st["residual_eur"] == tetto - 9_500.5                       # il primo è di tre anni fa esatti: fuori; «altro» regime non conta
        assert st["status"] == "NON_VERIFICATO"                                                               # mancano le risposte sull'impresa unica
        st = aiuti.save_group(o, {k: "no" for k in "abcde"}, [], "prova")
        assert st["status"] == "VERIFICATO" and st["usable_residual_eur"] == st["residual_eur"]
        sorella = partita_iva(u.numero + 5_000)
        st = aiuti.save_group(o, {**{k: "no" for k in "bcde"}, "a": "si"}, [{"cf": sorella, "name": "Sorella"}], "prova")
        assert st["status"] == "NON_VERIFICATO" and any("Sorella" in p for p in st["problems"])
        st = aiuti.save_entries(o, sorella, "RNA", [{"granted": OGGI.isoformat(), "amount_eur": "12.000,00", "measure": "Bando", "cor": "77"}], OGGI.isoformat(), "prova")
        assert st["status"] == "VERIFICATO" and st["received_eur"] == 21_500.5                                # gli aiuti della collegata riempiono lo stesso tetto
        st = aiuti.save_entries(o, "SELF", "RNA", righe, (OGGI - timedelta(days=31)).isoformat(), "prova")
        assert st["status"] == "SCADUTO" and st["usable_residual_eur"] == round(max(0, tetto - 21_500.5 - tetto * 0.1), 2)
        assert aiuti.save_entries(o, "SELF", "RNA", righe, (OGGI - timedelta(days=30)).isoformat(), "prova")["status"] == "VERIFICATO"
        stima = de_minimis.estimate(o, OGGI.year)                                                             # il piano dell'anno in corso vede anche gli aiuti presi da gennaio
        assert stima["basis"] == "RNA" and stima["residual_eur"] == tetto - 21_500.5 and stima["plafond_eur"] == tetto
        assert ("Attenzione" in de_minimis.estimate(f"{o}|x", OGGI.year)["note"]) is False


def differenze_spiegate(utenti, v):
    """Documenti e visura a confronto, uno a uno: due aiuti uguali nei documenti e uno solo nella visura sono una differenza; la stessa concessione in due fonti non conta doppio."""
    for u in utenti:
        r = u.caso(v)
        giorno, imp = (OGGI - timedelta(days=r.randint(30, 900))).isoformat(), float(r.randint(1, 20) * 1000)
        a = {"granted": giorno, "amount_eur": imp, "company": "SELF", "cor": None, "id": "x", "measure": "Garanzia"}
        assert len(aiuti._unmatched([a, {**a}], [{**a}])) == 1 and aiuti._unmatched([a], [{**a, "amount_eur": imp + 0.3}]) == []
        assert len(aiuti._unmatched([{**a, "cor": "COR-5"}], [{**a, "cor": "6"}])) == 1 and aiuti._unmatched([{**a, "cor": "COR-005"}], [{**a, "cor": "5", "amount_eur": 1}]) == []
        assert len(aiuti._union([[a, {**a}], [{**a}, {**a}]])) == 2 and len(aiuti._union([[{**a, "cor": "1"}], [{**a, "cor": "2"}]])) == 2
        for brutto in ({"granted": "31/02/2026", "amount_eur": 1}, {"granted": giorno, "amount_eur": -5}, {"granted": giorno, "amount_eur": "nan"}, {"granted": giorno, "amount_eur": None}, {"granted": "", "amount_eur": 10}):
            try:
                aiuti.save_entries(u.owner, "SELF", "RNA", [brutto], OGGI.isoformat(), "x")
                raise AssertionError(brutto)
            except aiuti.AidsError as exc:
                assert str(exc)


def quanto_vale_davvero(utenti, v):
    """Valore atteso, costi e cassa: rifatti a mano. Senza un'ipotesi il numero non esce e si dice cosa manca."""
    for u in utenti:
        r = u.caso(v)
        spese = [{"item_id": f"S{i}", "category": "CAPITAL_ASSETS", "amount_eur": round(r.uniform(1_000, 40_000), 2), "month": r.randint(1, 12), "expense_type": None} for i in range(4)]
        fondi = [{"fund_id": "F0", "allowed_categories": ["CAPITAL_ASSETS"], "coverage_pct": 0.5, "de_minimis": False}]
        p = piano(spese, fondi).model_dump(mode="json")
        coperto = d(p["covered_by_public_funds_eur"])
        prob, costo, quota, mesi, anticipo = r.randint(1, 100), r.choice((0, 1_500, 250_000)), r.choice((0, 5, 12.5)), r.randint(0, 24), r.choice((0, 30, 40))
        ipotesi = {"F0": {"probability_pct": str(prob), "admin_cost_eur": euro(costo), "fee_pct": str(quota).replace(".", ","), "reimbursement_lag_months": mesi, "advance_pct": anticipo}}
        e = realta.assess(u.owner, p, ipotesi, 2027, fondi)
        f = e["funds"][0]
        atteso = coperto * prob / 100
        assert abs(d(f["expected_eur"]) - atteso) <= D("0.01") and abs(d(f["net_expected_eur"]) - (atteso * (1 - d(quota) / 100) - costo)) <= D("0.02")
        assert f["worth_it"] == (f["net_expected_eur"] > 0)
        pareggio = d(costo) / (coperto * (1 - d(quota) / 100)) * 100
        assert (f["break_even_probability_pct"] is None) == (pareggio > 100) and ("anche vincendo" in f["message"]) == (pareggio > 100 and not f["worth_it"])
        saldo, picco = D(0), D(0)                                                                             # la cassa: si paga nel mese della spesa, si incassa dopo
        primo = min(s["month"] for s in spese)
        for mese in range(1, 12 + mesi + 1):
            uscite = sum(d(s["amount_eur"]) for s in spese if s["month"] == mese)
            entrate = sum(d(next(x for x in p["allocation_plan"] if x["item_id"] == s["item_id"])["covered_amount_eur"]) for s in spese if s["month"] + mesi == mese) * (1 - d(anticipo) / 100)
            entrate += coperto * d(anticipo) / 100 if mese == primo else 0
            saldo += entrate - uscite
            picco = max(picco, -saldo)
            riga = e["cash"]["rows"][mese - 1]
            assert abs(d(riga["cumulative_eur"]) - saldo) <= D("0.03"), mese
        assert abs(d(e["cash"]["peak_need_eur"]) - picco) <= D("0.03") and abs(saldo + sum(d(s["amount_eur"]) for s in spese) - coperto) <= D("0.03")
        vuoto = realta.assess(u.owner, p, {}, 2027, fondi)
        assert "expected_eur" not in vuoto["funds"][0] and len(vuoto["funds"][0]["missing"]) == 3 and vuoto["totals"]["expected_eur"] is None and vuoto["cash"]["funds_not_in_timeline"] == ["F0"]
        for brutto in ({"probability_pct": 101}, {"probability_pct": -1}, {"admin_cost_eur": -1}, {"reimbursement_lag_months": 25}, {"fee_pct": "boh"}, {"probability_pct": "inf"}):
            try:
                realta.assess(u.owner, p, {"F0": brutto}, 2027, fondi)
                raise AssertionError(brutto)
            except ValueError as exc:
                assert "_" not in str(exc)                                                                    # la persona legge il nome del campo, non il codice


def bilancio_di_un_altro(utenti, v):
    """Il piano parte dal bilancio indicato per numero: deve essere dello stesso studio e dello stesso lavoro, altrimenti «non trovato»."""
    a, b, _c = utenti
    studio = sessione(a)
    ha, hb = lavoro(studio, a.impresa), lavoro(sessione(b), b.impresa)
    testo = pdf(["BILANCIO D'ESERCIZIO 2025", "Conto economico", f"Consulenze tecniche {euro(12_000 + v, 2)}", f"Canoni di locazione {euro(8_000, 2)}", f"Totale costi della produzione {euro(20_000 + v, 2)}"])
    r = client.post("/api/v2/fonte-c/documents", json={"doc_type": "BALANCE_SHEET", "filename": "bilancio.pdf", "content_base64": base64.b64encode(testo).decode()}, headers=ha)
    assert r.status_code == 201, r.text
    numero = r.json()["id"]
    corpo = {"fiscal_year": 2027, "historical_balance_ref": numero, "available_funding_lines": [{"fund_id": "F", "allowed_categories": ["CONSULTING", "OVERHEAD"], "coverage_pct": 0.5}]}
    assert client.post("/api/v2/allocation/optimize", json=corpo, headers=ha).status_code in (200, 400, 409)        # il proprietario lo usa (o gli si chiede di verificare le righe)
    altrui = client.post("/api/v2/allocation/optimize", json=corpo, headers=hb)
    assert altrui.status_code == 404 and "Consulenze" not in altrui.text
    stesso_studio = client.post("/api/v2/allocation/optimize", json=corpo, headers=lavoro(studio, "Altro cliente"))
    assert stesso_studio.status_code == 404


def dalle_pagine(utenti, v):
    """La stessa richiesta scritta da una persona: numeri all'italiana, dati mancanti, valori impossibili. Mai un errore interno, sempre una frase leggibile."""
    for u in utenti:
        h = lavoro(sessione(u), u.impresa)
        fondo = {"fund_id": "F", "allowed_categories": ["CONSULTING"], "coverage_pct": "0,5", "max_total_eur": "85.000"}
        ok = client.post("/api/v2/allocation/optimize", json={"fiscal_year": 2027, "historical_expenses": [{"item_id": "A", "category": "CONSULTING", "amount_eur": "200.000,00"}], "available_funding_lines": [fondo]}, headers=h)
        assert ok.status_code == 200 and ok.json()["covered_by_public_funds_eur"] == 85_000, ok.text
        spesa = {"item_id": "A", "category": "CONSULTING", "amount_eur": 100}
        for corpo, parola in (({"historical_expenses": [spesa, spesa], "available_funding_lines": [fondo]}, "stesso codice"), ({"historical_expenses": [spesa], "available_funding_lines": [{**fondo, "de_minimis": True}]}, "de minimis"),
                              ({"historical_expenses": [], "available_funding_lines": [fondo]}, "vuoto"), ({"historical_expenses": [{**spesa, "amount_eur": -1}], "available_funding_lines": [fondo]}, "maggiore"),
                              ({"historical_expenses": [spesa], "available_funding_lines": [{**fondo, "active_from_month": 9, "active_to_month": 3}]}, "primo mese"),
                              ({"historical_expenses": [{**spesa, "category": "CIBO"}], "available_funding_lines": [fondo]}, "")):
            r = client.post("/api/v2/allocation/optimize", json={"fiscal_year": 2027, **corpo}, headers=h)
            assert r.status_code in (400, 422) and parola in r.text, r.text
            assert "_eur" not in str([x.get("msg") if isinstance(x, dict) else x for x in (r.json()["detail"] if isinstance(r.json()["detail"], list) else [r.json()["detail"]])])
        r = client.post("/api/v2/allocation/optimize", content='{"fiscal_year":2027,"historical_expenses":[{"item_id":"A","category":"CONSULTING","amount_eur":1e999}]}', headers={**h, "Content-Type": "application/json"})
        assert r.status_code == 422
        assert client.post("/api/v2/allocation/reality", json={"allocation": {}, "fiscal_year": 2027}, headers=h).status_code == 422


@prove(6, (ogni_regola_rispettata, 30), (ottimo_vero, 16), (stesso_piano, 10), (tre_obiettivi, 8), (tetto_de_minimis, 12), (differenze_spiegate, 4), (quanto_vale_davvero, 12), (bilancio_di_un_altro, 4), (dalle_pagine, 4))
def test_blocco_06(prova):
    esegui(prova)
