"""Quartier Generale: accesso con codice manager, consultazione di timeline/dossier/documenti/database e gestione dei dati (archivio bandi, file originali,
regole, requisiti, eliminazioni). Tutto tranne il registro firmato, che è append-only."""
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, status
from pydantic import BaseModel, ConfigDict, Field

from app.api.deps import actor_of, require_hq
from app.core import access, analysis, archive, consultant, datacenter, events, hq, hq_assistant, manual, tokens, users
from app.core.ingestion import Ingestion

router = APIRouter()


deps = [Depends(require_hq)]


@router.get("/overview", dependencies=deps, summary="Panoramica: contatori, storage, registro, operazioni, ultimi eventi")
def hq_overview() -> dict:
    return hq.overview()


@router.get("/manual", dependencies=deps, summary="Il manuale dei processi di QUANTO (testo)")
def hq_manual() -> dict:
    return manual.load()


@router.get("/manual.pdf", dependencies=deps, summary="Il manuale dei processi di QUANTO in PDF (costruito dallo stesso testo)")
def hq_manual_pdf() -> Response:
    return Response(content=manual.to_pdf(), media_type="application/pdf", headers={"Content-Disposition": 'attachment; filename="QUANTO_manuale_dei_processi.pdf"'})


DOC_FILES = {"riassunto": ("QUANTO_riassunto.pdf", "Riassunto di QUANTO (7 pagine)"), "dossier": ("QUANTO_v4_2_documento_completo.pdf", "Dossier completo v5.0")}


@router.get("/files", dependencies=deps, summary="I documenti di presentazione di QUANTO disponibili al download")
def hq_files() -> list:
    return [{"key": k, "filename": f, "title": t} for k, (f, t) in DOC_FILES.items()]


@router.get("/files/{key}.pdf", dependencies=deps, summary="Scarica il riassunto o il dossier in PDF")
def hq_file_pdf(key: str) -> Response:
    if key not in DOC_FILES:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Documento non trovato")
    from pathlib import Path
    path = Path(__file__).resolve().parents[2] / "data" / "docs" / DOC_FILES[key][0]
    if not path.exists():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Il file non è presente su questo server")
    return Response(content=path.read_bytes(), media_type="application/pdf", headers={"Content-Disposition": f'attachment; filename="{DOC_FILES[key][0]}"'})


@router.get("/operations", dependencies=deps, summary="Mappa di tutte le operazioni fattibili con le loro fasi e le statistiche")
def hq_operations() -> list:
    return hq.operations_catalog()


@router.get("/timeline", dependencies=deps, summary="Timeline degli eventi (filtrabile)")
def hq_timeline(op: Optional[str] = None, project: Optional[str] = None, bando: Optional[str] = None, event_status: Optional[str] = Query(default=None, alias="status"),
                limit: int = Query(default=100, ge=1, le=500), before_id: Optional[int] = None) -> list:
    return events.list_events(op=op, project_id=project, bando_id=bando, status=event_status, limit=limit, before_id=before_id)


@router.get("/runs/{run_id}", dependencies=deps, summary="Esecuzione salvata (richiesta e risposta complete, con la traccia dell'algoritmo)")
def hq_run(run_id: int) -> dict:
    run = hq.get_run(run_id)
    if run is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Esecuzione non trovata")
    return run


@router.get("/projects", dependencies=deps, summary="Elenco dei progetti lavorati")
def hq_projects() -> list:
    return hq.projects_index()


@router.get("/projects/{project_id}", dependencies=deps, summary="Fascicolo di un progetto: timeline, esecuzioni, documenti, registrazione")
def hq_project(project_id: str) -> dict:
    return hq.project_dossier(project_id)


@router.get("/bandi/{bando_id}", dependencies=deps, summary="Fascicolo di un bando: regole, requisiti, fonti, progetti che lo hanno usato")
def hq_bando(bando_id: str) -> dict:
    dossier = hq.bando_dossier(bando_id)
    if dossier is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Bando non trovato")
    return dossier


@router.get("/documents", dependencies=deps, summary="Documenti lavorati (bandi caricati, import, export)")
def hq_documents(kind: Optional[str] = None, limit: int = Query(default=200, ge=1, le=500)) -> list:
    return hq.documents_index(kind, limit)


@router.get("/db/tables", dependencies=deps, summary="Tabelle del database (sola lettura)")
def hq_db_tables() -> list:
    return hq.db_tables()


@router.get("/db/table/{table}", dependencies=deps, summary="Righe di una tabella (sola lettura, paginate)")
def hq_db_rows(table: str, limit: int = Query(default=50, ge=1, le=200), offset: int = Query(default=0, ge=0)) -> dict:
    try:
        return hq.db_rows(table, limit, offset)
    except KeyError:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Tabella non consultabile") from None


# ------------------------------------------------------------------ archivio bandi: vedere, correggere, eliminare
class RuleValue(BaseModel):
    model_config = ConfigDict(extra="forbid")
    value: object


class RequirementIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    topic: str = Field(..., min_length=2, max_length=120)
    kind: str = Field(..., pattern=r"^(OBBLIGO|DIVIETO|LIMITE|INFO|DA_REVISIONARE)$")
    text: str = Field(..., min_length=5, max_length=2000)
    criteria: List[int] = Field(default_factory=list, max_length=60)


class RequirementPatch(BaseModel):
    model_config = ConfigDict(extra="forbid")
    kind: Optional[str] = Field(default=None, pattern=r"^(OBBLIGO|DIVIETO|LIMITE|INFO|DA_REVISIONARE)$")
    topic: Optional[str] = Field(default=None, max_length=120)
    criteria: Optional[List[int]] = Field(default=None, max_length=60)


class RenameIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str = Field(..., min_length=3, max_length=200)


def _log(op: str, summary: str, request: Request, bando_id: Optional[str] = None, details: Optional[dict] = None) -> None:
    events.record(op, summary, bando_id=bando_id, actor=actor_of(request), details=details)


@router.get("/archive", dependencies=deps, summary="Tutti i bandi in memoria (predefiniti, dal web, caricati) con contatori")
def archive_list() -> dict:
    return {"bandi": archive.list_archive(), "deleted_defaults": archive.tombstones()}


@router.get("/archive/{bando_id}", dependencies=deps, summary="Tutto di un bando: regole (anche in disaccordo), requisiti, fonti e file originali")
def archive_detail(bando_id: str) -> dict:
    d = archive.bando_archive(bando_id)
    if d is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Bando non trovato")
    return d


@router.get("/archive/{bando_id}/consultant", dependencies=deps, summary="Scheda per il consulente: cosa dicono i documenti, cosa non dicono, cosa cercare e come verificare")
def archive_consultant(bando_id: str) -> dict:
    s = consultant.consultant_sheet(bando_id)
    if s is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Bando non trovato")
    return s


@router.get("/archive/{bando_id}/sources/{sha256}/text", dependencies=deps, summary="Testo estratto di un documento")
def archive_source_text(bando_id: str, sha256: str) -> dict:
    for s in events.list_bando_sources(bando_id):
        if s["sha256"] == sha256:
            return {"name": s["name"], "url": s.get("url"), "tier": s.get("tier"), "pages": s.get("pages"), "chars": len(s["text"]), "ts": s["ts"], "text": s["text"]}
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Fonte non trovata")


@router.get("/archive/{bando_id}/sources/{sha256}/file", dependencies=deps, summary="File originale del documento (PDF, pagina, Word) così come è stato scaricato")
def archive_source_file(bando_id: str, sha256: str, download: bool = False) -> Response:
    src = next((s for s in events.list_bando_sources(bando_id) if s["sha256"] == sha256), None)
    f = events.get_bando_file(bando_id, src["file_sha256"]) if src and src.get("file_sha256") else None
    if f is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="File originale non conservato per questo documento")
    name = "".join(c if c.isalnum() or c in "._- " else "_" for c in f["name"])[:100] or "documento"
    ctype = f.get("content_type") or "application/octet-stream"
    if ctype.startswith("text/html"):
        ctype = "text/plain; charset=utf-8"   # una pagina scaricata si mostra come testo: non si esegue nel browser del manager
    disp = "attachment" if download else "inline"
    return Response(content=f["data"], media_type=ctype, headers={"Content-Disposition": f'{disp}; filename="{name}"', "X-Content-Type-Options": "nosniff"})


@router.delete("/archive/{bando_id}/sources/{sha256}", dependencies=deps, summary="Elimina un documento (testo e file originale) dalla memoria del bando")
def archive_delete_source(bando_id: str, sha256: str, request: Request) -> dict:
    if not archive.delete_source(bando_id, sha256):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Fonte non trovata")
    _log("hq.bando.source.delete", f"Documento eliminato dal bando {bando_id}", request, bando_id, {"sha256": sha256})
    return {"deleted": True}


@router.post("/archive/{bando_id}/reanalyze", dependencies=deps, summary="Rilegge tutti i documenti in memoria (ricalcola regole automatiche e requisiti)")
def archive_reanalyze(bando_id: str, request: Request) -> dict:
    if Ingestion.get_bando(bando_id) is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Bando non trovato")
    if not events.list_bando_sources(bando_id):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Nessun documento in memoria da analizzare")
    res = analysis.run_analysis(bando_id)
    _log("bando.research.analyze", f"Rilettura del manager: {len(res['requirements'])} requisiti da {res['sources']} fonti", request, bando_id,
         {"requirements": len(res["requirements"]), "report": res["report"]})
    return {"requirements": len(res["requirements"]), "rules_published": res["outcome"].published, "sources_report": res["report"]}


@router.put("/archive/{bando_id}/rules/{key}", dependencies=deps, summary="Imposta o corregge una regola (decisione del manager)")
def archive_set_rule(bando_id: str, key: str, body: RuleValue, request: Request) -> dict:
    try:
        v = archive.set_rule(bando_id, key, body.value)
    except KeyError:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Bando non trovato") from None
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc
    _log("hq.bando.rule.set", f"Regola {key} = {v} nel bando {bando_id}", request, bando_id, {"rule": key, "value": v})
    return {"rule": key, "value": v}


@router.delete("/archive/{bando_id}/rules/{key}", dependencies=deps, summary="Elimina una regola")
def archive_delete_rule(bando_id: str, key: str, request: Request) -> dict:
    if not archive.delete_rule(bando_id, key):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Regola non trovata")
    _log("hq.bando.rule.delete", f"Regola {key} eliminata dal bando {bando_id}", request, bando_id)
    return {"deleted": True}


@router.post("/archive/{bando_id}/requirements", dependencies=deps, status_code=status.HTTP_201_CREATED, summary="Aggiunge un requisito a mano")
def archive_add_requirement(bando_id: str, body: RequirementIn, request: Request) -> dict:
    if Ingestion.get_bando(bando_id) is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Bando non trovato")
    seq = archive.add_requirement(bando_id, body.topic, body.kind, body.text, body.criteria)
    _log("hq.bando.requirement.add", f"Requisito aggiunto al bando {bando_id}", request, bando_id, {"seq": seq})
    return {"seq": seq}


@router.patch("/archive/{bando_id}/requirements/{seq}", dependencies=deps, summary="Riclassifica un requisito (tipo, tema, controlli collegati)")
def archive_patch_requirement(bando_id: str, seq: int, body: RequirementPatch, request: Request) -> dict:
    if not archive.update_requirement(bando_id, seq, body.kind, body.topic, body.criteria):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Requisito non trovato")
    _log("hq.bando.requirement.update", f"Requisito {seq} riclassificato nel bando {bando_id}", request, bando_id)
    return {"updated": True}


@router.delete("/archive/{bando_id}/requirements/{seq}", dependencies=deps, summary="Elimina un requisito")
def archive_delete_requirement(bando_id: str, seq: int, request: Request) -> dict:
    if not archive.delete_requirement(bando_id, seq):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Requisito non trovato")
    _log("hq.bando.requirement.delete", f"Requisito {seq} eliminato dal bando {bando_id}", request, bando_id)
    return {"deleted": True}


@router.patch("/archive/{bando_id}", dependencies=deps, summary="Rinomina il bando")
def archive_rename(bando_id: str, body: RenameIn, request: Request) -> dict:
    if not archive.rename_bando(bando_id, body.name):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Bando non trovato")
    _log("hq.bando.rename", f"Bando {bando_id} rinominato «{body.name}»", request, bando_id)
    return {"renamed": True}


@router.delete("/archive/{bando_id}", dependencies=deps, summary="Elimina il bando con tutti i suoi documenti, file, regole e requisiti")
def archive_delete(bando_id: str, request: Request) -> dict:
    counts = archive.delete_bando(bando_id)
    if counts is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Bando non trovato")
    _log("hq.bando.delete", f"Bando {bando_id} eliminato ({counts['bando_sources']} documenti, {counts['rules']} regole, {counts['requirements']} requisiti)", request, bando_id, counts)
    return {"deleted": True, "removed": counts}


@router.post("/archive/restore-defaults", dependencies=deps, summary="Ripristina i bandi predefiniti eliminati")
def archive_restore(request: Request) -> dict:
    n = archive.restore_defaults()
    _log("hq.bando.restore", f"Ripristinati {n} bandi predefiniti", request)
    return {"restored": n}


@router.get("/archive/{bando_id}/export.zip", dependencies=deps, summary="Scarica tutto il bando: scheda JSON, testi e file originali")
def archive_export(bando_id: str) -> Response:
    data = archive.export_zip(bando_id)
    if data is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Bando non trovato")
    return Response(content=data, media_type="application/zip", headers={"Content-Disposition": f'attachment; filename="{bando_id}.zip"'})


# ------------------------------------------------------------------ database: correzione dei dati (non del registro firmato)
@router.delete("/db/table/{table}/row/{rowid}", dependencies=deps, summary="Elimina una riga (tranne il registro firmato)")
def db_delete_row(table: str, rowid: str, request: Request) -> dict:
    try:
        ok = archive.db_delete_row(table, rowid)
    except KeyError:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Tabella non consultabile") from None
    except PermissionError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc
    if not ok:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Riga non trovata")
    _log("hq.db.delete_row", f"Riga {rowid} eliminata dalla tabella {table}", request, None, {"table": table, "rowid": rowid})
    return {"deleted": True}


@router.delete("/db/table/{table}", dependencies=deps, summary="Svuota una tabella (serve confirm=<nome tabella>); il registro firmato è escluso")
def db_clear(table: str, request: Request, confirm: str = Query(default="")) -> dict:
    if confirm != table:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Per svuotare la tabella passa confirm=<nome della tabella>")
    try:
        n = archive.db_clear_table(table)
    except KeyError:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Tabella non consultabile") from None
    except PermissionError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc
    _log("hq.db.clear", f"Tabella {table} svuotata ({n} righe)", request, None, {"table": table, "rows": n})
    return {"deleted_rows": n}


@router.get("/db/table/{table}/export.csv", dependencies=deps, summary="Esporta una tabella in CSV (testi completi, file come dimensione)")
def db_export(table: str) -> Response:
    try:
        data = archive.db_export_csv(table)
    except KeyError:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Tabella non consultabile") from None
    return Response(content=data.encode("utf-8-sig"), media_type="text/csv; charset=utf-8", headers={"Content-Disposition": f'attachment; filename="{table}.csv"'})


# ------------------------------------------------------------------ utenti (solo manager)
class UserCreate(BaseModel):
    email: str = Field(..., max_length=200)
    name: str = Field(..., min_length=1, max_length=120)
    password: str = Field(..., min_length=1, max_length=200)
    role: str = "USER"


class UserPatch(BaseModel):
    role: Optional[str] = None
    active: Optional[bool] = None
    name: Optional[str] = Field(default=None, max_length=120)
    new_password: Optional[str] = Field(default=None, max_length=200)
    unlock: bool = False


def _user_guard(fn, *a, **kw):
    try:
        return fn(*a, **kw)
    except users.UserError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc
    except KeyError:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Utente non trovato") from None


@router.get("/users", dependencies=deps, summary="Utenti dell'app")
def list_users() -> list:
    return users.list_users()


@router.post("/users", dependencies=deps, status_code=status.HTTP_201_CREATED, summary="Crea un utente (la password iniziale la comunichi tu, va cambiata al primo accesso)")
def create_user(body: UserCreate, request: Request) -> dict:
    return _user_guard(users.create_user, body.email, body.name, body.password, body.role, actor_of(request))


@router.patch("/users/{user_id}", dependencies=deps, summary="Cambia ruolo, attiva o disattiva, reimposta la password, sblocca")
def patch_user(user_id: int, body: UserPatch, request: Request) -> dict:
    return _user_guard(users.update_user, user_id, actor_of(request), body.role, body.active, body.name, body.new_password, body.unlock)


class Ask(BaseModel):
    question: str = Field(..., min_length=1, max_length=500)


class DataQuery(BaseModel):
    model_config = ConfigDict(extra="ignore")
    dataset: str = Field(..., max_length=60)
    filters: list = Field(default_factory=list, max_length=10)
    group_by: Optional[str] = Field(default=None, max_length=60)
    bucket: Optional[str] = Field(default=None, max_length=10)
    measure: Optional[str] = Field(default=None, max_length=10)
    measure_column: Optional[str] = Field(default=None, max_length=60)
    columns: list = Field(default_factory=list, max_length=30)
    order_by: Optional[str] = Field(default=None, max_length=60)
    order: Optional[str] = Field(default=None, max_length=4)
    limit: int = Field(default=100, ge=1, le=500)


@router.post("/ask", dependencies=deps, summary="Chatbot interno: domanda in italiano sui dati di QUANTO (risposta con dati, grafico e ricerca usata)")
def hq_ask(body: Ask, request: Request) -> dict:
    out = hq_assistant.ask(body.question)
    events.record("hq.ask", "Domanda al chatbot interno", actor=actor_of(request), details={"engine": out.get("engine"), "dataset": (out.get("plan") or {}).get("dataset")})
    return out


@router.get("/datacenter", dependencies=deps, summary="Gli insiemi di dati interrogabili, con colonne e numero di righe")
def hq_datacenter() -> list:
    return datacenter.catalog()


def _run(body: DataQuery) -> dict:
    import psycopg
    try:
        return datacenter.run(body.model_dump())
    except (datacenter.QueryError, ValueError, TypeError, psycopg.Error) as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=f"Ricerca non valida: {exc}") from exc


@router.post("/datacenter/query", dependencies=deps, summary="Ricerca controllata in sola lettura su un insieme di dati")
def hq_datacenter_query(body: DataQuery) -> dict:
    return _run(body)


@router.post("/datacenter/query.csv", dependencies=deps, summary="La stessa ricerca, scaricata in CSV")
def hq_datacenter_csv(body: DataQuery) -> Response:
    res = _run(body)
    return Response(content="\ufeff" + datacenter.to_csv(res), media_type="text/csv; charset=utf-8",
                    headers={"Content-Disposition": f'attachment; filename="quanto_{res["dataset"]}.csv"'})


class AccessApprove(BaseModel):
    level: str = Field(..., max_length=20)


class AccessReject(BaseModel):
    reason: str = Field(default="", max_length=500)


def _access_guard(fn, *a):
    try:
        return fn(*a)
    except access.AccessError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc
    except KeyError:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Richiesta non trovata") from None


@router.get("/access-requests", dependencies=deps, summary="Richieste di accesso (prima quelle da decidere) con i livelli disponibili e le e-mail già pronte")
def access_list(request_status: Optional[str] = Query(default=None, alias="status")) -> dict:
    return {"requests": access.list_requests(request_status), "counts": access.counts(), "levels": [{"id": k, "label": v, "help": access.LEVEL_HELP[k]} for k, v in access.LEVELS.items()]}


@router.post("/access-requests/{request_id}/approve", dependencies=deps, summary="Approva la richiesta con il livello scelto: l'account si attiva e l'e-mail resta pronta da inviare")
def access_approve(request_id: int, body: AccessApprove, request: Request) -> dict:
    return _access_guard(access.approve, request_id, body.level, actor_of(request))


@router.post("/access-requests/{request_id}/reject", dependencies=deps, summary="Rifiuta la richiesta (motivo facoltativo, entra nella risposta preparata)")
def access_reject(request_id: int, body: AccessReject, request: Request) -> dict:
    return _access_guard(access.reject, request_id, body.reason, actor_of(request))


@router.post("/access-requests/{request_id}/mail-sent", dependencies=deps, summary="Segna come inviata l'e-mail preparata")
def access_mail_sent(request_id: int, request: Request) -> dict:
    return _access_guard(access.mark_mail_sent, request_id, actor_of(request))


class TokenGrant(BaseModel):
    tokens: float = Field(..., ge=0.1, le=100000)
    note: str = Field(default="", max_length=300)


@router.get("/people", dependencies=deps, summary="Gli iscritti: dati, accessi, uso e token messi da parte per il futuro (solo il titolare)")
def people_list() -> dict:
    from app.core import people
    return people.overview()


@router.get("/users/{user_id}/tokens", dependencies=deps, summary="Saldo e movimenti dei token di un utente")
def user_tokens(user_id: int) -> dict:
    u = users.get(user_id)
    if u is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Utente non trovato")
    return tokens.overview({"id": u["id"], "email": u["email"]})


@router.post("/users/{user_id}/tokens", dependencies=deps, status_code=status.HTTP_201_CREATED, summary="Accredita token a un utente (ricarica elaborata o regalo)")
def grant_tokens(user_id: int, body: TokenGrant, request: Request) -> dict:
    try:
        return tokens.grant(user_id, body.tokens, body.note, actor_of(request), kind="TOPUP" if "ricarica" in body.note.lower() else "GRANT")
    except KeyError:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Utente non trovato") from None
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc


@router.get("/template-examples", dependencies=deps, summary="Gli esempi del motore collettivo: budget costruiti sulle regole dei bandi e verificati con esse")
def template_examples_list() -> dict:
    from app.core import template_examples as te, template_learning as tl
    from app.core.db import connect
    te.ensure()
    with connect() as conn:
        rows = conn.execute("SELECT * FROM budget_templates WHERE origin='ESEMPIO' ORDER BY bando_id, ateco_code, id").fetchall()
    items = [tl._row(r) for r in rows]
    for t in items:
        t.pop("owner", None)
    return {"count": len(items), "items": items, "enabled": te.enabled(),
            "note": "Esempi costruiti sulle regole dei bandi e verificati con esse: non sono budget reali e non hanno un esito di bando. Pesano la metà e escono dal calcolo con 8 template reali nel gruppo."}


@router.post("/template-examples", dependencies=deps, status_code=status.HTTP_201_CREATED, summary="Crea gli esempi mancanti e rifà quelli le cui regole sono cambiate")
def template_examples_seed(request: Request) -> dict:
    from app.core import template_examples as te
    if not te.enabled():
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Gli esempi sono disattivati (QUANTO_SEED_TEMPLATES=0)")
    te._DONE["generation"] = None
    return te.seed(actor_of(request))


@router.delete("/template-examples", dependencies=deps, summary="Elimina tutti gli esempi: non si rimettono da soli")
def template_examples_remove(request: Request) -> dict:
    from app.core import template_examples as te
    return {"deleted": te.remove_all(actor_of(request))}
