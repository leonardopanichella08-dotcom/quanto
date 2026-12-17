"""Fatture elettroniche (FatturaPA, XML) e bilanci in formato XBRL: dati strutturati, niente lettura ottica.

- **Fatture**: ogni file XML (o un archivio ZIP di file XML, come lo scarica il gestionale o il cassetto fiscale) è una fattura. Si sommano le righe per anno e per voce di spesa, con lo stesso criterio
  dei bilanci e dei fogli Excel (``supplier_spend``). Una nota di credito (TD04, TD08) sottrae. Non si conserva il nome del fornitore: servono solo le somme.
  Contano solo gli **acquisti**: le fatture che l'impresa ha emesso sono ricavi e si scartano (dal suo numero di partita IVA o, se non si conosce, perché in un archivio sono tutte dello stesso
  cedente verso clienti diversi). La stessa fattura presente due volte conta una volta; l'integrazione in reverse charge (TD16) ripete l'imponibile della fattura del fornitore e non si somma.
- **Bilancio XBRL** (il formato in cui un bilancio si deposita al Registro delle Imprese): si leggono i totali del conto economico (ricavi, costi della produzione, personale, utile). Un bilancio XBRL non
  divide i servizi tra consulenze, affitti e utenze: quel dettaglio sta nella nota integrativa o nel bilancio di verifica del gestionale; i totali, qui, arrivano senza OCR.
  I nomi degli elementi si riconoscono dalle parole del loro nome (tassonomia italiana «itcc-ci»): se un elemento non si riconosce non si legge, non si indovina. Il lettore è provato su file
  costruiti seguendo quei nomi, non ancora su un bilancio depositato vero.

Sicurezza: un file con una DOCTYPE (definizioni di entità) si rifiuta; dimensione e numero dei file sono limitati.
"""
from __future__ import annotations

import io
import re
import zipfile
import zlib
from typing import Any, Dict, List, Optional, Tuple
from xml.etree import ElementTree as ET

from app.core import numeri
from app.core.fonte_c import parsers, sheets

Field = parsers.Field
MAX_FILES = 6000
MAX_XML_BYTES = 2_000_000
MAX_UNCOMPRESSED = 200_000_000
CREDIT_NOTES = {"TD04", "TD08"}
# TD16: integrazione della fattura del fornitore (reverse charge interno), già presente come fattura. TD21: sola IVA per splafonamento. TD27: autoconsumo, non è un acquisto.
NOT_A_PURCHASE = {"TD16", "TD21", "TD27"}


def _safe_root(data: bytes) -> Optional[ET.Element]:
    head = data[:8192].upper()
    if len(data) > MAX_XML_BYTES or b"<!DOCTYPE" in head or b"<!ENTITY" in head:
        return None
    try:
        return ET.fromstring(data)
    except ET.ParseError:
        return None


def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def _find_all(el: ET.Element, name: str) -> List[ET.Element]:
    return [e for e in el.iter() if _local(e.tag) == name]


def _first(el: ET.Element, name: str) -> str:
    for e in el.iter():
        if _local(e.tag) == name and (e.text or "").strip():
            return e.text.strip()
    return ""


def _num(v: str) -> Optional[float]:
    """Nei file XML il decimale è sempre il punto («1000.00»): qui il punto non separa mai le migliaia."""
    try:
        x = float(v.replace(",", "."))
    except ValueError:
        return None
    return x if numeri.finito(x) and abs(x) <= numeri.MAX_ABS else None


def is_invoice(root: ET.Element) -> bool:
    return _local(root.tag).lower().startswith("fatturaelettronica")


def _party(root: ET.Element, who: str) -> str:
    """La partita IVA (o il codice fiscale) di chi emette o di chi riceve, solo cifre e lettere."""
    for el in _find_all(root, who):
        return (_first(el, "IdCodice") or _first(el, "CodiceFiscale")).upper().removeprefix("IT")
    return ""


def _issued_by_us(invoices: List[Dict[str, Any]], own_vat: str) -> set:
    """Gli indici delle fatture emesse dall'impresa: sono ricavi. Se la partita IVA non si conosce, un archivio con un solo cedente e più clienti è un archivio di fatture attive."""
    if own_vat:
        return {i for i, x in enumerate(invoices) if x["from"] == own_vat and x["to"] != own_vat}
    senders, buyers = {x["from"] for x in invoices if x["from"]}, {x["to"] for x in invoices if x["to"]}
    return set(range(len(invoices))) if len(senders) == 1 and len(buyers) > 1 else set()


def read_invoices(files: List[Tuple[str, bytes]], own_vat: str = "") -> Tuple[str, List[Field], List[str]]:
    agg: Dict[Tuple[int, Optional[str], Optional[str]], List[float]] = {}
    invoices: List[Dict[str, Any]] = []
    seen = set()
    doubles = 0
    for _name, data in files[:MAX_FILES]:
        root = _safe_root(data)
        if root is None or not is_invoice(root):
            continue
        sender, buyer = _party(root, "CedentePrestatore"), _party(root, "CessionarioCommittente")
        for body in _find_all(root, "FatturaElettronicaBody") or [root]:                # un solo file può contenere un lotto di fatture, ognuna con la sua data e il suo tipo
            when = sheets._date(_first(body, "Data"))                                    # DatiGeneraliDocumento/Data
            if not when:
                continue
            kind, number = _first(body, "TipoDocumento"), _first(body, "Numero")
            key = (sender, number, when, kind)
            if sender and number and key in seen:                                        # la stessa fattura due volte nell'archivio (o con un altro nome di file)
                doubles += 1
                continue
            seen.add(key)
            invoices.append({"body": body, "from": sender, "to": buyer, "when": when, "kind": kind})
    ours = _issued_by_us(invoices, re.sub(r"\D", "", own_vat or ""))
    skipped = sum(1 for i, x in enumerate(invoices) if i not in ours and x["kind"] in NOT_A_PURCHASE)
    n_ok = 0
    for i, inv in enumerate(invoices):
        if i in ours or inv["kind"] in NOT_A_PURCHASE:
            continue
        year = int(inv["when"][:4])
        sign = -1.0 if inv["kind"] in CREDIT_NOTES else 1.0
        n_ok += 1
        for line in _find_all(inv["body"], "DettaglioLinee"):
            desc = _first(line, "Descrizione")
            amount = _num(_first(line, "PrezzoTotale"))
            if amount is None:
                continue
            cat, typ = sheets._cost_class(desc)
            a = agg.setdefault((year, typ, cat), [0.0, 0])
            a[0] += sign * amount
            a[1] += 1
    fields = [sheets._fact("supplier_spend", {"year": y, "expense_type": t, "category": c, "amount_eur": round(a[0], 2), "invoices": a[1]}, 1, f"{numeri.quanti(n_ok, 'fattura elettronica', 'fatture elettroniche')}, {numeri.quanti(a[1], 'riga', 'righe')}")
              for (y, t, c), a in sorted(agg.items(), key=lambda kv: (kv[0][0], -kv[1][0]))]
    left = [f"{n} {what}" for n, what in ((doubles, "ripetute"), (len(ours), "emesse dall'impresa (ricavi, non spese)"), (skipped, "integrazioni o autofatture già comprese")) if n]
    summary = f"Fatture elettroniche lette: {n_ok}" + (f" · non contate: {', '.join(left)}" if left else "")
    return (summary if fields else ""), fields, ([f"{n_ok} fatture"] if fields else [])


def read_zip(data: bytes, own_vat: str = "") -> Tuple[str, List[Field], List[str]]:
    try:
        z = zipfile.ZipFile(io.BytesIO(data))
    except zipfile.BadZipFile:
        return "", [], []
    infos = [i for i in z.infolist() if i.filename.lower().endswith(".xml") and i.file_size <= MAX_XML_BYTES][:MAX_FILES]
    if sum(i.file_size for i in infos) > MAX_UNCOMPRESSED:                              # un archivio che si espande oltre ogni misura non è un elenco di fatture
        return "", [], []
    files: List[Tuple[str, bytes]] = []
    for i in infos:
        try:
            files.append((i.filename, z.read(i)))
        except (zipfile.BadZipFile, zlib.error, RuntimeError, NotImplementedError, EOFError):      # una voce rovinata o protetta da password: si salta, le altre si leggono
            continue
    return read_invoices(files, own_vat)


# ------------------------------------------------------------------------------------------------ XBRL
_PATTERNS: List[Tuple[str, List[str]]] = [          # chiave, [parole che l'elemento deve contenere]
    ("revenue_eur", ["RICAVI", "VENDITE", "PRESTAZIONI"]),
    ("total_costs_eur", ["TOTALE", "COSTI", "PRODUZIONE"]),
    ("personnel_eur", ["TOTALE", "COSTI", "PERSONALE"]),
    ("net_result_eur", ["UTILE", "ESERCIZIO"]),
]


def read_xbrl(data: bytes) -> Tuple[str, List[Field], List[str]]:
    root = _safe_root(data)
    if root is None or "xbrl" not in _local(root.tag).lower():
        return "", [], []
    periods: Dict[str, int] = {}
    for ctx in _find_all(root, "context"):
        end = _first(ctx, "endDate") or _first(ctx, "instant")
        if end[:4].isdigit() and not _find_all(ctx, "explicitMember"):                  # solo il contesto «generale» dell'esercizio, senza dimensioni
            periods[ctx.attrib.get("id", "")] = int(end[:4])
    by_year: Dict[int, Dict[str, Any]] = {}
    for el in root.iter():
        ref = el.attrib.get("contextRef")
        if ref not in periods or not (el.text or "").strip():
            continue
        v = _num(el.text.strip())
        if v is None:
            continue
        name = re.sub(r"[^A-Z]", "", _local(el.tag).upper())
        for key, words in _PATTERNS:
            if all(w in name for w in words):
                cur = by_year.setdefault(periods[ref], {})
                if key not in cur or len(name) < cur.get("_len_" + key, 10 ** 6):           # il nome più corto è il totale, non una sua voce
                    cur[key], cur["_len_" + key] = v, len(name)
    fields = []
    for y, vals in sorted(by_year.items()):
        payload = {"year": y, **{k: round(v, 2) for k, v in vals.items() if not k.startswith("_")}}
        if len(payload) > 2:
            fields.append(sheets._fact("xbrl_balance", payload, 1, f"bilancio XBRL {y}"))
    return (f"Bilancio XBRL letto: esercizi {', '.join(str(y) for y in sorted(by_year))}" if fields else ""), fields, ([str(y) for y in sorted(by_year)] if fields else [])
