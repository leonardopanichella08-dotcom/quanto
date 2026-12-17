"""Blocco 9 (prove 801-900): albero di Merkle e registro firmato, verifica di un revisore, notifiche, conto dei token, Quartier Generale."""
import csv
import hashlib
import hmac
import io
import json
import os
import re
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

import httpx
import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from fastapi.testclient import TestClient

from app.core import auditor_engine, datacenter, hq_assistant, tokens, users, webhooks
from app.core.db import connect
from app.core.merkle_tree import MerkleTreeEngine as M
from app.core.registry import Registry
from main import app
from tests.campagna.profili import PASSWORD, esegui, prove
from tests.campagna.test_blocco_01_accesso_e_lavori import lavoro, sessione, titolare
from tests.campagna.test_blocco_05_sessanta_criteri import budget_a_caso, regole_a_caso
from tests.conftest import tamper_sql

client = TestClient(app)
REG = "/api/v2/registry"


def sha(b):
    return hashlib.sha256(b).digest()


def radice(righe):
    """La radice rifatta da capo, sui byte: foglie con 0x00, nodi con 0x01 e figli in ordine, il nodo spaiato sale così com'è."""
    livello = [sha(b"\x00" + bytes.fromhex(h)) for h in righe]
    while len(livello) > 1:
        livello = [sha(b"\x01" + min(livello[i:i + 2]) + max(livello[i:i + 2])) if i + 1 < len(livello) else livello[i] for i in range(0, len(livello), 2)]
    return livello[0].hex()


def valida(h, r, progetto, n=5):
    corpo = {"project_id": progetto, "grant_rules": regole_a_caso(r).model_dump(mode="json"), "cost_items": [x.model_dump(mode="json") for x in budget_a_caso(r, n)]}
    x = client.post("/api/v2/budget/validate", json=corpo, headers=h)
    assert x.status_code == 200, x.text
    return corpo, x.json()


def registra(h, progetto, root):
    return client.post(f"{REG}/register", json={"project_id": progetto, "merkle_root": root}, headers=h)


def utente_db(u):
    """L'utente come lo vede il conto dei token."""
    sessione(u)
    with connect() as conn:
        return dict(conn.execute("SELECT * FROM users WHERE email=?", (u.email,)).fetchone())


# ------------------------------------------------------------------------------------------------ scenari
def albero_di_merkle(utenti, v):
    """Radice uguale a un calcolo indipendente; ogni riga ha la sua prova; una riga, una prova o una radice cambiate si scoprono; ripetere l'ultima riga cambia la radice."""
    for u in utenti:
        r = u.caso(v)
        n = r.choice((1, 2, 3, 4, 5, 7, 8, 9, 16, 17, 33, 60)) if v else 1
        righe = [hashlib.sha256(f"{u.numero}-{i}-{r.random()}".encode()).hexdigest() for i in range(n)]
        root = M.compute_merkle_root(righe)
        assert root == radice(righe) == M.build_levels(righe)[-1][0]
        for h in righe:
            prova = M.generate_merkle_proof(righe, h)
            assert M.verify_merkle_proof(h, prova, root) and M.verify_merkle_proof(h, prova, "0x" + root.upper())
            altra = hashlib.sha256(h.encode()).hexdigest()
            assert not M.verify_merkle_proof(altra, prova, root) and M.generate_merkle_proof(righe, altra) == []
            if prova:
                assert not M.verify_merkle_proof(h, [{**prova[0], "hash": altra}] + prova[1:], root) and not M.verify_merkle_proof(h, prova[:-1], root)
        assert M.compute_merkle_root(righe + [righe[-1]]) != root
        i = r.randrange(n)
        assert M.compute_merkle_root(righe[:i] + [hashlib.sha256(b"x").hexdigest()] + righe[i + 1:]) != root
        testi = [f"Voce {i}: {r.randint(1, 9999)} €" for i in range(min(n, 12))]
        lab = client.post(f"{REG}/merkle-lab", json={"rows": testi, "prove_index": 0}).json()
        assert lab["root"] == radice([hashlib.sha256(t.encode()).hexdigest() for t in testi]) and lab["proof"]["reaches_root"] and lab["proof"]["verified"]


def stesso_codice_tre_studi(utenti, v):
    """Il codice «PRJ-2026-001» lo usano tutti: ogni studio registra il suo budget, nessuno blocca l'altro e nessuno vede l'impronta altrui. Nello stesso lavoro non si sovrascrive."""
    codice = f"PRJ-2026-{v:03d}"
    reg = []
    for u in utenti:
        h = lavoro(sessione(u), u.impresa)
        _, esito = valida(h, u.caso(v), codice, 3)
        x = registra(h, codice, esito["merkle_root"])
        assert x.status_code == 201, x.text
        a = x.json()
        Ed25519PublicKey.from_public_bytes(bytes.fromhex(a["public_key"])).verify(bytes.fromhex(a["signature"]), bytes.fromhex(a["entry_hash"]))          # la firma si controlla senza QUANTO
        reg.append((h, a))
        uguale, diversa = registra(h, codice, esito["merkle_root"]), registra(h, codice, "ab" * 32)
        assert uguale.status_code == diversa.status_code == 409
        assert uguale.json()["detail"]["same_root"] is True and diversa.json()["detail"]["same_root"] is False and diversa.json()["detail"]["existing_merkle_root"] == a["merkle_root"]
        assert registra({**h, **{"X-Client-Id": lavoro(h, "Altro cliente")["X-Client-Id"]}}, codice, "cd" * 31 + f"{v:02x}").status_code == 201             # un altro cliente dello stesso studio
    assert len({a["project_key"] for _, a in reg}) == 3 and all(a["seq"] == reg[0][1]["seq"] + 2 * i for i, (_, a) in enumerate(reg))
    for h, a in reg:
        for chi in ({}, h):                                                                                       # il revisore senza account e lo studio vedono lo stesso esito
            x = client.get(f"{REG}/verify/{codice}", params={"merkle_root": a["merkle_root"]}, headers=chi).json()
            assert x["is_valid_and_unaltered"] and x["seq"] == a["seq"] and x["note"] is None
        assert client.get(f"{REG}/attestation/{codice}", headers=h).json()["seq"] == a["seq"]
        assert client.get(f"{REG}/attestation/{codice}", params={"merkle_root": a["merkle_root"]}).json()["signature"] == a["signature"]
    nessuno = client.get(f"{REG}/verify/{codice}", params={"merkle_root": "ef" * 32}).json()
    assert nessuno["registration_found"] and not nessuno["is_valid_and_unaltered"] and nessuno["registered_merkle_root"] == "" and "più studi" in nessuno["note"]
    assert client.get(f"{REG}/attestation/{codice}").status_code == 409 and client.get(f"{REG}/attestation/MAI-{v}").status_code == 404
    a = reg[0][1]
    assert client.post(f"{REG}/verify/attestation", json=a).json()["valid"] is True
    for cambio in ({"merkle_root": "0x" + "12" * 32}, {"seq": a["seq"] + 1}, {"registered_at": "2020-01-01T00:00:00Z"}, {"signature": "00" * 64}, {"public_key": None}, {"signature": 5}, {"entry_hash": None}, {"prev_hash": []}):
        assert client.post(f"{REG}/verify/attestation", json={**a, **cambio}).json()["valid"] is False, cambio


def ricalcolo_del_revisore(utenti, v):
    """Dagli stessi dati esce la stessa impronta; un centesimo in più, una riga tolta o scambiata la cambiano. Se il motore è cambiato nel frattempo si dice, invece di accusare."""
    for u in utenti:
        r = u.caso(v)
        h = lavoro(sessione(u), u.impresa)
        codice = f"PRJ-R-{u.numero}"
        corpo, esito = valida(h, r, codice, r.randint(2, 7))
        assert esito["engine_version"] == auditor_engine.engine_version() and len(esito["engine_version"]) == 12
        assert registra(h, codice, esito["merkle_root"]).status_code == 201
        rifai = lambda c: client.post(f"{REG}/verify/recompute", json=c).json()                                   # noqa: E731
        x = rifai(corpo)
        assert x["is_valid_and_unaltered"] and x["recomputed_from_data"] and x["provided_merkle_root"] == esito["merkle_root"] and x["note"] is None
        voci = corpo["cost_items"]
        k = r.randrange(len(voci))
        campo = "ral_eur" if voci[k].get("ral_eur") else "amount_eur"
        ritoccata = [dict(i) for i in voci]
        ritoccata[k][campo] = round(ritoccata[k][campo] + 1, 2)
        scambiate = [voci[1:] + voci[:1]] if len(voci) > 2 else []                                               # due sole righe scambiate danno la stessa impronta: i figli si ordinano, i dati sono gli stessi
        for falso in (ritoccata, voci[:-1], *scambiate, [{**i, "source_c_ref": "ALTRO"} if j == k else i for j, i in enumerate(voci)]):
            y = rifai({**corpo, "cost_items": falso})
            assert y["registration_found"] and not y["is_valid_and_unaltered"] and y["note"] is None and y["registered_merkle_root"] == esito["merkle_root"]
        with patch.object(auditor_engine, "engine_version", lambda: "motorenuovo0"):
            assert rifai(corpo)["note"] is None                                                                  # l'impronta torna lo stesso: niente da spiegare
            y = rifai({**corpo, "cost_items": ritoccata})
            assert not y["is_valid_and_unaltered"] and "aggiornato" in y["note"] and "Non vuol dire" in y["note"]
        assert client.post(f"{REG}/verify/recompute", json={**corpo, "cost_items": []}).status_code == 400


def registro_manomesso(utenti, v):
    """Chi entra nel database e cambia una riga già scritta viene scoperto, qualunque colonna tocchi; e il database stesso rifiuta modifiche e cancellazioni."""
    h = lavoro(sessione(utenti[0]), utenti[0].impresa)
    for k in range(3):
        assert registra(h, f"PRJ-M-{v}-{k}", hashlib.sha256(f"{v}-{k}".encode()).hexdigest()).status_code == 201
    stato = client.get(f"{REG}/status").json()
    assert stato["intact"] and stato["entries"] == len(Registry.entries()) and stato["reason"] is None
    with connect() as conn:
        riga = dict(conn.execute("SELECT * FROM anchors ORDER BY seq DESC OFFSET 1 LIMIT 1").fetchone())
    falso = {"merkle_root": "99" * 32, "registered_at": "2020-01-01T00:00:00Z", "project_key": "88" * 32, "prev_hash": "77" * 32, "signature": "66" * 64, "public_key": "55" * 32, "project_ref": "44" * 32, "studio_ref": "33" * 32,
             "key_id": "finta", "entry_hash": "22" * 32}
    for colonna, valore in falso.items():
        tamper_sql(f"UPDATE anchors SET {colonna}=%s WHERE seq=%s", (valore, riga["seq"]))
        rotta = client.get(f"{REG}/status").json()
        assert not rotta["intact"] and rotta["broken_at_seq"] in (riga["seq"], riga["seq"] + 1) and rotta["reason"], colonna
        assert not client.get(f"{REG}/verify/PRJ-M-{v}-2", params={"merkle_root": hashlib.sha256(f"{v}-2".encode()).hexdigest()}).json()["is_valid_and_unaltered"]
        tamper_sql(f"UPDATE anchors SET {colonna}=%s WHERE seq=%s", (riga[colonna], riga["seq"]))
    for comando in ("UPDATE anchors SET merkle_root='x' WHERE seq=1", "DELETE FROM anchors WHERE seq=1", "TRUNCATE anchors"):
        with pytest.raises(Exception, match="append-only"):
            with connect() as conn:
                conn.execute(comando)
    tamper_sql("DELETE FROM anchors WHERE seq=%s", (riga["seq"],))
    assert "mancante" in client.get(f"{REG}/status").json()["reason"]
    colonne = list(riga)
    tamper_sql(f"INSERT INTO anchors ({','.join(colonne)}) VALUES ({','.join(['%s'] * len(colonne))})", tuple(riga[c] for c in colonne))
    assert client.get(f"{REG}/status").json()["intact"]
    t = titolare()
    assert client.delete("/api/v2/hq/db/table/anchors", params={"confirm": "anchors"}, headers=t).status_code == 403


def conto_dei_token(utenti, v):
    """Un conto tenuto a mano accanto a quello di QUANTO: mai sotto −2, prima i token del mese, la stessa consegna non si paga due volte, ogni token reso torna da dove era uscito."""
    with patch.dict(os.environ, {"QUANTO_TOKENS_CHARGE": "1"}):
        for u in utenti:
            r, x = u.caso(v), utente_db(u)
            mese, extra, pagato = 15.0, 10.0, {}
            for passo in range(30):
                cosa = r.choice(("consegna", "consegna", "regalo", "errore", "studio"))
                if cosa == "regalo":
                    q = float(r.randint(1, 5))
                    tokens.grant(x["id"], q, "prova", "test")
                    extra += q
                    continue
                if cosa == "studio":
                    costo, chiave = float(r.choice((1, 3))), f"study:{x['id']}:B{passo}"
                    spendi = lambda: tokens.spend(x, "study_new", costo, ref=f"B{passo}", dedupe=chiave)          # noqa: E731
                else:
                    voci = r.choice((1, 25, 26, 60, 61, 400))
                    progetto = f"P{r.randint(1, 3)}" if cosa == "consegna" else f"E{passo}"
                    pieno = 1.0 if voci <= 25 else 1.5 if voci <= 60 else 2.0
                    costo = max(0.0, pieno - pagato.get(progetto, 0.0))
                    spendi = lambda: tokens.charge_delivery(x, tokens.delivery_key(1, progetto, "B"), voci)      # noqa: E731
                if mese + extra + 2 < costo - 1e-9:
                    with pytest.raises(tokens.NotEnoughTokens):
                        spendi()
                    continue
                fatto = spendi()
                assert round(fatto["charged"], 1) == round(costo, 1)
                da_mese = min(max(mese, 0), costo)
                da_extra = min(max(extra, 0), costo - da_mese)
                da_mese = costo - da_extra
                if cosa == "errore":
                    tokens.undo_delivery(x, fatto)
                    assert tokens.delivery_status(x, tokens.delivery_key(1, progetto, "B"), voci)["cost"] == pieno     # riprovare si paga, una volta sola
                elif cosa == "studio" and passo % 2:
                    tokens.refund(x, "study_new", costo, ref=f"B{passo}", note="Studio senza risultato", release=chiave)
                    ancora = tokens.spend(x, "study_new", costo, ref=f"B{passo}", dedupe=chiave)
                    assert ancora["charged"] == costo and tokens.spend(x, "study_new", costo, ref=f"B{passo}", dedupe=chiave)["charged"] == 0
                    mese, extra = mese - da_mese, extra - da_extra
                else:
                    mese, extra = mese - da_mese, extra - da_extra
                    if cosa == "consegna":
                        pagato[progetto] = pagato.get(progetto, 0.0) + costo
                c = tokens.overview(x)
                assert (c["included"], c["extra"]) == (round(mese, 1), round(extra, 1)), (passo, cosa, c["included"], c["extra"], mese, extra)
                assert c["balance"] >= -2 and c["balance"] == tokens.balance(x["id"])
    assert tokens.overview(x)["charging"] is False and tokens.spend(x, "study_new", 3)["charged"] == 0             # spento l'interruttore, tutto è gratuito


def token_nel_tempo(utenti, v):
    """Ogni mese 15 token, con un tetto di 30 a quelli non usati; chi è iscritto da oltre tre anni continua a riceverli. Il premio per un budget pubblicato si dà una volta per cliente e bando."""
    for u in utenti:
        x = utente_db(u)
        mesi = (1, 2, 5, 36, 40, 60)[v % 6]
        oggi = datetime.now(timezone.utc).replace(day=1)
        y, m = divmod(oggi.year * 12 + oggi.month - 1 - (mesi - 1), 12)
        with connect() as conn:
            conn.execute("UPDATE users SET created_at=? WHERE id=?", (f"{y:04d}-{m + 1:02d}-01T00:00:00Z", x["id"]))
            conn.execute("DELETE FROM token_ledger WHERE user_id=?", (x["id"],))
        o = tokens.overview(x)
        assert o["included"] == min(30, 15 * mesi) and o["extra"] == 10
        with connect() as conn:
            assert conn.execute("SELECT 1 FROM token_ledger WHERE user_id=? AND op='monthly' AND ref=?", (x["id"], oggi.strftime("%Y-%m"))).fetchone()
        assert date_ok(o["next_grant"]) and o["plan"]["monthly_eur"] == 209 and o["payments_active"] is False
        premi = [tokens.reward_publish(x, 1 + k // 2, f"B{k % 2}", k)["granted"] for k in range(8)] + [tokens.reward_publish(x, 1, "B0", 99)["granted"]]
        assert premi == [0.5] * 8 + [0] and tokens.reward_publish(x, None, "B9", 1)["granted"] == 0
        assert [tokens.reward_publish(x, 50 + k, "B", k)["granted"] for k in range(4)] == [0.5, 0.5, 0, 0]            # al massimo dieci al mese
        assert tokens.overview(x)["extra"] == 15


def date_ok(testo):
    d = datetime.fromisoformat(testo)
    return d.day == 1 and d > datetime.now() and d - datetime.now() < timedelta(days=32)


def costo_dell_allocazione(utenti, v):
    """Il piano costa da 2 a 4,8 token secondo le righe e i bandi: si rifà il conto a mano e i due estremi non si superano mai."""
    for u in utenti:
        r = u.caso(v)
        righe = r.choice((0, 4, 5, 23, 70, 71, 5_000))
        bandi = [{"bando_id": f"B{i}", "units": r.randint(0, 60)} for i in range(r.randint(0, 25))]
        c = tokens.allocation_cost(righe, bandi)
        a = min(1.4, (righe // 5) / 10)
        b = round(min(1.4, sum(0.1 + min(0.15, x["units"] / 100) for x in bandi)) + 1e-9, 1)
        assert c["cost"] == pytest.approx(2 + a + b, abs=0.051) and 2 <= c["cost"] <= 4.8 and (c["min"], c["max"]) == (2, 4.8)
        assert c["balance_tokens"] == pytest.approx(a) and len(c["bandi"]) == len(bandi)
        for voci, atteso in ((None, 1), (0, 1), (1, 1), (25, 1), (26, 1.5), (60, 1.5), (61, 2), (10_000, 2)):
            assert tokens.delivery_cost(voci) == atteso
        for q in (0, -5, 100_001, float("nan")):
            with pytest.raises((ValueError, KeyError)):
                tokens.grant(-u.numero, q, "x", "y")
    h = sessione(utenti[0])
    q = client.get("/api/v2/tokens/quote", params={"op": "deliver", "project_id": "P"}, headers=h).json()
    assert q["cost"] == 0 and q["total"] == 1 and "gratuito" in q["reason"] and "1,0" in q["reason"]
    assert client.get("/api/v2/tokens").status_code == 401 and client.get("/api/v2/tokens/quote", params={"op": "boh"}, headers=h).status_code == 422
    assert client.post("/api/v2/tokens/topup-request", json={"pack": "S", "quantity": 3}, headers=h).json()["requested"]["price_eur"] == 447
    assert client.post("/api/v2/tokens/topup-request", json={"pack": "Z"}, headers=h).status_code == 422


def notifiche_firmate(utenti, v):
    """La notifica porta una firma che chi riceve sa rifare, nessun nome e nessuna e-mail. Senza segreto non parte; un indirizzo sbagliato non ferma gli altri."""
    u = utenti[0]
    h = lavoro(sessione(u), u.impresa)
    inviate = []

    def finto(url, content, timeout, headers):
        if "rotto" in url:
            raise (httpx.InvalidURL("x") if v % 2 else httpx.ConnectError("x"))
        inviate.append((url, content, headers))

    ambiente = {"QUANTO_WEBHOOK_URLS": "https://rotto.example, https://buono.example/hook", "QUANTO_WEBHOOK_SECRET": "segreto-di-prova"}
    with patch.dict(os.environ, ambiente), patch.object(webhooks.httpx, "post", finto):
        assert registra(h, f"PRJ-W-{v}", hashlib.sha256(f"w{v}".encode()).hexdigest()).status_code == 201
        valida(h, u.caso(v), f"PRJ-W-{v}-b", 2)
    assert [x[0] for x in inviate] and all(x[0] == "https://buono.example/hook" for x in inviate)
    for _, corpo, testate in inviate:
        assert testate["X-Quanto-Signature"] == "sha256=" + hmac.new(b"segreto-di-prova", corpo.encode(), hashlib.sha256).hexdigest()
        assert u.email not in corpo and u.nome not in corpo and u.piva not in corpo and json.loads(corpo)["event"] == testate["X-Quanto-Event"]
        assert json.loads(corpo)["event_id"] == testate["X-Quanto-Event-Id"]
    assert len({json.loads(c)["event_id"] for _, c, _ in inviate}) == len(inviate)                   # ogni evento ha il suo numero: chi lo riceve due volte può scartare il doppione
    prima = len(inviate)
    with patch.dict(os.environ, {**ambiente, "QUANTO_WEBHOOK_SECRET": ""}), patch.object(webhooks.httpx, "post", finto):
        webhooks.emit("prova", {})
    assert len(inviate) == prima


ROTTE_HQ = [(m.upper(), p) for p, voci in sorted(app.openapi()["paths"].items()) for m in sorted(voci) if p.startswith(("/api/v2/hq", "/api/v2/cron"))]


def quartier_generale_chiuso(utenti, v):
    """Ogni porta del Quartier Generale resta chiusa a chi non è il titolare: senza accesso, con un account normale e anche con il livello di manager."""
    assert len(ROTTE_HQ) >= 40
    a, b, _ = utenti
    h = sessione(a)
    users.create_user(f"m{v}.{b.email}", b.nome, PASSWORD, "MANAGER", actor="test")
    manager = {"Authorization": f"Bearer {users.issue_token(users.authenticate(f'm{v}.{b.email}', PASSWORD))['access_token']}"}
    for metodo, rotta in ROTTE_HQ[v::8]:
        indirizzo = re.sub(r"\{[^}]+\}", "1", rotta)
        for chi, attesi in (({}, (401,)), (h, (401, 403)), (manager, (401, 403)), ({"Authorization": "Bearer sbagliato"}, (401,)), ({**h, "X-HQ-Token": "x"}, (401, 403))):
            x = client.request(metodo, indirizzo, headers=chi, json={} if metodo in ("POST", "PUT", "PATCH") else None)
            assert x.status_code in attesi, (metodo, indirizzo, x.status_code)
    assert client.get("/api/v2/hq/overview", headers=titolare()).status_code == 200


DOMANDE = (("Quanti utenti ci sono?", "users"), ("Quante visite al sito negli ultimi 30 giorni?", "site_events"), ("Quanti requisiti hanno i bandi?", "requirements"), ("documenti lavorati per tipo", "documents"),
           ("Quali richieste di accesso sono arrivate oggi?", "access_requests"), ("quante regole dei bandi", "rules"), ("mostra i clienti", "clients"), ("budget controllati questa settimana", "runs"),
           ("un requisito", "requirements"), ("iscritti alla newsletter", "newsletter_subscribers"), ("operazioni per giorno", "events"), ("movimenti dei token", "token_ledger"))


def domande_ai_dati(utenti, v):
    """Il chatbot capisce di cosa si parla, conta giusto e scrive i numeri all'italiana. Chi prova a leggere password o a infilare comandi viene respinto; un nome che è una formula resta testo."""
    domanda, insieme = DOMANDE[v % len(DOMANDE)]
    assert hq_assistant.keyword_plan(domanda)["dataset"] == insieme
    t = titolare()
    cattivo = sessione(utenti[0])
    client.post("/api/v2/clients", json={"name": f'=HYPERLINK("http://male.example/{v}";"apri")'}, headers=cattivo)
    x = client.post("/api/v2/hq/ask", json={"question": domanda}, headers=t).json()
    assert x["result"]["dataset"] == insieme, x
    if x["result"]["columns"] == ["gruppo", "valore"] and not x["plan"].get("filters") and not x["result"]["truncated"]:
        with connect() as conn:
            n = conn.execute(f'SELECT COUNT(*) n FROM "{insieme}"').fetchone()["n"]
        assert abs(sum(r["valore"] for r in x["result"]["rows"]) - n) <= 1                                         # la domanda stessa aggiunge una riga alla cronologia
    chiedi = lambda **q: client.post("/api/v2/hq/datacenter/query", json=q, headers=t)                            # noqa: E731
    for q in ({"dataset": "users", "columns": ["password_hash"]}, {"dataset": "pg_user"}, {"dataset": 'users"; DROP TABLE users; --'}, {"dataset": "users", "group_by": "email; DELETE FROM users"},
              {"dataset": "users", "filters": [{"column": "id", "op": "= 1 OR 1=1 --", "value": 1}]}, {"dataset": "users", "filters": [{"column": "id", "op": "=", "value": "parola"}]},
              {"dataset": "users", "filters": [{"column": "created_at", "op": "since_days", "value": "dieci"}]}, {"dataset": "users", "measure": "sum", "measure_column": "email"}):
        y = chiedi(**q)
        assert y.status_code == 422 and not re.search(r"invalid input|syntax error|LINE 1|literal", y.text), y.text
    assert not any(re.search(r"password|token|hash|secret", c["name"]) for d in datacenter.catalog() for c in d["columns"])
    for indirizzo, dati in (("/api/v2/hq/datacenter/query.csv", {"dataset": "clients", "limit": 500}), ("/api/v2/hq/db/table/events/export.csv", None)):
        z = client.post(indirizzo, json=dati, headers=t) if dati else client.get(indirizzo, headers=t)
        celle = [c for riga in csv.reader(io.StringIO(z.content.decode("utf-8-sig")), delimiter=";" if dati else ",") for c in riga]
        assert z.status_code == 200 and celle and not [c for c in celle if c[:1] in "=+@" and c]
    giorni = chiedi(dataset="events", group_by="ts", bucket="day", measure="count", limit=1).json()
    assert giorni["rows"][0]["gruppo"] == datetime.now(timezone.utc).date().isoformat() and giorni["truncated"]      # con un solo giorno si vede l'ultimo, non il primo


@prove(9, (albero_di_merkle, 14), (stesso_codice_tre_studi, 14), (ricalcolo_del_revisore, 12), (registro_manomesso, 8), (conto_dei_token, 12), (token_nel_tempo, 6), (costo_dell_allocazione, 8),
       (notifiche_firmate, 6), (quartier_generale_chiuso, 8), (domande_ai_dati, 12))
def test_blocco_09(prova):
    esegui(prova)
