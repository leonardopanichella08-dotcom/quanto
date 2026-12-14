"""Il sito compilato (frontend/dist) servito dal backend: serve dove non c'è Vercel (Google Cloud Run, un contenitore, un server proprio).

Le intestazioni di sicurezza si leggono da vercel.json, così restano una sola fonte. Si accende solo se esiste QUANTO_STATIC_DIR:
su Vercel, in sviluppo e nei test non cambia nulla."""
import json
import re
from pathlib import Path
from typing import List, Optional, Tuple

from fastapi import FastAPI, Request
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import FileResponse, PlainTextResponse, Response

# indirizzi che restano al backend anche se la richiesta è un GET
DYNAMIC = re.compile(r"/(api/.*|docs|redoc|openapi\.json)")


def header_rules(vercel_json: Path) -> List[Tuple[re.Pattern, dict]]:
    """Le regole «continue» di vercel.json: per ogni percorso, le intestazioni da aggiungere (sicurezza, CSP)."""
    routes = json.loads(vercel_json.read_text(encoding="utf-8"))["routes"]
    return [(re.compile(r["src"]), r["headers"]) for r in routes if r.get("continue") and r.get("headers")]


def headers_for(rules: List[Tuple[re.Pattern, dict]], path: str) -> dict:
    out: dict = {}
    for src, h in rules:
        if src.fullmatch(path):
            out.update(h)
    return out


def install(app: FastAPI, dist: Path, vercel_json: Path) -> None:
    dist = dist.resolve()
    rules = header_rules(vercel_json)

    def file_response(f: Path, path: str) -> Response:
        if path.startswith("/assets/"):
            cache = "public, max-age=31536000, immutable"       # nomi con impronta: non cambiano mai
        elif f.suffix == ".html":
            cache = "public, max-age=0, must-revalidate"         # la pagina va sempre ricontrollata, così un deploy si vede subito
        else:
            cache = "public, max-age=86400"
        return FileResponse(f, headers={"Cache-Control": cache})

    def static(request: Request) -> Optional[Response]:
        """La risposta del sito, oppure None se la richiesta spetta al backend."""
        path = request.url.path
        if request.method not in ("GET", "HEAD") or DYNAMIC.fullmatch(path):
            return None
        f = (dist / path.lstrip("/")).resolve()
        if f.is_relative_to(dist) and f.is_file():
            return file_response(f, path)
        if "." in path.rsplit("/", 1)[-1]:
            return PlainTextResponse("Non trovato", status_code=404)
        return file_response(dist / "index.html", path)          # l'app decide la pagina dal ?tab=

    @app.middleware("http")
    async def site(request: Request, call_next):
        response = static(request) or await call_next(request)
        for k, v in headers_for(rules, request.url.path).items():
            response.headers[k] = v
        return response

    app.add_middleware(GZipMiddleware, minimum_size=1000)
