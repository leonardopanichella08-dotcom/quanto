"""Lavori periodici (li chiede GitHub: .github/workflows/cron.yml). Accesso: segreto del cron (CRON_SECRET) oppure il titolare (un manager dove il titolare non è configurato)."""
import hmac
import os

from fastapi import APIRouter, HTTPException, Query, Request, status

from app.api.deps import user_of
from app.core import catalog_job, catalog_meta, events, lifecycle, marketing, official_sources, users

router = APIRouter()


def _allowed(request: Request) -> bool:
    header = request.headers.get("authorization", "")
    secret = os.getenv("CRON_SECRET", "")
    if secret and header.lower().startswith("bearer ") and hmac.compare_digest(header[7:].strip().encode(), secret.encode()):
        return True
    u = user_of(request)                                              # come il Quartier Generale: il titolare, oppure un manager dove il titolare non è configurato
    return bool(u and (users.is_owner(u["email"]) if users.owner_email() else u["role"] == "MANAGER"))


def _done(job: str, request: Request, out: dict) -> dict:
    """Lascia scritto che il lavoro è arrivato in fondo: per settimane GitHub li ha segnati «riusciti» senza lanciarli, e nessuno se ne accorgeva. Lo mostra HQ → Sistema → Salute."""
    by_hand = not request.headers.get("authorization", "").lower().startswith("bearer ") or user_of(request) is not None
    events.record("cron.run", f"Lavoro «{job}» finito", actor="cron", details={"job": job, "by_hand": by_hand})
    return out


@router.api_route("/marketing", methods=["GET", "POST"], summary="Pubblica su LinkedIn i post programmati la cui ora è passata")
def marketing_tick(request: Request) -> dict:
    if not _allowed(request):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Accesso non consentito")
    return _done("marketing", request, marketing.publish_due(actor="cron"))


@router.api_route("/catalog-refresh", methods=["GET", "POST"], summary="Stadio 1: aggiorna il catalogo dei bandi (solo metadati)")
def catalog_refresh(request: Request, enrich: int = Query(default=15, ge=0, le=50)) -> dict:
    if not _allowed(request):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Accesso non consentito")
    return _done("catalog-refresh", request, catalog_job.refresh(enrich=enrich, actor="cron"))


@router.api_route("/catalog-describe", methods=["GET", "POST"], summary="Legge la scheda ufficiale di un lotto di bandi del catalogo: descrizione breve e caratteristiche")
def catalog_describe(request: Request, limit: int = Query(default=400, ge=1, le=800)) -> dict:
    if not _allowed(request):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Accesso non consentito")
    harvest = official_sources.run(budget_s=15.0, workers=12, actor="cron")          # prima le fonti ufficiali (ministeri, Regioni, agenzie): le voci nuove si leggono subito dopo
    out = catalog_meta.describe_batch(limit=limit, workers=24, budget_s=32.0)
    return _done("catalog-describe", request, {**out, "harvest": {k: v for k, v in harvest.items() if k != "sources"}, "deleted": catalog_job.cleanup_stale(actor="cron")["deleted"]})


@router.api_route("/catalog-check", methods=["GET", "POST"], summary="Ogni notte: rilegge le pagine ufficiali dei bandi aperti e toglie dal catalogo quelli chiusi")
@router.api_route("/catalog-check-2", methods=["GET", "POST"], summary="Secondo giro della notte: continua da dove il primo si è fermato", include_in_schema=False)
def catalog_check(request: Request) -> dict:
    if not _allowed(request):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Accesso non consentito")
    return _done("catalog-check-2" if request.url.path.endswith("-2") else "catalog-check", request, catalog_job.night_check(budget_s=42.0, actor="cron"))


@router.api_route("/catalog-lifecycle", methods=["GET", "POST"], summary="Legge le date di apertura/chiusura di un lotto di voci del catalogo ed elimina quelle chiuse")
def catalog_lifecycle(request: Request, limit: int = Query(default=120, ge=1, le=300)) -> dict:
    if not _allowed(request):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Accesso non consentito")
    scan = lifecycle.scan_catalog(limit=limit, workers=16, budget_s=40.0)
    return {**scan, "deleted": catalog_job.cleanup_stale(actor="cron")["deleted"]}


@router.api_route("/sources-harvest", methods=["GET", "POST"], summary="Cerca nuovi bandi nelle fonti ufficiali (ministeri, Regioni, agenzie, UE) e li iscrive nel catalogo")
def sources_harvest(request: Request) -> dict:
    if not _allowed(request):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Accesso non consentito")
    out = official_sources.run(budget_s=45.0, workers=10, actor="cron")
    return {k: v for k, v in out.items() if k != "sources"}
