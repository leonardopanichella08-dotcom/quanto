import logging

from typing import List, Optional

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request, status
from pydantic import BaseModel, Field

from app.api.deps import actor_of, client_of, scope_of, require_hq, user_of
from app.api.endpoints.tokens import not_enough
from app.core import admission, allocation_budgets, allocation_reality, budget_basis, company_profile, events, funds, llm, numeri, tokens, webhooks
from app.core.db import connect
from app.core.renderer import render_with_grounding
from app.core.fonte_c import service as fonte_c
from app.core.allocation_engine import AllocationOptimizerEngine
from app.models.allocation import AllocationOptimizationRequest, AllocationResponse, ExpenseLine
from app.core.numeri import Numero

router = APIRouter()
logger = logging.getLogger("quanto.allocation")


def _charge_allocation(http: Request, request: AllocationOptimizationRequest) -> dict:
    """Il piano costa da 2 a 4,8 token secondo quanti dati analizza (righe del bilancio, bandi nel piano). Vale 30 giorni per lo stesso lavoro e anno;
    prima di spendere si chiede conferma (409 con il costo): il piano si ricalcola a ogni scelta, non si addebita di nascosto."""
    user = user_of(http)
    if tokens.exempt(user):
        return {"charged": 0, "ids": []}
    fund_ids = [f.fund_id for f in request.available_funding_lines]
    bando_ids: list = []
    if fund_ids:
        with connect() as conn:
            rows = conn.execute(f"SELECT bando_id FROM funding_lines WHERE fund_id IN ({','.join('?' for _ in fund_ids)})", tuple(fund_ids)).fetchall()
        bando_ids = [r["bando_id"] for r in rows if r["bando_id"]]
    est = tokens.allocation_cost(len(request.historical_expenses), tokens.bandi_size(bando_ids))
    key = tokens.allocation_key(client_of(http), request.fiscal_year)
    st = tokens.metered_status(user, "allocate", key, est["cost"])
    if st["covered"]:
        return {"charged": 0, "ids": []}
    if not request.confirm_tokens:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail={
            "code": "TOKENS_CONFIRM", "cost": est["cost"], "due": st["due"], "paid": st["paid"], "reason": st["reason"], "breakdown": est,
            "message": f"Calcolare il piano costa {str(st['due']).replace('.', ',')} token. Vale 30 giorni per questo lavoro e questo anno: ricalcolare con altre scelte non costa di più."})
    try:
        return tokens.charge_metered(user, "allocate", key, est["cost"], f"Piano di allocazione {request.fiscal_year}: {len(request.historical_expenses)} righe, {len(bando_ids)} bandi")
    except tokens.NotEnoughTokens as exc:
        raise not_enough(exc) from exc


def _not_for_client(request: AllocationOptimizationRequest, scope: str) -> list:
    """Toglie dal piano le linee di un bando che il cliente non può chiedere (un requisito smentito), qualunque cosa abbia mandato la richiesta. Torna i motivi."""
    bando_of = {f["fund_id"]: f.get("bando_id") for f in funds.list_funds()}
    keep, why = [], []
    for line in request.available_funding_lines:
        no = admission.refusal(scope, bando_of.get(line.fund_id) or line.fund_id, project=False)
        (why if no else keep).append(no or line)
    if why and not keep:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=" ".join(why) + " Nessun altro bando da mettere nel piano.")
    request.available_funding_lines = keep
    return why


@router.post("/optimize", response_model=AllocationResponse,
             summary="Mappa le spese correnti sulle linee di finanziamento attive (Missione Due)")
def optimize_allocation_plan(request: AllocationOptimizationRequest, background: BackgroundTasks, http: Request) -> AllocationResponse:
    timer = events.Timer()
    source = "spese fornite"
    if request.historical_balance_ref is not None:          # spese lette dal bilancio caricato (Fonte C): solo righe sicure o confermate
        try:
            ex = fonte_c.balance_expenses(request.historical_balance_ref, scope_of(http))          # solo i bilanci di questo studio e di questo lavoro: senza la chiave si leggevano quelli di chiunque
        except KeyError:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Bilancio non trovato") from None
        except fonte_c.DocumentError as exc:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc
        pending = ex["needs_review"] + ex["needs_category"]
        if pending:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail={
                "message": f"{'1 riga del bilancio va verificata' if len(pending) == 1 else str(len(pending)) + ' righe del bilancio vanno verificate'} (lettura incerta o categoria mancante) prima di pianificare", "lines": pending})
        years = max(1, request.fiscal_year - ex["fiscal_year"]) if ex["fiscal_year"] else 1       # anni da proiettare: la variazione si compone
        growth = {k.value: v for k, v in request.growth_pct.items()}
        request.historical_expenses = [ExpenseLine(item_id=f"EXP-{ln['field_id']}", category=ln["category"],
                                                    amount_eur=round(float(ln["amount_eur"]) * (1 + growth.get(ln["category"], 0.0)) ** years, 2), expense_type=ln.get("expense_type"), label=ln.get("description")) for ln in ex["lines"]]
        request.historical_expenses = [e for e in request.historical_expenses if e.amount_eur > 0]
        source = f"bilancio {request.historical_balance_ref}" + (" con variazioni" if growth else "")
    elif request.use_profile_forecast:                      # spese dell'anno da pianificare, voce per voce: budget dell'azienda, piano degli investimenti o previsione dal bilancio
        try:
            al = budget_basis.allocation_lines(scope_of(http), request.fiscal_year, {k.value: v for k, v in request.growth_pct.items()})
        except company_profile.ProfileError as exc:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc
        request.historical_expenses = [ExpenseLine(item_id=ln["item_id"], category=ln["category"], amount_eur=ln["amount_eur"], expense_type=ln["expense_type"], label=ln["label"]) for ln in al["lines"]]
        source = f"stima dal profilo aziendale (base {al['base_year']})"
    if not request.historical_expenses:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Elenco spese storiche vuoto.")
    if not request.available_funding_lines:                # fondi dalle linee attive (ricavate dai bandi), mai dal codice
        request.available_funding_lines = funds.funding_lines_for_allocation()
        if not request.available_funding_lines:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Nessuna linea di finanziamento attiva: creala dai bandi (Quartier Generale → Fondi) prima di pianificare")
    left_out = _not_for_client(request, scope_of(http))
    if request.de_minimis_residual_eur is None and any(f.de_minimis for f in request.available_funding_lines):
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Almeno un bando è in regime de minimis: indica quanto tetto de minimis resta all'impresa")
    paid = _charge_allocation(http, request)
    try:
        result = AllocationOptimizerEngine.optimize_annual_allocation(request)
    except Exception as exc:  # noqa: BLE001 - il motore consegna sempre un piano: qui arriva solo un guasto del server
        logger.exception("Allocazione interrotta")
        tokens.undo_metered(user_of(http), paid)                                     # nessun piano: i token tornano
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Il calcolo si è interrotto. Riprova tra qualche istante: non hai perso nulla.") from exc
    ctx = {"fiscal_year": result.fiscal_year, "total_cost_eur": result.total_gross_expense_eur, "covered_by_funds_eur": result.covered_by_public_funds_eur,
           "net_cost_to_entity_eur": result.net_cost_to_entity_eur, "coverage_percentage": result.overall_coverage_percentage,
           "funds_involved": result.funds_involved, "items_covered": result.items_covered, "items_total": len(result.allocation_plan)}
    result.summary, result.summary_source = render_with_grounding(ctx, result.summary, llm.get_client())
    if left_out:
        result.summary = f"{result.summary} Fuori dal piano: {' '.join(left_out)}"
    run_id = events.save_run("ALLOCATION", None, None, request.model_dump(mode="json"), result.model_dump(mode="json"), owner=events.owner_ref(scope_of(http)))
    events.record("allocation.optimize",
                  f"Piano {result.fiscal_year} da {source}: coperto {numeri.it(result.covered_by_public_funds_eur)} € su {numeri.it(result.total_gross_expense_eur)} € ({result.optimization_target.value})",
                  actor=actor_of(http), duration_ms=timer.ms, run_id=run_id,
                  details={"target": result.optimization_target.value, "excluded_funds": result.excluded_funds, "funds_involved": result.funds_involved,
                           "net_cost_to_entity_eur": result.net_cost_to_entity_eur, "solver": result.solver, "status": result.status})
    background.add_task(webhooks.emit, "event.allocation.optimized", {
        "fiscal_year": result.fiscal_year, "net_cost_to_entity_eur": result.net_cost_to_entity_eur,
        "target": result.optimization_target.value})
    return result


# ------------------------------------------------------------------ linee di finanziamento (Fonte A → fondi dell'allocazione)
class FundBody(BaseModel):
    fund_id: str = Field(..., min_length=2, max_length=64)
    name: Optional[str] = None
    bando_id: Optional[str] = None
    allowed_categories: List[str]
    coverage_pct: Numero
    category_coverage_pct: dict = Field(default_factory=dict)
    max_total_eur: Optional[Numero] = None
    category_max_share: dict = Field(default_factory=dict)
    de_minimis: bool = False
    excludes: List[str] = Field(default_factory=list)
    active_from_month: int = 1
    active_to_month: int = 12
    source_ref: Optional[str] = None
    active: bool = True


class DeriveBody(BaseModel):
    bando_id: str
    fiscal_year: int = Field(..., ge=2020, le=2100)
    max_total_eur: Optional[Numero] = Field(default=None, gt=0, description="Dotazione massima erogabile all'ente: il bando non la dice, la indica una persona (vuoto = nessun tetto dichiarato)")
    de_minimis: bool = False
    fund_id: Optional[str] = None


def _fund_guard(fn, *a, **kw):
    try:
        return fn(*a, **kw)
    except funds.FundError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc


@router.get("/funds", summary="Linee di finanziamento usate dall'allocazione (ricavate dai bandi)")
def list_funds() -> list:
    return funds.list_funds()


@router.post("/funds", dependencies=[Depends(require_hq)], summary="Crea o modifica una linea di finanziamento")
def upsert_fund(body: FundBody, request: Request) -> dict:
    return _fund_guard(funds.upsert_fund, body.model_dump(), actor_of(request))


@router.post("/funds/from-bando", dependencies=[Depends(require_hq)], summary="Ricava la linea dalle regole pubblicate di un bando")
def derive_fund(body: DeriveBody, request: Request) -> dict:
    return _fund_guard(funds.derive_from_bando, body.bando_id, body.fiscal_year, actor_of(request), body.max_total_eur, body.de_minimis, body.fund_id)


@router.delete("/funds/{fund_id}", dependencies=[Depends(require_hq)], summary="Elimina una linea di finanziamento")
def delete_fund(fund_id: str, request: Request) -> dict:
    if not funds.delete_fund(fund_id, actor_of(request)):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Linea non trovata")
    return {"deleted": fund_id}


class BudgetsBody(BaseModel):
    allocation: dict = Field(..., description="Il risultato dell'allocazione (la risposta di /optimize)")
    fiscal_year: int = Field(..., ge=2020, le=2100)
    validate_budgets: bool = Field(default=True, description="Controlla ogni budget con i 60 criteri del suo bando")
    funding_lines: List[dict] = Field(default_factory=list, description="Le linee di finanziamento usate per l'allocazione (con il bando di ognuna)")


@router.post("/budgets", summary="Dall'allocazione ai budget: uno per bando, controllati e verificati insieme (ammissibili da soli e tra loro)")
def budgets_from_allocation(body: BudgetsBody, request: Request) -> dict:
    owner = scope_of(request)
    if not body.allocation.get("allocation_plan"):
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="L'allocazione non ha spese: eseguila prima di creare i budget")
    try:
        out = allocation_budgets.build(owner, body.allocation, body.fiscal_year, body.validate_budgets, body.funding_lines or None)
    except company_profile.ProfileError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc
    events.record("allocation.budgets", f"Budget dall'allocazione {body.fiscal_year}: {out['summary']['funds']} bandi, {'tutti compatibili' if out['ok'] else 'ci sono incompatibilità'}", actor=actor_of(request),
                  details={"ok": out["ok"], "funds": [b["fund_id"] for b in out["budgets"]]})
    return out


class RealityBody(BaseModel):
    allocation: dict = Field(..., description="Il risultato dell'allocazione (la risposta di /optimize)")
    fiscal_year: int = Field(..., ge=2020, le=2100)
    assumptions: dict = Field(default_factory=dict, description="Per fondo: probability_pct, admin_cost_eur, fee_pct, reimbursement_lag_months, advance_pct (le indica una persona)")
    funding_lines: List[dict] = Field(default_factory=list)


@router.post("/reality", summary="Dall'allocazione alla realtà: valore atteso, costo dell'istruttoria, tempi di incasso, cumulo con altri aiuti")
def reality(body: RealityBody, request: Request) -> dict:
    if not body.allocation.get("allocation_plan"):
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="L'allocazione non ha spese: eseguila prima")
    try:
        return allocation_reality.assess(scope_of(request), body.allocation, body.assumptions, body.fiscal_year, body.funding_lines or None)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc
