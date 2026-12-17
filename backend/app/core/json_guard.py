"""Alla porta: ferma i numeri impossibili (NaN, Infinity, 1e400, cifre lunghissime) e toglie i caratteri che il database non sa scrivere.

Perché serve: JSON non prevede «NaN», ma la libreria standard di Python lo accetta. Un valore così passava i controlli (ogni confronto con NaN è falso), arrivava ai calcoli o
alla risposta d'errore e il server rispondeva «errore interno» invece di dire cosa non andava (campagna del 16/12/2026). Qui si risponde 422 con una frase chiara.
Il corpo si esamina solo se contiene un candidato sospetto: le richieste normali non si leggono due volte.

Il carattere nullo (\\u0000) è invisibile e arriva davvero: si trova nel testo copiato da certi PDF. PostgreSQL lo rifiuta e il salvataggio finiva in «errore interno». Non porta
nessun significato, quindi si toglie e il resto del testo si salva. Lo stesso vale per le mezze emoji (surrogati spaiati). In un indirizzo invece non ha motivo di esserci: 404.
"""
from __future__ import annotations

import json
import math
import re
from typing import Any, Awaitable, Callable, Dict

#: un importo, un identificativo o un istante in millisecondi stanno tutti sotto questa cifra
MAX_NUMBER = 1e15
_SUSPECT = re.compile(rb"NaN|Infinity|\d[eE]\+?\d{2}|\d{16}")
MESSAGE = "Nella richiesta c'è un numero non valido o fuori scala: controlla gli importi."


def _bad(node: Any) -> bool:
    if isinstance(node, bool):
        return False
    if isinstance(node, int):
        return abs(node) > MAX_NUMBER
    if isinstance(node, float):
        return not math.isfinite(node) or abs(node) > MAX_NUMBER
    if isinstance(node, dict):
        return any(_bad(v) for v in node.values())
    return isinstance(node, list) and any(_bad(v) for v in node)


def has_impossible_number(body: bytes) -> bool:
    if not _SUSPECT.search(body):
        return False
    try:
        return _bad(json.loads(body))
    except (ValueError, RecursionError):
        return False                                   # JSON scritto male: lo dice già FastAPI


_ILLEGAL = re.compile("[\x00\ud800-\udfff]")
_ILLEGAL_ESCAPED = re.compile(rb"\\u(?:0000|[dD][89a-fA-F][0-9a-fA-F]{2})")


def _clean(node: Any) -> Any:
    if isinstance(node, str):
        return _ILLEGAL.sub("", node)
    if isinstance(node, dict):
        return {_clean(k): _clean(v) for k, v in node.items()}
    return [_clean(v) for v in node] if isinstance(node, list) else node


def without_illegal_text(body: bytes) -> bytes:
    """Lo stesso corpo senza caratteri nulli e mezze emoji. Se non ce ne sono, torna identico byte per byte."""
    if not _ILLEGAL_ESCAPED.search(body):
        return body
    try:
        node = json.loads(body)
    except (ValueError, RecursionError):
        return body
    cleaned = _clean(node)
    return body if cleaned == node else json.dumps(cleaned, ensure_ascii=False).encode("utf-8")


async def _reply(send: Callable, code: int, text: str) -> None:
    reply = json.dumps({"detail": text}, ensure_ascii=False).encode("utf-8")
    await send({"type": "http.response.start", "status": code, "headers": [(b"content-type", b"application/json"), (b"content-length", str(len(reply)).encode())]})
    await send({"type": "http.response.body", "body": reply})


class JsonGuard:
    def __init__(self, app: Callable[..., Awaitable[None]]) -> None:
        self.app = app

    async def __call__(self, scope: Dict[str, Any], receive: Callable, send: Callable) -> None:
        if scope["type"] == "http" and ("\x00" in scope.get("path", "") or b"%00" in scope.get("query_string", b"")):
            return await _reply(send, 404, "Pagina non trovata: l'indirizzo contiene un carattere non valido")
        if scope["type"] != "http" or scope["method"] not in ("POST", "PUT", "PATCH", "DELETE"):
            return await self.app(scope, receive, send)
        kind = next((v for k, v in scope["headers"] if k == b"content-type"), b"").lower()
        if b"multipart/" in kind or b"octet-stream" in kind:          # i file caricati non sono JSON: si lasciano passare senza tenerli in memoria
            return await self.app(scope, receive, send)
        chunks = []
        while True:
            message = await receive()
            if message["type"] != "http.request":                     # il visitatore ha chiuso la pagina a metà
                return None
            chunks.append(message.get("body", b""))
            if not message.get("more_body"):
                break
        body = b"".join(chunks)
        if has_impossible_number(body):
            return await _reply(send, 422, MESSAGE)
        body = without_illegal_text(body)
        sent = False

        async def replay() -> Dict[str, Any]:
            nonlocal sent
            if not sent:
                sent = True
                return {"type": "http.request", "body": body, "more_body": False}
            return await receive()

        await self.app(scope, replay, send)
