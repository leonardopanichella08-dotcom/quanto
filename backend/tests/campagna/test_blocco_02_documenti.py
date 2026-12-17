"""Blocco 2 (prove 101-200): lettura dei documenti dell'impresa (Fonte C). Ogni cifra letta si confronta con quella scritta nel documento."""
import base64
import json
import re
import zipfile
from datetime import date, timedelta
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient

from app.core import company_facts, company_profile as cp, numeri
from app.core.db import connect
from app.core.fonte_c import fatture_xml, parsers, service as fonte_c, sheets
from main import app
from tests.campagna.carte import archivio, euro, fattura, pdf
from tests.campagna.profili import esegui, prove
from tests.campagna.test_blocco_01_accesso_e_lavori import lavoro, sessione

client = TestClient(app)


def letti(doc, chiave):
    return [f for f in doc["fields"] if f["field_key"] == chiave]


def valore(doc, chiave):
    f = letti(doc, chiave)
    return f[0]["value"] if f else None


def carica(owner, dati, nome="documento.pdf", tipo="OTHER"):
    return fonte_c.upload(tipo, nome, dati, owner)


# ------------------------------------------------------------------------------------------------ scenari
def bilancio_in_perdita_o_in_utile(utenti, v):
    """Il segno del risultato in tutte le forme che si trovano nei bilanci veri, in centesimi e in unità di euro, con la colonna dell'anno prima."""
    for k, u in enumerate(utenti):
        r = u.caso(v)
        n, prima = r.randint(1_000, 900_000), r.randint(1_000, 900_000)
        dec = 2 if (v + k) % 2 else 0
        cifra, altra = euro(n, dec), euro(prima, dec)
        forme = [(f"UTILE (PERDITA) DELL'ESERCIZIO {cifra} {altra}", n), (f"UTILE (PERDITA) DELL'ESERCIZIO ({cifra}) {altra}", -n), (f"21) Utile (perdita) dell'esercizio -{cifra} {altra}", -n),
                 (f"Perdita dell'esercizio {cifra}", -n), (f"Utile dell'esercizio {cifra}", n), (f"Utile (perdita) dell'esercizio {cifra} ({altra})", n), (f"Utile o perdita dell'esercizio ({cifra}) ({altra})", -n)]
        riga, atteso = forme[(v + k) % len(forme)]
        doc = carica(u.owner, pdf(["BILANCIO D'ESERCIZIO 2025", "A) VALORE DELLA PRODUZIONE", f"1) Ricavi delle vendite e delle prestazioni {euro(u.ricavi, dec)} {altra}", "B) COSTI DELLA PRODUZIONE",
                                   f"B.9 Salari e stipendi {euro(1000, dec)}", "C) PROVENTI E ONERI FINANZIARI", riga]), tipo="BALANCE_SHEET")
        assert Decimal(valore(doc, "net_result_eur")) == atteso, (riga, valore(doc, "net_result_eur"))
        assert Decimal(valore(doc, "revenue_eur")) == Decimal(str(round(u.ricavi, dec))).quantize(Decimal("0.01"))
        fonte_c.delete(doc["id"], u.owner)


def costi_senza_doppioni(utenti, v):
    """Voci riassuntive e dettaglio nello stesso bilancio: la somma letta è quella dei dettagli, una volta sola; «imposte e tasse» resta nel totale ma fuori dalle spese agevolabili."""
    for k, u in enumerate(utenti):
        r = u.caso(v)
        voci = {"Salari e stipendi": r.randint(10, 200) * 1000, "Oneri sociali": r.randint(5, 60) * 1000, "Consulenze professionali": r.randint(1, 50) * 1000, "Spese telefoniche": r.randint(1, 9) * 100,
                "Ammortamento macchinari": r.randint(1, 40) * 1000, "Corsi di formazione del personale": r.randint(1, 9) * 1000, "Imposte e tasse indeducibili": r.randint(1, 9) * 100}
        servizi = voci["Consulenze professionali"] + voci["Spese telefoniche"]
        personale = voci["Salari e stipendi"] + voci["Oneri sociali"]
        giri = r.randint(1, 5) * 1000 if v % 2 else 0                                            # una variazione delle rimanenze negativa riduce i costi
        totale = sum(voci.values()) - giri
        righe = ["BILANCIO D'ESERCIZIO 2025", "B) COSTI DELLA PRODUZIONE", f"7) Per servizi {euro(servizi)}", f"Consulenze professionali {euro(voci['Consulenze professionali'])}",
                 f"Spese telefoniche {euro(voci['Spese telefoniche'])}", f"9) Per il personale {euro(personale)}", f"Salari e stipendi {euro(voci['Salari e stipendi'])}",
                 f"Oneri sociali {euro(voci['Oneri sociali'])}", f"10) Ammortamento macchinari {euro(voci['Ammortamento macchinari'])}",
                 *([f"11) Variazioni delle rimanenze di materie prime ({euro(giri)})"] if giri else []),
                 f"14) Oneri diversi di gestione {euro(voci['Imposte e tasse indeducibili'] + voci['Corsi di formazione del personale'])}", f"Corsi di formazione del personale {euro(voci['Corsi di formazione del personale'])}",
                 f"Imposte e tasse indeducibili {euro(voci['Imposte e tasse indeducibili'])}", f"TOTALE COSTI DELLA PRODUZIONE {euro(totale)}", "C) PROVENTI E ONERI FINANZIARI"]
        doc = carica(u.owner, pdf(righe), tipo="BALANCE_SHEET")
        spese = [json.loads(f["value"]) for f in letti(doc, "expense_line")]
        somma = sum(Decimal(s["amount_eur"]) * (-1 if s.get("reduces") else 1) for s in spese)
        assert somma == totale, [(s["description"], s["amount_eur"]) for s in spese]
        esito = fonte_c.balance_expenses(doc["id"], u.owner)
        ammesse = sum(Decimal(x["amount_eur"]) for x in esito["lines"])
        fuori = {x["description"] for x in esito["other"]}
        assert any("Imposte" in x for x in fuori) and not any("rimanenze" in x["description"].lower() for x in esito["lines"])
        assert ammesse + sum(Decimal(x["amount_eur"]) for x in esito["needs_review"] + esito["needs_category"]) <= totale + giri - voci["Imposte e tasse indeducibili"]
        fonte_c.delete(doc["id"], u.owner)


def numeri_scritti_all_italiana(utenti, v):
    """La stessa cifra scritta in dieci modi dà sempre lo stesso importo, in ogni punto dell'app; ciò che non è un numero si rifiuta con una frase."""
    for k, u in enumerate(utenti):
        n = u.caso(v).randint(1_000, 9_999_999)
        interi = [euro(n, 0), euro(n), f"€ {euro(n)}", f"{euro(n)} €", str(n), f"{n},00", euro(n).replace(".", " "), f" {euro(n, 0)} ", f"{n}.00", f"EUR {euro(n, 0)}"]
        for testo in interi:
            assert numeri.leggi(testo) == n, testo
            assert cp._clean("money", testo) == n and sheets._num(testo) == n
            assert fonte_c._validate_correction("ral_annual_eur", testo) == f"{n}.00"
        cent = round(n + 0.37, 2)
        assert numeri.leggi(euro(cent)) == cent and numeri.leggi(f"({euro(cent)})") == -cent and numeri.leggi(f"-{euro(cent)}") == -cent
        for falso in ("nan", "NaN", "inf", "-Infinity", "1e400", "1.2.3", "12.34.5", "1,2,3", "ventimila", "1.00,5,0", "--5", "9" * 30):
            with pytest.raises(ValueError):
                numeri.leggi(falso)
            with pytest.raises(cp.ProfileError):
                cp._clean("money", falso)
            with pytest.raises(fonte_c.DocumentError):
                fonte_c._validate_correction("ral_annual_eur", falso)
            assert sheets._num(falso) is None
        assert numeri.leggi("0.125") == 0.125 and numeri.leggi("") is None and numeri.leggi("1200.50") == 1200.5


def registri_in_csv(utenti, v):
    """Il registro degli acquisti e il bilancio di verifica esportati dal gestionale: la somma per voce è quella del file, anche con punti, virgole, simboli e segni meno."""
    scrivi = (lambda x: euro(x), lambda x: euro(x, 0) if x == int(x) else euro(x), lambda x: f"€ {euro(x)}", lambda x: f"{x:.2f}")[v % 4]
    for u in utenti:
        r = u.caso(v)
        righe, attese = ["PROTOCOLLO;DATA;FORNITORE;DESCRIZIONE;IMPONIBILE"], {}
        for i in range(r.randint(3, 25)):
            anno, (desc, voce) = r.choice((2024, 2025)), r.choice((("Consulenza legale", "CONSULTING"), ("Acquisto macchinari", "CAPITAL_ASSETS"), ("Corsi di formazione", "TRAINING")))
            x = float(r.randint(1, 90) * 1000) if r.random() < 0.5 else round(r.uniform(10, 90_000), 2)
            x = -x if r.random() < 0.1 else x
            attese[(anno, voce)] = round(attese.get((anno, voce), 0) + x, 2)
            righe.append(f"{i};{r.randint(1, 28):02d}/0{r.randint(1, 9)}/{anno};Fornitore {i};{desc};{scrivi(x)}")
        testo = "\n".join(righe) + "\n"
        carica(u.owner, testo.encode("utf-8-sig" if v % 2 else "cp1252"), "registro acquisti.csv")
        lette = {}
        for s in company_facts.facts(u.owner)["supplier_spend"]:
            lette[(s["year"], s["category"])] = round(lette.get((s["year"], s["category"]), 0) + s["amount_eur"], 2)
        assert lette == pytest.approx(attese)


def fatture_elettroniche(utenti, v):
    """Acquisti, note di credito, copie doppie, reverse charge, autoconsumo, fatture emesse, file rovinati: contano solo gli acquisti, una volta."""
    for k, u in enumerate(utenti):
        r = u.caso(v)
        voci, atteso = [], 0.0
        for i in range(r.randint(2, 12)):
            x = round(r.uniform(50, 9_000), 2)
            dati = fattura(f"A{i}", f"2025-{r.randint(1, 12):02d}-10", [("Consulenza fiscale", x)], cedente=f"1111111500{i % 10}", cliente=u.piva)
            voci.append((f"acq{i}.xml", dati))
            atteso += x
            if r.random() < 0.3:
                voci.append((f"copia di acq{i}.xml", dati))                                       # la stessa fattura due volte nell'archivio
        nota = round(r.uniform(10, 40), 2)
        voci.append(("nota.xml", fattura("NC1", "2025-06-30", [("Consulenza fiscale", nota)], cedente="11111115000", cliente=u.piva, tipo="TD04")))
        atteso -= nota
        voci += [("td16.xml", fattura("INT1", "2025-07-01", [("Consulenza fiscale", 5000)], cedente="11111115000", cliente=u.piva, tipo="TD16")),
                 ("emessa.xml", fattura("V1", "2025-07-02", [("Consulenza resa al cliente", 77_000)], cedente=u.piva, cliente="33333335003")),
                 ("rotta.xml", b"<?xml version='1.0'?><FatturaElettronica><senza chiusura>"), ("leggimi.txt", b"ciao")]
        r.shuffle(voci)
        cp.update_profile(u.owner, {"vat_number": u.piva})
        doc = carica(u.owner, archivio(voci), "fatture 2025.zip")
        somma = sum(s["amount_eur"] for s in company_facts.facts(u.owner)["supplier_spend"] if s["year"] == 2025)
        assert somma == pytest.approx(atteso, abs=0.01), doc["status"]
        # le stesse fatture una alla volta, con una copia identica: stesso totale
        altro = u.owner + "#sfuse"
        cp.update_profile(altro, {"vat_number": u.piva})
        sfuse = {d: n for n, d in voci if n.endswith(".xml") and n != "rotta.xml"}
        for dati, nome in list(sfuse.items()) + list(sfuse.items())[:1]:
            fonte_c.upload("OTHER", nome, dati, altro)
        assert sum(s["amount_eur"] for s in company_facts.facts(altro)["supplier_spend"]) == pytest.approx(atteso, abs=0.01)


NOMI_DIPENDENTI = (("ROSSI", "MARIO", "RSSMRA80A01H501U"), ("VERDI", "ANNA", "VRDNNA85M41F205X"), ("ESPOSITO", "LUCA", "SPSLCU90C15F839K"), ("FERRARI", "SARA", "FRRSRA88T50L219J"))


def buste_paga_senza_nomi(utenti, v):
    """Nome e codice fiscale del dipendente non restano da nessuna parte: né nei campi, né nel diario, né nelle risposte. La retribuzione stimata resta da confermare."""
    for k, u in enumerate(utenti):
        cognome, nome, cf = NOMI_DIPENDENTI[(v + k) % 4]
        lordo = u.caso(v).randint(1_500, 4_900)
        h = sessione(u) if k == 0 else None
        righe = [f"COGNOME E NOME: {cognome} {nome}", f"CODICE FISCALE: {cf}", "CCNL: Terzo Settore", "LIVELLO: 3", "PERIODO DI RETRIBUZIONE: 08/2026", "MENSILITA: 13", f"TOTALE COMPETENZE {euro(lordo)}",
                 "NETTO IN BUSTA 1.250,00"]
        file = f"Busta paga {cognome.title()} {nome.title()} {cf}.pdf"
        if h:
            risposta = client.post("/api/v2/fonte-c/documents", json={"doc_type": "PAYSLIP", "filename": file, "content_base64": base64.b64encode(pdf(righe)).decode()}, headers=h)
            assert risposta.status_code == 201
            doc = risposta.json()
        else:
            doc = carica(u.owner, pdf(righe), file, "PAYSLIP")
        campi = json.dumps(doc["fields"], ensure_ascii=False).upper()
        assert cf not in campi and cognome not in campi and f"{nome} " not in campi
        assert all(f["status"] == "NEEDS_REVIEW" for f in letti(doc, "ral_annual_eur"))
        assert Decimal(valore(doc, "ral_annual_eur")) == lordo * 13
        with connect() as conn:
            righe_db = conn.execute("SELECT value, snippet FROM client_document_fields WHERE document_id=?", (doc["id"],)).fetchall()
            diario = conn.execute("SELECT summary, details FROM events WHERE op='fonte_c.upload' ORDER BY id DESC LIMIT 3").fetchall()
            grezzo = conn.execute("SELECT data_enc FROM client_documents WHERE id=?", (doc["id"],)).fetchone()["data_enc"]
        tutto = " ".join(str(x) for r in (*righe_db, *diario) for x in dict(r).values()).upper()
        assert cf not in tutto and cognome not in tutto
        assert cf.encode() not in bytes(grezzo) and b"%PDF" not in bytes(grezzo)[:200]            # il file è cifrato
        token = [f for f in doc["fields"] if f["pii"]]
        assert token
        with pytest.raises(fonte_c.DocumentError):
            fonte_c.review_field(token[0]["id"], "CORRECT", "BIANCHI GINO", "prova")


def bomba():
    return archivio([("xl/workbook.xml", b"<workbook/>"), ("grande.xml", b"<FatturaElettronica>" + b" " * 30_000_000)])


def ostili(v):
    buono = archivio([("a.xml", fattura("1", "2025-01-01", [("Consulenza", 10)]))])
    rovinato = bytearray(archivio([("a.xml", fattura("1", "2025-01-01", [("Consulenza", 10)]) * 3)]))
    rovinato[60] ^= 0xFF
    entita = b'<?xml version="1.0"?><!DOCTYPE f [<!ENTITY a "aaaaaaaaaa"><!ENTITY b "&a;&a;&a;&a;&a;&a;&a;&a;">]><FatturaElettronica><Data>2025-01-01</Data><x>&b;</x></FatturaElettronica>'
    esterna = b'<?xml version="1.0"?><!DOCTYPE f [<!ENTITY a SYSTEM "file:///etc/passwd">]><FatturaElettronica><Data>2025-01-01</Data><Descrizione>&a;</Descrizione></FatturaElettronica>'
    casi = [("pdf troncato.pdf", b"%PDF-1.7\n%\xe2\xe3", "BALANCE_SHEET"), ("finto.pdf", b"questo non e un pdf", "BALANCE_SHEET"), ("solo testa.zip", b"PK\x03\x04", "OTHER"), ("tronco.zip", buono[:40], "OTHER"),
            ("rovinato.zip", bytes(rovinato), "OTHER"), ("bomba.zip", bomba(), "OTHER"), ("entita.xml", entita, "OTHER"), ("esterna.xml", esterna, "OTHER"), ("../../etc/passwd", b"x;y;z\n1;2;3\n4;5;6\n", "OTHER"),
            ("C:\\Windows\\win.csv", b"\xff\xfe\x00\x00;;;\n" * 5, "OTHER"), ("nullo.csv", b"\x00" * 500, "OTHER"), ("vuota.pdf", pdf([]), "PAYSLIP"), ("profondo.xml", b"<a>" * 5000, "OTHER"),
            ("a" * 900 + ".pdf", pdf(["BILANCIO"]), "F24"), ("importo enorme.pdf", pdf(["BILANCIO D'ESERCIZIO 2025", "Utile dell'esercizio " + "9" * 60]), "BALANCE_SHEET"), ("nome\x00\x1bstrano\n.pdf", b"%PDF-1.4", "OTHER")]
    return [casi[(v * 3 + k) % len(casi)] for k in range(3)]


def file_rovinati_o_ostili(utenti, v):
    """Nessun file fa cadere il server: o si conserva senza leggerlo, o si spiega cosa non va. Mai un «errore interno», mai cifre inventate."""
    h = lavoro(sessione(utenti[0]), utenti[0].impresa)
    for nome, dati, tipo in ostili(v):
        r = client.post("/api/v2/fonte-c/documents", json={"doc_type": tipo, "filename": nome, "content_base64": base64.b64encode(dati).decode()}, headers=h)
        assert r.status_code in (201, 422), (nome, r.status_code, r.text[:200])
        if r.status_code == 201:
            d = r.json()
            assert "/" not in d["filename"] and "\\" not in d["filename"] and d["filename"].isprintable() and len(d["filename"]) <= 200
            assert not [f for f in d["fields"] if f["field_key"] == "supplier_spend" and not nome.startswith(("rovinato", "tronco"))]
            assert d["status"] in ("STORED", "FAILED", "PARSED", "NEEDS_REVIEW") and (d["status"] != "FAILED" or d["error"])
            assert client.get(f"/api/v2/fonte-c/documents/{d['id']}/file", headers=h).content == dati
        else:
            spiegazione = r.json()["detail"]
            spiegazione = spiegazione if isinstance(spiegazione, str) else "; ".join(x["msg"] for x in spiegazione)
            assert spiegazione and not re.search(r"should|Input|String|Traceback|Error", spiegazione), spiegazione
    vuoto = {"doc_type": "OTHER", "filename": "vuoto.pdf", "content_base64": ""}
    assert client.post("/api/v2/fonte-c/documents", json=vuoto, headers=h).status_code in (400, 422)
    assert client.post("/api/v2/fonte-c/documents", json={**vuoto, "content_base64": "@@non-base64@@"}, headers=h).status_code in (400, 422)
    assert client.post("/api/v2/fonte-c/documents", json={**vuoto, "doc_type": "INVENTATO", "content_base64": "eA=="}, headers=h).status_code in (400, 422)
    for rotta in ("/api/v2/profile", "/api/v2/profile/facts", "/api/v2/profile/consistency", "/api/v2/profile/staff"):
        assert client.get(rotta, headers=h).status_code == 200, rotta
    for u in utenti[1:]:
        with pytest.raises(fonte_c.DocumentError):
            carica(u.owner, b"", "vuoto.pdf")


def it_data(d):
    return d.strftime("%d/%m/%Y")


def coerenza_tra_documenti(utenti, v):
    """IVA contro ricavi, quote dei soci, DURC, visura aiuti e preventivi: ogni controllo dice OK o ATTENZIONE secondo le cifre, e le scrive all'italiana."""
    oggi = date.today()
    for k, u in enumerate(utenti):
        r = u.caso(v)
        ricavi = float(r.randint(100, 3000) * 1000)
        scarto = (0.0, 0.04, 0.2)[(v + k) % 3]
        cp.update_financials(u.owner, 2025, {"revenue_eur": ricavi})
        carica(u.owner, pdf(["DICHIARAZIONE ANNUALE IVA", "Anno d'imposta 2025", f"Volume d'affari dell'anno {euro(ricavi * (1 + scarto))}"]))
        quote = ([33.33, 33.33, 33.34], [60.0, 40.0], [50.0, 30.0], [33.33, 33.33, 33.33], [100.0])[v % 5]
        carica(u.owner, pdf(["LIBRO DEI SOCI"] + [f"SOCIO PROVA {'ABCDE'[i]} {cf} {euro(q) if q != int(q) else int(q)}% {euro(1000)} 12/05/2015"
                                                   for i, (q, cf) in enumerate(zip(quote, ("RSSMRA80A01H501U", "VRDNNA85M41F205X", "01234567890")))]))
        giorni = (-3, 10, 90)[(v + k) % 3]
        carica(u.owner, pdf(["DURC - DOCUMENTO UNICO DI REGOLARITA CONTRIBUTIVA", "ESITO REGOLARE", f"Data emissione {it_data(oggi - timedelta(days=30))}", f"Scadenza validita {it_data(oggi + timedelta(days=giorni))}"]))
        carica(u.owner, pdf(["DURC - DOCUMENTO UNICO DI REGOLARITA CONTRIBUTIVA", "ESITO REGOLARE", "Data emissione 31/02/2026", "Scadenza validita 30/02/2026"]))        # date impossibili: si ignora, senza fermarsi
        eta = (5, 45)[(v + k) % 2]
        carica(u.owner, pdf(["REGISTRO NAZIONALE DEGLI AIUTI - VISURA AIUTI", f"Codice fiscale {u.piva}", f"Denominazione {u.impresa}", f"Data della visura {it_data(oggi - timedelta(days=eta))}"]))
        carica(u.owner, pdf(["PREVENTIVO n. 77/A", "Fornitore Macchine Prova", "Oggetto Acquisto macchinari", "Data 01/01/2026", f"Valido fino al {it_data(oggi + timedelta(days=giorni))}", f"Totale imponibile {euro(12_000)}"]))
        c = {x["key"]: x for x in company_facts.consistency(u.owner)}
        assert c["iva_vs_ricavi"]["status"] == ("WARN" if scarto > 0.05 else "OK") and euro(ricavi, 0) + " €" in c["iva_vs_ricavi"]["detail"], c["iva_vs_ricavi"]
        assert c["soci"]["status"] == ("OK" if abs(sum(quote) - 100) < 0.05 else "WARN"), (quote, c["soci"])
        assert c["durc"]["status"] == ("OK" if giorni == 90 else "WARN")
        assert c["visura_rna"]["status"] == ("OK" if eta <= 30 else "WARN")
        assert ("preventivo_scaduto" in c) == (giorni < 0)
        assert ("soci_societa" in c) == (len(quote) == 3)
        assert not re.search(r"\d,\d{3}\b(?!\d)", " ".join(x["detail"] for x in c.values()).replace(",00", "")), "migliaia scritte con la virgola"


def soglie_e_conferme(utenti, v):
    """Sotto 0,90 decide una persona; confermare e correggere cambiano solo quel campo; una riga senza categoria non si conferma; il documento di un altro non si tocca."""
    for k, u in enumerate(utenti):
        costo = u.caso(v).randint(1, 90) * 1000
        doc = carica(u.owner, pdf(["BILANCIO D'ESERCIZIO 2025", "B) COSTI DELLA PRODUZIONE", f"B.9 Salari e stipendi {euro(costo)}", f"B.7 Costi vari {euro(1500)}", f"B.7 Voce senza nome noto {euro(700)}",
                                   f"TOTALE COSTI DELLA PRODUZIONE {euro(costo + 2200)}", "C) PROVENTI E ONERI FINANZIARI", f"Utile (perdita) dell'esercizio - {euro(45_200, 0)}"]), tipo="BALANCE_SHEET")
        for f in doc["fields"]:
            assert 0 <= f["confidence"] <= 1
            assert (f["status"] == "NEEDS_REVIEW") == (f["confidence"] < parsers.confidence_min()), f
        dubbio = letti(doc, "net_result_eur")[0]                                                  # «- 45.200» con lo spazio: meno o trattino? lo dice una persona
        assert dubbio["status"] == "NEEDS_REVIEW" and dubbio["confidence"] <= 0.55
        corretto = fonte_c.review_field(dubbio["id"], "CORRECT", "-45.200", "prova", u.owner)
        assert valore(corretto, "net_result_eur") == "-45200.00" and letti(corretto, "net_result_eur")[0]["status"] == "CORRECTED"
        senza = [f for f in letti(doc, "expense_line") if not json.loads(f["value"])["category"]]
        assert senza
        with pytest.raises(fonte_c.DocumentError):
            fonte_c.review_field(senza[0]["id"], "CONFIRM", None, "prova", u.owner)
        for brutto in ('{"amount_eur": "nan", "category": "PERSONNEL", "description": "x"}', '{"amount_eur": -5, "category": "PERSONNEL", "description": "x"}', "non json", '{"amount_eur": 5, "category": "INVENTATA", "description": "x"}', "[]"):
            with pytest.raises(fonte_c.DocumentError):
                fonte_c.review_field(senza[0]["id"], "CORRECT", brutto, "prova", u.owner)
        fonte_c.review_field(senza[0]["id"], "CORRECT", json.dumps({"amount_eur": "1.500", "category": "OVERHEAD", "description": "Costi vari"}), "prova", u.owner)
        righe = fonte_c.balance_expenses(doc["id"], u.owner)["lines"]
        assert {"1500.00", f"{costo}.00"} <= {x["amount_eur"] for x in righe}
        with pytest.raises(KeyError):
            fonte_c.review_field(senza[0]["id"], "CORRECT", "{}", "prova", utenti[(k + 1) % 3].owner)


@prove(2, (bilancio_in_perdita_o_in_utile, 14), (costi_senza_doppioni, 12), (numeri_scritti_all_italiana, 8), (registri_in_csv, 12), (fatture_elettroniche, 14), (buste_paga_senza_nomi, 8),
       (file_rovinati_o_ostili, 11), (coerenza_tra_documenti, 12), (soglie_e_conferme, 9))
def test_blocco_02(prova):
    esegui(prova)
