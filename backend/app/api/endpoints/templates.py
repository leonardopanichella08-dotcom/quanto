"""Template di budget: le nicchie, i bandi che scelgono e come ripartiscono il budget. Il consiglio si ricalcola a ogni template salvato."""
from typing import Dict, Optional

from fastapi import APIRouter, HTTPException, Request, status
from pydantic import BaseModel, ConfigDict, Field

from app.api.deps import actor_of, client_of, user_of
from app.core import template_learning as tl, tokens
from app.core.numeri import Numero

router = APIRouter()


class TemplateBody(BaseModel):
    model_config = ConfigDict(extra="forbid")

    ateco_code: str = Field(..., max_length=12, description="Codice ATECO dell'azienda: la nicchia")
    bando_id: str = Field(..., max_length=80, description="Il bando scelto")
    shares: Dict[str, Numero] = Field(..., description="Ripartizione del budget del progetto (quote da 0 a 1 o in %, somma 100%)")
    outcome: str = Field(default="BOZZA", description="BOZZA, PRESENTATO, AMMESSO, NON_AMMESSO")
    score: Optional[Numero] = Field(default=None, ge=0, le=1000)
    total_eur: Optional[Numero] = Field(default=None, gt=0)
    company_size: Optional[str] = Field(default=None, max_length=20)
    region: Optional[str] = Field(default=None, max_length=40)
    note: str = Field(default="", max_length=500)
    shared: bool = Field(default=True, description="True = pubblicato per tutti (motore collettivo, +0,5 token); False = resta nello studio (solo motore interno)")


class TemplatePatch(BaseModel):
    model_config = ConfigDict(extra="forbid")

    outcome: Optional[str] = None
    score: Optional[Numero] = Field(default=None, ge=0, le=1000)
    total_eur: Optional[Numero] = Field(default=None, gt=0)
    note: Optional[str] = Field(default=None, max_length=500)
    shares: Optional[Dict[str, Numero]] = None
    shared: Optional[bool] = None


class RecommendBody(BaseModel):
    model_config = ConfigDict(extra="forbid")

    ateco_code: Optional[str] = Field(default=None, max_length=12)
    bando_id: Optional[str] = Field(default=None, max_length=80)
    draft: Optional[Dict[str, Numero]] = Field(default=None, description="Il tuo budget bozza da confrontare con il consiglio")
    engine: str = Field(default="COLLETTIVO", description="COLLETTIVO (tutti i template) o INTERNO (solo quelli del tuo studio)")


def _guard(fn, *a, **kw):
    try:
        return fn(*a, **kw)
    except tl.TemplateError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc


@router.get("/meta", summary="Voci del budget, esiti e livelli usati dai template")
def meta() -> dict:
    return {"shares": [{"key": k, "label": tl.SHARE_LABEL[k]} for k in tl.SHARES], "outcomes": [{"key": k, "label": tl.OUTCOME_LABEL[k], "weight": tl.OUTCOME_WEIGHT[k]} for k in tl.OUTCOMES],
            "min_templates": tl.MIN_TEMPLATES, "engines": [{"key": k, "label": v} for k, v in tl.ENGINES.items()], "tiers": [{"key": k, "label": v} for k, v in tl.TIERS]}


@router.get("", summary="I miei template di budget")
def mine(request: Request) -> list:
    return tl.list_templates(actor_of(request))


@router.post("", status_code=status.HTTP_201_CREATED, summary="Salva un template: nicchia, bando scelto, ripartizione del budget ed esito")
def create(body: TemplateBody, request: Request) -> dict:
    owner = actor_of(request)
    client = client_of(request)
    t = _guard(tl.save_template, owner, body.model_dump(), owner, client)
    t["bonus"] = tokens.reward_publish(user_of(request), client, t["bando_id"], t["id"]) if t["shared"] else {"granted": 0, "reason": "Resta nello studio: allena solo il tuo motore interno."}
    return t


@router.patch("/{template_id}", summary="Aggiorna l'esito, il punteggio o le quote di un mio template: l'algoritmo si riallena da solo")
def patch(template_id: int, body: TemplatePatch, request: Request) -> dict:
    owner = actor_of(request)
    try:
        t = _guard(tl.update_template, owner, template_id, {k: v for k, v in body.model_dump().items() if v is not None}, owner)
        if t["shared"] and body.shared:
            t["bonus"] = tokens.reward_publish(user_of(request), t.get("client_id"), t["bando_id"], t["id"])
        return t
    except KeyError:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Template non trovato") from None


@router.delete("/{template_id}", summary="Elimina un mio template")
def remove(template_id: int, request: Request) -> dict:
    owner = actor_of(request)
    if not tl.delete_template(owner, template_id, owner):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Template non trovato")
    return {"deleted": template_id}


@router.post("/recommend", summary="Il budget consigliato per una nicchia e un bando (e il confronto con un budget bozza)")
def recommend(body: RecommendBody, request: Request) -> dict:
    return _guard(tl.recommend, actor_of(request), body.ateco_code, body.bando_id, body.draft, None, body.engine)


@router.get("/win-rate", summary="Quanti budget di un bando sono stati ammessi (dato di partenza per la probabilità di successo, se ci sono almeno 3 esiti)")
def win_rate(request: Request, bando_id: str, ateco_code: Optional[str] = None) -> dict:
    return {"win_rate": _guard(tl.win_rate, actor_of(request), bando_id, ateco_code)}


@router.get("/niches", summary="Mappa: quali nicchie partecipano a quali bandi, con quale ripartizione e quanti ammessi")
def niches(request: Request, engine: str = "COLLETTIVO") -> list:
    return _guard(tl.niche_map, actor_of(request), engine)


@router.get("/learning", summary="Come sta imparando l'algoritmo: template, esiti e se seguire il consiglio conviene")
def learning(request: Request, engine: str = "COLLETTIVO") -> dict:
    return _guard(tl.learning_status, actor_of(request), engine)
