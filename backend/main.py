import logging
import os

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
import psycopg

from contextlib import asynccontextmanager

from app.core import budget_refresh, db, errori, open_data, rules_guard
from app.core.json_guard import JsonGuard
from fastapi.middleware.cors import CORSMiddleware

from app.api.router import api_router


@asynccontextmanager
async def _avvio(_: FastAPI):
    budget_refresh.start_in_background()          # se le regole di calcolo sono cambiate, i budget salvati si rifanno da soli
    open_data.start_in_background()               # il catalogo nazionale degli incentivi, se l'ultima lettura non è di oggi
    rules_guard.start_in_background()             # le regole dei bandi scritte da chi non poteva, o lette da siti non ufficiali, tornano «da confermare»
    yield


app = FastAPI(
    lifespan=_avvio,
    title="QUANTO - Financial Knowledge Operating System",
    version="2.1.0",
    description="Motore di budgeting deterministico, allocazione annuale e asseverazione crittografica (Merkle + registro firmato)",
    docs_url="/docs",
    redoc_url="/redoc",
)

# Origini esplicite (mai "*" con credenziali). Configurabili via QUANTO_CORS_ORIGINS (separate da virgola).
_origins = [o.strip() for o in os.getenv("QUANTO_CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173").split(",") if o.strip()]
app.add_middleware(JsonGuard)          # prima di CORS: così anche il rifiuto porta le intestazioni che il browser si aspetta
app.add_middleware(
    CORSMiddleware, allow_origins=_origins, allow_credentials=False,
    allow_methods=["GET", "POST"], allow_headers=["Content-Type", "Authorization", "X-Quanto-Timestamp", "X-Quanto-Signature", "X-HQ-Token"],
)

app.include_router(api_router)

# Su Google Cloud Run (Dockerfile in radice) il backend serve anche il sito compilato; su Vercel e in sviluppo la variabile non c'è.
if os.getenv("QUANTO_STATIC_DIR"):
    from pathlib import Path

    from app import static_site

    static_site.install(app, Path(os.environ["QUANTO_STATIC_DIR"]), Path(os.getenv("QUANTO_VERCEL_JSON", "/app/vercel.json")))


@app.exception_handler(RequestValidationError)
async def _bad_request(_: Request, exc: RequestValidationError):
    return JSONResponse(status_code=422, content={"detail": errori.in_italiano(exc.errors())})


@app.exception_handler(db.DatabaseNotConfigured)
async def _db_missing(_: Request, exc: db.DatabaseNotConfigured):
    return JSONResponse(status_code=503, content={"detail": str(exc)})


@app.exception_handler(psycopg.DataError)
async def _bad_value(request: Request, exc: psycopg.DataError):
    """Un valore che il database non sa scrivere (un numero enorme, una data impossibile): è un dato sbagliato, non un guasto. Nei log resta il motivo, senza il valore."""
    logging.getLogger("quanto").warning("valore rifiutato dal database su %s: %s", request.scope.get("route").path if request.scope.get("route") else "?", type(exc).__name__)
    return JSONResponse(status_code=422, content={"detail": "Un dato della richiesta non si può salvare: controlla numeri, date e testi"})


@app.exception_handler(psycopg.OperationalError)
async def _db_down(_: Request, exc: psycopg.OperationalError):
    return JSONResponse(status_code=503, content={"detail": "Il database non risponde: riprova tra poco"})


@app.get("/api/v2/health/ready", tags=["Health Check"])
def readiness():
    """Pronto solo se il database risponde e lo schema è aggiornato."""
    with db.connect() as conn:
        conn.execute("SELECT 1")
    return {"status": "READY", "database": "PostgreSQL"}


@app.get("/api/v2/health", tags=["Health Check"])
@app.get("/", tags=["Health Check"])
def system_health_check():
    return {
        "system": "QUANTO Engine",
        "status": "OPERATIONAL",
        "version": "2.1.0",
        "registry": "Catena di hash append-only firmata Ed25519",
        "privacy": "Pseudonimizzazione lato server; nel registro solo la Merkle Root",
    }


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
