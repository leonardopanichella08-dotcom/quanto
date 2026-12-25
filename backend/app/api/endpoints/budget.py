import base64
import binascii
import io
import json
import logging
from typing import Optional

from fastapi import APIRouter, BackgroundTasks, HTTPException, Request, status
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, ConfigDict, Field

from app.api.deps import actor_of, scope_of
from app.api.endpoints.tokens import charge_delivery, undo_delivery
from app.core import admission, bandi, budget_form, budget_split, ccnl_sources, events, numeri, webhooks, wp_allocation
from app.core.budget_io import parse_import, template_xlsx
from app.core.budget_service import validate_budget
from app.core.criteria_catalog import BUDGET_LEVEL, CRITERIA_TITLES
from app.core.deterministic_engine import PLANNED_REF
from app.core.export import build_pdf, build_xlsx
from app.core.field_catalog import CATEGORY_OPTIONS, FIELDS
from app.models.schemas import BudgetValidationRequest, BudgetValidationResponse, GrantRuleSet
from app.models.wp import WPRequest

router = APIRouter()
logger = logging.getLogger("quanto.budget")


class ImportRequest(BaseModel):
    filename: str = Field(..., max_length=200)
    content_base64: str = Field(..., max_length=3_000_000)


def _require_items(request: BudgetValidationRequest) -> None:
    if not request.cost_items:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Il budget inviato non contiene alcuna riga di costo da validare.")


def _require_admitted(request: BudgetValidationRequest, http: Request) -> None:
    """Un requisito smentito: la domanda non si può inviare, quindi il budget non si controlla e non si consegna. Vale anche per le voci scritte a mano."""
    no = admission.refusal(scope_of(http), request.grant_rules.bando_id, project=any(i.source_c_ref == PLANNED_REF for i in request.cost_items))
    if no:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=f"{no} Il budget non si prepara.")


def _same_as_last(project_id: str, response: dict, owner: str) -> Optional[int]:
    """Se l'ultima validazione del progetto ha lo stesso esito (radice, totali e controlli di budget) non crea una nuova esecuzione. Solo tra quelle dello stesso studio e
    dello stesso lavoro: il codice di progetto lo sceglie chi lavora, e due studi possono usare «PRJ-2026-001»."""
    with events.connect() as conn:
        row = conn.execute("SELECT id, response_json FROM runs WHERE owner=? AND project_id=? AND kind='VALIDATE' ORDER BY id DESC LIMIT 1", (owner, project_id)).fetchone()
    if row is None:
        return None
    last = json.loads(row["response_json"])
    keys = ("merkle_root", "total_approved_eur", "total_requested_eur", "conformity_score", "budget_checks", "bando_id")
    return row["id"] if all(last.get(k) == response.get(k) for k in keys) else None


@router.post("/validate", response_model=BudgetValidationResponse, summary="Valida deterministicamente un budget di progetto (Missione Uno)")
def validate_project_budget(request: BudgetValidationRequest, background: BackgroundTasks, http: Request) -> BudgetValidationResponse:
    timer = events.Timer()
    owner = events.owner_ref(scope_of(http))
    _require_items(request)
    _require_admitted(request, http)
    result = validate_budget(request)
    dumped = result.model_dump(mode="json")
    run_id = _same_as_last(request.project_id, dumped, owner)
    if run_id is None:
        run_id = events.save_run("VALIDATE", request.project_id, request.grant_rules.bando_id, request.model_dump(mode="json"), dumped, result.merkle_root, owner=owner)
        by_status = {}
        for i in result.items:
            by_status[i.status.value] = by_status.get(i.status.value, 0) + 1
        events.record(
            "budget.validate",
            f"{numeri.quanti(len(result.items), 'voce', 'voci')} · ammesso {numeri.it(result.total_approved_eur)} € su {numeri.it(result.total_requested_eur)} € · punteggio {result.conformity_score}/100",
            project_id=request.project_id, bando_id=request.grant_rules.bando_id, actor=actor_of(http), duration_ms=timer.ms, run_id=run_id,
            details={"status": result.status, "conformity_score": result.conformity_score, "total_requested_eur": result.total_requested_eur,
                     "total_approved_eur": result.total_approved_eur, "by_status": by_status, "merkle_root": result.merkle_root, "cep_id": result.cep_id,
                     "stages": [{"key": s.key, "ms": s.duration_ms} for s in (result.trace.stages if result.trace else [])]})
    result.run_id = run_id
    background.add_task(webhooks.emit, "event.budget.validated", {
        "project_id": result.project_id, "bando_id": result.bando_id, "conformity_score": result.conformity_score, "merkle_root": result.merkle_root})
    for item in result.items:
        if item.criteria_failed and item.status.value in ("REJECTED", "MISSING_DOCUMENTS"):
            background.add_task(webhooks.emit, "event.criteria.failed", {
                "project_id": result.project_id, "item_id": item.item_id, "criteria_failed": item.criteria_failed})
    return result


def _export(request: BudgetValidationRequest, http: Request, kind: str):
    timer = events.Timer()
    _require_items(request)
    _require_admitted(request, http)
    result = validate_budget(request)
    paid = charge_delivery(http, request.project_id, request.grant_rules.bando_id, len(request.cost_items))       # da 1 a 2 token a consegna secondo le voci, valida 30 giorni per lo stesso budget
    try:
        data = build_xlsx(result) if kind == "xlsx" else build_pdf(result)
    except Exception:
        undo_delivery(http, paid)                                                          # esportazione fallita: il token torna
        raise
    name = f"{result.cep_id}.{kind}"
    events.add_document("EXPORT_XLSX" if kind == "xlsx" else "EXPORT_PDF", name, data, project_id=request.project_id, bando_id=request.grant_rules.bando_id,
                        meta={"cep_id": result.cep_id, "merkle_root": result.merkle_root})
    events.record(f"budget.export_{kind}", f"Esportato {name} ({len(data):,} byte)", project_id=request.project_id, bando_id=request.grant_rules.bando_id,
                  actor=actor_of(http), duration_ms=timer.ms, details={"cep_id": result.cep_id, "sha256": events.sha256_hex(data)})
    media = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet" if kind == "xlsx" else "application/pdf"
    return StreamingResponse(io.BytesIO(data), media_type=media, headers={"Content-Disposition": f'attachment; filename="{name}"'})


@router.post("/export/xlsx", summary="Esporta il budget validato in XLSX con CEP-ID e QR (Layer 1)")
def export_budget_xlsx(request: BudgetValidationRequest, http: Request) -> StreamingResponse:
    return _export(request, http, "xlsx")


@router.post("/export/pdf", summary="Esporta il budget validato in PDF con CEP-ID e QR (Layer 1)")
def export_budget_pdf(request: BudgetValidationRequest, http: Request) -> StreamingResponse:
    return _export(request, http, "pdf")


@router.get("/fields", summary="Catalogo dei campi di una voce di costo (per l'editor e il template)")
def fields() -> dict:
    from app.core import fonte_b
    ccnl_sources.ensure_quietly()
    fb = fonte_b.load()
    contracts = ccnl_sources.contracts(fb.ccnl_codes())
    dynamic = {"ccnl_code": [c["code"] for c in contracts], "depreciation_category": fb.amortization_categories()}
    out = []
    for f in FIELDS:
        f = dict(f)
        if f["name"] in dynamic:
            f["options"] = dynamic[f["name"]]
            if f["name"] == "ccnl_code":
                f["option_labels"] = {c["code"]: c["label"] for c in contracts}
        elif f["name"] == "benchmark_category":
            f["options"] = sorted(set(fb.benchmark_categories("PRICE")) | set(fb.benchmark_categories("DAILY_RATE")))
        out.append(f)
    return {"categories": CATEGORY_OPTIONS, "fields": out, "fonte_b": fb.summary(), "ccnl_levels": {c["code"]: c["levels"] for c in contracts}, "contracts": contracts}


@router.get("/form", summary="Il modello di budget da compilare: i dati già dati dal cliente, le spese previste e le voci tipiche")
def fill_form(bando_id: str, http: Request) -> dict:
    try:
        return budget_form.form(scope_of(http), bando_id)
    except KeyError:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Bando non trovato") from None


class WrittenItem(BaseModel):
    """Una voce del modello come sta nella pagina: può essere ancora a metà (una persona senza retribuzione è proprio quella da riempire)."""
    model_config = ConfigDict(extra="allow")

    item_id: str = Field(..., min_length=1, max_length=64)
    amount_eur: Optional[numeri.Numero] = Field(default=None, ge=0)
    ral_eur: Optional[numeri.Numero] = Field(default=None, ge=0)
    fte_allocation: Optional[numeri.Numero] = Field(default=None, gt=0, le=1)
    duration_months: Optional[int] = Field(default=None, gt=0, le=36)
    ccnl_code: Optional[str] = Field(default=None, max_length=40)
    employee_level: Optional[str] = Field(default=None, max_length=30)
    social_charges_actual_pct: Optional[numeri.Numero] = Field(default=None, ge=0, le=1)


class SplitRequest(BaseModel):
    bando_id: str = Field(..., min_length=1, max_length=120)
    activity: Optional[str] = Field(default=None, max_length=24, description="Tipo di attività; se manca si ricava dall'ATECO")
    items: list[WrittenItem] = Field(default_factory=list, max_length=200, description="Le voci del modello già scritte: restano come sono")


@router.post("/form/split", summary="Divisione prevista: la stima del cliente ripartita nelle righe che il bando paga")
def split_form(request: SplitRequest, http: Request) -> dict:
    written = [i.model_dump(mode="json", exclude_unset=True) for i in request.items]
    try:
        return budget_split.run(scope_of(http), request.bando_id, request.activity, written)
    except KeyError:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Bando non trovato") from None
    except budget_split.SplitError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from None


@router.get("/template.xlsx", summary="Template Excel con tutte le colonne, esempi e guida ai campi")
def template(http: Request) -> StreamingResponse:
    timer = events.Timer()
    data = template_xlsx()
    events.record("budget.template", "Scaricato il template Excel delle voci", actor=actor_of(http), duration_ms=timer.ms)
    return StreamingResponse(io.BytesIO(data), media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                             headers={"Content-Disposition": 'attachment; filename="quanto_template_voci.xlsx"'})


@router.post("/import", summary="Importa le voci da un file .xlsx o .csv (errori riga per riga)")
def import_items(body: ImportRequest, http: Request) -> dict:
    timer = events.Timer()
    try:
        data = base64.b64decode(body.content_base64, validate=True)
    except (binascii.Error, ValueError):                 # ValueError: un carattere accentato o un'emoji al posto del file codificato
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Contenuto base64 non valido") from None
    try:
        parsed = parse_import(body.filename, data)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except Exception as exc:
        logger.exception("Import fallito")
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="File illeggibile") from exc
    events.add_document("IMPORT_XLSX", body.filename, data, meta={"rows_read": parsed["rows_read"], "imported": len(parsed["items"]), "errors": len(parsed["errors"])})
    events.record("budget.import", f"Import di {body.filename}: {len(parsed['items'])} voci valide, {len(parsed['errors'])} righe con errori",
                  status="OK" if not parsed["errors"] else "WARN", actor=actor_of(http), duration_ms=timer.ms,
                  details={"rows_read": parsed["rows_read"], "imported": len(parsed["items"]), "errors": parsed["errors"][:20], "ignored_columns": parsed["ignored_columns"]})
    return parsed


@router.get("/criteria", summary="I 60 criteri del Deterministic Engine")
def list_criteria() -> dict:
    return {
        "total_criteria": 60, "implemented_count": len(CRITERIA_TITLES),
        "note": "Un criterio si esegue solo se la riga (o le regole del bando) forniscono il dato necessario; altrimenti risulta non valutato.",
        "criteria": [{"number": n, "title": t, "level": "BUDGET" if n in BUDGET_LEVEL else "ITEM"} for n, t in sorted(CRITERIA_TITLES.items())],
    }


@router.post("/wp-plan", summary="Ripartisce le voci ammesse tra i pacchetti di lavoro (WP) del bando, rispettando quote e tetti")
def wp_plan(body: WPRequest, http: Request) -> dict:
    try:
        out = wp_allocation.allocate(body)
    except Exception:  # noqa: BLE001 - un errore del risolutore non deve diventare un 500 senza spiegazione
        logger.exception("Ripartizione WP fallita")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Il calcolo della ripartizione non è riuscito")
    events.record("budget.wp_plan", f"Ripartizione in {len(body.work_packages)} WP di {len(body.items)} voci: {out['status']}"
                  + (f", {numeri.it(out['total_eur'])} € ripartiti" if out["status"] in ("OPTIMAL", "BEST_FOUND") else ""),
                  status="OK" if out["status"] in ("OPTIMAL", "BEST_FOUND") else "WARN", actor=actor_of(http), project_id=body.project_id,
                  details={"status": out["status"], "work_packages": [w.wp_id for w in body.work_packages], "allow_split": body.allow_split})
    return out
