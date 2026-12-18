"""Gli errori di compilazione detti in italiano, con il nome del campo che l'utente vede nella pagina.

FastAPI risponde a un dato sbagliato con una lista in inglese («cost_items.0.ral_eur: Input should be greater than 0») e ci mette dentro il valore ricevuto. Chi usa QUANTO è un
commercialista o un imprenditore: deve leggere «Voce 1, RAL dichiarata: deve essere maggiore di 0». Il valore ricevuto non si ripete: può essere una password o un dato personale.
"""
from __future__ import annotations

import re
from typing import Any, Dict, Iterable, List

from app.core.field_catalog import FIELDS

LABELS = {f["name"]: re.sub(r"\s*\(€\)", "", f["label"]) for f in FIELDS} | {
    "email": "E-mail", "password": "Password", "current_password": "Password attuale", "new_password": "Nuova password", "confirm_email": "E-mail di conferma", "name": "Nome", "phone": "Telefono",
    "studio_name": "Nome dello studio", "studio_vat": "Partita IVA dello studio", "filename": "Nome del file", "content_base64": "File", "doc_type": "Tipo di documento", "project_id": "Nome del progetto",
    "cost_items": "Voci di costo", "grant_rules": "Regole del bando", "entity_liquidity_eur": "Liquidità dell'impresa", "merkle_root": "Impronta del budget", "note": "Nota", "year": "Anno", "value": "Valore",
    "amount_eur": "Importo", "region": "Regione", "ateco_code": "Codice ATECO", "funds": "Agevolazioni", "expenses": "Spese", "growth": "Crescita"}

_TEXT = {"missing": "manca", "float_parsing": "serve un numero", "int_parsing": "serve un numero intero", "float_type": "serve un numero", "int_type": "serve un numero intero",
         "int_from_float": "serve un numero intero", "finite_number": "serve un numero", "bool_parsing": "serve sì o no", "bool_type": "serve sì o no", "string_type": "serve un testo",
         "enum": "valore non ammesso", "literal_error": "valore non ammesso", "extra_forbidden": "campo non previsto", "string_pattern_mismatch": "formato non valido",
         "json_invalid": "la richiesta non è scritta bene", "list_type": "serve un elenco", "dict_type": "formato non valido", "model_attributes_type": "formato non valido", "model_type": "formato non valido"}


def _message(e: Dict[str, Any]) -> str:
    kind, ctx = e.get("type", ""), e.get("ctx") or {}
    if kind == "value_error":
        return re.sub(r"^Value error, ", "", str(e.get("msg", ""))) or "valore non valido"
    if kind == "string_too_short":
        return "non può essere vuoto" if ctx.get("min_length") == 1 else f"servono almeno {ctx.get('min_length')} caratteri"
    if kind == "string_too_long":
        if (e.get("loc") or ("",))[-1] == "content_base64":          # il file viaggia come testo, un terzo più lungo: allo studio si dicono i MB, non i caratteri
            return f"è troppo grande (massimo {int(ctx.get('max_length', 0)) * 3 // 4 // 1_000_000} MB)"
        return f"al massimo {ctx.get('max_length')} caratteri"
    if kind in ("too_long", "too_short"):
        return f"al massimo {ctx.get('max_length')} elementi" if kind == "too_long" else f"ne servono almeno {ctx.get('min_length')}"
    for key, words in (("greater_than_equal", "non può essere minore di {ge}"), ("greater_than", "deve essere maggiore di {gt}"), ("less_than_equal", "non può essere maggiore di {le}"),
                       ("less_than", "deve essere minore di {lt}")):
        if kind == key:
            return words.format(**{k: (int(v) if isinstance(v, float) and v == int(v) else v) for k, v in ctx.items()})
    if kind.startswith(("date", "time")):
        return "serve una data valida"
    return _TEXT.get(kind, "valore non valido")


def _where(loc: Iterable[Any]) -> str:
    parts: List[str] = []
    for x in loc:
        if x in ("body", "query", "path", "header"):
            continue
        if isinstance(x, int):
            parts = parts[:-1] + [f"{'Voce' if parts and parts[-1] == LABELS['cost_items'] else (parts[-1] if parts else 'Riga')} {x + 1}"]
        else:
            parts.append(LABELS.get(str(x), str(x).replace("_", " ").capitalize()))
    return ", ".join(parts)


def in_italiano(errors: Iterable[Dict[str, Any]]) -> List[Dict[str, Any]]:
    out = []
    for e in errors:
        where, msg = _where(e.get("loc", ())), _message(e)
        out.append({"type": e.get("type"), "loc": [x if isinstance(x, (int, str)) else str(x) for x in e.get("loc", ())], "msg": f"{where}: {msg}" if where else msg[:1].upper() + msg[1:]})
    return out
