"""Strumenti per le prove sui permessi: l'elenco vero delle rotte (anche quelle nascoste dalla documentazione) e corpi di richiesta costruiti dallo schema.

Le prove che li usano girano su TUTTE le rotte, comprese quelle che si aggiungeranno: una rotta nuova senza classe di accesso fa fallire la prova finché qualcuno non la dichiara.
"""
from __future__ import annotations

import pathlib
import re
from typing import Any, Callable, Dict, Iterator, List, Optional, Tuple

from fastapi.routing import APIRoute

from main import app

DICHIARATE = pathlib.Path(__file__).with_name("permessi_rotte.txt")
CLASSI = ("PUBBLICA", "UTENTE", "TITOLARE", "CRON")


def _nomi(dep) -> List[str]:
    return [n for d in dep.dependencies for n in (getattr(d.call, "__name__", "?"), *_nomi(d))]


def rotte() -> Iterator[Tuple[str, str, set]]:
    """(metodo, indirizzo, nomi dei controlli) di ogni rotta dell'applicazione."""
    def giro(elenco, prefisso: str, controlli: set):
        for r in elenco:
            if isinstance(r, APIRoute):
                for m in sorted(r.methods):
                    yield m, prefisso + r.path, controlli | set(_nomi(r.dependant))
            elif hasattr(r, "original_router"):
                inc = r.include_context
                yield from giro(r.original_router.routes, prefisso + (inc.prefix or ""), controlli | {getattr(d.dependency, "__name__", "?") for d in (inc.dependencies or [])})
    yield from giro(app.routes, "", set())


def classe(indirizzo: str, controlli: set) -> str:
    if indirizzo.startswith("/api/v2/cron/"):
        return "CRON"
    return "TITOLARE" if "require_hq" in controlli else "UTENTE" if "require_auth" in controlli else "PUBBLICA"


def dichiarate() -> Dict[Tuple[str, str], str]:
    out = {}
    for riga in DICHIARATE.read_text(encoding="utf-8").splitlines():
        if riga.strip() and not riga.startswith("#"):
            cl, metodo, indirizzo = riga.split()
            out[(metodo, indirizzo)] = cl
    return out


# ------------------------------------------------------------------------------------------------ corpi dallo schema
def _schema(s: Dict[str, Any], comp: Dict[str, Any]) -> Dict[str, Any]:
    while "$ref" in s:
        s = comp[s["$ref"].rsplit("/", 1)[-1]]
    for k in ("anyOf", "oneOf", "allOf"):
        if k in s:
            return _schema(next((x for x in s[k] if x.get("type") != "null"), s[k][0]), comp)
    return s


def valore(nome: str, s: Dict[str, Any], comp: Dict[str, Any], di: Callable[[str, Dict[str, Any]], Any], livello: int = 0) -> Any:
    """Un valore che rispetta lo schema. ``di(nome, schema)`` può sceglierne uno ostile o un identificativo altrui; con ``None`` decide lo schema."""
    s = _schema(s, comp)
    scelto = di(nome, s)
    if scelto is not None:
        return scelto
    if "enum" in s:
        return s["enum"][0]
    if "const" in s:
        return s["const"]
    t = s.get("type")
    if t == "object" or "properties" in s:
        if livello > 6:
            return {}
        props = s.get("properties") or {}
        if props:
            return {k: valore(k, v, comp, di, livello + 1) for k, v in props.items()}
        extra = s.get("additionalProperties")
        return {"x": valore("x", extra, comp, di, livello + 1)} if isinstance(extra, dict) and extra else {}
    if t == "array":
        return [valore(nome, s.get("items") or {"type": "string"}, comp, di, livello + 1) for _ in range(max(1, s.get("minItems") or 1))]
    if t in ("integer", "number"):
        low, high = s.get("minimum", s.get("exclusiveMinimum", 0)), s.get("maximum", s.get("exclusiveMaximum"))
        n = max(1, low + (1 if "exclusiveMinimum" in s else 0))
        return min(n, high) if high is not None else n
    if t == "boolean":
        return True
    return "testo di prova"[: s.get("maxLength") or 200]


def richiesta(metodo: str, indirizzo: str, di: Callable[[str, Dict[str, Any]], Any], docs: Optional[Dict[str, Any]] = None) -> Tuple[str, Dict[str, Any], Any]:
    """(indirizzo pieno, parametri, corpo) per chiamare la rotta."""
    docs = docs or app.openapi()
    comp = docs.get("components", {}).get("schemas", {})
    op = docs["paths"].get(indirizzo, {}).get(metodo.lower(), {})
    query: Dict[str, Any] = {}
    pieno = indirizzo
    for p in op.get("parameters", []):
        v = valore(p["name"], p.get("schema") or {}, comp, di)
        if p["in"] == "path":
            pieno = pieno.replace("{" + p["name"] + "}", str(v))
        elif p["in"] == "query" and not isinstance(v, (dict, list)):
            query[p["name"]] = v
    corpo = None
    contenuto = (op.get("requestBody") or {}).get("content") or {}
    if contenuto:
        corpo = valore("corpo", next(iter(contenuto.values())).get("schema") or {}, comp, di)
    return re.sub(r"\{[^}]+\}", "x", pieno), query, corpo
