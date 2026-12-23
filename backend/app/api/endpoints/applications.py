"""Nuova impresa, candidatura (facoltativa, per ogni cliente) e richieste di campagna."""
import logging
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from pydantic import BaseModel, ConfigDict, Field

from app.api.deps import actor_of, client_of, require_hq, scope_of, user_of
from app.api.endpoints.tokens import not_enough
from app.core import application_writer as writer, campaigns, clients, company_profile as cp, new_business, tokens, users
from app.core.numeri import Numero

router = APIRouter()
log = logging.getLogger("quanto.applications")


class Answers(BaseModel):
    model_config = ConfigDict(extra="forbid")

    company_type: Optional[str] = None
    company_status: str
    founded_year: Optional[int] = None
    region: Optional[str] = None
    other_regions: Optional[bool] = None
    province: Optional[str] = None
    ateco_code: Optional[str] = None
    founders_age: Optional[str] = None
    women_majority: Optional[bool] = None
    founders_unemployed: Optional[bool] = None
    innovative: Optional[bool] = None
    hires: Optional[int] = Field(default=None, ge=0, le=1000)
    spend: Dict[str, Optional[Numero]] = Field(default_factory=dict, max_length=20)
    employees: Optional[int] = Field(default=None, ge=0, le=1_000_000)
    town: Optional[str] = Field(default=None, max_length=80)
    de_minimis_received_eur: Optional[Numero] = None
    with_partners: Optional[bool] = None
    ip_assets: Optional[List[str]] = Field(default=None, max_length=10)
    hire_types: Optional[List[str]] = Field(default=None, max_length=10)

    def given(self) -> Dict[str, Any]:
        """Le risposte come sono arrivate: una domanda non fatta non c'è, e così non cancella ciò che il profilo sa già."""
        data = self.model_dump()
        return {k: v for k, v in data.items() if k not in new_business.KEPT_IF_NOT_GIVEN or k in self.model_fields_set}


class PdfBody(BaseModel):
    bando_ids: List[str] = Field(default_factory=list, max_length=4)


class SaveBody(BaseModel):
    model_config = ConfigDict(extra="forbid")

    story: Optional[Dict[str, str]] = None
    questions: Optional[List[str]] = Field(default=None, max_length=60)
    answers: Optional[Dict[str, str]] = Field(default=None, max_length=60)


class ImportBody(BaseModel):
    text: str = Field(..., min_length=1, max_length=120_000)


class CampaignBody(BaseModel):
    model_config = ConfigDict(extra="forbid")

    audience: str = Field(..., max_length=300)
    area: str = Field(..., max_length=200)
    days: int = 30
    note: str = Field(default="", max_length=1000)


class StatusBody(BaseModel):
    status: str


def _job(request: Request) -> Dict[str, Any]:
    cid = client_of(request)
    if cid is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Scegli prima un lavoro")
    return clients.get(actor_of(request), cid)


def _studio(request: Request) -> Dict[str, Any]:
    """La riga intera dell'utente (nome dello studio, telefono, logo); vuota senza login."""
    u = user_of(request)
    return (users.get(u["id"]) if u else None) or {}


def _guard(fn, *a, **kw):
    try:
        return fn(*a, **kw)
    except (cp.ProfileError, clients.ClientError, campaigns.CampaignError) as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc
    except KeyError as exc:
        # «Non trovato» è vero solo se manca proprio ciò che è stato chiesto (il codice del bando o della richiesta). Ogni altro KeyError è un guasto del
        # programma: prima diventava anch'esso «Non trovato» e nascondeva la causa.
        if exc.args and any(exc.args[0] is x or exc.args[0] == x for x in a):
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Non trovato") from None
        log.exception("Errore interno in %s", getattr(fn, "__name__", fn))
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                            detail=f"L'operazione si è fermata per un errore interno (dato mancante: {exc}). È stato registrato: riprova tra poco.") from None


@router.get("/new-business", summary="Nuova impresa: voci di spesa, regioni e ultima ricerca salvata del lavoro attivo")
def new_state(request: Request) -> dict:
    _job(request)
    scope = scope_of(request)
    saved = clients.get_state(scope, new_business.STATE)
    return {"spend": [{"key": k, "label": v["label"]} for k, v in new_business.SPEND.items()], "regions": sorted(cp.REGIONS), "saved": new_business.as_of_today((saved or {}).get("value"), scope),
            "prefill": None if saved else new_business.prefill(scope),
            "choices": {k: [{"value": v, "label": t} for v, t in opts.items()] for k, opts in cp.CHOICES.items()}}


@router.post("/new-business/search", summary="Nuova impresa: salva le risposte e cerca in tutto il catalogo")
def new_search(body: Answers, request: Request) -> dict:
    _job(request)
    return _guard(new_business.search, scope_of(request), body.given(), actor_of(request))


@router.post("/new-business/questions", summary="Nuova impresa: quali domande in più contano con le risposte date fin qui (non salva niente)")
def new_questions(body: Answers, request: Request) -> dict:
    _job(request)
    return {"needed": _guard(new_business.questions, scope_of(request), body.given()), "choices": {k: [{"value": v, "label": t} for v, t in opts.items()] for k, opts in cp.CHOICES.items()}}


@router.get("/new-business/cost-items", summary="Nuova impresa: le spese previste come voci di budget")
def new_items(request: Request) -> dict:
    _job(request)
    return _guard(new_business.cost_items, scope_of(request))


@router.post("/new-business/pdf", summary="Nuova impresa: una pagina da dare al cliente, con il nome e il logo dello studio")
def new_pdf(body: PdfBody, request: Request) -> Response:
    job = _job(request)
    return Response(content=_guard(new_business.client_pdf, scope_of(request), job["name"], _studio(request), body.bando_ids), media_type="application/pdf")


@router.get("/applications", summary="Le candidature iniziate per il lavoro attivo")
def started(request: Request) -> list:
    _job(request)
    return writer.started(scope_of(request))


@router.get("/applications/{bando_id}", summary="La candidatura: cosa premia il bando, domande, bozze e richiesta da copiare")
def application(bando_id: str, request: Request) -> dict:
    return _guard(writer.get, scope_of(request), bando_id, _job(request)["name"])


@router.put("/applications/{bando_id}", summary="Salva racconto del progetto, domande o testi")
def save(bando_id: str, body: SaveBody, request: Request) -> dict:
    job = _job(request)
    _guard(writer.save, scope_of(request), bando_id, body.story, body.questions, body.answers)
    return _guard(writer.get, scope_of(request), bando_id, job["name"])


@router.post("/applications/{bando_id}/draft", summary="Scrive la bozza dei testi (3 token, valida 30 giorni per lo stesso bando; gratuita nella fase di prova)")
def draft(bando_id: str, request: Request) -> dict:
    job, user = _job(request), user_of(request)
    try:
        paid = tokens.charge_metered(user, "application_text", f"{job['id']}|{bando_id}", tokens.COSTS["application_text"]["cost"], "Bozza dei testi della candidatura (30 giorni)")
    except tokens.NotEnoughTokens as exc:
        raise not_enough(exc) from exc
    try:
        _guard(writer.draft, scope_of(request), bando_id, actor_of(request))
    except Exception:
        tokens.undo_metered(user, paid)
        raise
    return _guard(writer.get, scope_of(request), bando_id, job["name"])


@router.post("/applications/{bando_id}/import", summary="Riporta i testi migliorati fuori da QUANTO e segnala i numeri che non erano nei dati")
def import_text(bando_id: str, body: ImportBody, request: Request) -> dict:
    job = _job(request)
    n = _guard(writer.import_text, scope_of(request), bando_id, body.text)
    return {"imported": n, **_guard(writer.get, scope_of(request), bando_id, job["name"])}


@router.get("/applications/{bando_id}/docx", summary="I testi della candidatura in Word")
def docx(bando_id: str, request: Request) -> Response:
    return Response(content=_guard(writer.docx, scope_of(request), bando_id, _job(request)["name"]),
                    media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document")


@router.get("/campaigns", summary="Le mie richieste di campagna")
def my_campaigns(request: Request) -> list:
    u = user_of(request)
    return campaigns.mine(u["id"]) if u else []


@router.post("/campaigns", status_code=status.HTTP_201_CREATED, summary="Invia a QUANTO una richiesta di campagna marketing")
def ask_campaign(body: CampaignBody, request: Request) -> dict:
    u = _studio(request)
    if not u:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Accesso richiesto")
    return _guard(campaigns.create, u, body.audience, body.area, body.days, body.note)


@router.get("/campaigns/all", dependencies=[Depends(require_hq)], summary="Quartier Generale: tutte le richieste di campagna")
def all_campaigns() -> list:
    return campaigns.list_all()


@router.patch("/campaigns/{request_id}", dependencies=[Depends(require_hq)], summary="Quartier Generale: cambia lo stato di una richiesta")
def campaign_status(request_id: int, body: StatusBody, request: Request) -> dict:
    return _guard(campaigns.set_status, request_id, body.status, actor_of(request))
