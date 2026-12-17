"""Blocco 10 (prove 901-1.000): le stesse cifre in ogni pagina, parole giuste per ogni impresa, errori comprensibili, pagine vuote, studi con molti clienti, lavoro che si riprende."""
import io
import json
import random
import re
import shutil
import subprocess
import time
import warnings
from decimal import Decimal as D
from functools import lru_cache
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from openpyxl import load_workbook
from pypdf import PdfReader

from app.core import clients, export, numeri
from main import app
from tests.campagna.profili import esegui, prove
from tests.campagna.test_blocco_01_accesso_e_lavori import lavoro, sessione, titolare
from tests.campagna.test_blocco_03_profilo_e_stime import frasi_di
from tests.campagna.test_blocco_07_budget_e_candidatura import bando

client = TestClient(app)
FRONTEND = Path(__file__).resolve().parents[3] / "frontend"
API = "/api/v2"


def d(x):
    return D(str(round(x, 2)))


def it(x):
    return f"{x:,.2f}".replace(",", "_").replace(".", ",").replace("_", ".")


def con_bilanci(u, r, anni=(2024, 2025)):
    """Un lavoro con il profilo completo e due esercizi; restituisce le intestazioni e i costi scritti per ogni anno."""
    h = lavoro(sessione(u), u.impresa)
    assert client.put(f"{API}/profile", json={"fields": {**u.profilo(), "company_status": "COSTITUITA", "founded_year": min(u.fondata, 2020)}}, headers=h).status_code == 200
    costi = {}
    for anno in anni:
        b = {k: round(x * r.uniform(0.9, 1.1), 2) for k, x in u.bilancio().items() if k not in ("net_result_eur", "total_costs_eur")} | {"employees_avg": u.dipendenti}
        x = client.put(f"{API}/profile/financials/{anno}", json={"values": b}, headers=h)
        assert x.status_code == 200, x.text
        costi[anno] = b
    return h, costi


# --- cosa non deve mai leggere un cliente ---------------------------------------------------------------------------------
SIGLE = re.compile(r"\b(?:[A-Z]{3,}_[A-Z_]{2,}|None|null|undefined|NaN|nan|Traceback|[a-z]+(?:_[a-z]+)+)\b")                             # CAPITAL_ASSETS, revenue_eur, None…
INGLESE = re.compile(r"\b(?:should|must be|field required|input|expected|valid string|not found|invalid|missing|unexpected|failed|unauthorized|forbidden|internal server)\b", re.I)
NUMERO_USA = re.compile(r"\d,\d{3}\.\d|\d{4,}\.\d{2}\b|\d\.\d{1,2} ?(?:€|%)")
SINGOLARE = re.compile(r"(?<![\d.,])1 (?:persone|dipendenti|addetti|anni|mesi|giorni|bandi|voci|righe|documenti|clienti|budget approvati|esercizi|agevolazioni|regole|requisiti)\b")
DOPPI = re.compile(r"  +\S|\(\)|«»|€ €|%%|\.\.(?!\.)| ,| \.(?:\s|$)")
#: campi che portano codici o testi altrui: non sono frasi scritte per il cliente
TECNICI = {"key", "id", "code", "kind", "type", "status", "state_key", "expense_type", "category", "project_types", "source", "origin", "basis", "bando_id", "fund_id", "item_id", "url", "field", "value", "unit",
           "company_type", "company_status", "growth_origin", "departments_basis", "types", "reason_code", "fit", "needs_kind", "size", "engine", "state", "dataset", "name", "legal_name", "filename", "sha256", "keywords", "regex",
           "fields", "covers", "target", "quick", "ask", "unlock", "measure_id", "project_type", "verified_on", "on", "group", "level", "doc_type", "column", "icon", "param", "gets", "law", "by_category", "rule_key", "conditions_keys"}


def frasi_per_chi_usa(o, chiave=""):
    """Le frasi che arrivano a chi usa QUANTO, con il percorso; i campi tecnici (codici, indirizzi, chiavi) si saltano."""
    if isinstance(o, dict):
        return [x for k, v in o.items() if k not in TECNICI for x in frasi_per_chi_usa(v, f"{chiave}.{k}")]
    if isinstance(o, list):
        return [x for v in o for x in frasi_per_chi_usa(v, chiave)]
    return [(chiave, o)] if isinstance(o, str) and " " in o.strip() else []


def controlla_frasi(dove, o, tipo=None):
    for chiave, t in frasi_per_chi_usa(o):
        for nome, regola in (("sigla", SIGLE), ("inglese", INGLESE), ("numero all'americana", NUMERO_USA), ("singolare", SINGOLARE), ("punteggiatura", DOPPI)):
            m = regola.search(t)
            assert not m, f"{dove}{chiave}: {nome} «{m.group(0)}» in «{t[:200]}»"
        if tipo in ("DITTA", "PERSONE"):
            assert not re.search(r"\bbilanci[o]?\b", t, re.I), f"{dove}{chiave}: «bilancio» a chi non lo deposita: «{t[:200]}»"


PAGINE = ("", "/needs", "/project-ideas", "/measures", "/consistency", "/aids", "/staff", "/assets", "/quotes", "/facts", "/expenses", "/shareholders", "/forecast-template")


# ------------------------------------------------------------------------------------------------ scenari
def stesse_cifre_in_ogni_pagina(utenti, v):
    """Dal bilancio al registro, al centesimo: spese del profilo = base della stima = base del piano; piano = budget = controllo = Excel = PDF = impronta verificata dal revisore."""
    for u in utenti:
        r = u.caso(v)
        h, costi = con_bilanci(u, r)
        ultimo = costi[2025]
        voci = {"PERSONNEL": "personnel_eur", "CAPITAL_ASSETS": "capital_assets_eur", "CONSULTING": "consulting_eur", "OVERHEAD": "overhead_eur"}
        spese = client.get(f"{API}/profile/expenses", headers=h).json()
        assert spese["year"] == 2025 and all(d(spese["by_category"][c]) == d(ultimo[k]) for c, k in voci.items())
        stima = client.post(f"{API}/profile/forecast", json={"year": 2026, "growth": {}}, headers=h).json()
        abbinati = client.post(f"{API}/profile/match", json={"year": 2026, "growth": {}}, headers=h).json()
        righe = {c["category"]: c for c in stima["categories"]}
        assert all(d(righe[c]["baseline_eur"]) == d(ultimo[k]) for c, k in voci.items() if c in righe)
        assert [(c["category"], c["forecast_eur"]) for c in abbinati["forecast"]["categories"]] == [(c["category"], c["forecast_eur"]) for c in stima["categories"]]
        assert abs(sum(D(str(c["forecast_eur"])) for c in stima["categories"]) - d(stima["total_forecast_eur"])) <= D("0.02")
        if not any(c["forecast_eur"] > 0 for c in stima["categories"]):
            continue
        codice = bando(f"CAT-T{v}-{u.numero}", r.choice((30, 50, 65)))
        trovato = [x for x in client.post(f"{API}/profile/match", json={"year": 2026, "growth": {}}, headers=h).json()["matching"]["results"] if x["bando_id"] == codice]
        assert len(trovato) == 1
        controlla_frasi("scheda del bando", trovato[0], u.tipo)
        fondo = {"fund_id": codice, "name": "Bando di prova", "bando_id": codice, "allowed_categories": ["PERSONNEL", "CAPITAL_ASSETS", "CONSULTING"], "coverage_pct": r.choice((0.3, 0.5)), "max_total_eur": r.choice((None, 40_000.0)), "de_minimis": False}
        x = client.post(f"{API}/allocation/optimize", json={"fiscal_year": 2026, "use_profile_forecast": True, "growth_pct": {c["category"]: c["growth_applied"] for c in stima["categories"]}, "available_funding_lines": [fondo]}, headers=h)
        assert x.status_code == 200, x.text
        piano = x.json()
        assert abs(d(piano["total_gross_expense_eur"]) - d(stima["total_forecast_eur"])) <= D("0.02"), (piano["total_gross_expense_eur"], stima["total_forecast_eur"])
        assert d(piano["covered_by_public_funds_eur"]) + d(piano["net_cost_to_entity_eur"]) == d(piano["total_gross_expense_eur"])
        controlla_frasi("piano", piano, u.tipo)
        y = client.post(f"{API}/allocation/budgets", json={"allocation": piano, "fiscal_year": 2026, "funding_lines": [fondo]}, headers=h)
        if y.status_code != 200:
            assert y.status_code == 422 and piano["covered_by_public_funds_eur"] == 0, y.text
            continue
        controlla_frasi("budget dal piano", y.json(), u.tipo)
        for b in y.json()["budgets"]:
            assert d(b["contribution_planned_eur"]) == d(piano["covered_by_public_funds_eur"])
            pronte = [i for i in b["cost_items"] if i["category"] != "PERSONNEL" or (i.get("ral_eur") or 0) > 0]
            if not pronte:
                continue
            corpo = {"project_id": f"PRJ-{u.numero}", "grant_rules": client.get(f"{API}/bandi/{codice}", headers=h).json()["grant_rules"], "cost_items": pronte}
            z = client.post(f"{API}/budget/validate", json=corpo, headers=h)
            assert z.status_code == 200, z.text
            esito = z.json()
            controlla_frasi("controllo", esito, u.tipo)
            foglio = load_workbook(io.BytesIO(client.post(f"{API}/budget/export/xlsx", json=corpo, headers=h).content)).active
            celle = {c.value for riga in foglio.iter_rows() for c in riga}
            pdf = "\n".join(p.extract_text() for p in PdfReader(io.BytesIO(client.post(f"{API}/budget/export/pdf", json=corpo, headers=h).content)).pages)
            assert esito["total_approved_eur"] in celle and it(esito["total_approved_eur"]) in pdf
            assert client.post(f"{API}/registry/register", json={"project_id": corpo["project_id"], "merkle_root": esito["merkle_root"]}, headers=h).status_code == 201
            assert client.post(f"{API}/registry/verify/recompute", json=corpo).json()["is_valid_and_unaltered"]
        scheda = next(c for c in client.get(f"{API}/clients", headers=h).json() if c["id"] == int(h["X-Client-Id"]))
        assert scheda["last_year"] == 2025 and scheda["region"] == u.regione and scheda["legal_name"] == u.impresa


def parole_giuste_ovunque(utenti, v):
    """Ogni frase di ogni pagina: in italiano, senza sigle del programma, con i numeri all'italiana, il singolare quando serve, e mai «bilancio» a chi presenta la dichiarazione dei redditi."""
    for u in utenti:
        r = u.caso(v)
        h, _ = con_bilanci(u, r, ((2024, 2025), (2025,), (2023, 2025))[v % 3])
        for p in PAGINE:
            x = client.get(f"{API}/profile{p}", headers=h)
            assert x.status_code == 200, (p, x.text)
            controlla_frasi(f"profile{p}", x.json(), u.tipo)
        for p in ("needs", "project-ideas"):
            x = client.get(f"{API}/profile/{p}", params={"split": "MARKETING:1" if v % 2 else "PRODUZIONE:1,VENDITE:2"}, headers=h)
            assert x.status_code == 200, x.text
            controlla_frasi(f"profile/{p}?split", x.json(), u.tipo)
        for crescita in ({}, {"PERSONNEL": 0.05, "REVENUE": 0.12}, {"REVENUE": 0.4}):
            for p in ("forecast", "match"):
                x = client.post(f"{API}/profile/{p}", json={"year": 2026, "growth": crescita}, headers=h)
                assert x.status_code == 200, x.text
                dati = x.json()
                dati.get("matching", {}).pop("results", None)                                                         # i testi dei bandi li scrivono gli enti, si controllano a parte
                controlla_frasi(p, dati, u.tipo)


@lru_cache(maxsize=None)
def node(codice):
    out = subprocess.run(["node", "--input-type=module", "-e", codice], cwd=FRONTEND, capture_output=True, timeout=60)
    assert out.returncode == 0, out.stderr.decode(errors="replace")
    return json.loads(out.stdout.decode("utf-8"))


def scritture(r):
    """Cifre come le scrive una persona: giuste, quasi giuste e sbagliate."""
    n = r.choice((r.randint(0, 999), r.randint(1000, 9_999_999), round(r.uniform(0, 1e6), 2), round(r.uniform(0, 1), 3), r.randint(10**9, 10**12)))
    migliaia, piatto = f"{n:,}".replace(",", "_").replace(".", ",").replace("_", "."), str(n)
    base = r.choice((migliaia, piatto, piatto.replace(".", ","), f"{int(n):,}".replace(",", "."), f"{n:,}", f"{int(n)}.{r.randint(0, 9)}", f"{int(n)},"))
    return r.choice((base, f"€ {base}", f"{base} €", f"-{base}", f"({base})", f" {base} ", f"{base}-", f"EUR {base}", base.replace(".", "'"), base + "a", base + "." + base, "+" + base, base.replace(".", " "), "", "uno", "1e5", "NaN", "--5", "0x1F", "1.2.3", "1,2,3", "12.34,5", "٣"))


def cifre_lette_allo_stesso_modo(utenti, v):
    """«85.000» vale ottantacinquemila nella pagina come nel server: duemila scritture per prova lette da tutti e due, stesso esito. La cifra riscritta e riletta resta uguale; le celle dei CSV pure."""
    if shutil.which("node") is None:
        pytest.skip("serve Node.js")
    r = random.Random(sum(u.numero for u in utenti) * 31 + v)
    prove_ = ["85.000", "1.234,50", "85,5", "0.125", "1200.50", "1.234.567", "0.500", "01.234"] + [scritture(r) for _ in range(2_000)]
    out = node("import { leggiNumero, scriviNumero } from './src/lib/numero.js'; import { csvCell } from './src/lib/csv.js';"
               f"const t = {json.dumps(prove_)}; const f = (x) => Number.isNaN(x) ? 'NO' : x;"
               "console.log(JSON.stringify(t.map((s) => { const n = leggiNumero(s); return [f(n), n === null || Number.isNaN(n) ? null : f(leggiNumero(scriviNumero(n, 10))), csvCell(s)] })))")
    for s, (pagina, riletta, cella) in zip(prove_, out):
        try:
            server = numeri.leggi(s)
        except ValueError:
            server = "NO"
        assert pagina == server, f"«{s}»: pagina {pagina}, server {server}"
        assert riletta is None or abs(riletta - pagina) <= 1e-9 * max(1, abs(pagina)), (s, pagina, riletta)
        assert cella == '"' + str(export.csv_cell(s)).replace('"', '""') + '"', (s, cella)
    assert dict(zip(prove_[:8], (x[0] for x in out))) == {"85.000": 85000, "1.234,50": 1234.5, "85,5": 85.5, "0.125": 0.125, "1200.50": 1200.5, "1.234.567": 1234567, "0.500": 0.5, "01.234": 1.234}
    assert not [f for f in (FRONTEND / "src").rglob("*.jsx") for riga in f.read_text(encoding="utf-8").splitlines() if 'type="number"' in riga and re.search(r"_eur|€|%|importo", riga, re.I)]


def studio_con_molti_clienti(utenti, v):
    """Uno studio con 55 lavori: la lista arriva in fretta e completa, in ordine, ogni lavoro ha i suoi dati; con l'uso non rallenta più di quanto cresca."""
    u = utenti[0]
    r = u.caso(v)
    h = sessione(u)
    nomi = [f"Cliente {i:03d} {u.numero}" for i in range(55)]
    r.shuffle(nomi)
    id_di = {n: int(lavoro(h, n)["X-Client-Id"]) for n in nomi}
    scelti = r.sample(nomi, 12)
    for k, n in enumerate(scelti):
        w = {**h, "X-Client-Id": str(id_di[n])}
        assert client.put(f"{API}/profile", json={"fields": {"legal_name": f"Impresa {k}", "employees": k}}, headers=w).status_code == 200
        assert client.put(f"{API}/profile/financials/2025", json={"values": {"revenue_eur": 1000 * (k + 1)}}, headers=w).status_code == 200
        assert client.put(f"{API}/clients/current/state/allocation", json={"value": {"k": k}}, headers=w).status_code == 200
    t = time.perf_counter()
    lista = client.get(f"{API}/clients", headers=h).json()
    durata = time.perf_counter() - t
    assert [c["name"] for c in lista] == sorted(nomi) and {c["id"] for c in lista} == set(id_di.values())
    for k, n in enumerate(scelti):
        c = next(c for c in lista if c["name"] == n)
        assert c["legal_name"] == f"Impresa {k}" and c["last_year"] == 2025 and [s["key"] for s in c["saved"]] == ["allocation"]
        w = {**h, "X-Client-Id": str(id_di[n])}
        assert client.get(f"{API}/clients/current/state/allocation", headers=w).json()["value"] == {"k": k}
    vuoti = [c for c in lista if c["name"] not in scelti]
    assert all(c["legal_name"] is None and c["last_year"] is None and not c["saved"] for c in vuoti)
    assert durata < 3, f"55 lavori in {durata:.1f} s"
    doppio = client.post(f"{API}/clients", json={"name": nomi[0].upper()}, headers=h)
    assert doppio.status_code == 422 and "già" in doppio.json()["detail"]
    for altro in utenti[1:]:
        assert client.get(f"{API}/clients", headers=sessione(altro)).json() == []


def rotte(*metodi):
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        tutte = app.openapi()["paths"]
    return [(m.upper(), p, o) for p, voci in sorted(tutte.items()) for m, o in sorted(voci.items()) if m.upper() in metodi and not p.startswith((f"{API}/hq", f"{API}/cron"))]


def pagine_vuote(utenti, v):
    """Chi è appena entrato non ha niente: ogni pagina risponde, spiega cosa manca, e non mostra zeri inventati. Con e senza un lavoro aperto."""
    for k, u in enumerate(utenti):
        h = sessione(u)
        if k:
            h = lavoro(h, u.impresa)
        for _, p, o in rotte("GET")[(v * 3 + k) % 4::4]:
            valori = {x["name"]: {"bando_id": "CAT-NIENTE", "sha256": "0" * 64, "project_id": "PRJ-NIENTE", "key": "allocation", "kind": "ccnl", "code": "NIENTE", "q": "macchinari", "op": "deliver", "merkle_root": "ab" * 32}.get(x["name"], 999_999)
                      for x in o.get("parameters", []) if x.get("required") and x["in"] != "header"}
            x = client.get(re.sub(r"\{(\w+)\}", lambda m: str(valori[m.group(1)]), p), params={a: b for a, b in valori.items() if "{" + a + "}" not in p}, headers=h, follow_redirects=False)
            assert x.status_code < 500, (p, x.text)
            if x.status_code >= 400:
                controlla_frasi(f"GET {p}", x.json())
                assert x.json()["detail"], p
        if k:
            for p in PAGINE:
                controlla_frasi(f"vuoto{p}", client.get(f"{API}/profile{p}", headers=h).json())
            x = client.post(f"{API}/profile/match", json={"year": 2026}, headers=h)
            assert x.status_code in (200, 409, 422), x.text
            controlla_frasi("match", x.json() if x.status_code != 200 else {a: b for a, b in x.json().items() if a != "matching"})


OSTILI = (None, "", "testo", -1, 0, 1e308, 10**30, True, [], {}, [None], {"a": {"b": []}}, "x" * 5_000, "85.000", "\u0000", "prima\u0000dopo", "\ud83d", 10**19, "'; DROP TABLE users; --", "<script>alert(1)</script>", "2026-02-31", "🙂", "../../etc/passwd")


def richieste_sbagliate(utenti, v):
    """Ogni modulo riceve dati mancanti, di tipo sbagliato o ostili: mai un errore interno, sempre una frase in italiano che non ripete il valore ricevuto."""
    r = utenti[0].caso(v)
    h = lavoro(sessione(utenti[0]), utenti[0].impresa)
    admin = titolare()
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        schemi = app.openapi()["components"]["schemas"]
    saltate = ("/auth/me/sign-out-everywhere", "/auth/change-password", "/auth/me", "/bandi/catalog/read-more", "/bandi/research/", "/application/collect", "/sources/refresh", "/marketing/")                  # escono dall'accesso o vanno in rete
    for metodo, p, o in rotte("POST", "PUT", "PATCH")[v % 5::5]:
        if any(s in p for s in saltate):
            continue
        rif = o.get("requestBody", {}).get("content", {}).get("application/json", {}).get("schema", {}).get("$ref", "").split("/")[-1]
        campi = list(schemi.get(rif, {}).get("properties", {}))
        corpi = [{}, [], None, "testo", {"inventato": 1}] + [{c: r.choice(OSTILI) for c in campi} for _ in range(8)] + [{c: x} for c in campi[:6] for x in r.sample(OSTILI, 3)]
        indirizzo = re.sub(r"\{(\w+)\}", lambda m: r.choice(("1", "999999", "CAT-X", "%00", "a" * 300, "2026", "9" * 25)), p)
        for corpo in corpi:
            dati = json.dumps(corpo).replace("1e+308", r.choice(("1e308", "1e999", "NaN")))
            x = client.request(metodo, indirizzo, content=dati, headers={**(admin if "fonte-b" in p or "ingestion" in p or "campaigns" in p else h), "Content-Type": "application/json"})
            assert x.status_code < 500, (metodo, p, dati[:300], x.text[:300])
            if x.status_code >= 400 and "json" in x.headers.get("content-type", ""):
                controlla_frasi(f"{metodo} {p}", x.json())
                assert "/auth/" not in p or ("DROP TABLE" not in x.text and "xxxxxx" not in x.text), (p, x.text[:300])           # in un modulo d'accesso il valore potrebbe essere una password


@lru_cache(maxsize=None)
def sorgenti():
    return {f.relative_to(FRONTEND / "src").as_posix(): f.read_text(encoding="utf-8") for f in (FRONTEND / "src").rglob("*.js*")}


def pagine_scritte_bene(utenti, v):
    """I testi scritti nelle pagine rispettano le regole di QUANTO: niente promesse, niente icone da «intelligenza artificiale», un nome per ogni controllo, nessun importo formattato a mano."""
    S = sorgenti()
    assert len(S) > 60
    regole = (
        lambda n, t: re.findall(r"Sparkles|Wand2|\bBot\b|BrainCircuit|✨|🤖", t),
        lambda n, t: re.findall(r"(?i)(?<!nessun )(?<!non è un )(?:contributo garantito|finanziamento garantito|fondi garantiti|approvazione garantita|100% sicuro|senza alcun rischio)", t),
        lambda n, t: [x for x in re.findall(r"<button[^>]*>\s*<[A-Z]\w+[^>]*/>\s*</button>", t) if "aria-label" not in x and "title=" not in x],                # solo icona: serve un nome
        lambda n, t: [x for x in re.findall(r"<img[^>]*>", t) if "alt=" not in x],
        lambda n, t: [x for x in re.findall(r"<a [^>]*target=\"_blank\"[^>]*>", t) if "rel=" not in x],
        lambda n, t: re.findall(r"dangerouslySetInnerHTML|\beval\(", t),
        lambda n, t: re.findall(r"\blocalhost:\d+|console\.log\(|\bTODO\b|\bFIXME\b|lorem ipsum", t) if n != "data/tutorials.js" else [],
        lambda n, t: re.findall(r"\.toFixed\(\d\)\}? ?€|toLocaleString\('en|€\{", t),
    )
    trovati = {n: x for n, t in S.items() if (x := regole[v](n, t))}
    assert not trovati, trovati
    assert len(utenti) == 3


def lavoro_che_si_riprende(utenti, v):
    """Scelte e risultati salvati tornano identici quando si riapre il lavoro, non passano a un altro cliente, e l'esportazione dei propri dati li contiene. Una chiave inventata o un dato enorme si rifiuta."""
    for u in utenti:
        r = u.caso(v)
        h = sessione(u)
        a, b = lavoro(h, "Primo " + u.impresa), lavoro(h, "Secondo " + u.impresa)
        salvati = {}
        for chiave in sorted(clients.STATE_KEYS):
            for w in r.sample((a, b), r.choice((1, 2))):
                valore = r.choice(({"anno": 2026, "scelti": [f"B{i}" for i in range(r.randint(0, 40))], "nota": "Perché «così» € ù \n\t\"x\""}, [], {"n": r.random(), "x": None}, "testo", {"dmOverride": "85.000,50"}, {"profondo": {"a": [{"b": [1, 2, {"c": "🙂"}]}]}}))
                assert client.put(f"{API}/clients/current/state/{chiave}", json={"value": valore}, headers=w).status_code == 200, chiave
                salvati[(w["X-Client-Id"], chiave)] = valore
        for w in (a, b):
            for chiave in clients.STATE_KEYS:
                assert client.get(f"{API}/clients/current/state/{chiave}", headers=w).json()["value"] == salvati.get((w["X-Client-Id"], chiave))
        assert client.get(f"{API}/clients/current/state/allocation", headers=h).status_code == 400                         # senza un lavoro aperto
        assert client.put(f"{API}/clients/current/state/inventata", json={"value": 1}, headers=a).status_code == 422
        grande = client.put(f"{API}/clients/current/state/allocation", json={"value": "x" * (clients.MAX_STATE_BYTES + 1)}, headers=a)
        assert grande.status_code in (413, 422) and "grand" in grande.text
        assert client.get(f"{API}/clients/current/state/allocation", headers=a).json()["value"] == salvati.get((a["X-Client-Id"], "allocation"))
        x = client.get(f"{API}/auth/me/export", headers=h)
        assert x.status_code == 200 and "Primo " + u.impresa in x.text and "password_hash" not in x.text


@prove(10, (stesse_cifre_in_ogni_pagina, 16), (parole_giuste_ovunque, 18), (cifre_lette_allo_stesso_modo, 10), (studio_con_molti_clienti, 6), (pagine_vuote, 12), (richieste_sbagliate, 20),
       (pagine_scritte_bene, 8), (lavoro_che_si_riprende, 10))
def test_blocco_10(prova):
    esegui(prova)
