"""Biblioteca dei bandi: elenco, dettaglio, selezione e caricamento di un nuovo bando (testo o PDF)."""
import base64
import binascii
import io
import re
from datetime import date
from typing import List, Optional

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, Request, Response, status
from pydantic import BaseModel, Field, model_validator

from app.api.deps import actor_of, require_auth, require_hq, user_of
from app.api.endpoints.tokens import not_enough
from app.core import analysis, application_forms, bandi, discovery, events, limits, official_sources, pipeline, research, tokens, webhooks
from app.core.ingestion import Ingestion

router = APIRouter()
MAX_UPLOAD_BYTES = 3_000_000
MAX_PDF_PAGES = 250


class UploadRequest(BaseModel):
    name: str = Field(..., min_length=3, max_length=200, description="Denominazione del bando")
    bando_id: Optional[str] = Field(default=None, max_length=64, pattern=r"^[A-Za-z0-9._\-]+$")
    filename: str = Field(default="bando.txt", max_length=200)
    text: Optional[str] = Field(default=None, max_length=500_000)
    content_base64: Optional[str] = Field(default=None, description="Contenuto del file (PDF o testo) in base64")
    issuer: Optional[str] = Field(default=None, max_length=120)
    source_url: Optional[str] = Field(default=None, max_length=300)

    @model_validator(mode="after")
    def _one_source(self) -> "UploadRequest":
        if not self.text and not self.content_base64:
            raise ValueError("Carica il file del bando oppure incollane il testo")
        return self


def _limit(op: str, request: Request) -> None:
    try:
        limits.check(op, actor_of(request))
    except limits.TooMany as exc:
        raise HTTPException(status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail=str(exc), headers={"Retry-After": "600"}) from exc


def _slug(name: str) -> str:
    return "CUSTOM-" + re.sub(r"[^A-Za-z0-9]+", "-", name).strip("-").upper()[:40]


def _web_slug(name: str) -> str:
    return "WEB-" + re.sub(r"[^A-Za-z0-9]+", "-", name).strip("-").upper()[:40]


# ------------------------------------------------------------------ ricerca sul web
class ResearchSearch(BaseModel):
    name: str = Field(..., min_length=3, max_length=120, description="Nome del bando da cercare")
    hint: str = Field(default="", max_length=120, description="Parole in più per restringere la ricerca (ente, anno…)")
    urls: List[str] = Field(default_factory=list, max_length=5, description="Link ufficiali che conosci già")


class ResearchFetch(BaseModel):
    bando_id: str = Field(..., max_length=64, pattern=r"^[A-Za-z0-9._\-]+$")
    url: str = Field(..., min_length=8, max_length=800)


class ResearchRun(BaseModel):
    bando_id: str = Field(..., max_length=64, pattern=r"^[A-Za-z0-9._\-]+$")
    urls: List[str] = Field(default_factory=list, max_length=8, description="Indirizzi ufficiali già noti (passano per primi)")


class ResearchAnalyze(BaseModel):
    bando_id: str = Field(..., max_length=64, pattern=r"^[A-Za-z0-9._\-]+$")


def _pdf_text(data: bytes) -> str:
    from pypdf import PdfReader

    reader = PdfReader(io.BytesIO(data))
    if len(reader.pages) > MAX_PDF_PAGES:
        raise ValueError(f"PDF troppo lungo ({len(reader.pages)} pagine, max {MAX_PDF_PAGES})")
    return "\n".join((p.extract_text() or "") for p in reader.pages)


def _charge_study(request: Request, bando_id: str):
    """Studiare un bando: 3 token se è nuovo, 1 se si rifà uno già in memoria; una volta al giorno per bando. Restituisce l'utente e ciò che è stato addebitato."""
    user = user_of(request)
    info = tokens.study_cost(bando_id)
    key = f"study:{user['id'] if user else 0}:{bando_id}:{date.today().isoformat()}"
    try:
        res = tokens.spend(user, info["op"], info["cost"], ref=bando_id, dedupe=key,
                           note="Studio di un bando nuovo" if not info["cached"] else "Nuovo studio di un bando già in memoria")
    except tokens.NotEnoughTokens as exc:
        raise not_enough(exc) from exc
    return user, {"charged": res["charged"], "new": not info["cached"], "op": info["op"], "key": key}


def _settle_study(user, bando_id: str, paid: dict, status_: Optional[str]) -> None:
    """Esito dello studio: senza risultato i token tornano; un bando nuovo letto per intero ne restituisce 1 (premio al catalogo)."""
    if not paid or not paid["charged"]:
        return
    if status_ in ("ERRORE", "INSUFFICIENTE"):
        tokens.refund(user, paid["op"], paid["charged"], ref=bando_id, note="Studio senza risultato", release=paid["key"])
    elif status_ == "COMPLETA" and paid["new"]:
        tokens.refund(user, "study_bonus", tokens.BONUS_COMPLETE_STUDY, ref=bando_id, note="Premio al catalogo: bando nuovo letto per intero",
                      dedupe=f"bonus:{user['id']}:{bando_id}:{date.today().isoformat()}")


@router.post("/research/search", dependencies=[Depends(require_auth)], summary="Cerca il bando sul web: pagine e documenti, ufficiali per primi")
def research_search(body: ResearchSearch, request: Request) -> dict:
    timer = events.Timer()
    _limit("bando.research.search", request)
    bandi.ensure_seeded()
    bando_id = _web_slug(body.name)
    try:
        result = research.search_web(body.name, body.hint, body.urls, discover=discovery.discover)
    except research.ResearchError as exc:
        raise HTTPException(status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail=str(exc)) from exc
    cands = result["candidates"]
    official = sum(1 for c in cands if c["tier"] == "UFFICIALE")
    events.record("bando.research.search", f"Ricerca web «{body.name}»: {len(cands)} risultati pertinenti ({official} ufficiali)", bando_id=bando_id,
                  status="OK" if cands else "WARN", actor=actor_of(request), duration_ms=timer.ms,
                  details={"queries": result["queries"], "engine_errors": result["engine_errors"], "top": [c["url"] for c in cands[:8]]})
    return {"bando_id": bando_id, "name": body.name.strip(), **result}


class ResearchConfirm(BaseModel):
    name: str = Field(..., min_length=3, max_length=120)
    bando_id: Optional[str] = Field(default=None, max_length=64, pattern=r"^[A-Za-z0-9._\-]+$", description="Se il bando è già nel catalogo interno")


def _company_profile(request: Request):
    """Il profilo dell'azienda del lavoro attivo (per dire quali bandi la riguardano); nessuno se non c'è un lavoro o non ha dati."""
    from app.api.deps import scope_of
    from app.core import company_profile as cp
    try:
        p = cp.profile_values(scope_of(request))
    except Exception:  # noqa: BLE001 - senza profilo la ricerca resta quella di sempre
        return None
    return p if (p.get("region") or p.get("ateco_code")) else None


class SignalBody(BaseModel):
    signal: str = Field(..., description="NOT_FOR_ME (non è per questa azienda) o FOR_ME (invece è per lei)")
    engine_fit: Optional[str] = Field(default=None, max_length=16, description="Il giudizio di QUANTO al momento del segnale")


@router.post("/{bando_id}/signal", dependencies=[Depends(require_auth)], summary="Segnala che il giudizio di pertinenza sbaglia (anonimo): serve a migliorare il dizionario dei settori")
def relevance_signal(bando_id: str, body: SignalBody, request: Request) -> dict:
    from app.core import relevance
    profile = _company_profile(request) or {}
    try:
        return relevance.record_signal(actor_of(request), bando_id, body.signal, body.engine_fit, profile)
    except KeyError:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Bando non trovato") from None
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc


@router.delete("/{bando_id}/signal", dependencies=[Depends(require_auth)], summary="Annulla la propria segnalazione di pertinenza su questo bando")
def relevance_signal_withdraw(bando_id: str, request: Request) -> dict:
    from app.core import relevance
    return relevance.withdraw_signal(actor_of(request), bando_id)


@router.get("/relevance/signals", dependencies=[Depends(require_hq)], summary="Solo Quartier Generale: i bandi su cui gli studi non sono d'accordo con il giudizio di pertinenza")
def relevance_signals() -> dict:
    from app.core import relevance
    return {"signals": relevance.signal_summary()}


@router.get("/search", summary="Cerca per nome (esatto o approssimato) tra i bandi già in memoria")
def search_internal(request: Request, q: str = Query(..., min_length=2, max_length=120),
                    for_company: bool = Query(default=False, description="Solo i bandi che possono riguardare l'azienda del lavoro (regione, settore, soggetti)")) -> dict:
    return {"query": q, "matches": bandi.search_catalog(q, profile=_company_profile(request) if for_company else None)}


@router.get("/catalog", summary="Sfoglia tutti i bandi in memoria: i curati e le voci del catalogo nazionale, con ricerca, filtro per ente e paginazione")
def browse(request: Request, q: str = Query(default="", max_length=120), issuer: Optional[str] = Query(default=None, max_length=200),
           only_new: bool = Query(default=False, description="Solo le voci non ancora analizzate (né curate né con regole/fonti)"),
           page: int = Query(default=1, ge=1), page_size: int = Query(default=30, ge=1, le=100),
           described: Optional[bool] = Query(default=None, description="Solo le voci con (true) o senza (false) la scheda ufficiale già letta"),
           with_meta: bool = Query(default=False, description="Aggiunge le caratteristiche lette dalla scheda (forma di agevolazione, costi ammessi, regioni…)")) -> dict:
    return bandi.browse_catalog(q, issuer, only_new, page, page_size, described, with_meta, profile=_company_profile(request))


@router.get("/catalog/stats", summary="Numeri del catalogo nazionale: voci, schede lette, aperte, studiate")
def catalog_stats() -> dict:
    return bandi.catalog_stats()


@router.post("/catalog/read-more", dependencies=[Depends(require_auth)], summary="Legge subito un lotto di schede del catalogo non ancora lette: la ricerca dei bandi adatti vale su tutto il catalogo")
def catalog_read_more(request: Request) -> dict:
    from app.core import catalog_meta
    _limit("catalog.read_more", request)
    events.record("catalog.read_more", "Chiesta la lettura di altre schede del catalogo", actor=actor_of(request))
    out = catalog_meta.describe_batch(limit=160, workers=24, budget_s=22.0, actor="studio", retry_after_h=6)
    return {k: out.get(k, 0) for k in ("read", "errors", "closed", "rejected", "remaining", "waiting", "seconds")}


@router.get("/catalog/issuers", summary="Elenco degli enti presenti nel catalogo, per il filtro della sfoglia")
def catalog_issuers() -> list:
    return bandi.catalog_issuers()


@router.post("/research/confirm", dependencies=[Depends(require_auth)],
             summary="Il cliente conferma «è il bando giusto»: registra la richiesta e controlla la cache prima di scaricare")
def research_confirm(body: ResearchConfirm, request: Request) -> dict:
    _limit("bando.research.confirm", request)
    bandi.ensure_seeded()
    bando_id = body.bando_id or _web_slug(body.name)
    if Ingestion.get_bando(bando_id) is None:
        if body.bando_id and body.bando_id != _web_slug(body.name):
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Bando non trovato nel catalogo")
        if problem := bandi.name_problem(body.name):                          # il nome lo leggeranno tutti gli studi
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=problem)
        Ingestion.catalog(bando_id, body.name.strip(), None, None, None)      # ricerca mirata: il bando entra nel catalogo solo dopo la conferma
    cache_hit = Ingestion.confirm(bando_id)
    st = Ingestion.status(bando_id) or {}
    sources = len(events.list_bando_sources(bando_id))
    complete = cache_hit and sources > 0 and st.get("rules_pending_human_review", 0) == 0
    events.record("bando.research.confirm", f"Bando confermato: {body.name.strip()[:80]} — " + ("regole già in cache" if cache_hit else "estrazione necessaria"),
                  bando_id=bando_id, actor=actor_of(request), details={"cache_hit": cache_hit, "sources": sources})
    return {"bando_id": bando_id, "cache_hit": cache_hit, "complete": complete, "sources": sources, "extraction_status": st.get("extraction_status"),
            "requested_by_clients_count": st.get("requested_by_clients_count")}


@router.post("/research/fetch", dependencies=[Depends(require_auth)], summary="Scarica una pagina o un PDF, ne salva il testo in memoria e restituisce i link utili")
def research_fetch(body: ResearchFetch, request: Request) -> dict:
    timer = events.Timer()
    b = Ingestion.get_bando(body.bando_id)
    if b is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Bando non trovato: avvia prima la ricerca")
    _limit("bando.research.fetch", request)
    try:
        if body.url.startswith(("http://", "https://")) and not official_sources.is_official_for(body.url, b):
            raise research.ResearchError(pipeline.NOT_OFFICIAL)                # un sito qualsiasi non si apre nemmeno
        doc = research.fetch_document(body.url)
        if no := pipeline.refusal(b, doc, body.url):
            raise research.ResearchError(no)
        doc["tier"] = "UFFICIALE"
    except research.ResearchError as exc:
        events.record("bando.research.fetch", f"Download non riuscito: {body.url[:120]} — {exc}", bando_id=body.bando_id, status="WARN",
                      actor=actor_of(request), duration_ms=timer.ms, details={"url": body.url, "error": str(exc)})
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc
    warns = list(doc["warnings"])
    if doc["chars"] > events.MAX_SOURCE_TEXT:
        warns.append(f"Testo salvato solo per i primi {events.MAX_SOURCE_TEXT:,} caratteri su {doc['chars']:,} (il file originale è conservato per intero)".replace(",", "."))
    digest = pipeline.store_fetched(body.bando_id, doc, actor_of(request))
    known = {research.normalize_url(s["url"]) for s in events.list_bando_sources(body.bando_id) if s.get("url")}
    links = research.find_links(doc["url"], doc["links"], known, focus=b["name"])
    events.record("bando.research.fetch", f"Scaricato {doc['kind']} ({doc['tier'].lower()}): {doc['title'][:80]}, {doc['chars']} caratteri",
                  bando_id=body.bando_id, actor=actor_of(request), duration_ms=timer.ms,
                  details={"url": doc["url"], "sha256": digest, "size_bytes": doc["size_bytes"], "pages": doc["pages"], "links_found": len(links), "warnings": doc["warnings"]})
    return {"source": {"name": doc["title"], "url": doc["url"], "tier": doc["tier"], "kind": doc["kind"], "chars": doc["chars"], "pages": doc["pages"],
                       "size_bytes": doc["size_bytes"], "sha256": digest, "warnings": warns}, "links": links}


@router.post("/research/run", dependencies=[Depends(require_auth)],
             summary="Processo standard: cerca, scarica, legge e valuta un bando in un colpo solo, con il rapporto di completezza")
def research_run(body: ResearchRun, request: Request) -> dict:
    if Ingestion.get_bando(body.bando_id) is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Bando non trovato")
    _limit("bando.pipeline", request)
    Ingestion.confirm(body.bando_id)
    user, paid = _charge_study(request, body.bando_id)
    try:
        report = pipeline.run(body.bando_id, body.urls, actor=actor_of(request))
    except Exception:
        _settle_study(user, body.bando_id, paid, "ERRORE")           # lo studio è fallito: i token tornano
        raise
    _settle_study(user, body.bando_id, paid, (report or {}).get("status"))
    d = bandi.get_bando_detail(body.bando_id)
    return {"bando_id": body.bando_id, "report": report, "detail": bandi.for_studio(d), "study": pipeline.study_state(body.bando_id, d)}


@router.post("/research/analyze", dependencies=[Depends(require_auth)], summary="Legge tutti i documenti in memoria: regole, requisiti, dati chiave, riferimenti di legge")
def research_analyze(body: ResearchAnalyze, request: Request, background: BackgroundTasks) -> dict:
    timer = events.Timer()
    if Ingestion.get_bando(body.bando_id) is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Bando non trovato")
    if not events.list_bando_sources(body.bando_id):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Nessun documento in memoria da analizzare")
    _limit("bando.research.analyze", request)
    user, paid = _charge_study(request, body.bando_id)
    try:
        res = analysis.run_analysis(body.bando_id)
    except Exception:
        _settle_study(user, body.bando_id, paid, "ERRORE")
        raise
    outcome, reqs = res["outcome"], res["requirements"]
    _settle_study(user, body.bando_id, paid, "COMPLETA" if (reqs and outcome.published) else ("ERRORE" if not reqs and not outcome.published else "PARZIALE"))
    detail = bandi.get_bando_detail(body.bando_id)
    to_review = [r for r in reqs if r["kind"] == "DA_REVISIONARE"]
    topics = {}
    for r in reqs:
        topics[r["topic"]] = topics.get(r["topic"], 0) + 1
    empty = [x for x in res["report"] if not x["requirements"]]
    events.record("bando.research.analyze", f"Analizzate {res['sources']} fonti: {len(outcome.published)} regole, {len(reqs)} requisiti ({len(to_review)} da rivedere), "
                  f"{len(detail['legal_refs'])} atti citati" + (f"; {len(empty)} documenti senza requisiti" if empty else ""),
                  bando_id=body.bando_id, actor=actor_of(request), duration_ms=timer.ms, status="OK" if reqs else "WARN",
                  details={"sources": res["sources"], "rules_published": sorted(outcome.published), "requirements": len(reqs), "to_review": len(to_review), "topics": topics,
                           "report": res["report"]})
    if outcome.coverage_activated:
        background.add_task(webhooks.emit, "event.bando.coverage_activated", {"bando_id": body.bando_id})
    return {"bando_id": body.bando_id, "sources": res["sources"], "rules_published": outcome.published, "requirements_total": len(reqs),
            "requirements_to_review": len(to_review), "topics": topics, "legal_refs": detail["legal_refs"], "sources_report": res["report"],
            "warning": None if reqs else "Non sono riuscito a ricavare requisiti da nessun documento: vedi il motivo per ciascuno e aggiungi il link di un'altra pagina ufficiale.", "detail": bandi.for_studio(detail)}


@router.get("/{bando_id}/application", summary="Documenti pubblici per fare la domanda (modulo, formulario, allegati) e che cosa chiedono: documenti, domande, dati, dichiarazioni")
def application(bando_id: str) -> dict:
    if Ingestion.get_bando(bando_id) is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Bando non trovato")
    return application_forms.get(bando_id)


@router.post("/{bando_id}/application/collect", dependencies=[Depends(require_auth)],
             summary="Cerca e scarica i documenti pubblici di domanda del bando e ne ricava che cosa chiedono")
def application_collect(bando_id: str, request: Request) -> dict:
    if Ingestion.get_bando(bando_id) is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Bando non trovato")
    _limit("bando.application", request)
    res = application_forms.collect(bando_id, actor=actor_of(request))
    return {**res, "application": application_forms.get(bando_id)}


@router.get("/{bando_id}/application/file/{sha256}", summary="Scarica il documento originale di domanda (PDF, Word, Excel) salvato da QUANTO")
def application_file(bando_id: str, sha256: str) -> Response:
    f = events.get_bando_file(bando_id, sha256) if re.fullmatch(r"[0-9a-f]{64}", sha256) else None
    if not f:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Documento non trovato")
    name = re.sub(r'[^A-Za-z0-9._\- ]+', "_", f["name"] or "documento")[:120]
    return Response(content=f["data"], media_type=f.get("content_type") or "application/octet-stream",
                    headers={"Content-Disposition": f'attachment; filename="{name}"', "X-Content-Type-Options": "nosniff"})


@router.get("/{bando_id}/sources/{sha256}", dependencies=[Depends(require_hq)], summary="Testo integrale di una fonte salvata in memoria (solo Quartier Generale)")
def source_text(bando_id: str, sha256: str) -> dict:
    for s in events.list_bando_sources(bando_id):
        if s["sha256"] == sha256:
            return {"name": s["name"], "url": s.get("url"), "tier": s.get("tier"), "pages": s.get("pages"), "chars": len(s["text"]), "ts": s["ts"], "text": s["text"][:400_000]}
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Fonte non trovata")


@router.get("", summary="Elenco dei bandi con copertura dei 60 criteri")
def list_all() -> list:
    return bandi.list_bandi()


@router.get("/references", summary="Quadri normativi di riferimento (es. de minimis)")
def references() -> list:
    return bandi.references()


@router.get("/{bando_id}", summary="Dettaglio del bando: regole con fonte, requisiti, copertura dei criteri, lacune")
def detail(bando_id: str) -> dict:
    d = bandi.get_bando_detail(bando_id)
    if d is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Bando non trovato")
    d = bandi.for_studio(d)
    d["study"] = pipeline.study_state(bando_id, d)              # cosa si può fare ora (budget, valore, ha senso ristudiare), detto in una frase
    return d


@router.post("/{bando_id}/select", summary="Seleziona il bando: restituisce le regole pronte per la validazione")
def select(bando_id: str, request: Request) -> dict:
    timer = events.Timer()
    d = bandi.get_bando_detail(bando_id)
    if d is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Bando non trovato")
    if d["grant_rules"] is None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Nessuna regola pubblicata per questo bando")
    events.record("bandi.select", f"Selezionato {d['name']} ({len(d['rules'])} regole, {d['coverage_summary']['REGOLA_DEL_BANDO']} criteri attivati)",
                  bando_id=bando_id, actor=actor_of(request), duration_ms=timer.ms,
                  details={"rules": len(d["rules"]), "coverage": d["coverage_summary"], "rule_version_hash": d["grant_rules"]["rule_version_hash"]})
    return {"bando_id": bando_id, "name": d["name"], "status": d["status"], "grant_rules": d["grant_rules"], "coverage_summary": d["coverage_summary"],
            "not_specified": d["not_specified"]}


@router.post("/upload", dependencies=[Depends(require_hq)], summary="Solo Quartier Generale: analizza il testo o il PDF di un bando caricato dall'operatore")
def upload(body: UploadRequest, request: Request, background: BackgroundTasks) -> dict:
    timer = events.Timer()
    bandi.ensure_seeded()
    raw = b""
    try:
        if body.content_base64:
            raw = base64.b64decode(body.content_base64, validate=True)
            if len(raw) > MAX_UPLOAD_BYTES:
                raise ValueError("File troppo grande (max 3 MB)")
            text = _pdf_text(raw) if (raw[:4] == b"%PDF" or body.filename.lower().endswith(".pdf")) else raw.decode("utf-8", errors="replace")
        else:
            text = body.text or ""
            raw = text.encode("utf-8")
    except (binascii.Error, ValueError) as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc) if isinstance(exc, ValueError) and not isinstance(exc, binascii.Error) else "Contenuto non valido") from exc
    except Exception as exc:  # PDF corrotto o cifrato
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Impossibile leggere il file (PDF corrotto o protetto?)") from exc
    if len(text.strip()) < 100:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Testo insufficiente: un PDF scansionato richiede un OCR (non incluso)")

    bando_id = body.bando_id or _slug(body.name)
    kind = "BANDO_PDF" if raw[:4] == b"%PDF" else "BANDO_TEXT"
    Ingestion.catalog(bando_id, body.name, body.issuer, None, body.source_url)
    file_sha = events.save_bando_file(bando_id, body.filename, raw, "application/pdf" if raw[:4] == b"%PDF" else "text/plain")
    digest = events.save_bando_source(bando_id, body.filename, text, url=body.source_url, origin="UPLOAD", file_sha256=file_sha,
                                      content_type="application/pdf" if raw[:4] == b"%PDF" else "text/plain")
    events.add_document(kind, body.filename, raw, bando_id=bando_id, meta={"chars": len(text)})
    Ingestion.confirm(bando_id)
    res = analysis.run_analysis(bando_id)
    outcome = res["outcome"]
    outcome.requirements = res["requirements"]
    detail = bandi.get_bando_detail(bando_id)
    to_review = [r for r in (outcome.requirements or []) if r["kind"] == "DA_REVISIONARE"]
    events.record("bando.upload", f"Analizzato «{body.name}»: {len(outcome.published)} regole, {len(outcome.requirements or [])} requisiti, {len(to_review)} da rivedere",
                  bando_id=bando_id, actor=actor_of(request), duration_ms=timer.ms,
                  details={"sha256": digest, "chars": len(text), "rules_published": sorted(outcome.published), "requirements": len(outcome.requirements or []),
                           "to_review": len(to_review), "kind": kind})
    if outcome.coverage_activated:
        background.add_task(webhooks.emit, "event.bando.coverage_activated", {"bando_id": bando_id})
    mine = next((x for x in res["report"] if x["sha256"] == digest), None)
    return {"bando_id": bando_id, "sha256": digest, "characters_read": len(text), "rules_published": outcome.published,
            "requirements_total": len(outcome.requirements or []), "requirements_to_review": len(to_review), "sources_report": res["report"],
            "this_document": mine, "warning": (mine["note"] if mine and not mine["requirements"] else None), "detail": detail}
